"""Pure adjudication. Money is accumulated as fractions and rounded per line."""
import re
from datetime import date
from fractions import Fraction as F

CUT=date(2027,1,1)
def dt(s):
    try: return date.fromisoformat(str(s)[:10])
    except ValueError: return None

def decide(c,new=None):
    f=c['fields']
    a,d,start,birth=map(dt,(f['admission_date'],f['discharge_date'],c.get('start'),c.get('dob')))
    if new is None: new=bool(a and a>=CUT)
    daycare=new and (bool(a and a==d) or bool(c.get('day')))
    kind='daycare' if daycare else 'inpatient'
    plan=c['plan']
    age=a.year-birth.year-((a.month,a.day)<(birth.month,birth.day)) if birth and a else c.get('age')
    insured=c['sum']
    base=20 if plan=='Senior' else 10 if plan=='Smart' and (age or 0)>=61 else 0
    extra=15 if new and c.get('network') is False else 0
    share=min(30,base+extra)
    cap={'Smart':F(insured,100),'Family':6000,'Senior':5000}.get(plan,0)*(2 if c.get('icu') else 1)
    flags=list(c.get('flags',[]))
    checks=list(c.get('checks',[]))
    if a and d and d<a: flags.append('impossible_dates')
    if not a or not d or not all(f.values()) or not c['items']: checks.append('Verify missing fields')
    if not start or not insured or not cap or (plan=='Smart' and age is None): checks.append('Verify cover with core')
    if new and c.get('network') is None: checks.append('Confirm hospital network')
    diagnosis=(f['diagnosis']+' '+c.get('procedure','')).lower()
    cataract=re.search('cataract|phacoemul',diagnosis)
    listed=re.search('cataract|inguinal hernia|knee replacement|hysterectomy|kidney stone|renal calcul|lithotripsy|phacoemul',diagnosis)
    denial=''
    if start and a:
        if a<start: denial='Before cover §2.1'
        elif (a-start).days<30 and not re.search('accident|trauma|road traffic|rta\\b',diagnosis):
            denial='Initial 30 days §3.1'
        elif listed and (a.year-2,a.month,a.day)<(start.year,start.month,start.day):
            denial='24-month wait §3.2'
    if re.search('cosmetic treatment|cosmetic surgery|self.inflicted|treatment outside india',diagnosis):
        denial='Excluded §5.2'
    if a and a==d and not new: checks.append('Historical Annexure II missing §1.1')
    rate=c.get('rate',0)
    ratio=F(1) if daycare or not rate or not cap else min(F(cap)/rate,F(1))
    lines=[]
    subtotal=F(0)
    for label,amount in c['items']:
        low=label.lower()
        value,reason=F(amount),'Covered §2.1'
        if denial: value,reason=0,denial
        elif re.search('admission kit|toiletr|attendant|documentation|glove|telephone|cosmetic',low):
            value,reason=0,'Excluded §5.1'
        elif not daycare and re.search(r'room|^icu',low):
            if not rate: checks.append('Verify daily room rate')
            value,reason=value*ratio,'Room §4.1'
        elif not daycare and re.search(r'nurs|doctor|surgeon|an.esthet|anesthet|\bot\b|operation theatre',low):
            value,reason=value*ratio,'Linked charge §4.2'
        elif daycare: reason='Day-care · M7 / §2.1'
        value=round(value)
        subtotal+=value
        lines.append(dict(label=label,billed=amount,allowed=round(float(value),2),reason=reason))
    limit={'Smart':40000,'Family':35000,'Senior':30000}.get(plan,0)*(2 if re.search('bilateral|both eyes',diagnosis) else 1)
    eligible=min(subtotal,limit) if cataract and limit else subtotal
    covered=min(eligible,insured) if insured else eligible
    paid=round(covered*(100-share)/100)
    total=f['total_billed']
    decision='reject' if not paid else 'partial' if paid<total else 'approve'
    if flags or checks: decision='query'
    reason=[kind.title(),denial or 'Covered lines §2.1']
    if ratio<1: reason.append(f'Room ratio {float(ratio):.2%} §4.1–2')
    if subtotal>eligible: reason.append('Cataract cap §4.3')
    if covered<eligible: reason.append('Sum insured §1.3')
    reason.append(f'{base}% plan + {extra}% network → {share}% §6.1'+(' / M7' if new else ''))
    reason+=list(dict.fromkeys(flags+checks))
    result=dict(fields=f,claim_type=kind,payable_amount=paid,decision=decision,fraud_flags=sorted(set(flags)))
    return dict(result=result,reason=' · '.join(reason),lines=lines,version='2027.01' if new else '2026',
        subtotal=round(subtotal),eligible=round(eligible),covered=round(covered),share=share,checks=checks,
        cap=float(cap),ratio=round(100*float(ratio),2),age=age)
