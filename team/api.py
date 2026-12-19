"""Private, same-origin Team workspace. Durable queue with optional standalone workers."""
import json
import os
import secrets
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from argon2.exceptions import VerificationError
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .store import PASSWORD, Store, cache_key, digest, encode
from .workspace import install


class Data(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Login(Data):
    username: str = Field(min_length=3, max_length=48, pattern=r'^[a-zA-Z0-9_.-]+$')
    password: str = Field(min_length=1, max_length=128)


class Titled(Data):
    title: str = Field(min_length=1, max_length=80)


class Job(Titled):
    source: str
    claims: str
    keys: list[str] = Field(min_length=1, max_length=30)
    value: str
    unit: str | None = None
    citation: str | None = None


class Doc(Titled):
    text: str = Field(min_length=1, max_length=32000)


class Query(Data):
    query: str = Field(min_length=1, max_length=256)


class Feedback(Data):
    verdict: str = Field(pattern='^(agree|disagree)$')
    note: str = Field(default='', max_length=500)


class Comparison(Data):
    other: str = Field(max_length=40)


def require(ok, message='未找到记录', code=404):
    if not ok:
        raise HTTPException(code, message)


def job(row):
    require(row)
    data = dict(row)
    data['cached'] = bool(data['cached'])
    if 'payload' in data:
        data['input'] = json.loads(data.pop('payload'))
        for key in ('trace', 'result', 'feedback'):
            data[key] = json.loads(data[key]) if data[key] else None
        for key in ('digest', 'owner', 'valid_until'):
            data.pop(key)
    return data


def create(store=None, origin=None, worker=True):
    worker = worker and os.getenv('OA_EXTERNAL_WORKERS')!='1'
    db = store or Store(os.getenv('OA_DATABASE','workspace-data/team.sqlite3'), os.getenv('OA_REDIS'))
    origin = origin or os.getenv('OA_ORIGIN','http://127.0.0.1:8788')
    url = urlsplit(origin)
    if (url.scheme not in ('https','http') or not url.hostname or url.username or
            url.path or url.fragment or url.query or
            (url.scheme == 'http' and url.hostname not in ('localhost','127.0.0.1'))):
        raise ValueError('请设置完整 HTTPS 源，明文仅允许本机开发。')
    secure = url.scheme == 'https'
    cookie = '__Host-oa_team' if secure else 'oa_team'
    dummy = PASSWORD.hash(secrets.token_hex(24))
    auth_slots = threading.BoundedSemaphore(2)
    search_slots = threading.BoundedSemaphore(2)
    limits = {}
    lock = threading.Lock()

    def throttle(key, cap):
        minute = int(time.time()) // 60
        with lock:
            if limits.get('minute') != minute:
                limits.clear()
                limits['minute'] = minute
            limits[key] = limits.get(key, 0) + 1
            require(limits[key] <= cap, '操作过于频繁，请稍后重试。', 429)

    @asynccontextmanager
    async def lifespan(app):
        if worker:
            db.recover()
            db.stop.clear()
            runner = threading.Thread(target=db.run, daemon=True)
            runner.start()
        yield
        if worker:
            db.stop.set()
            db.notify()
            runner.join(timeout=5)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({'detail':'字段、类型、数量或长度不符合要求。'}, 422)

    @app.middleware('http')
    async def bounds(req, call_next):
        def reject(code):
            return JSONResponse({'detail':'请求来源、类型或大小不符合要求。'}, code)
        if req.headers.get('host') != url.netloc or req.headers.get('origin',origin) != origin:
            return reject(403)
        if req.method not in ('GET','HEAD','POST'):
            return reject(405)
        if req.method == 'POST':
            if req.headers.get('content-type','').split(';')[0].strip() != 'application/json':
                return reject(415)
            if req.headers.get('origin') != origin:
                return reject(403)
            limit = 1100000 if req.url.path == '/api/jobs' else 200000
            if req.url.path in ('/api/deliveries/bind','/api/deliveries/check'):
                limit = 8 * 1024 * 1024
            if req.url.path == '/api/research':
                limit = 800000
            if req.url.path == '/api/vision':
                limit = 1450000
            if req.url.path == '/api/login':
                limit = 2048
            length = req.headers.get('content-length','')
            if not length.isdigit() or len(length)>8 or int(length)>limit or 'transfer-encoding' in req.headers:
                return reject(413)
            try:
                raw = await req.body()
                if len(raw)>limit:
                    return reject(413)
                obj = json.loads(raw.decode('utf8')) if raw else {}
                if not isinstance(obj,dict) or chr(0) in str(raw.decode('utf8')) or '\\u0000' in raw.decode('utf8').lower():
                    return reject(400)
                encode(obj).encode('utf8')
            except (ValueError, UnicodeError, RecursionError):
                return reject(400)
        response = await call_next(req)
        response.headers.update({'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff',
            'Referrer-Policy':'same-origin','X-Frame-Options':'DENY',
            'Content-Security-Policy':"default-src 'self'; object-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
        return response

    def identity(request: Request):
        sid = digest(request.cookies.get(cookie, ''))
        with db.tx() as sql:
            row = sql('SELECT * FROM sessions WHERE sid=? AND expiry>?',sid,int(time.time())).fetchone()
        require(row, '请重新登录。', 401)
        if request.url.path != '/api/me':
            require(request.headers.get('x-csrf') == row['csrf'], '会话已改变，请重新登录。',401)
        throttle(('api',row['owner']),240)
        return dict(row)

    def user(session=Depends(identity)):
        return session['owner']

    @app.post('/api/login')
    def login(body:Login, req: Request, response: Response):
        name = body.username
        throttle('login',100)
        throttle(('login', name),8)
        require(auth_slots.acquire(False),'服务忙，请稍后重试。',429)
        try:
            with db.tx() as sql:
                row = sql('SELECT pwd FROM accounts WHERE owner=?', name).fetchone()
            try:
                PASSWORD.verify(row['pwd'] if row else dummy,body.password)
            except VerificationError:
                raise HTTPException(401,'账号或密码有误。')
            require(row,'账号或密码有误。',401)
        finally:
            auth_slots.release()
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = int(time.time())
        with db.tx() as sql:
            require(sql('SELECT 1 FROM accounts WHERE owner=? AND pwd=?',name,row['pwd']).fetchone(),'请重新登录。',401)
            sql('DELETE FROM sessions WHERE expiry<=? OR sid=?',now,digest(req.cookies.get(cookie,'')))
            sql('DELETE FROM sessions WHERE sid IN (SELECT sid FROM sessions WHERE owner=? ORDER BY expiry DESC LIMIT 500 OFFSET 4)',name)
            sql('INSERT INTO sessions VALUES(?,?,?,?)',digest(token),name,csrf,now+28800)
        response.set_cookie(cookie,token,max_age=28800,secure=secure,httponly=True,samesite='strict')
        return dict(username=name,csrf=csrf)

    @app.get('/api/me')
    def me(session=Depends(identity)):
        return dict(username=session['owner'],csrf=session['csrf'])

    @app.post('/api/logout')
    def logout(response: Response, session=Depends(identity)):
        with db.tx() as sql:
            sql('DELETE FROM sessions WHERE sid=?',session['sid'])
        response.delete_cookie(cookie,secure=secure,httponly=True,samesite='strict')
        return {'ok':True}

    def get(sql, name, jid):
        return job(sql('SELECT * FROM jobs WHERE owner=? AND id=?',name,jid).fetchone())

    def submit(name, data):
        throttle(('job',name),20)
        require(data['title'].strip() and all(data[k].strip() for k in ('source','claims')), '请输入标题和表格。',422)
        require(all(len(data[k].encode())<=262144 for k in ('source','claims')), '单表上限 256 KiB。',413)
        require(all(1<=len(k)<=128 for k in [*data['keys'],data['value'],data['unit'] or '-',data['citation'] or '-']), '列名长度不符。',422)
        with db.tx() as sql:
            counts = sql("SELECT count(*) AS n, sum(CASE WHEN status IN ('running','queued') THEN 1 ELSE 0 END) AS active FROM jobs WHERE owner=?",name).fetchone()
            require(counts['n']<100 and (counts['active'] or 0)<5,'最多保存100条任务，同时排队或运行5条。',429)
            jid = secrets.token_hex(16)
            sql("INSERT INTO jobs(id,owner,title,created,status,digest,payload) VALUES(?,?,?,?,'queued',?,?)",
                jid,name,data['title'],int(time.time()),cache_key(name,data),encode(data))
            record = get(sql,name,jid)
        db.notify()
        return record

    @app.post('/api/jobs')
    def enqueue(body:Job, name=Depends(user)):
        return submit(name,body.model_dump())

    @app.get('/api/jobs')
    def jobs(name=Depends(user)):
        with db.tx() as sql:
            return {'jobs':[job(row) for row in sql('SELECT id,title,status,created,cached,error FROM jobs WHERE owner=? ORDER BY created DESC,id',name)]}

    @app.get('/api/jobs/{jid}')
    def detail(jid:str,name=Depends(user)):
        with db.tx() as sql:
            return get(sql,name,jid)

    @app.post('/api/jobs/{jid}/feedback')
    def feedback(jid:str,body:Feedback,name=Depends(user)):
        with db.tx() as sql:
            require(get(sql,name,jid)['status']=='done','任务尚未完成。',409)
            sql('UPDATE jobs SET feedback=? WHERE owner=? AND id=?',encode(body.model_dump()),name,jid)
        return dict(ok=True)

    @app.post('/api/jobs/{jid}/compare')
    def compare(jid:str,body:Comparison,name=Depends(user)):
        with db.tx() as sql:
            a,b = [get(sql,name,i) for i in (jid,body.other)]
        require(a['result'] and b['result'] and a['input']['claims']==b['input']['claims'],'请选择相同待核表的两个已完成任务。',409)
        pairs = zip(a['result']['rows'],b['result']['rows'],strict=True)
        return dict(total=a['result']['total'],changed=sum(x['code']!=y['code'] for x,y in pairs))

    @app.post('/api/jobs/{jid}/{action}')
    def change(jid:str,action:str,name=Depends(user)):
        with db.tx() as sql:
            record = get(sql,name,jid)
            active = record['status'] in ('queued','running')
            if action == 'cancel':
                require(active,'任务已结束。',409)
                sql("UPDATE jobs SET status='cancelled' WHERE owner=? AND id=?",name,jid)
                return get(sql,name,jid)
            require(not active,'请先取消运行中的任务。',409)
            if action == 'delete':
                sql('DELETE FROM leases WHERE job=?',jid)
                sql('DELETE FROM jobs WHERE owner=? AND id=?',name,jid)
                return dict(ok=True)
            require(action=='retry')
        return submit(name,record['input'])

    @app.get('/api/stats')
    def stats(name=Depends(user)):
        with db.tx() as sql:
            rows = list(sql('SELECT status,cached,elapsed FROM jobs WHERE owner=?',name))
        done = [r for r in rows if r['status']=='done']
        hits = sum(r['cached'] for r in done)
        return dict(hits=hits,misses=len(done)-hits,avg_ms=round(sum(r['elapsed'] for r in done)/max(1,len(done)),2),
                    **{k:sum(r['status']==k for r in rows) for k in ('queued','running','done')})

    @app.get('/api/catalog')
    def catalog(name=Depends(user)):
        from omniagent.mcp_catalog import catalog, read_resource, input_schema, prompt_text
        items = catalog()
        for tool in items['tools']:
            tool['preview'] = input_schema(tool['name'])
        for resource in items['resources']:
            resource['preview'] = read_resource(resource['uri'])
        for prompt in items['prompts']:
            prompt['preview'] = {lang: prompt_text(prompt['name'], {'language': lang})
                                 for lang in ('zh','en')}
        return items

    @app.post('/api/benchmark')
    def benchmark(name=Depends(user)):
        from omniagent.bridge import Bridge
        from omniagent.mcp_catalog import read_resource
        from omniagent import __version__
        throttle(('benchmark',name),10)
        sample = read_resource('omniagent://examples/version-mismatch')
        bridge = Bridge()
        rows = []
        for label, claim, expected in [
            ('正确引证', 'A,v1,91,R1', 'MATCH'),
            ('同值错版本', 'A,v1,91,R2', 'CITATION_KEY_MISMATCH'),
            ('数值不符', 'A,v1,92,R1', 'VALUE_MISMATCH'),
            ('缺少引用', 'A,v1,91,', 'CITATION_INVALID'),
        ]:
            req = sample['arguments']['request']
            req['claims']['text'] = 'model,version,score,ref\n'+claim+'\n'
            actual = bridge.dispatch(sample['tool'],req)['rows'][0]['code']
            rows.append(dict(label=label,claim=claim,expected=expected,actual=actual))
        return dict(version=__version__,rows=rows,passed=sum(x['expected']==x['actual'] for x in rows))

    @app.get('/api/docs')
    def docs(name=Depends(user)):
        with db.tx() as sql:
            return dict(docs=[dict(r) for r in sql('SELECT id,title FROM docs WHERE owner=? ORDER BY title',name)])

    @app.post('/api/docs')
    def upload(body:Doc,name=Depends(user)):
        require(body.title.strip() and body.text.strip(),'文档不能为空。',422)
        with db.tx() as sql:
            require(sql('SELECT count(*) AS n FROM docs WHERE owner=?',name).fetchone()['n']<30,'最多保存30份文档。',429)
            doc_id = secrets.token_hex(16)
            sql('INSERT INTO docs VALUES(?,?,?,?)',doc_id,name,body.title,body.text)
        return dict(id=doc_id,title=body.title)

    @app.post('/api/docs/{doc_id}/delete')
    def remove(doc_id:str,name=Depends(user)):
        with db.tx() as sql:
            require(sql('DELETE FROM docs WHERE owner=? AND id=?',name,doc_id).rowcount)
        from .semantic_index import purge
        purge(name,doc_id)
        return dict(ok=True)

    @app.post('/api/search')
    def retrieve(body:Query,name=Depends(user)):
        throttle(('search',name),15)
        require(body.query.strip(),'请输入检索词。',422)
        require(search_slots.acquire(False),'检索繁忙。',429)
        try:
            with db.tx() as sql:
                documents = [dict(r) for r in sql('SELECT id,title,body AS text FROM docs WHERE owner=?',name)]
            from .semantic_index import search_indexed
            return search_indexed(name,documents,body.query)
        finally:
            search_slots.release()

    install(app,db,user,require,throttle)
    from .deliveries import install as install_deliveries
    install_deliveries(app,db,user,require,throttle)
    dist = Path(__file__).parent/'ui'/'dist'
    if (dist/'index.html').is_file():
        app.mount('/',StaticFiles(directory=dist,html=True))
    return app
