"""Original synthetic examples, kept separate from the evaluation path."""
from extract import extract
from workflow import adjudicate
import time

def examples(use_scans=True):
    cases=[
      ('Meera Das','City Care','Senior','Cataract',68,False,0,0,80000,0,28),
      ('Rohan Ali','Lake Hospital','Smart','Dengue fever',41,True,2,8000,32000,5500,37),
      ('Anya Bose','East Clinic','Family','Dialysis',32,None,0,0,16400,0,12),
      ('Sanjay Rao','Central Hospital','Family','Pneumonia',50,True,3,5000,27200,0,51),
      ('Nila Roy','City Care','Smart','Chemotherapy',62,False,0,0,58600,0,7),
      ('Abid Khan','Seaside Hospital','Smart','Fracture',48,True,3,9600,87500,0,18),
      ('Maya Shah','Lotus Hospital','Senior','Dengue fever',73,True,4,4800,47000,0,85)]
    out=[]
    for i,(name,hosp,plan,dx,age,net,days,rate,amt,gap,hours) in enumerate(cases):
        a='2027-01-05' if i!=6 else '2026-12-28'
        d=('2027-01-0'+str(5+days)) if i!=6 else '2027-01-01'
        room=f'Room: Single room @ Rs {rate}/day x {days}\nParticulars\nRoom rent {rate*days}.00\n' if rate else 'Particulars\n'
        items=room+f'Doctor visit charges 4800.00\nPharmacy {amt-4800}.00'
        if i in (0,5):items+='\nAdmission kit 500.00'
        total=amt+rate*days+gap+(500 if i in (0,5) else 0)
        docs=[f'{hosp}\nFINAL BILL / INVOICE\nBill No: SAMPLE-{i or 7}\nPatient: {name}\n{items}\nTOTAL {total}.00',
              f'{hosp}\nDISCHARGE SUMMARY\nName: {name}\nAge: {age} years\nDate of admission: {a}\nDate of discharge: {d}\nDiagnosis: {dx}\nProcedure: '+('Day-care' if i==0 or days==0 else 'Inpatient')]
        policy=dict(Plan=plan,SumInsured=500000,FirstPolicyStartDate='2022-01-01',Age=age)
        if use_scans:
            from demo_ocr import PAGES
            docs=[p['text'] for p in PAGES[i]]
        c=extract(docs,policy,net)
        c['hospital']=c['hospital'].split(' SYNTHETIC')[0]
        out.append(dict(claim='DEMO-10'+str(i),policy='Illustrative cover',created=time.time()-hours*3600,c=c,detail=adjudicate(c),
            pages=PAGES[i] if use_scans else [dict(file=j,page=1,text=t) for j,t in enumerate(docs)],events=[dict(at=time.time()-hours*3600,what='Synthetic example · rules evaluated')],status='ready',demo=True))
    return out

def test_document():
    """Generate a scan from scratch on the server, using invented details only."""
    import fitz
    doc=fitz.open()
    for page in examples(False)[1]['pages']:
        sheet=doc.new_page()
        sheet.insert_text((55,75),page['text'],fontsize=15,lineheight=1.7)
    scans=fitz.open()
    for sheet in doc:
        pix=sheet.get_pixmap(matrix=fitz.Matrix(2,2))
        scans.new_page().insert_image(sheet.rect,stream=pix.tobytes('png'))
    return scans.tobytes(deflate=True)
