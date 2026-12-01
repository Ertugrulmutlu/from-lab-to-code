"""Packet-level educational simulator. Not a replacement for ns-3 or IEEE 802.11."""
from collections import deque, defaultdict
from dataclasses import dataclass, field
import heapq, math, random, statistics

SCENARIOS = {
    'bottleneck': {'name':'TCP / UDP Bottleneck', 'description':'Two competing flows share a wired bottleneck.', 'params':{
        'duration':(12,3,60,'s'), 'seed':(42,0,999999,'integer'), 'capacity':(5,0.5,20,'Mbps'), 'access_rate':(15,1,30,'Mbps'), 'delay':(5,1,50,'ms'), 'queue':(40,5,200,'packets'), 'udp_rate':(5,0.2,15,'Mbps'), 'mode':('TCP/TCP',['TCP/TCP','UDP/TCP','UDP/UDP'])}},
    'wireless': {'name':'Wireless Channels', 'description':'Compare one, two or three shared wireless channels.', 'params':{
        'duration':(12,3,60,'s'), 'seed':(42,0,999999,'integer'), 'channels':(3,1,3,'integer'), 'rate':(12,1,24,'Mbps'), 'queue':(40,5,200,'packets')}},
    'routing': {'name':'Routing & Failover', 'description':'A failed wireless interface forces traffic onto an alternate wired route.', 'params':{
        'duration':(30,10,60,'s'), 'seed':(42,0,999999,'integer'), 'failure_start':(6,1,50,'s'), 'failure_end':(22,2,59,'s'), 'protocol':('AODV',['AODV','Periodic distance vector']), 'recovery':(8,1,20,'s'), 'rate':(2,0.2,8,'Mbps')}},
    'mobility': {'name':'Mobile Network', 'description':'Compare a static grid with moving nodes and changing reachability.', 'params':{
        'duration':(20,5,60,'s'), 'seed':(42,0,999999,'integer'), 'nodes':(100,16,100,'integer'), 'mobile':('On',['On','Off']), 'speed':(18,0,45,'m/s'), 'range':(125,65,200,'m'), 'rate':(1,0.2,4,'Mbps')}},
    'voip': {'name':'VoIP & QoS', 'description':'Voice packets compete with background traffic on a shared medium.', 'params':{
        'duration':(20,5,60,'s'), 'seed':(42,0,999999,'integer'), 'background_flows':(3,0,6,'integer'), 'background_rate':(0.4032,0.1,2,'Mbps'), 'capacity':(1,0.5,8,'Mbps'), 'priority':('Off',['On','Off']), 'queue':(30,5,150,'packets')}}}


def validate(scenario, supplied):
    if scenario not in SCENARIOS or not isinstance(supplied,dict): raise ValueError('Unknown scenario or invalid parameters')
    out={}; specs=SCENARIOS[scenario]['params']
    if set(supplied)-set(specs): raise ValueError('Unknown parameters: '+', '.join(sorted(set(supplied)-set(specs))))
    for key,s in specs.items():
        v=supplied.get(key,s[0])
        if len(s)==2:
            if v not in s[1]: raise ValueError(f'{key}: choose one of {s[1]}')
        else:
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not s[1]<=v<=s[2]: raise ValueError(f'{key}: expected number in [{s[1]}, {s[2]}]')
            if s[3]=='integer':
                if v!=int(v): raise ValueError(f'{key}: expected integer')
                v=int(v)
        out[key]=v
    if scenario=='routing' and not out['failure_start']<out['failure_end']<out['duration']:
        raise ValueError('Require failure_start < failure_end < duration')
    return out

@dataclass
class Flow:
    id: str; protocol: str; src: int; dst: int; rate: float; size: int=1200; priority: bool=False
    sent:int=0; received:int=0; dropped:int=0; bytes_rx:int=0; in_flight:int=0; cwnd:float=4; ssthresh:float=32
    delays:list=field(default_factory=list); jitters:list=field(default_factory=list); bins:dict=field(default_factory=lambda:defaultdict(int)); loss_bins:dict=field(default_factory=lambda:defaultdict(int)); sent_bins:dict=field(default_factory=lambda:defaultdict(int)); cwnd_bins:dict=field(default_factory=dict)
    delay_bins:dict=field(default_factory=lambda:defaultdict(list)); last_delay:float|None=None; last_cut:float=-1

@dataclass
class Packet:
    flow:Flow; born:float; path:list; hop:int=0; trace:dict|None=None

