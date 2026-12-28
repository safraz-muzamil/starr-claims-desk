import time,ipaddress,socket,ssl,http.client,threading
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
from extract import extract
from rules import decide
from scan import read
from core import core
from store import load,save

# Pin a validated public address on each attempt. Keep hostname for TLS and Host.
def download(url):
    u=urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username or u.port not in (None,443):raise ValueError('HTTPS required')
    for attempt in range(3):
        try:
            addr=socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)[0][4][0]
            ip=ipaddress.ip_address(addr)
            if not ip.is_global or ip.is_multicast:raise ValueError('Private address')
            conn=http.client.HTTPSConnection(u.hostname,timeout=12)
            conn.sock=ssl.create_default_context().wrap_socket(socket.create_connection((addr,443),timeout=12),server_hostname=u.hostname)
            try:
                conn.request('GET',(u.path or '/')+('?' + u.query if u.query else ''))
                res=conn.getresponse()
                if res.status!=200:raise OSError('download')
                data=res.read(10000001)
                if len(data)>10000000:raise ValueError('Oversize')
                return data
            finally:conn.close()
        except OSError:
            if attempt==2:raise
            time.sleep(.4*(attempt+1))

lock=threading.RLock()
def event(job,what):
    job['events'].append(dict(at=time.time(),what=what))
def adjudicate(c):
    details=decide(c)
    details['replay']={k:decide(c,n)['result']['payable_amount'] for k,n in [('old',False),('new',True)]}
    return details

def process(key,data,uploads=None):
    job=dict(status='processing',claim=data['claim_id'],created=time.time(),events=[],step='Read documents')
    job.update(work=[data,uploads is not None],lease=time.time()+115)
    try:
        save(key,job)
        with ThreadPoolExecutor(max_workers=4) as pool:
            lookup=pool.submit(core.call,'GetPolicy',PolicyNumber=data['policy_number'])
            docs=uploads if uploads is not None else pool.map(download,data['files'])
            pages=[]
            for i,blob in enumerate(docs):
                for j,s in enumerate(read(blob)):
                    pages.append(dict(file=i,page=j+1,text=s[:12000]))
                job['step']=f'Read {i+1} of {len(data["files"])} files'
                if i==0 or (i+1)%5==0:
                    save(key,job)
            for index, source in enumerate(pages):
                if 'OCR recheck (two resolutions agreed)' in source['text']:
                    event(job,f'Invoice OCR rechecked on page {index+1} · first reading retained in transcript')
            event(job,f'OCR complete · {len(pages)} pages')
            try: policy=lookup.result()
            except Exception:policy={}
        job['read_seconds']=round(time.time()-job['created'],3)
        c=extract([p['text'] for p in pages],policy,data['network'])
        event(job,'Policy retrieved' if policy else 'Core unavailable · ID estimate only')
        with lock:
            fp=c['fingerprint']
            if fp:
                previous=load('bill'+fp)
                if previous and previous!=job['claim']: c['flags'].append('duplicate_bill')
                else: save('bill'+fp,job['claim'])
        detail=adjudicate(c)
        event(job,detail['reason'])
        job.update(status='ready',step='Review',detail=detail,c=c,pages=pages,policy=data['policy_number'],duration=round(time.time()-job['created'],2))
    except Exception as e:
        job.update(status='failed',step='Check source files and retry · '+type(e).__name__)
    job.pop('work',None)
    job.pop('lease',None)
    save(key,job)
