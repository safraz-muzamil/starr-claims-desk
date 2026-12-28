"""Run locally with python3 verify_pack.py /path/to/extracted/pack.
No claims are sent to the sandbox. Policy tenure is assumed for offline scoring.
"""
import base64
import json
import os
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import fitz
from evaluate import run
from test_integration import request
from workflow import core


def verify(root):
    policies = json.loads(Path('public/policies.js').read_text().split('=',1)[1].strip().rstrip(';'))
    for plan, clauses in policies.items():
        with fitz.open(root/'policies'/(plan.lower()+'_policy_wording.pdf')) as doc:
            text = ''.join(''.join(p.get_text() for p in doc).split())
        for key, clause in clauses.items():
            if key != 'M7':
                assert ''.join((key+clause).split()) in text, (plan,key)
    print('Verified policy excerpts',sum(len(p)-1 for p in policies.values()))
    counter, kinds, flags = Counter(), Counter(), Counter()
    count = 0
    with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,
            dict(CLAIMS_DB=folder+'/claims.db',VERCEL='1',BLOB_STORE_ID='',BLOB_READ_WRITE_TOKEN='')), \
            patch.object(core,'call',return_value={'FirstPolicyStartDate':'2000-01-01'}):
        for row in json.loads((root/'claims_index.json').read_text()):
            cid = row['claim_id']
            files = [base64.b64encode((root/'claims'/cid/f).read_bytes()).decode() for f in row['files']]
            code,ack = request('/api/upload',dict(claim_id=cid,policy_number=row['policy_number'],
                                                  files=files,network=True))
            if code!=202:
                counter['failed']+=1
                continue
            deadline=time.monotonic()+150
            while True:
                _,job=request('/api/job/'+ack['key'])
                if job.get('status') in ('ready','failed') or time.monotonic()>deadline:
                    break
                time.sleep(.05)
            if job.get('status')!='ready':
                counter['failed' if job.get('status')=='failed' else 'stuck']+=1
                continue
            counter['ready']+=1
            kinds.update(job['c']['kinds'])
            detail=job['detail']
            flags.update(detail['result']['fraud_flags'])
            lines=detail['lines']
            assert all(line['reason'] and 0<=line['allowed']<=line['billed'] for line in lines)
            assert sum(line['allowed'] for line in lines)==detail['subtotal']
            assert round(detail['covered']*(100-detail['share'])/100)==detail['result']['payable_amount']
            count+=len(lines)
            print(cid,job['status'],detail['result']['decision'],job['duration'],'s',flush=True)
        print('Jobs',dict(counter),'pages',dict(kinds),'flags',dict(flags),'lines',count)
        if counter['failed'] or counter['stuck']:
            raise RuntimeError('Inspect failed or stalled jobs')
    run(root)


if __name__=='__main__':
    verify(Path(sys.argv[1]))
