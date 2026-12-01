import argparse, csv, json
from pathlib import Path
from .simulator import SCENARIOS, run

def main():
    p=argparse.ArgumentParser(description='Network Simulation Playground'); p.add_argument('--serve',action='store_true'); p.add_argument('--port',type=int,default=8000); p.add_argument('--scenario',choices=SCENARIOS,default='bottleneck'); p.add_argument('--params',default='{}',help='JSON parameter object'); p.add_argument('--output',type=Path); p.add_argument('--csv',type=Path); args=p.parse_args()
    if args.serve:
        from .server import serve
        serve(args.port); return
    try: result=run(args.scenario,json.loads(args.params))
    except ValueError as exc: p.error(str(exc))
    content=json.dumps(result,indent=2,allow_nan=False)
    if args.output: args.output.write_text(content,encoding='utf-8'); print(f'Wrote {args.output}')
    else: print(content)
    if args.csv:
        with args.csv.open('w',newline='',encoding='utf-8') as f:
            keys=list(dict.fromkeys(k for row in result['flows'] for k in row)); w=csv.DictWriter(f,fieldnames=keys); w.writeheader(); w.writerows(result['flows'])
if __name__=='__main__': main()
