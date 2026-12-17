"""Independent educational air-levitation model; SI plant states, percent height output."""
from dataclasses import dataclass, asdict
import math, cmath, random

@dataclass(frozen=True)
class Plant:
    mass: float = .00272
    radius: float = .015
    rho: float = 1.2041
    drag: float = .74
    gravity: float = 9.81
    tau: float = .14
    gain: float = .136
    length: float = .30
    @property
    def beta(self): return .5*self.drag*self.rho*math.pi*self.radius**2/self.mass
    @property
    def g_eff(self): return self.gravity*(1-self.rho*4*math.pi*self.radius**3/(3*self.mass))
    @property
    def flow_eq(self): return math.sqrt(self.g_eff/self.beta)
    @property
    def bias(self): return self.flow_eq/self.gain
    @property
    def a(self): return 2*self.beta*self.flow_eq
    @property
    def b(self): return 1/self.tau
    @property
    def alpha(self): return 100/self.length
    @property
    def numerator(self): return self.alpha*self.a*self.b*self.gain
    def derivative(self,x,u,dist=0):
        h,v,f=x; rel=f-v
        return (v,self.beta*rel*abs(rel)-self.g_eff+dist,(self.gain*u-f)/self.tau)
    def linear(self,x,u,dist=0):
        h,v,f=x
        return (v,self.a*(f-self.flow_eq-v)+dist,(self.gain*u-f)/self.tau)
    def matrices(self):
        return {'A':[[0,1,0],[0,-self.a,self.a],[0,0,-self.b]],'B':[[0],[0],[self.b*self.gain]],'C':[[self.alpha,0,0]],'D':[[0]],'numerator':[self.numerator],'denominator':[1,self.a+self.b,self.a*self.b,0], 'poles':[0,-self.a,-self.b]}

def rk4(fn,x,u,dt,dist=0):
    def add(a,b,k): return tuple(v+k*w for v,w in zip(a,b))
    k1=fn(x,u,dist); k2=fn(add(x,k1,dt/2),u,dist); k3=fn(add(x,k2,dt/2),u,dist); k4=fn(add(x,k3,dt),u,dist)
    return tuple(v+dt*(a+2*b+2*c+d)/6 for v,a,b,c,d in zip(x,k1,k2,k3,k4))

def lead_coeff(v,w,ts):
    d=math.exp(-v*w*ts); return d,1-(1-d)/v

def smooth(t,start,end,y0,y1):
    """Seventh-degree transition with zero first through third endpoint derivatives."""
    if t<=start: return y0,0,0,0
    if t>=end: return y1,0,0,0
    T=end-start; q=(t-start)/T; c={4:35,5:-84,6:70,7:-20}
    return tuple((y0 if k==0 else 0)+(y1-y0)*sum(a*math.prod(range(i-k+1,i+1))*q**(i-k) for i,a in c.items() if i>=k)/T**k for k in range(4))

# Original challenge, not the lab's exact course or official solution.
GATES=[(0,5,50,12,88),(5,12,65,48,84),(12,19,32,14,53),(19,26,76,58,92),(26,33,26,10,46),(33,40,58,37,80)]

def reference(t,c):
    if c['scenario']=='step':
        if c['controller']=='feedforward': return smooth(t,1,1+c['transition'],c['initial'],c['target'])
        return (c['target'] if t>=1 else c['initial'],0,0,0)
    if c['scenario']=='challenge':
        for i,(start,end,y,lo,hi) in enumerate(GATES):
            prev=GATES[i-1][2] if i else c['initial']
            if t<end:
                # plan the change BEFORE the next narrow corridor opens
                if i+1<len(GATES) and t>=end-c['transition']:
                    return smooth(t,end-c['transition'],end,y,GATES[i+1][2]) if c['controller']=='feedforward' else (y,0,0,0)
                return (y,0,0,0)
        return GATES[-1][2],0,0,0
    return c['target'],0,0,0

