"""Offline evaluation. Gold data is never imported by the running service."""
import json
import sys
from pathlib import Path
from time import perf_counter
from statistics import mean

from extract import extract
from scan import read
from rules import decide


def run(root, cache=None):
    gold = {r['claim_id']: r for r in json.loads((root/'gold_set_20.json').read_text())}
    rows = json.loads((root/'claims_index.json').read_text())
    hits = predicted = 0
    scores = {'legacy': [], 'dated': []}
    stages = []
    for row in rows:
        cid = row['claim_id']
        if cid not in gold:
            continue
        t0 = perf_counter()
        if cache:
            texts = json.loads((cache/cid).read_text())
        else:
            texts = [s for f in row['files'] for s in read((root/'claims'/cid/f).read_bytes())]
        t1 = perf_counter()
        facts = extract(texts, {'FirstPolicyStartDate': '2000-01-01'}, True)
        t2 = perf_counter()
        current = decide(facts)['result']
        t3 = perf_counter()
        stages.append((t1-t0, t2-t1, t3-t2))
        previous = decide(facts, False)['result']
        reference = gold[cid]
        for mode, result in [('legacy', previous), ('dated', current)]:
            scores[mode].append((abs(result['payable_amount'] - reference['payable_amount']),
                                 result['decision'] == reference['decision']))
        fields = current['fields']
        wrong = [k for k, v in fields.items() if reference[k] != v]
        hits += len(fields) - len(wrong)
        predicted += sum(v is not None and v != '' for v in fields.values())
        print(cid, scores['dated'][-1], current['decision'], reference['decision'], wrong)
    if len(stages) != len(gold) or not stages:
        raise ValueError('Expected one result per labelled claim')
    print('Exact fields', hits, '/', 5 * len(gold), 'micro F1', 2 * hits / (predicted + 5 * len(gold)))
    for mode, rows in scores.items():
        print(mode, 'exact amounts', sum(err == 0 for err, _ in rows),
              'decisions', sum(ok for _, ok in rows), 'MAE INR', mean(err for err, _ in rows))
    print('Mean ms for', 'cache' if cache else 'read/OCR', 'extract and rules',
          [round(mean(values)*1000, 3) for values in zip(*stages)])
    print('Paid model API fees INR 0. Offline run excludes core, staff and hosting.')


if __name__ == '__main__':
    run(*map(Path, sys.argv[1:]))
