"""Pixel-to-payment checks for the public, fictional evidence packets."""
import unittest
import fitz
from examples import examples
from scan import read, bill_retry
from test_integration import request


class Evidence(unittest.TestCase):
    def test_evidence(self):
        for raw, job in zip(examples(False), examples()):
            path='/api/scans/'+job['claim']
            code,pdf=request(path+'.pdf')
            self.assertEqual(code,200)
            with fitz.open(stream=pdf,filetype='pdf') as doc:
                self.assertEqual(len(doc),2)
                for i, page in enumerate(doc):
                    self.assertFalse(page.get_text())
                    code,jpeg=request(path+'/'+str(i+1)+'.jpg')
                    self.assertEqual(code,200)
                    self.assertEqual(jpeg,doc.extract_image(page.get_images()[0][0])['image'])
            self.assertEqual(list(read(pdf)),[p['text'] for p in job['pages']])
            self.assertEqual(raw['c'],job['c'])
            self.assertEqual(raw['detail'],job['detail'])
            for key,index in job['c']['sources'].items():
                self.assertIn(key,job['pages'][index]['anchors'])
            for label,_ in job['c']['items']:
                self.assertIn(label,job['pages'][0]['anchors'])

    def test_closed_routes(self):
        for suffix in ['DEMO-107.pdf','DEMO-101/3.jpg','CLM001.pdf','../private.pdf']:
            self.assertEqual(request('/api/scans/'+suffix)[0],404)

    def test_recheck(self):
        original='FINAL BILL\nProcedure 108.00\nTax 10.00\nTOTAL 110.00'
        fixed=original.replace('108.00','100.00')
        result=bill_retry(original,lambda size:fixed)
        self.assertTrue(result.startswith(fixed))
        self.assertIn('First reading | Procedure 108.00',result)
        for other in [original, fixed.replace('Tax','Fee'),fixed.replace('110','111'),
                      fixed.replace('100.00','99.00').replace('10.00\n','11.00\n')]:
            self.assertEqual(bill_retry(original,lambda size:other),original)
        self.assertEqual(bill_retry(original,lambda size:fixed if size==2000 else original),original)
