"""SOAP 1.1. Never include a token or document in service logs."""
import os,time,threading,urllib.request,urllib.error
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

NS='http://starrhealth.example/core/v1'
class Core:
    def __init__(self):
        self.lock=threading.Lock()
        self.token=None
    def send(self,action,params):
        body=''.join('<s:%s>%s</s:%s>'%(k,escape(str(v)),k) for k,v in params.items())
        payload=f'<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:s="{NS}"><soap:Body><s:{action}>{body}</s:{action}></soap:Body></soap:Envelope>'
        req=urllib.request.Request(os.getenv('CORE_URL','https://d1zpa9eaxy19y4.cloudfront.net/core'),data=payload.encode(),headers={'Content-Type':'text/xml; charset=utf-8','SOAPAction':action})
        try: response=urllib.request.urlopen(req,timeout=12)
        except urllib.error.HTTPError as err: response=err
        raw=response.read(100000)
        for code in ['SESSION_EXPIRED','SYSTEM_BUSY','INVALID_REQUEST','POLICY_NOT_FOUND']:
            if code.encode() in raw:raise RuntimeError(code)
        parsed=ET.fromstring(raw)
        if any(e.tag.endswith('Fault') for e in parsed.iter()):raise RuntimeError('SOAP_FAULT')
        return {e.tag.split('}')[-1]:(e.text or '').strip() for e in parsed.iter() if len(e)==0}
    def call(self,action,**kw):
        if not os.getenv('CORE_PASSWORD'):raise RuntimeError('NO_CORE')
        for attempt in range(3):
            try:
                with self.lock:
                    if not self.token or time.monotonic()>=self.until or self.calls>=24:
                        self.token=self.send('Login',dict(Username=os.getenv('CORE_USER','sandbox'),Password=os.environ['CORE_PASSWORD']))['SessionToken']
                        self.until=time.monotonic()+280
                        self.calls=0
                    self.calls+=1
                    token=self.token
                return self.send(action,dict(SessionToken=token,**kw))
            except RuntimeError as e:
                if str(e)=='SESSION_EXPIRED': self.token=None
                elif str(e)!='SYSTEM_BUSY': raise
            except (OSError,ET.ParseError):pass
            time.sleep(.3*2**attempt)
        raise RuntimeError('CORE_UNAVAILABLE')
    def submit(self,cid,request_id,decision,amount,reason):
        saved=self.call('SubmitClaimDecision',ClaimId=cid,Decision=decision.upper(),PayableAmount=amount,Remarks=reason,RequestId=request_id)
        echo=self.call('GetClaimStatus',ClaimId=cid)
        ok=bool(saved.get('ReferenceNumber')) and saved['ReferenceNumber']==echo.get('ReferenceNumber') and float(echo.get('PayableAmount',-1))==amount and echo.get('Status') in ('DECIDED','OK')
        return dict(confirmed=ok,reference=saved.get('ReferenceNumber'),status=echo.get('Status'),ack=saved.get('Status'),read_reference=echo.get('ReferenceNumber'),read_amount=echo.get('PayableAmount'))
core=Core()
