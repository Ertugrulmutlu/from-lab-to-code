"""Run the lab-inspired comparisons and write reproducible CSV output."""
import csv
from pathlib import Path
from networklab.simulator import run
CASES=[('bottleneck','unconstrained',{'capacity':20}),('bottleneck','5 Mbps TCP',{}),('bottleneck','mixed',{'mode':'UDP/TCP'}),('bottleneck','UDP only',{'mode':'UDP/UDP'}),*[('wireless',f'{n} channels',{'channels':n}) for n in (3,2,1)],('routing','AODV',{}),('routing','periodic distance vector',{'protocol':'Periodic distance vector'}),('mobility','static',{'mobile':'Off'}),('mobility','mobile',{}),('voip','one background flow',{'background_flows':1}),('voip','loaded',{}),('voip','prioritized',{'priority':'On'})]
def main():
    out=Path('results');out.mkdir(exist_ok=True); rows=[]
    for scenario,name,p in CASES:
        r=run(scenario,p)
        for f in r['flows']:rows.append({'scenario':scenario,'case':name,**f})
    with (out/'comparison.csv').open('w',newline='',encoding='utf-8') as file:
        w=csv.DictWriter(file,fieldnames=list(dict.fromkeys(k for row in rows for k in row)));w.writeheader();w.writerows(rows)
    print(f'Wrote {len(rows)} flow results to {out / "comparison.csv"}')
if __name__=='__main__':main()
