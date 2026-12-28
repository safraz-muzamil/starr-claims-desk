import json,os,time,base64,uuid,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from workflow import process,event,adjudicate,core,load,save,lock
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import urlsplit,parse_qs

queue=ThreadPoolExecutor(1)
active={}

def poll(key):
    # The platform may suspend idle workers. Keep compute available during polling.
    with lock:
        job=load(key)
        future=active.get(key)
        if job and 'work' in job and future is None and time.time()>=job.get('lease',0):
            data,upload=job['work']
            blobs=[base64.b64decode(x,validate=True) for x in data['files']] if upload else None
            future=queue.submit(process,key,data,blobs)
            active[key]=future
            def clear(done):
                with lock:
                    active.pop(key,None)
            future.add_done_callback(clear)
    if future:
        wait([future],timeout=4)
        job=load(key)
    return job

def submit(data,upload=False):
    if not isinstance(data,dict) or not isinstance(data.get('files'),list) or not 1<=len(data['files'])<=40:raise ValueError()
    if not all(re.fullmatch(r'[\w.-]{1,80}',data.get(k,'')) for k in ('policy_number','claim_id')):raise ValueError()
    if type(data['network'])!=bool and not (upload and data['network'] is None):raise ValueError()
    blobs=[base64.b64decode(x,validate=True) for x in data['files']] if upload else None
    if not upload and not all(x.startswith('https://') for x in data['files']):raise ValueError()
    key=uuid.uuid4().hex
    save(key,dict(status='queued',step='In queue',work=[data,upload],created=time.time()))
    if not os.getenv('VERCEL'):
        with lock:
            active[key]=queue.submit(process,key,data,blobs)
            active[key].add_done_callback(lambda done:active.pop(key,None))
    return key

class handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,obj,code=200,mime='application/json'):
        b=obj if isinstance(obj,bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def dispatch(self):
        u=urlsplit(self.path)
        path=parse_qs(u.query).get('route',[u.path])[0]
        if not path.startswith('/'):path='/'+path
        if path in ('/','/check.html','/app.js','/clause-worker.js','/style.css','/policies.js'):
            return self.reply((Path('public')/(path[1:] or 'index.html')).read_bytes(),200,{'/':'text/html; charset=utf-8','/check.html':'text/html; charset=utf-8','/app.js':'application/javascript','/clause-worker.js':'application/javascript','/style.css':'text/css','/policies.js':'application/javascript'}[path])
        scan=re.fullmatch(r'/api/scans/DEMO-10([0-6])(?:\.pdf|/([12])\.jpg)',path)
        if scan and self.command=='GET':
            from demo_scans import packet
            pdf,pages=packet(int(scan[1]))
            if scan[2]:
                return self.reply(pages[int(scan[2])-1][0],200,'image/jpeg')
            return self.reply(pdf,200,'application/pdf')
        if path=='/api/sample.pdf' and os.getenv('ENABLE_EVAL')=='1':
            from examples import test_document
            return self.reply(test_document(),200,'application/pdf')
        if path=='/api/examples':
            from examples import examples
            return self.reply(examples())
        if path=='/api/simulate' and self.command=='POST':
            from examples import examples
            params=json.loads(self.rfile.read(min(300,int(self.headers.get('Content-Length',0)))))
            if type(params['network'])!=bool or type(params['i'])!=int or not 0<=params['i']<7:
                raise ValueError()
            j=examples()[params['i']]
            j['c']['network']=params['network']
            j['detail']=adjudicate(j['c'])
            return self.reply(j)
        if path=='/api/health' :return self.reply(dict(ok=True,core=bool(os.getenv('CORE_PASSWORD')),evaluation=os.getenv('ENABLE_EVAL')=='1',storage='blob' if (os.getenv('BLOB_STORE_ID') or os.getenv('BLOB_READ_WRITE_TOKEN')) else 'sqlite'))
        if path.startswith('/api/eval/') and os.getenv('ENABLE_EVAL')!='1':return self.reply({},404)
        post=self.command=='POST'
        if post:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<16000000:return self.reply({},413)
            data=json.loads(self.rfile.read(size))
            if path in ['/api/eval/claims','/api/upload']:
                key=submit(data,path=='/api/upload')
                if path=='/api/upload':return self.reply(dict(key=key),202)
                host=self.headers.get('Host','localhost:8000')
                scheme='http' if host.startswith(('localhost','127.')) else 'https'
                return self.reply(dict(status_url=f'{scheme}://{host}/api/eval/status/{key}'),202)
        m=re.fullmatch(r'/api/(eval/status|job|review|network)/([a-f0-9]{32})',path)
        if not m:return self.reply({},404)
        op,key=m.groups()
        job=poll(key) if op in ('eval/status','job') else load(key)
        if job and job['status'] in ('queued','processing'):
            job={k:job[k] for k in ('status','step','created') if k in job}
        if not job:return self.reply({},404)
        if (op in ('review','network'))!=post:return self.reply({},405)
        if op=='eval/status':
            result={'status':job['status']}
            if job['status']=='ready':result['result']=job['detail']['result']
            return self.reply(result)
        if post and op in ('review','network'):
            with lock:
                job=load(key)
                if job['status']!='ready' or job.get('final'):return self.reply({},409)
                if op=='network':
                    if type(data['network'])!=bool or job.get('pending'):raise ValueError()
                    job['c']['network']=data['network']
                    job['detail']=adjudicate(job['c'])
                    event(job,'Officer set network '+str(data['network'])+' · '+job['detail']['reason'])
                else:
                    if type(data['amount'])!=int:raise ValueError()
                    amount,decision,reason=data['amount'],data['decision'],data['reason'].strip()[:400]
                    total=job['c']['fields']['total_billed']
                    if not reason or not 0<=amount<=total or decision not in ('query','approve','partial','reject'):raise ValueError()
                    if decision!='query' and (decision!=('reject' if amount==0 else 'approve' if amount==total else 'partial') or job['detail']['checks']):raise ValueError()
                    intended=[amount,decision,reason]
                    if job.get('pending',intended)!=intended:return self.reply({},409)
                    job['pending']=intended
                    officer=str(data.get('officer','Pilot officer')).strip()[:60]
                    before=job['detail']['result']
                    event(job,f"{officer} · {before['decision']} {before['payable_amount']} → {decision} {amount} · {reason}")
                    save(key,job)
                    response=core.submit(job['claim'],key,decision,amount,reason)
                    job['sync']=response
                    if response['confirmed']:job['final']=intended
                    event(job,'Reconciliation '+str(response))
                save(key,job)
        return self.reply(job)
    def do_GET(self):
        try:self.dispatch()
        except (ValueError,KeyError,TypeError,AttributeError):self.reply(dict(error='Check claim inputs'),400)
        except Exception as e:self.reply(dict(error='Service unavailable · '+type(e).__name__),503)
    do_POST=do_GET

if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',8000),handler).serve_forever()
