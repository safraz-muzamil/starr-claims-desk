"""Run from unzipped pack. Scoring data is never imported by the service."""
import json,sys,time
from pathlib import Path
from extract import extract
from scan import read
from rules import decide

def run(root,cache=None):
    gold={r['claim_id']:r for r in json.loads((root/'gold_set_20.json').read_text())}
    exact=labels=hits=error=0
    for row in json.loads((root/'claims_index.json').read_text()):
        cid=row['claim_id']
        if cid not in gold: continue
        texts=json.loads((cache/cid).read_text()) if cache else [s for f in row['files'] for s in read((root/'claims'/cid/f).read_bytes())]
        c=extract(texts,{'FirstPolicyStartDate':'2000-01-01'},True)
        r=decide(c)['result']
        g=gold[cid]
        diff=r['payable_amount']-g['payable_amount']
        wrong=[k for k,v in r['fields'].items() if g[k]!=v]
        hits+=5-len(wrong)
        exact+=diff==0
        error+=abs(diff)
        labels+=r['decision']==g['decision']
        print(cid,diff,r['decision'],g['decision'],wrong,c['flags'],c['checks'])
    print('fields',hits,'amounts',exact,'decisions',labels,'MAE',error/len(gold))
if __name__=='__main__': run(*map(Path,sys.argv[1:]))