DEFAULT={'scenario':'step','controller':'lead','model':'nonlinear','kp':.07,'v':5.,'w':1.4,'ts':.025,'duration':15.,'initial':35.,'target':65.,'transition':3.,'noise':0.,'disturbance':0.,'seed':42,'manual':65.,'mass_scale':1.}
RANGES={'kp':(0,1),'v':(1,20),'w':(.1,10),'ts':(.005,.2),'duration':(2,60),'initial':(5,95),'target':(5,95),'transition':(.5,4),'noise':(0,5),'disturbance':(-3,3),'seed':(0,2**32-1),'manual':(0,100),'mass_scale':(.7,1.3)}
def config(raw=None):
    if raw is not None and not isinstance(raw,dict): raise ValueError('Expected JSON object')
    c=DEFAULT.copy(); raw=raw or {}
    if set(raw)-set(c): raise ValueError('Unknown parameter')
    c.update(raw)
    for key,options in {'scenario':('step','challenge','manual'),'controller':('p','lead','feedforward','open'),'model':('nonlinear','linear','transfer')}.items():
        if c[key] not in options: raise ValueError('Invalid '+key)
    for k,(lo,hi) in RANGES.items():
        val=c[k]
        if isinstance(val,bool) or not isinstance(val,(float,int)) or not math.isfinite(val) or not lo<=val<=hi: raise ValueError(f'{k} must be in [{lo}, {hi}]')
    if int(c['seed'])!=c['seed']: raise ValueError('Seed must be an integer')
    if c['scenario']=='challenge': c['duration']=40.; c['initial']=50.
    if c['scenario']=='manual': c['controller']='open'
    if c['controller']=='feedforward' and c['scenario']=='step' and c['duration']<1+c['transition']: raise ValueError('Duration must cover transition')
    return c

def analysis(c,p):
    def g(s): return p.numerator/(s*(s+p.a)*(s+p.b))
    def k(s): return 0 if c['controller']=='open' else c['kp']*(1 if c['controller']=='p' else c['v']*(s+c['w'])/(s+c['v']*c['w']))
    rows=[]
    for i in range(241):
        w=10**(-2+i/40); s=1j*w; plant=g(s); loop=plant*k(s)
        phase=-90-math.degrees(math.atan(w/p.a)+math.atan(w/p.b))
        lp=phase+(math.degrees(math.atan(w/c['w'])-math.atan(w/(c['v']*c['w']))) if c['controller'] in ('lead','feedforward') else 0)
        rows.append({'omega':w,'plant_db':20*math.log10(abs(plant)),'plant_phase':phase,'loop_db':20*math.log10(abs(loop)) if abs(loop)>0 else None,'loop_phase':lp if abs(loop)>0 else None})
    cross=margin=None
    for a,b in zip(rows,rows[1:]):
        if a['loop_db'] is not None and a['loop_db']>=0>b['loop_db']:
            q=a['loop_db']/(a['loop_db']-b['loop_db']); cross=a['omega']*(b['omega']/a['omega'])**q; margin=180+a['loop_phase']+q*(b['loop_phase']-a['loop_phase']); break
    return {'matrices':p.matrices(),'equilibrium_input':p.bias,'equilibrium_flow':p.flow_eq,'p_gain_limit':(p.a+p.b)*p.a*p.b/p.numerator,'crossover':cross,'phase_margin':margin,'bode':rows,'lead':dict(zip(('d','z0'),lead_coeff(c['v'],c['w'],c['ts']))),'plant':asdict(p)}

