"""Run directly to print before/after values and execute the test suite."""
import os
import tempfile
import unittest
from unittest.mock import patch

from core import Core
from examples import examples
from extract import extract
from rules import decide
from workflow import process, load


def claim(plan='Smart', age=60, network=True, a='2027-01-01', d='2027-01-02',
          dx='Fever', items=None, **kwargs):
    items = items or [('Pharmacy', 50000)]
    fields = dict(admission_date=a, discharge_date=d, patient_name='Demo Patient',
                  diagnosis=dx, total_billed=sum(v for _, v in items))
    return dict(plan=plan, age=age, network=network, start='2022-01-01',
                sum=500000, items=items, fields=fields, **kwargs)


def scenarios():
    return [
        ('December admission', claim('Senior', 68, False, '2026-12-31'), 40000, 'inpatient'),
        ('January admission', claim('Senior', 68, False), 35000, 'inpatient'),
        ('Smart at 61', claim('Smart', 61, False), 37500, 'inpatient'),
        ('Smart at 60', claim('Smart', 60, False), 42500, 'inpatient'),
        ('Family non-network', claim('Family', 42, False), 42500, 'inpatient'),
        ('Same-day dialysis', claim(dx='Dialysis', d='2027-01-01',
             items=[('Doctor fees', 20000), ('Gloves', 200)], rate=10000), 20000, 'daycare'),
        ('Explicit day-care', claim(dx='Chemotherapy', day=True, rate=10000,
             items=[('Surgeon fees', 30000)]), 30000, 'daycare'),
        ('Both plus cataract', claim('Senior', 72, False, d='2027-01-01',
             dx='Cataract'), 21000, 'daycare'),
        ('Both on Smart', claim('Smart', 61, False, dx='Dialysis', day=True), 37500, 'daycare')
    ]


class Tests(unittest.TestCase):
    def test_change(self):
        for name, c, expected, kind in scenarios():
            with self.subTest(name=name):
                r = decide(c)['result']
                self.assertEqual((r['payable_amount'], r['claim_type']), (expected, kind))

    def test_early(self):
        c = claim()
        c['start'] = '2026-12-30'
        self.assertEqual(decide(c)['result']['decision'], 'reject')
        c['fields']['diagnosis'] = 'Road accident'
        self.assertEqual(decide(c)['result']['decision'], 'approve')

    def test_specific(self):
        c = claim(dx='Cataract', day=True)
        c['start'] = '2025-01-02'
        self.assertEqual(decide(c)['result']['payable_amount'], 0)
        c['start'] = '2025-01-01'
        self.assertEqual(decide(c)['result']['payable_amount'], 40000)

    def test_dob(self):
        self.assertEqual(decide(claim(age=61, dob='1966-01-02'))['share'], 0)

    def test_room(self):
        c = claim(rate=10000, items=[('Room rent',10000), ('Doctor fees',10000),
                                    ('Diagnostics',8000), ('Gloves',500)])
        self.assertEqual(decide(c)['result']['payable_amount'], 18000)
        c['icu'] = True
        self.assertEqual(decide(c)['result']['payable_amount'], 28000)

    def test_unknown(self):
        self.assertEqual(decide(claim(network=None))['result']['decision'], 'query')

    def test_mismatch(self):
        j = examples()[1]
        self.assertEqual(j['detail']['result']['fraud_flags'], ['total_mismatch'])
        self.assertEqual(j['detail']['result']['payable_amount'], 40200)

    def test_dates_and_age(self):
        docs = ['FINAL BILL\nPatient: A Rao\nAge: 40\nPharmacy 80.00\nTOTAL 80.00',
                'DISCHARGE SUMMARY\nName: B Rao\nAge: 55\nDate of admission: 2026-12-31\nDate of discharge: 2026-12-20\nDiagnosis: Flu']
        self.assertEqual(decide(extract(docs, {}, True))['result']['fraud_flags'],
                         ['impossible_dates','name_age_mismatch'])

    def test_repeated_bill(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            'CLAIMS_DB':tmp+'/test', 'BLOB_STORE_ID':'', 'BLOB_READ_WRITE_TOKEN':'',
            'CORE_PASSWORD':''}), patch('workflow.read', return_value=[
                'FINAL BILL\nBill No: INV-101\nPharmacy 400.00\nTOTAL 400.00']):
            for name in ['a', 'b']:
                process(name, dict(claim_id=name, policy_number='S', network=True,
                                   files=['one']), [b'none'])
            self.assertIn('duplicate_bill', load('b')['c']['flags'])
            self.assertNotIn('duplicate_bill', load('a')['c']['flags'])

    def test_expiry_and_retry(self):
        core = Core()
        saved = dict(ReferenceNumber='A', Status='OK', PayableAmount=50)
        responses = [dict(SessionToken='a'), RuntimeError('SESSION_EXPIRED'),
                     dict(SessionToken='b'), RuntimeError('SYSTEM_BUSY'), saved, saved]
        with patch.dict(os.environ, {'CORE_PASSWORD':'mock'}), patch.object(
                core, 'send', side_effect=responses) as mock, patch('core.time.sleep'):
            self.assertTrue(core.submit('X','fixed','partial',50,'test')['confirmed'])
            self.assertEqual([p.args[1]['RequestId'] for p in mock.call_args_list
                              if p.args[0]=='SubmitClaimDecision'], ['fixed']*3)

    def test_legacy_does_not_mutate(self):
        c = claim(network=False, a='2026-12-31', day=True)
        old = decide(c)
        decide(c, True)
        self.assertEqual(old, decide(c))
        self.assertEqual(old['version'], '2026')
        self.assertEqual(old['result']['claim_type'], 'inpatient')

    def test_contract(self):
        self.assertEqual(set(decide(claim())['result']),
                         {'fields','fraud_flags','decision','payable_amount','claim_type'})


if __name__ == '__main__':
    for name, c, n, k in scenarios():
        print(name, *[(r['payable_amount'],r['claim_type'])
                      for r in (decide(c,False)['result'],decide(c)['result'])])
    unittest.main()
