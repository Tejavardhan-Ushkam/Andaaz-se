"""Standalone, single-process Studio 7.3 public demo guard."""
import os, re, sqlite3, threading, shutil, uuid
from pathlib import Path
from fastapi.responses import JSONResponse

DB = Path('artifacts/public73.sqlite')
DB.parent.mkdir(exist_ok=True)
# Micro-USD. 1 per input token, 4 per output token for both Nova v1 models.
LIMIT = 5_000_000
RESERVE = 350_000
LOCK = threading.Lock()
MODELS = {'amazon.nova-lite-v1:0', 'amazon.nova-pro-v1:0'}

def transaction(fn):
    with LOCK, sqlite3.connect(DB, timeout=10) as c:
        c.execute('BEGIN IMMEDIATE')
        c.execute('CREATE TABLE IF NOT EXISTS meter (id INTEGER PRIMARY KEY, cost INTEGER NOT NULL)')
        c.execute('INSERT OR IGNORE INTO meter VALUES (1,0)')
        c.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY)')
        return fn(c)

def adjust(delta=0):
    def change(c):
        cost = c.execute('SELECT cost FROM meter WHERE id=1').fetchone()[0] + delta
        if not 0 <= cost <= LIMIT:
            raise RuntimeError('Demo allowance reached')
        c.execute('UPDATE meter SET cost=? WHERE id=1',(cost,))
        return cost
    return transaction(change)

def track(jid, new=False):
    jid = str(uuid.UUID(jid))
    def operation(c):
        if new:
            c.execute('INSERT OR IGNORE INTO jobs VALUES (?)',(jid,))
        return c.execute('SELECT 1 FROM jobs WHERE id=?',(jid,)).fetchone() is not None
    return transaction(operation)

def metered(call):
    def invoke(**kw):
        if kw.get('modelId') not in MODELS or not 0 < kw.get('inferenceConfig',{}).get('maxTokens',0) <= 8192:
            raise RuntimeError('Unsupported demo request')
        adjust(RESERVE)
        result = call(**kw)
        u = result.get('usage',{})
        a,b = u.get('inputTokens'),u.get('outputTokens')
        if type(a) is int and type(b) is int and a>=0 and b>=0:
            adjust(min(0,a+4*b-RESERVE))
        return result
    return invoke

def install_meter():
    import boto3.session
    from botocore.config import Config
    original = boto3.session.Session.client
    def client(self,service_name,*args,**kw):
        if service_name != 'bedrock-runtime':
            return original(self,service_name,*args,**kw)
        override = Config(retries={'total_max_attempts':1})
        kw['config'] = (kw.get('config') or Config()).merge(override)
        obj = original(self,service_name,*args,**kw)
        obj.converse = metered(obj.converse)
        return obj
    boto3.session.Session.client = client

def mount(app,intake):
    old = intake.submit
    def submit(file,lang):
        if adjust()+RESERVE > LIMIT:
            return dict(state='ERROR',message='Demo processing allowance reached.')
        result = old(file,lang)
        if result.get('state')=='ACCEPTED':
            track(result['jobId'], True)
        return result
    intake.submit = submit
    intake.STORE = Path('artifacts/public-intake73')
    intake.STORE.mkdir(mode=0o700,exist_ok=True)
    @app.middleware('http')
    async def guard(request,call_next):
        path=request.url.path
        if not path.startswith('/demo73/'):
            return await call_next(request)
        route=path[len('/demo73'):]
        method=request.method
        key=r'([a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12})'
        allowed = method=='GET' and route in ('/','/health','/api/release73')
        if method=='GET' and re.fullmatch('/api/intake73/'+key,route):
            allowed=True
        if method=='POST' and re.fullmatch('/api/intake73/'+key+'/(auto|en|hi|te)/[0-9]{1,8}/[0-9]{1,2}',route):
            if adjust()+RESERVE > LIMIT or shutil.disk_usage('.').free < 1024**3:
                return JSONResponse({'detail':'Demo capacity reached'},429)
            allowed=True
        job = re.fullmatch('/api/jobs/'+key+'(?:/media)?',route) if method=='GET' else (
            re.fullmatch('/api/wording73/'+key+'/(hi|te)',route) if method=='POST' else None)
        if job and track(job.group(1)):
            allowed=True
        if not allowed:
            return JSONResponse({'detail':'Not found'},404)
        request.scope.update(path=route,raw_path=route.encode(),query_string=b'')
        response=await call_next(request)
        response.headers['Cache-Control']='private, no-store'
        return response
    @app.get('/internal/demo-meter')
    def meter():
        return dict(limit=LIMIT,charged_or_reserved=adjust(),unit='microUSD',guard='73')
