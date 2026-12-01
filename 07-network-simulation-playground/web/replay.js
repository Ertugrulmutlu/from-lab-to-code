/* Trace-backed visual replay. Packet travel time is deliberately stretched. */
'use strict';
class NetworkReplay {
  constructor(result, palette) {
    this.r=result; this.palette=palette; this.canvas=document.getElementById('topology');
    this.ctx=this.canvas.getContext('2d'); this.t=0; this.raf=null; this.last=null; this.lastSnapshot=-1;
    this.duration=result.params.duration; this.mobile=result.scenario==='mobility';
    this.size=this.mobile ? Math.ceil(Math.sqrt(result.nodes.length))*80+80 : 800;
    this.height=this.mobile?this.size:330;
    this.flows=new Map(result.flows.map((f,i)=>[f.id,{...f,color:palette[i%palette.length]}]));
    this.ends=new Set(result.flows.flatMap(f=>[f.source,f.destination]));
    this.trace=(result.packet_trace||[]).map(p=>({...p,visualDuration:Math.max(.7,Math.min(1.5,(p.end??this.duration)-p.born))}));
    this.trace.sort((a,b)=>a.born-b.born);
    this.observer=new ResizeObserver(()=>this.draw());this.observer.observe(this.canvas);
    this.canvas.style.aspectRatio=this.mobile?'1 / 1':'800 / 330';
    const legend=document.getElementById('legend');legend.replaceChildren();
    for(const f of this.flows.values()){const e=document.createElement('span');e.textContent=`● ${f.id} (${f.protocol})`;e.style.color=f.color;legend.append(e)}
    const e=document.createElement('span');e.textContent='× Dropped sample · Dashed red: failed link';e.style.color='#ff9090';legend.append(e);
  }
  destroy(){this.pause();this.observer.disconnect()}
  pause(){if(this.raf!==null)cancelAnimationFrame(this.raf);this.raf=null;this.last=null;document.getElementById('play').textContent='Play'}
  toggle(){if(this.raf!==null)this.pause();else this.play()}
  play(){if(this.raf!==null)return;if(this.t>=this.duration)this.seek(0);this.last=null;document.getElementById('play').textContent='Pause';this.raf=requestAnimationFrame(ts=>this.tick(ts))}
  tick(ts){if(this.last!==null){const speed=Number(document.getElementById('speed').value);this.t=Math.min(this.duration,this.t+Math.min(.1,(ts-this.last)/1000)*speed)}this.last=ts;this.draw();if(this.t>=this.duration){this.pause();return}this.raf=requestAnimationFrame(next=>this.tick(next))}
  seek(t){this.t=Math.max(0,Math.min(this.duration,t));this.last=null;this.draw()}
  updateCursor(){const x=53+Math.min(1,this.t/Math.max(1,Math.ceil(this.duration)-1))*587;for(const id of ['chartcursor','chart2cursor']){const el=document.getElementById(id);if(el){el.setAttribute('x1',x);el.setAttribute('x2',x)}}}
  geometry(){const r=this.r;if(!this.mobile)return {nodes:r.nodes,links:r.links,path:[]};const frames=r.frames,i=Math.min(frames.length-1,Math.floor(this.t)),a=frames[i],b=frames[Math.min(i+1,frames.length-1)],f=Math.min(1,this.t-a.t);return {nodes:a.nodes.map(([id,x,y],j)=>({id,x:x+(b.nodes[j][1]-x)*f,y:y+(b.nodes[j][2]-y)*f,kind:'host'})),links:a.edges.map(([a,b])=>({a,b,medium:'air'})),path:a.path}}
  draw(){const c=this.canvas,ctx=this.ctx,w=c.clientWidth,h=c.clientHeight;if(!w||!h)return;const dpr=Math.min(2,window.devicePixelRatio||1);if(c.width!==Math.round(w*dpr)||c.height!==Math.round(h*dpr)){c.width=Math.round(w*dpr);c.height=Math.round(h*dpr)}ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);const scale=Math.min(w/this.size,h/this.height);ctx.translate((w-this.size*scale)/2,(h-this.height*scale)/2);ctx.scale(scale,scale);
    const {nodes,links,path}=this.geometry(), coords=new Map(nodes.map(n=>[n.id,n]));const p=this.r.params;
    const failed=this.r.scenario==='routing'&&this.t>=p.failure_start&&this.t<p.failure_end;
    const recovery=p.protocol==='AODV'?.8:p.recovery;const state=failed?(this.t<p.failure_start+recovery?'disconnected':'backup'):'direct';
    const line=(a,b,color,width,dash=[])=>{const x=coords.get(a),y=coords.get(b);if(!x||!y)return;ctx.beginPath();ctx.setLineDash(dash);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.moveTo(x.x,x.y);ctx.lineTo(y.x,y.y);ctx.stroke();ctx.setLineDash([])};
    const label=(x,y,text,color='#b5c8de',size=11)=>{ctx.font=`${size}px system-ui`;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=color;ctx.fillText(text,x,y)};
    for(const l of links){const broken=failed&&l.a===1&&l.medium==='radio';const color=broken?'#ff7777':l.medium==='3-4'?'#ffbb77':l.medium?.startsWith('CH')?this.palette[Number(l.medium.slice(2))-1]:this.mobile?'#48617c55':'#48617c';line(l.a,l.b,color,this.mobile?1:2,broken?[6,5]:[]);if(l.label&&this.r.scenario==='bottleneck'){const a=coords.get(l.a),b=coords.get(l.b);label((a.x+b.x)/2,(a.y+b.y)/2-12,l.label)}}
    if(this.mobile)for(let i=1;i<path.length;i++)line(path[i-1],path[i],'#65d9c7',3.5);
    if(this.r.scenario==='routing'){if(state==='direct')line(1,3,'#65d9c7',2,[5,5]);if(state==='backup'){line(1,4,'#65d9c7',4);line(4,3,'#65d9c7',3,[5,5])}if(failed)line(1,3,'#ff777788',2,[5,7])}
    for(const n of nodes){const radius=this.mobile?(this.ends.has(n.id)?9:5):17;ctx.beginPath();if(n.kind==='router'||n.kind==='AP'){ctx.roundRect(n.x-radius,n.y-radius,2*radius,2*radius,5)}else{ctx.arc(n.x,n.y,radius,0,2*Math.PI)}ctx.fillStyle=this.ends.has(n.id)?'#226454':'#1b3c58';ctx.fill();ctx.strokeStyle=this.ends.has(n.id)?'#65d9c7':'#77a9ff';ctx.lineWidth=this.mobile?1.2:2;ctx.stroke();if(!this.mobile||this.ends.has(n.id))label(n.x,n.y+(this.mobile?-18:0),n.kind==='AP'?'AP':n.id,'#e9f1fb',this.mobile?14:12)}
    // Draw only samples already emitted by the actual discrete-event engine.
    for(const sample of this.trace){if(sample.born>this.t)break;const age=this.t-sample.born;if(age>sample.visualDuration+.24)continue;const route=sample.path,segments=Math.max(0,route.length-1),done=sample.hops.length;
      const limit=sample.outcome==='received'?segments:Math.min(segments,done);const progress=Math.min(1,age/sample.visualDuration),pos=limit*progress;const j=Math.min(Math.max(0,segments-1),Math.floor(pos));const a=coords.get(route[j]),b=coords.get(route[j+1])||a;if(!a||!b)continue;const frac=segments?Math.min(1,pos-j):0;const x=a.x+(b.x-a.x)*frac,y=a.y+(b.y-a.y)*frac;const color=this.flows.get(sample.flow)?.color||'#fff';
      if(progress>=1&&sample.outcome==='dropped'){ctx.strokeStyle='#ff7777';ctx.lineWidth=2.5;ctx.beginPath();ctx.moveTo(x-6,y-6);ctx.lineTo(x+6,y+6);ctx.moveTo(x+6,y-6);ctx.lineTo(x-6,y+6);ctx.stroke();continue}if(progress>=1&&sample.outcome!=='received')continue;
      ctx.beginPath();ctx.arc(x,y,this.mobile?4:5,0,2*Math.PI);ctx.fillStyle=color;ctx.shadowColor=color;ctx.shadowBlur=9;ctx.fill();ctx.shadowBlur=0;
    }
    const top=document.getElementById('topostate');top.textContent=this.mobile?`${nodes.length} nodes · ${path.length?`${path.length-1} hops`:'unreachable'}`:this.r.scenario==='routing'?`Route: ${state}${failed?' · radio down':''}`:`${nodes.length} nodes · ${links.length} links`;
    document.getElementById('frame').value=this.t;document.getElementById('time').textContent=`${this.t.toFixed(1)} / ${this.duration}s`;this.updateCursor();this.updateCounters();
  }
  updateCounters(){const timeline=this.r.timeline||[];const i=Math.min(timeline.length-1,this.t>=this.duration?timeline.length-1:Math.floor(this.t));if(i<0||i===this.lastSnapshot)return;this.lastSnapshot=i;const snap=timeline[i],sum=key=>snap.flows.reduce((a,f)=>a+f[key],0);const sent=sum('sent'),rx=sum('received'),drop=sum('dropped');const prev=timeline[Math.max(0,i-1)],interval=snap.t-prev.t;const rate=interval>0?(sum('bytes_rx')-prev.flows.reduce((a,f)=>a+f.bytes_rx,0))*8/interval/1e6:0;const queue=Object.entries(snap.queues).reduce((a,b)=>b[1]>a[1]?b:a,['—',0]);const data=[['Replay time',`${snap.t.toFixed(1)} s`],['Received',rx.toLocaleString()],['Dropped',drop.toLocaleString()],['In flight / queued',(sent-rx-drop).toLocaleString()],['Last window',`${rate.toFixed(2)} Mbps`],['Busiest queue',`${queue[0]} · ${queue[1]}`]];const root=document.getElementById('live');root.replaceChildren();for(const [k,v] of data){const box=document.createElement('div'),lab=document.createElement('span'),val=document.createElement('strong');lab.textContent=k;val.textContent=v;box.append(lab,val);root.append(box)}
  }
}
