import unittest, os, tempfile
from unittest.mock import patch
from test_integration import request
from test_claims import claim
from core import Core
from extract import extract
from rules import decide
from store import load

class Release(unittest.TestCase):
    def test_matrix(self):
        for plan, age, net, day, paid in [
            ('Senior',68,False,'2027-01-01',35000),('Senior',68,True,'2027-01-01',40000),
            ('Senior',68,False,'2026-12-31',40000),('Smart',61,False,'2027-01-01',37500),
            ('Smart',60,False,'2027-01-01',42500),('Smart',61,True,'2027-01-01',45000),
            ('Smart',60,True,'2027-01-01',50000)]:
            self.assertEqual(decide(claim(plan,age,net,day,'2027-01-02'))['result']['payable_amount'],paid)

    def test_dates_network(self):
        docs=['FINAL BILL\nHospital network: Non-network','DISCHARGE SUMMARY\nDate of admission: 01/02/2027\nDate of discharge: 02/02/2027\nDiagnosis: Cataract']
        c=extract(docs,{},None)
        self.assertIs(c['network'],False)
        self.assertIs(extract(docs,{},True)['network'],True)
        self.assertEqual(c['fields']['admission_date'],'2027-02-01')
        self.assertEqual(decide(c)['result']['claim_type'],'inpatient')
        empty=decide(extract([],{},None))['result']
        self.assertEqual((empty['decision'],empty['claim_type']),('query','inpatient'))

    def test_reconcile(self):
        for status,amount,ref,ok in [('DECIDED',50,'A',True),('DECIDED',55,'A',False),
                                    ('PENDING',50,'A',False),('DECIDED',50,'B',False)]:
            c=Core()
            with patch.object(c,'call',side_effect=[dict(Status='ACCEPTED',ReferenceNumber='A'),
                    dict(Status=status,PayableAmount=amount,ReferenceNumber=ref)]):
                self.assertEqual(c.submit('X','same','partial',50,'review')['confirmed'],ok)

    def test_poll_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,dict(VERCEL='1',
                ENABLE_EVAL='1',CLAIMS_DB=tmp+'/db',BLOB_STORE_ID='',BLOB_READ_WRITE_TOKEN='',
                CORE_PASSWORD='')),patch('workflow.download',return_value=b'doc'),patch('workflow.read',
                return_value=['FINAL BILL\nBill No: ABC\nDoctor 100.00\nTOTAL 100.00']):
            for cid in ('one','one','two'):
                data=dict(claim_id=cid,network=False,policy_number='POL',files=['https://example.org/scan'])
                code,ack=request('/api/eval/claims',data)
                self.assertEqual(code,202)
                key=ack['status_url'].split('/')[-1]
                self.assertEqual(load(key)['status'],'queued')
                result=request('/api/eval/status/'+key)[1]
                self.assertEqual(result['status'],'ready')
                self.assertNotIn('work',load(key))
                self.assertEqual('duplicate_bill' in result['result']['fraud_flags'],cid=='two')

    def test_arithmetic(self):
        from examples import examples
        for j in examples():
            d=j['detail']
            self.assertTrue(all(x['reason'] and 0<=x['allowed']<=x['billed'] for x in d['lines']))
            self.assertEqual(sum(x['allowed'] for x in d['lines']),d['subtotal'])
            self.assertLessEqual(d['covered'],d['subtotal'])
            self.assertEqual(round(d['covered']*(100-d['share'])/100),d['result']['payable_amount'])

    def test_insured_currency_separator(self):
        for mark in ['Rs-', 'Rs ', 'Rs. ', 'Rs: ']:
            c=extract(['STARR HEALTH INSURANCE\nSum insured: '+mark+'1,000,000'],{},True)
            self.assertEqual(c['sum'],1000000)

    def test_bad_scan_and_extensionless_url(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,dict(VERCEL='1',ENABLE_EVAL='1',
                CLAIMS_DB=folder+'/db',BLOB_STORE_ID='',BLOB_READ_WRITE_TOKEN='',CORE_PASSWORD='')), \
                patch('workflow.download',return_value=b'broken scan'):
            _,ack=request('/api/eval/claims',dict(claim_id='broken',policy_number='A',
                    network=True,files=['https://example.org/document']))
            key=ack['status_url'].split('/')[-1]
            self.assertEqual(request('/api/eval/status/'+key)[1],{'status':'failed'})
            self.assertNotIn('work',load(key))

    def test_invoice_and_identity_controls(self):
        bill='FINAL BILL\nPatient: Anita Bose\nAge: 40\nPharmacy 100.00\nTOTAL 100.00'
        summary='DISCHARGE SUMMARY\nName: Anita Bose\nAge: 40\nDate of admission: 2027-01-01\nDate of discharge: 2027-01-02'
        for a,b,flags in [(bill,summary,[]),(bill.replace('TOTAL 100','TOTAL 110'),summary,['total_mismatch']),
                (bill,summary.replace('40','45'),['name_age_mismatch']),
                (bill,summary.replace('2027-01-02','2026-12-30'),['impossible_dates']),
                (bill,summary.replace('Bose','B0se'),[])]:
            self.assertEqual(extract([a,b],{},True)['flags'],flags)

    def test_daycare_room_and_copay(self):
        c=claim(age=61,network=False,rate=10000,day=True,
                items=[('Room rent',10000),('Doctor fees',10000),('Gloves',500)])
        d=decide(c)
        self.assertEqual((d['ratio'],d['subtotal'],d['share'],d['result']['payable_amount']),(100,20000,25,15000))
        c['start']='2026-12-30'
        self.assertEqual(decide(c)['result']['decision'],'reject')