class Medium:
    def __init__(self,sim,rate,delay,queue):
        self.sim=sim; self.rate=rate*1e6; self.delay=delay/1000; self.limit=queue; self.high=deque(); self.normal=deque(); self.busy=False; self.drops=0; self.tx=0
    def enqueue(self,p):
        if len(self.high)+len(self.normal)>=self.limit:
            if p.flow.priority and self.normal:
                self.drops+=1; self.sim.drop(self.normal.pop())
            else:
                self.drops+=1; self.sim.drop(p); return
        (self.high if p.flow.priority else self.normal).append(p)
        if not self.busy: self.start()
    def start(self):
        q=self.high or self.normal
        if not q: self.busy=False; return
        self.busy=True; p=q.popleft(); self.tx+=1
        self.sim.at(self.sim.now+p.flow.size*8/self.rate,self.finish,p)
    def finish(self,p):
        self.sim.at(self.sim.now+self.delay,self.sim.forward,p)
        self.start()

class Simulation:
    def __init__(self,scenario,p):
        self.scenario=scenario; self.p=p; self.now=0.; self.end=p['duration']; self.rng=random.Random(p['seed']); self.events=[]; self.seq=0; self.flows=[]; self.media={}; self.nodes=[]; self.links=[]; self.frames=[]; self.notes=[]; self.routes={}; self.mob_path=[]; self.positions={}; self.route_state=None; self.packet_trace=[]; self.trace_slots=set(); self.timeline=[]
    def at(self,t,fn,*args):
        self.seq+=1; heapq.heappush(self.events,(t,self.seq,fn,args))
    def node(self,i,x,y,kind='host'):
        self.nodes.append({'id':i,'x':x,'y':y,'kind':kind})
    def medium(self,key,rate,delay=1,queue=40):
        self.media[key]=Medium(self,rate,delay,queue); return key
    def link(self,a,b,key,label=''):
        self.links.append({'a':a,'b':b,'medium':key,'label':label})
    def flow(self,id,proto,src,dst,rate,path,size=1200,priority=False):
        f=Flow(id,proto,src,dst,rate,size,priority); self.flows.append(f); self.routes[id]=path; return f
    def setup(self):
        p=self.p; s=self.scenario
        if s in ('bottleneck','wireless'):
            for i,x,y in [(1,70,75),(2,70,255),(3,270,165),(4,530,165),(5,730,75),(6,730,255)]: self.node(i,x,y,'router' if i in (3,4) else 'host')
            pairs=[(1,3),(2,3),(3,4),(4,5),(4,6)]
            if s=='bottleneck':
                for a,b in pairs:
                    key=f'{a}-{b}'; rate=p['capacity'] if (a,b)==(3,4) else p['access_rate']; self.medium(key,rate,p['delay'],p['queue']); self.link(a,b,key,f'{rate:g} Mbps')
                for i,(src,dst,path) in enumerate([(1,5,['1-3','3-4','4-5']),(2,6,['2-3','3-4','4-6'])]):
                    proto=p['mode'].split('/')[i]; self.flow(f'Flow {i+1}',proto,src,dst,p['udp_rate'] if proto=='UDP' else 0,path)
                self.notes.append('TCP uses an educational AIMD window and idealized acknowledgements; UDP is constant bit rate.')
            else:
                channels=[1,2,3] if p['channels']==3 else ([1,1,2] if p['channels']==2 else [1,1,1]); keys=[f'CH{c}' for c in channels]
                for k in set(keys): self.medium(k,p['rate'],2,p['queue'])
                for (a,b),k in zip(pairs,[keys[0],keys[0],keys[1],keys[2],keys[2]]): self.link(a,b,k,k)
                self.flow('Flow 1','TCP',5,1,0,keys[::-1]); self.flow('Flow 2','TCP',6,2,0,keys[::-1]); self.notes.append('Shared-channel airtime is modeled by a common FIFO server, not a radio PHY or 802.11 MAC.')
        elif s=='routing':
            for i,x,y in [(1,100,80),(2,290,40),(3,680,150),(4,100,250),(5,300,285),(6,500,40),(7,500,285)]: self.node(i,x,y,'router' if i==4 else 'host')
            self.medium('radio',12,2); self.medium('wired',20,4)
            for i in [1,2,3,5,6,7]: self.link(i,4,'radio','Wi-Fi')
            self.link(1,4,'wired','wired backup'); self.flow('CBR','UDP',1,3,p['rate'],['radio']); self.flow('Background TCP','TCP',4,5,0,['radio'])
            self.notes.append('Protocol comparison uses configurable recovery delays; it does not implement full AODV or Bellman-Ford messaging.')
        elif s=='mobility':
            n=p['nodes']; side=math.ceil(math.sqrt(n)); self.medium('air',12,2,60)
            for i in range(n):
                x=60+(i%side)*80; y=60+(i//side)*80; self.positions[i]=[x,y,self.rng.uniform(-1,1),self.rng.uniform(-1,1)]; self.node(i,x,y)
            src,dst=(89,79) if n==100 else (0,n-1); self.flow('Mobile flow','TCP',src,dst,p['rate'],[]); self.at(0,self.mobility_tick)
            self.notes.append('Range-based connectivity and shortest-hop routing; no physical-layer fading or routing control overhead.')
        else:
            self.node(0,400,165,'AP'); self.medium('air',p['capacity'],2,p['queue'])
            for i in range(1,11):
                a=2*math.pi*(i-1)/10; self.node(i,400+290*math.cos(a),165+140*math.sin(a)); self.link(i,0,'air','Wi-Fi')
            self.flow('Voice','UDP',2,6,0.064,['air','air'],size=160,priority=p['priority']=='On')
            pairs=[(3,9),(5,8),(4,10),(1,7),(8,3),(10,5)]
            for i,(src,dst) in enumerate(pairs[:p['background_flows']]): self.flow(f'Background {i+1}','UDP',src,dst,p['background_rate'],['air','air'],size=1512)
            self.notes.append('MOS is an illustrative narrowband E-model approximation, not a listening test or validated codec model.')
        for f in self.flows:
            self.at(0.05,self.tick,f)
        self.at(0,self.sample)
    def mobility_tick(self):
        p=self.p; n=len(self.positions); bound=60+(math.ceil(math.sqrt(n))-1)*80
        if self.now>0 and p['mobile']=='On':
            for pos in self.positions.values():
                for axis in (0,1):
                    pos[axis]+=pos[axis+2]*p['speed'];
                    if pos[axis]<30 or pos[axis]>bound+30: pos[axis+2]*=-1; pos[axis]=max(30,min(bound+30,pos[axis]))
        adj=[[] for _ in range(n)]; edges=[]
        for a in range(n):
            for b in range(a+1,n):
                if math.dist(self.positions[a][:2],self.positions[b][:2])<=p['range']:
                    adj[a].append(b); adj[b].append(a); edges.append([a,b])
        f=self.flows[0]; prev={f.src:None}; q=deque([f.src])
        while q and f.dst not in prev:
            a=q.popleft()
            for b in adj[a]:
                if b not in prev: prev[b]=a; q.append(b)
        path=[]
        if f.dst in prev:
            a=f.dst
            while a is not None: path.append(a); a=prev[a]
            path.reverse()
        self.mob_path=path; self.frames.append({'t':self.now,'nodes':[[i,round(v[0],2),round(v[1],2)] for i,v in self.positions.items()],'edges':edges,'path':path})
        self.at(self.now+1,self.mobility_tick)
    def get_path(self,f):
        if self.scenario=='routing' and f.id=='CBR':
            p=self.p; a,b=p['failure_start'],p['failure_end']; recovery=0.8 if p['protocol']=='AODV' else p['recovery']
            if a<=self.now<b: return [] if self.now<a+recovery else ['wired','radio']
        if self.scenario=='mobility': return ['air']*(len(self.mob_path)-1) if self.mob_path else []
        return self.routes[f.id][:]
    def tick(self,f):
        if self.now>=self.end: return
        if f.protocol=='UDP':
            self.send(f); interval=f.size*8/(f.rate*1e6); self.at(self.now+interval,self.tick,f)
        else:
            # Pace the window to avoid artificial zero-time bursts. ACKs are abstracted.
            if f.in_flight<max(1,int(f.cwnd)): self.send(f)
            self.at(self.now+max(0.0015,f.size*8/(f.rate*1e6) if f.rate else 0),self.tick,f)
    def visual_path(self,f,path):
        if not path: return [f.src]
        if self.scenario in ('bottleneck','wireless'):
            return [f.src,3,4,f.dst] if f.src<3 else [f.src,4,3,f.dst]
        if self.scenario=='routing':
            return [1,4,3] if f.id=='CBR' and len(path)==2 else [f.src,f.dst]
        if self.scenario=='mobility': return self.mob_path[:]
        return [f.src,0,f.dst]
    def capture(self):
        self.timeline.append({'t':self.now,'flows':[{'id':f.id,'sent':f.sent,'received':f.received,'dropped':f.dropped,'bytes_rx':f.bytes_rx,'cwnd':round(f.cwnd,2) if f.protocol=='TCP' else None} for f in self.flows], 'queues':{k:len(m.high)+len(m.normal) for k,m in self.media.items()}})
    def send(self,f):
        f.sent+=1; f.sent_bins[int(self.now)]+=1; f.in_flight+=1
        p=Packet(f,self.now,self.get_path(f))
        slot=(f.id,int(self.now*4))
        if slot not in self.trace_slots:
            self.trace_slots.add(slot)
            p.trace={'flow':f.id,'born':self.now,'path':self.visual_path(f,p.path),'hops':[], 'outcome':'pending','end':None,'drop_hop':None}
            self.packet_trace.append(p.trace)
        if not p.path: self.drop(p)
        else: self.media[p.path[0]].enqueue(p)
    def forward(self,p):
        p.hop+=1
        if p.trace is not None: p.trace['hops'].append(self.now)
        if p.hop<len(p.path): self.media[p.path[p.hop]].enqueue(p); return
        if p.trace is not None: p.trace.update(outcome='received',end=self.now)
        f=p.flow; f.received+=1; f.bytes_rx+=f.size; f.bins[int(self.now)]+=f.size*8; delay=(self.now-p.born)*1000; f.delays.append(delay); f.delay_bins[int(p.born)].append(delay)
        if f.last_delay is not None: f.jitters.append(abs(delay-f.last_delay))
        f.last_delay=delay
        self.at(self.now+0.01,self.ack,f,True)
    def drop(self,p):
        if p.trace is not None: p.trace.update(outcome='dropped',end=self.now,drop_hop=p.hop)
        f=p.flow; f.dropped+=1; f.loss_bins[int(self.now)]+=1; self.at(self.now+0.04,self.ack,f,False)
    def ack(self,f,success):
        f.in_flight=max(0,f.in_flight-1)
        if f.protocol=='TCP':
            if success: f.cwnd=min(128,f.cwnd+(1 if f.cwnd<f.ssthresh else 1/max(1,f.cwnd)))
            elif self.now-f.last_cut>=0.05: f.ssthresh=max(2,f.cwnd/2); f.cwnd=f.ssthresh; f.last_cut=self.now
    def sample(self):
        self.capture()
        for f in self.flows: f.cwnd_bins[int(self.now)]=round(f.cwnd,2) if f.protocol=='TCP' else None
        if self.scenario=='routing':
            path=self.get_path(self.flows[0]); self.frames.append({'t':self.now,'state':'direct' if path==['radio'] else 'backup' if path else 'disconnected'})
        self.at(self.now+1,self.sample)
    def run(self):
        self.setup()
        while self.events:
            t,_,fn,args=heapq.heappop(self.events)
            if t>=self.end: break
            self.now=t; fn(*args)
        self.now=self.end; self.capture()
        rows=[]; series=[]
        for f in self.flows:
            pending=f.sent-f.received-f.dropped; delay=statistics.mean(f.delays) if f.delays else None; jitter=statistics.mean(f.jitters) if f.jitters else None; loss=100*f.dropped/max(1,f.sent)
            row={'id':f.id,'protocol':f.protocol,'source':f.src,'destination':f.dst,'sent':f.sent,'received':f.received,'dropped':f.dropped,'pending':pending,'throughput_mbps':round(f.bytes_rx*8/self.end/1e6,4),'loss_pct':round(loss,3),'delay_ms':round(delay,3) if delay is not None else None,'jitter_ms':round(jitter,3) if jitter is not None else None}
            if self.scenario=='voip' and f.id=='Voice':
                row['mos_estimate']=mos(delay,loss)
                windows=[mos(statistics.mean(f.delay_bins[i]) if f.delay_bins[i] else None,100*max(0,f.sent_bins[i]-len(f.delay_bins[i]))/max(1,f.sent_bins[i])) for i in range(max(1,math.floor(self.end)-1)) if f.sent_bins[i]]
                row['mos_min']=min(windows) if windows else None; row['mos_max']=max(windows) if windows else None
            rows.append(row)
            series.append({'id':f.id,'samples':[{'t':i,'throughput_mbps':round(f.bins[i]/min(1,self.end-i)/1e6,4),'drops':f.loss_bins[i],'cwnd':f.cwnd_bins.get(i)} for i in range(math.ceil(self.end))]})
        vals=[r['throughput_mbps'] for r in rows]; fairness=sum(vals)**2/(len(vals)*sum(v*v for v in vals)) if any(vals) else None
        return {'engine':'educational-des','scenario':self.scenario,'params':self.p,'flows':rows,'series':series,'fairness':round(fairness,4) if fairness is not None else None,'nodes':self.nodes,'links':self.links,'frames':self.frames,'packet_trace':self.packet_trace,'timeline':self.timeline,'notes':self.notes,'media':{k:{'transmissions':v.tx,'drops':v.drops} for k,v in sorted(self.media.items())}}

def mos(delay,loss):
    if delay is None: return 1.0
    r=max(0,min(100,93.2-0.024*delay-0.11*max(0,delay-177.3)-95*loss/(loss+25)))
    return round(max(1,min(4.5,1+0.035*r+7e-6*r*(r-60)*(100-r))),3)

def run(scenario,params=None):
    return Simulation(scenario,validate(scenario,{} if params is None else params)).run()
