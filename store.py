import json,sqlite3,os
from contextlib import closing

def db():
    c=sqlite3.connect(os.getenv('CLAIMS_DB','/tmp/starr-pilot.sqlite'),timeout=10)
    c.execute('CREATE TABLE IF NOT EXISTS records(k TEXT PRIMARY KEY,v TEXT)')
    return c

def save(key,value):
    payload=json.dumps(value)
    if (os.getenv('BLOB_STORE_ID') or os.getenv('BLOB_READ_WRITE_TOKEN')):
        from vercel.blob import sync
        sync.put_blob('starr/'+key+'.json',payload.encode(),access='private',allow_overwrite=True,add_random_suffix=False)
    with closing(db()) as c,c:
        c.execute('INSERT OR REPLACE INTO records VALUES (?,?)',(key,payload))

def load(key):
    with closing(db()) as c:
        row=c.execute('SELECT v FROM records WHERE k=?',(key,)).fetchone()
    if (os.getenv('BLOB_STORE_ID') or os.getenv('BLOB_READ_WRITE_TOKEN')) and (not row or 'ready' not in row[0]):
        from vercel.blob import sync
        try:return json.loads(sync.get_blob('starr/'+key+'.json',access='private').body)
        except Exception as err:
            if 'NotFound' not in type(err).__name__ and '404' not in str(err):raise
    return json.loads(row[0]) if row else None
