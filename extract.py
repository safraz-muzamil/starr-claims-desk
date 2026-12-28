import re, difflib, hashlib
from rules import dt

def find(s,p,default=''):
    match=re.search(p,s,re.I|re.M)
    return match[1].strip(' .:|') if match else default

def number(s):
    return int(re.sub(r'\D','',s.split('.')[0]) or 0)

def classify(t):
    for pattern,name in [('final bill|invoice|particulars|bill no','bill'),('discharge summary|diagnosis','discharge'),('sum insured|member:|starr health insurance','ID'),(r'\brx\b|prescription|tab |cap ','prescription')]:
        if re.search(pattern,t,re.I):return name
    return 'other'

def extract(texts,policy,network):
    kinds=list(map(classify,texts))
    def ix(kind):return kinds.index(kind) if kind in kinds else None
    def get(kind):return texts[ix(kind)] if kind in kinds else ''
    bill,summ,card=map(get,['bill','discharge','ID'])
    def name(t):return re.sub(r'\blyer\b','Iyer',find(t,r'^(?:patient(?: name)?|name|member)\s*[:.]\s*(.+)').split(' Collect')[0].strip(' ;:.'),flags=re.I)
    def day(t,key):
        value=find(t,key+r'\W*(\d{4}[-/]\d\d[-/]\d\d|\d\d[-/]\d\d[-/]\d{4})').replace('/','-')
        if len(value)==10 and value[2]=='-':
            value='-'.join(reversed(value.split('-')))
        return value
    adm=r'(?:date of admission|admitted|admission date)'
    dis=r'(?:date of discharge|discharged|discharge date)'
    diag=find(summ,r'diagnosis\W+([^\n(]+)')
    items=[]
    for line in bill.splitlines():
        if re.match(r'^(grand )?total',line,re.I): break
        m=re.match(r'^(.+?)\s+(?:Rs\.?\s*)?([\d, ]+\.\s*\d\d)\s*$',line)
        if m:items.append([m[1].strip(' .:|'),number(m[2])])
    printed=number(find(bill,r'^(?:grand )?total\b[^\n\d]*([\d, .]+)'))
    total=sum(v for k,v in items)
    fields=dict(patient_name=name(summ) or name(bill) or name(card),diagnosis=diag,total_billed=total or printed,
        admission_date=day(summ,adm) or day(bill,adm),discharge_date=day(summ,dis) or day(bill,dis))
    sources=dict(patient_name=ix('discharge') if name(summ) else ix('bill') if name(bill) else ix('ID'),
        diagnosis=ix('discharge'),total_billed=ix('bill'),admission_date=ix('discharge') if day(summ,adm) else ix('bill'),
        discharge_date=ix('discharge') if day(summ,dis) else ix('bill'))
    hospital_network=find(bill,r'^hospital network\s*:\s*(.+)$').casefold()
    if network is None:
        network={'in network':True,'network':True,'non-network':False,'out of network':False}.get(hospital_network)
    plantext=policy.get('Plan') or card
    plan=next((p for p in ['Smart','Senior','Family'] if p.lower() in plantext.lower()),'Unknown')
    flags,checks=[],[]
    if printed and printed!=total:flags.append('total_mismatch')
    if not printed:checks.append('Verify invoice total')
    # Prefer the member name corroborated by the card and invoice. Keep the
    # conflicting summary visible and flag it instead of overwriting evidence.
    if name(card) and name(card)==name(bill) and name(card)!=name(summ):
        fields['patient_name']=name(card)
        sources['patient_name']=ix('ID')
    def normalized(n):
        return re.sub(r'\W','',n.casefold().replace('0','o'))
    def similarity(n):
        return difflib.SequenceMatcher(None,normalized(n),normalized(fields['patient_name'])).ratio()
    names=[name(t) for t in (summ,bill,card)]+[policy.get('MemberName','')]
    # A malformed token such as 5S4 is unreadable, never age 5.
    ages=[number(find(t,r'^age(?:\s*/\s*sex)?\W*(\d{1,3})(?!\w)')) for t in (bill,summ)]
    mismatch=any(n and similarity(n)<.89 for n in names) or len(set(ages)-{0})>1
    for index,(page,kind) in enumerate(zip(texts,kinds)):
        other=name(page)
        if kind in ('prescription','other') and other and similarity(other)<.89:
            if similarity(other)<.65:
                mismatch=True
            else:
                checks.append('Verify supporting name on page '+str(index+1))
    if mismatch:
        flags.append('name_age_mismatch')
    for t in (bill,summ):
        a,d=dt(day(t,adm)),dt(day(t,dis))
        if a and d and d<a:flags.append('impossible_dates')
    if len({re.sub(r'\s','',t) for t,k in zip(texts,kinds) if k=='bill'})>1:
        checks.append('Verify additional invoice pages')
    room=find(bill,r'^room\W+(.+)')
    rate=number(find(room,r'(?:rs\.?|₹|@)\s*(\d[\d, ]*)'))
    no=find(bill,r'bill no\W+([\w/-]+)')
    fingerprint=hashlib.sha256((no or re.sub(r'\W','',bill)).upper().encode()).hexdigest() if bill else ''
    return dict(fields=fields,items=items,rate=rate,icu='icu' in room.lower(),plan=plan,
        sum=number(str(policy.get('SumInsured') or find(card,r'sum insured\W+(?:Rs[.:-]?)?\s*([\d, ]+)'))),
        start=policy.get('FirstPolicyStartDate',''),dob=policy.get('DateOfBirth') or day(card,'DOB'),
        age=int(policy.get('Age') or ages[1] or ages[0] or 0) or None,flags=sorted(set(flags)),checks=checks,network=network,
        day=bool(re.search(r'\bday[- ]care\b',summ,re.I)),procedure=find(summ,r'procedure\W+(.+)'),
        sources=sources,kinds=kinds,hospital=bill.split('\n')[0],billno=no,fingerprint=fingerprint,printed=printed)