def simulate(raw=None):
    c=config(raw); nominal=Plant(); p=Plant(mass=nominal.mass*c['mass_scale']); ts=c['ts']; rng=random.Random(c['seed']); x=(c['initial']/p.alpha,0,p.flow_eq); lead=0.; d,_=lead_coeff(c['v'],c['w'],ts); rows=[]; t=0.; hits=0; saturated_time=0.; contacts=0; peak=0.; sum_sq=0.; sum_abs=0.; elapsed=0.; collision_time=0.
    # Transfer-function companion states [output deviation, first derivative, second derivative].
    z=(0.,0.,0.); origin=c['initial']; u=nominal.bias
    def transfer(z,u,dist):
        # Disturbance is acceleration: its derivative is not modeled in this canonical realization.
        return (z[1],z[2],p.numerator*(u-p.bias)-(p.a+p.b)*z[2]-p.a*p.b*z[1])
    if c['model']=='transfer' and c['disturbance']!=0: raise ValueError('Acceleration disturbance is available for state-space models only')
    while True:
        h,v,f=x; y=h*p.alpha if c['model']!='transfer' else origin+z[0]; vel=v if c['model']!='transfer' else z[1]/p.alpha
        r,r1,r2,r3=reference(t,c); measured=y+rng.gauss(0,c['noise']); e=r-measured; ff=0.
        if c['controller']=='feedforward': ff=(r3+(nominal.a+nominal.b)*r2+nominal.a*nominal.b*r1)/nominal.numerator
        if c['controller']=='open': fb=0.; command=c['manual']
        else:
            fb=c['kp']*(e if c['controller']=='p' else lead+c['v']*e); command=nominal.bias+fb+ff
        u=max(0.,min(100.,command)); saturated=abs(u-command)>1e-9
        gate=next((g for g in GATES if g[0]<=t<g[1]),GATES[-1]) if c['scenario']=='challenge' else None
        if gate:
            # Moving corridor anticipates each upcoming gate; same geometry for all controllers.
            idx=GATES.index(gate); lo,hi=gate[3:5]
            if idx+1<len(GATES) and t>=gate[1]-c['transition']:
                nxt=GATES[idx+1]; lo=smooth(t,gate[1]-c['transition'],gate[1],lo,nxt[3])[0]; hi=smooth(t,gate[1]-c['transition'],gate[1],hi,nxt[4])[0]
        else: lo,hi=0,100
        collision=bool(gate and not lo<=y<=hi)
        if collision and (not rows or not rows[-1]['collision']): hits+=1
        rows.append({'t':round(t,8),'height':y,'reference':r,'measured':measured,'error':r-y,'input':u,'feedback':fb,'feedforward':ff,'velocity':vel,'airflow':f if c['model']!='transfer' else None,'saturated':saturated,'collision':collision,'low':lo,'high':hi})
        if t>=c['duration']-1e-9: break
        dt=min(ts,c['duration']-t); sum_sq+=(r-y)**2*dt; sum_abs+=abs(r-y)*dt; elapsed+=dt; saturated_time+=dt*bool(saturated); collision_time+=dt*collision
        if c['controller'] in ('lead','feedforward'): lead=d*lead+(1-c['v'])*(1-d)*e
        n=max(1,math.ceil(dt/.005)); sub=dt/n
        for i in range(n):
            dist=c['disturbance'] if 4<=t+i*sub<5 else 0.
            if c['model']=='transfer': z=rk4(transfer,z,u,sub)
            else:
                x=rk4(p.derivative if c['model']=='nonlinear' else p.linear,x,u,sub,dist)
                if c['model']=='nonlinear':
                    if x[0]<0 or x[0]>p.length:
                        contacts+=1; x=(max(0,min(p.length,x[0])),0.,x[2])
        t+=dt
    post=[r for r in rows if r['t']>=1]; delta=c['target']-c['initial']; overshoot=rise=settle=None
    if c['scenario']=='step' and c['controller']!='open' and abs(delta)>1e-9:
        progress=[(r['height']-c['initial'])/delta for r in post]; overshoot=max(0,max(progress)-1)*100
        t10=next((r['t'] for r,q in zip(post,progress) if q>=.1),None); t90=next((r['t'] for r,q in zip(post,progress) if q>=.9),None); rise=t90-t10 if t10 is not None and t90 is not None else None
        bad=[r['t'] for r in post if abs(r['height']-c['target'])>.02*abs(delta)]
        if not bad: settle=0.
        elif bad[-1]<rows[-1]['t']: settle=next(r['t']-1 for r in post if r['t']>bad[-1])
    return {'config':c,'analysis':analysis(c,nominal),'samples':rows,'gates':GATES if c['scenario']=='challenge' else [],'metrics':{'rmse':math.sqrt(sum_sq/elapsed),'mae':sum_abs/elapsed,'overshoot_pct':overshoot,'rise_s':rise,'settling_s':settle,'final_error':rows[-1]['error'],'saturation_pct':100*saturated_time/elapsed,'wall_contacts':contacts,'collision_events':hits,'collision_s':collision_time}}
