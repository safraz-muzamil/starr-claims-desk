"""Exercise handler requests in memory. No socket listener or external writes."""
import io
import json
import os
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from api.index import handler, core
from examples import examples, test_document as raster_fixture
from extract import extract
from rules import decide
from workflow import download


def request(path, body=None):
    """Execute the same HTTP dispatch used on Vercel, holding I/O in memory."""
    obj = object.__new__(handler)
    payload = json.dumps(body).encode() if body is not None else b''
    obj.command = 'POST' if body is not None else 'GET'
    obj.path = path
    obj.headers = {'Host': 'pilot.example', 'Content-Length': str(len(payload))}
    obj.rfile = io.BytesIO(payload)
    responses = []
    obj.reply = lambda data, code=200, *args: responses.append((code, data))
    obj.do_GET()
    return responses[0]


class PilotIntegration(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, dict(CLAIMS_DB=folder.name+'/sandbox.db',
            BLOB_STORE_ID='', BLOB_READ_WRITE_TOKEN='', ENABLE_EVAL='1'))
        env.start()
        self.addCleanup(env.stop)

    def test_eval_flag(self):
        with patch.dict(os.environ, {'ENABLE_EVAL':'0'}):
            self.assertEqual(request('/api/eval/claims', {})[0], 404)
            self.assertEqual(request('/api/sample.pdf')[0], 404)

    def test_bad_request(self):
        for data in ({}, {'files':[]}, {'claim_id':'A','policy_number':'B',
                     'network':'false','files':['https://example.test/invoice']}):
            self.assertEqual(request('/api/eval/claims', data)[0], 400)

    def test_local_status_shape_and_reconciliation(self):
        sample = raster_fixture()
        policy = dict(Plan='Smart', SumInsured='500000', MemberName='Another Member',
                      FirstPolicyStartDate='2020-01-01', Age='41')
        with patch('workflow.download', return_value=sample), patch.object(core,'call',return_value=policy):
            code, ack = request('/api/index?route=api/eval/claims', dict(
                claim_id='X', policy_number='A', network=True, files=['https://example.test/invoice']))
            self.assertEqual(code,202)
            self.assertEqual(set(ack),{'status_url'})
            path = urlsplit(ack['status_url']).path
            key = path.split('/')[-1]
            for _ in range(300):
                status, job = request(path)
                self.assertEqual(status,200)
                if job['status'] not in ('processing','queued'):
                    break
                time.sleep(.05)
        self.assertEqual(job['status'],'ready')
        self.assertEqual(set(job),{'status','result'})
        result = job['result']
        self.assertEqual(result['payable_amount'],40200)
        self.assertEqual(result['decision'],'query')
        self.assertEqual(result['fraud_flags'],['name_age_mismatch','total_mismatch'])
        self.assertEqual(request('/api/job/'+key)[1]['c']['sources']['diagnosis'],1)
        review = '/api/review/'+key
        payload = dict(amount=40200, decision='query', reason='')
        self.assertEqual(request(review,payload)[0],400)
        payload['reason']='Confirm invoice'
        with patch.object(core,'submit',side_effect=[{'confirmed':False},{'confirmed':True}]) as submit:
            self.assertFalse(request(review,payload)[1]['sync']['confirmed'])
            self.assertEqual(request(review,dict(payload,amount=1))[0],409)
            self.assertEqual(request(review,payload)[1]['final'],[40200,'query','Confirm invoice'])
            self.assertEqual(submit.call_args_list[0],submit.call_args_list[1])
            self.assertEqual(request(review,payload)[0],409)

    def test_invalid_remote_source(self):
        for url in ('http://example.test','https://127.0.0.1','https://user@example.test'):
            with patch('workflow.socket.getaddrinfo',return_value=[(0,0,0,'',('127.0.0.1',443))]):
                with self.assertRaises(ValueError):
                    download(url)

    def test_ambiguous_age_and_real_conflict(self):
        bill='FINAL BILL\nPatient: A Rao\nAge / Sex: 5S4/F'
        discharge='DISCHARGE SUMMARY\nName: A Rao\nAge: 54 years'
        self.assertNotIn('name_age_mismatch',extract([bill,discharge],{},True)['flags'])
        self.assertIn('name_age_mismatch',extract([bill.replace('5S4','45'),discharge],{},True)['flags'])

    def test_supporting_name_discrepancy(self):
        docs=['FINAL BILL\nPatient: Usha Joshi','DISCHARGE SUMMARY\nName: Usha Joshi',
              'Prescription\nName: Yoha Joshi']
        facts=extract(docs,{},True)
        self.assertNotIn('name_age_mismatch',facts['flags'])
        self.assertIn('Verify supporting name on page 3',facts['checks'])

    def test_network_override(self):
        self.assertEqual(request('/api/simulate',dict(i=-1,network=True))[0],400)
        self.assertEqual(request('/api/simulate',dict(i=2,network=False))[1]['detail']['result']['payable_amount'],13940)
        self.assertEqual(examples()[2]['detail']['result']['decision'],'query')

    def test_daycare_markers(self):
        for marker in ('Day Care','Day-care','DAY CARE'):
            facts=extract(['DISCHARGE SUMMARY\nDate of admission: 2027-01-01\nProcedure: '+marker],{},True)
            self.assertEqual(decide(facts)['result']['claim_type'],'daycare')

    def test_verify_separate_invoices(self):
        facts=extract(['FINAL BILL\nBill No: A','FINAL BILL\nBill No: B'],{},True)
        self.assertIn('Verify additional invoice pages',facts['checks'])


if __name__=='__main__':
    unittest.main()
