"""Run independently reproducible controller comparisons; write a CSV summary."""
import csv
from pathlib import Path
from controllab.model import simulate

def main():
    rows=[]
    for scenario in ('step','challenge'):
        for controller in ('p','lead','feedforward'):
            r=simulate({'scenario':scenario,'controller':controller});rows.append({'scenario':scenario,'controller':controller,**r['metrics']})
    out=Path('comparison.csv')
    with out.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    print(f'Wrote {len(rows)} experiments to {out}')
if __name__=='__main__':main()
