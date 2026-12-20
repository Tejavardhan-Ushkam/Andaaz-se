"""Bounded file staging. Only the loopback studio can create a recipe job."""
import http.client, json, os, re, threading, time, uuid
from pathlib import Path
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from concurrent.futures import ThreadPoolExecutor
CHUNK=1024**2
STORE=Path('artifacts/intake73')
LOCK=threading.Lock()
POOL=ThreadPoolExecutor(max_workers=1)
ACTIVE=set()
def note(p,**values):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(values))
    os.replace(tmp,p)
def read(p):
    return json.loads(p.read_text()) if p.is_file() else {}
def clean():
    cutoff=time.time()-3600
    for f in STORE.iterdir():
        if f.stem in ACTIVE or f.suffix not in ('.mp4','.json','.tmp'):continue
        if f.stat().st_mtime<cutoff-(82800 if f.suffix=='.json' else 0):f.unlink(missing_ok=True)
def submit(file,lang):
    boundary='form'+uuid.uuid4().hex
    start=(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="video.mp4"\r\nContent-Type: video/mp4\r\n\r\n').encode()
    end=f'\r\n--{boundary}--\r\n'.encode()
    c=http.client.HTTPConnection('127.0.0.1',8010,timeout=165)
    try:
        c.putrequest('POST','/api/jobs?source_language='+lang)
        c.putheader('Content-Type','multipart/form-data; boundary='+boundary)
        c.putheader('Content-Length',str(len(start)+file.stat().st_size+len(end)))
        c.endheaders()
        c.send(start)
        with file.open('rb') as stream:c.send(stream)
        c.send(end)
        r=c.getresponse()
        if not 200<=r.status<300:
            return dict(state='ERROR',message={409:'Studio busy. Wait for the current job to finish.',413:'Video too large.',422:'The studio could not read this video.',429:'The studio is busy.'}.get(r.status,'Studio returned HTTP '+str(r.status)+'. Check recent jobs before retrying.'))
        return dict(state='ACCEPTED',jobId=str(uuid.UUID(json.loads(r.read(65536))['jobId'])))
    finally:c.close()
def commit(file,lang):
    try:
        outcome=submit(file,lang)
    except Exception as exc:
        print('INTAKE local response failed',type(exc).__name__,flush=True)
        outcome=dict(state='ERROR',message='Receipt uncertain. Check recent jobs before uploading again.')
    with LOCK:
        note(file.with_suffix('.json'),**outcome)
        ACTIVE.discard(file.stem);file.unlink(missing_ok=True)
    print('INTAKE',file.stem[:8],outcome['state'],flush=True)
def receive(uid,lang,total,index,body):
    if lang not in ('hi','te','auto','en') or not 0<total<=50*CHUNK or not 0<=index*CHUNK<total:raise HTTPException(400,'Invalid upload parameters')
    if len(body)!=min(CHUNK,total-index*CHUNK):raise HTTPException(400,'Incomplete part')
    key=str(uid);file=STORE/(key+'.mp4');meta=file.with_suffix('.json')
    with LOCK:
        clean()
        r=read(meta)
        if r.get('state') in ('ACCEPTED','SUBMITTING','ERROR'):return r
        if not r:
            if index!=0:raise HTTPException(410,'Upload expired')
            if len(list(STORE.glob('*.mp4')))>=6:raise HTTPException(429,'Too many uploads')
            note(meta,state='UPLOADING',lang=lang,total=total)
        elif (r.get('total'),r.get('lang'))!=(total,lang):raise HTTPException(409,'Upload parameters changed')
        size=file.stat().st_size if file.exists() else 0
        offset=index*CHUNK
        if offset>size:raise HTTPException(409,'Missing part')
        if offset<size:
            with file.open('rb') as f:
                f.seek(offset)
                if f.read(len(body))!=body:raise HTTPException(409,'Part mismatch')
        else:
            with file.open('ab') as f:f.write(body)
        size=file.stat().st_size
        if size==total:
            if ACTIVE:
                file.unlink();note(meta,state='ERROR',message='Studio busy. Try again after the current upload.')
                return read(meta)
            note(meta,state='SUBMITTING')
            ACTIVE.add(key);POOL.submit(commit,file,lang)
            return dict(state='SUBMITTING')
        return dict(state='UPLOADING',received=size)
def mount(app):
    STORE.mkdir(mode=0o700,parents=True,exist_ok=True)
    @app.post('/api/intake73/{uid}/{lang}/{total}/{index}')
    async def part(uid:uuid.UUID,lang:str,total:int,index:int,request:Request):
        data=bytearray()
        async for chunk in request.stream():
            if len(data)+len(chunk)>CHUNK:raise HTTPException(413,'Part too large')
            data.extend(chunk)
        return JSONResponse(receive(uid,lang,total,index,data),headers={'Cache-Control':'no-store'})
    @app.get('/api/intake73/{uid}')
    def receipt(uid:uuid.UUID):
        with LOCK:
            r=read(STORE/(str(uid)+'.json'))
            if not r:raise HTTPException(404,'Unknown upload')
            if r['state']=='SUBMITTING' and str(uid) not in ACTIVE:r=dict(state='ERROR',message='Studio restarted. Check recent jobs.')
            return JSONResponse(r,headers={'Cache-Control':'no-store'})
