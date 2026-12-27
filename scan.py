"""Local English OCR, with PDF text-layer fast path and deskew."""
import fitz, hashlib, io, os, tempfile, urllib.request
from pathlib import Path
from PIL import Image, ImageOps, ImageStat
from functools import lru_cache

@lru_cache
def language():
    target = Path(os.getenv('TESSDATA_PREFIX','.' ))/'eng.traineddata'
    if not target.exists():
        target=Path(tempfile.gettempdir())/'eng.traineddata'
        if not target.exists():
            url='https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/923915d4ced2a7235221788285785a29c4a42d4a/eng.traineddata'
            data=urllib.request.urlopen(url,timeout=18).read()
            if hashlib.sha256(data).hexdigest()!='7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2':
                raise ValueError('OCR integrity')
            target.write_bytes(data)
    return str(target.resolve().parent)

def straighten(im):
    gray=ImageOps.grayscale(im)
    thumb=gray.resize((600,round(600*gray.height/gray.width)))
    def score(angle):
        view=thumb.rotate(angle,fillcolor=255)
        w,h=view.size
        strip=view.crop((w//9,h//9,w*8//9,h*8//9)).point(lambda x:255 if x>150 else 0)
        return ImageStat.Stat(strip.resize((1,strip.height),Image.Resampling.BOX)).var[0]
    angle=max([i/4 for i in range(-20,21)],key=score)
    fixed=gray.rotate(angle,Image.Resampling.BICUBIC,fillcolor=255)
    return fixed.point(lambda x: 255 if x>185 else max(0,(x-80)*2))

def bill_retry(first, render):
    """Keep every mismatch unless two larger renders agree on all line amounts."""
    from extract import classify, extract
    if classify(first)!='bill':
        return first
    base=extract([first],{},None)
    if 'total_mismatch' not in base['flags'] or not base['items']:
        return first
    lines=first.splitlines()
    revisions=[]
    for size in (2000,2200):
        candidate=render(size)
        other=extract([candidate],{},None)
        if other['printed']!=base['printed'] or 'total_mismatch' in other['flags']:
            return first
        if [k for k,v in other['items']] != [k for k,v in base['items']]:
            return first
        revisions.append((other['items'],candidate.splitlines()))
    if revisions[0][0]!=revisions[1][0]:
        return first
    changes=[k for (k,v),(_,w) in zip(base['items'],revisions[0][0]) if v!=w]
    if len(changes)!=1:
        return first
    prefix=changes[0]+' '
    old=[l for l in lines if l.startswith(prefix)]
    new=[l for l in revisions[0][1] if l.startswith(prefix)]
    if len(old)!=1 or len(new)!=1:
        return first
    lines[lines.index(old[0])]=new[0]
    corrected='\n'.join(lines)
    if extract([corrected],{},None)['items']!=revisions[0][0]:
        return first
    return corrected+'\nOCR recheck (two resolutions agreed). First reading | '+old[0]+' |'


def read(data):
    if data.startswith(b'%PDF'):
        with fitz.open(stream=data,filetype='pdf') as doc:
            if len(doc)>50: raise ValueError('page limit')
            for p in doc:
                text=p.get_text(sort=True)
                def render(size):
                    scale=size/max(p.rect)
                    pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
                    return page(Image.frombytes('L',(pix.width,pix.height),pix.samples),'')
                yield page(None,text) if len(text.strip())>=30 else bill_retry(render(1650),render)
    else:
        with Image.open(io.BytesIO(data),formats=['JPEG','PNG','WEBP']) as im:
            if im.width*im.height>22000000 or im.height>im.width*5: raise ValueError('dimensions')
            im.thumbnail((1950,2200))
            yield page(ImageOps.exif_transpose(im),'')

def page(im,text):
    if len(text.strip())<30:
        fixed=straighten(im)
        pix=fitz.Pixmap(fitz.csRGB,fixed.width,fixed.height,fixed.convert('RGB').tobytes(),False)
        pix.set_dpi(180,180)
        with fitz.open(stream=pix.pdfocr_tobytes(tessdata=language()),filetype='pdf') as doc:
            text=doc[0].get_text(sort=True)
    return '\n'.join(' '.join(l.split()) for l in text.splitlines() if l.strip())
