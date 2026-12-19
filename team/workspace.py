"""Project summaries are published explicitly. Personal inputs never leave their account."""
import csv
import json
import secrets
import time
import threading
from typing import Literal
from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .gateway import routes, evaluate
from .research import reconcile
from .store import encode


class Form(BaseModel):
    model_config = ConfigDict(extra='forbid',strict=True)


class Project(Form):
    title:str=Field(min_length=1,max_length=80)
    org:str=Field(min_length=1,max_length=80)


class Member(Form):
    username:str=Field(min_length=3,max_length=48)
    role:Literal['editor','viewer','remove']


class Publish(Form):
    job:str=Field(max_length=40)


class Study(Form):
    scores:str=Field(alias='csv', max_length=100000)
    markdown:str=Field(max_length=75000)


class Image(Form):
    image:str=Field(max_length=1398104)
    mode:Literal['ocr','vlm']
    confirmed:bool=False


class Case(Form):
    prompt:str=Field(min_length=1,max_length=1000)
    expected:str=Field(min_length=1,max_length=1000)


class Evaluation(Form):
    mode:Literal['exact','number','unit','json']='exact'
    models:list[str]=Field(min_length=1,max_length=3)
    cases:list[Case]=Field(min_length=1,max_length=10)
    confirmed:bool=False


def install(app,db,user,require,throttle):
    registry=routes()
    slots=threading.BoundedSemaphore(2)
    vision_lock=threading.Lock()
    with db.tx() as sql:
        sql('CREATE TABLE IF NOT EXISTS spaces(id TEXT PRIMARY KEY,title TEXT,org TEXT)')
        sql('CREATE TABLE IF NOT EXISTS members(project TEXT,username TEXT,role TEXT,PRIMARY KEY(project,username))')
        sql('CREATE TABLE IF NOT EXISTS published(id TEXT PRIMARY KEY,project TEXT,author TEXT,title TEXT,passed INTEGER,total INTEGER,created BIGINT,job TEXT,UNIQUE(project,job))')
        sql('CREATE TABLE IF NOT EXISTS audit_events(project TEXT,actor TEXT,action TEXT,created BIGINT)')
        sql('CREATE TABLE IF NOT EXISTS evaluations(id TEXT PRIMARY KEY,owner TEXT,created BIGINT,report TEXT)')

    def check(sql,pid,name,roles):
        membership=sql('SELECT role FROM members WHERE project=? AND username=?',pid,name).fetchone()
        require(membership)
        require(membership['role'] in roles,'项目权限不足。',403)

    def event(sql,pid,name,action):
        last = sql('SELECT MAX(created) AS latest FROM audit_events WHERE project=?',pid).fetchone()['latest']
        stamp = max(time.time_ns()//1000, (last or 0)+1)
        sql('INSERT INTO audit_events VALUES(?,?,?,?)',pid,name,action,stamp)

    @app.get('/api/projects')
    def projects(name=Depends(user)):
        with db.tx() as sql:
            spaces=[dict(s) for s in sql('SELECT s.*,m.role FROM spaces s JOIN members m ON s.id=m.project WHERE m.username=? ORDER BY s.title',name)]
            for s in spaces:
                s['members']=[dict(x) for x in sql('SELECT username,role FROM members WHERE project=? ORDER BY username',s['id'])]
                s['reports']=[dict(x) for x in sql('SELECT id,author,title,passed,total,created FROM published WHERE project=? ORDER BY created DESC LIMIT 50',s['id'])]
                s['events']=[dict(x) for x in sql('SELECT actor,action,created FROM audit_events WHERE project=? ORDER BY created DESC LIMIT 30',s['id'])]
                for entry in s['events']:
                    if entry['created']>=10**14:
                        entry['created'] //= 1000000
        return dict(projects=spaces)

    @app.post('/api/projects')
    def create(body:Project,name=Depends(user)):
        require(body.title.strip() and body.org.strip(),'填写组织和项目名称。',422)
        pid=secrets.token_hex(16)
        with db.tx() as sql:
            require(sql('SELECT COUNT(*) AS n FROM members WHERE username=?',name).fetchone()['n']<20,'最多加入20个项目。',429)
            sql('INSERT INTO spaces VALUES(?,?,?)',pid,body.title.strip(),body.org.strip())
            sql('INSERT INTO members VALUES(?,?,?)',pid,name,'owner')
            event(sql,pid,name,'创建项目')
        return dict(ok=True,id=pid)

    @app.post('/api/projects/{pid}/members')
    def change(pid:str,body:Member,name=Depends(user)):
        with db.tx() as sql:
            check(sql,pid,name,('owner',))
            require(body.username!=name,'所有者不能修改自己的角色。',409)
            require(sql('SELECT 1 FROM accounts WHERE owner=?',body.username).fetchone(),'请使用已开通的账号。',404)
            removed=sql('DELETE FROM members WHERE project=? AND username=?',pid,body.username).rowcount
            if body.role!='remove':
                require(sql('SELECT count(*) AS n FROM members WHERE project=?',pid).fetchone()['n']<30,'项目已满。',429)
                require(sql('SELECT count(*) AS n FROM members WHERE username=?',body.username).fetchone()['n']<20,'成员项目数量已达上限。',429)
                sql('INSERT INTO members VALUES(?,?,?)',pid,body.username,body.role)
            else:
                require(removed)
            event(sql,pid,name,body.username+' → '+body.role)
        return dict(ok=True)

    @app.post('/api/projects/{pid}/publish')
    def publish(pid:str,body:Publish,name=Depends(user)):
        with db.tx() as sql:
            check(sql,pid,name,('owner','editor'))
            job=sql("SELECT title,result FROM jobs WHERE id=? AND owner=? AND status='done'",body.job,name).fetchone()
            require(job,'请选自己已完成的任务。',404)
            result=json.loads(job['result'])
            added=sql('INSERT INTO published VALUES(?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING',
                      secrets.token_hex(16),pid,name,job['title'],result['passed'],result['total'],int(time.time()),body.job)
            require(added.rowcount,'已分享该任务。',409)
            event(sql,pid,name,'发布核验摘要')
        return dict(ok=True)

    @app.post('/api/projects/{pid}/reports/{rid}/delete')
    def unpublish(pid:str,rid:str,name=Depends(user)):
        with db.tx() as sql:
            check(sql,pid,name,('owner','editor','viewer'))
            row=sql('SELECT author FROM published WHERE project=? AND id=?',pid,rid).fetchone()
            require(row)
            if row['author']!=name:
                check(sql,pid,name,('owner',))
            sql('DELETE FROM published WHERE project=? AND id=?',pid,rid)
            event(sql,pid,name,'撤回核验摘要')
        return dict(ok=True)

    @app.post('/api/research')
    def research(body:Study,name=Depends(user)):
        throttle(('research',name),20)
        try:
            return reconcile(body.scores,body.markdown)
        except (ValueError,csv.Error,ArithmeticError):
            raise HTTPException(422,'检查CSV与Markdown的列名、数字和重复记录。每组至少两个不同的整数种子。')

    def history(sql,name):
        return [dict(json.loads(x['report']),id=x['id'],created=x['created']) for x in
                sql('SELECT * FROM evaluations WHERE owner=? ORDER BY created DESC,id DESC',name)]

    @app.get('/api/models')
    def models(name=Depends(user)):
        available=[dict(name=k,provider='baseline') for k in ('echo','upper')]
        available.extend(dict(name=k,provider=v.provider) for k,v in registry.items())
        usage={}
        with db.tx() as sql:
            for run in history(sql,name):
                for row in run['rows']:
                    x=usage.setdefault(row['model'],dict(name=row['model'],calls=0,tokens=0,cost_usd=0,unknown=0))
                    x['calls']+=int(row['called'])
                    x['tokens']+=row['tokens'] or 0
                    x['unknown']+=int(row['tokens'] is None)
                    x['cost_usd']+=row['cost_usd'] or 0
        return dict(models=available,usage=list(usage.values()))

    @app.post('/api/evaluate')
    def compare(body:Evaluation,name=Depends(user)):
        throttle(('eval',name),4)
        external=set(body.models)-{'echo','upper'}
        require(len(set(body.models))==len(body.models) and external<=set(registry),'请选择不重复的已配置模型。',422)
        require(all(c.prompt.strip() and c.expected.strip() for c in body.cases),'输入和预期不能为空。',422)
        require(not external or body.confirmed,'调用模型需确认。',403)
        require(slots.acquire(False),'评测服务繁忙。',429)
        try:
            report=evaluate(registry,body.models,body.cases,body.mode)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        finally:
            slots.release()
        with db.tx() as sql:
            sql('DELETE FROM evaluations WHERE id IN (SELECT id FROM evaluations WHERE owner=? ORDER BY created DESC,id DESC LIMIT 100 OFFSET 19)',name)
            sql('INSERT INTO evaluations VALUES(?,?,?,?)',secrets.token_hex(16),name,int(time.time()),encode(report))
        return report

    @app.get('/api/evaluations')
    def results(name=Depends(user)):
        with db.tx() as sql:
            return dict(runs=history(sql,name))

    @app.post('/api/evaluations/{rid}/delete')
    def delete(rid:str,name=Depends(user)):
        with db.tx() as sql:
            require(sql('DELETE FROM evaluations WHERE id=? AND owner=?',rid,name).rowcount)
        return dict(ok=True)

    @app.post('/api/calibration')
    def quality(name=Depends(user)):
        with db.tx() as sql:
            votes=list(sql('SELECT feedback,digest FROM jobs WHERE owner=? AND feedback IS NOT NULL',name))
        agreed=sum(json.loads(v['feedback'])['verdict']=='agree' for v in votes)
        return dict(reviewed=len(votes),agreed=agreed,disagreed=len(votes)-agreed,
                    duplicates=len(votes)-len({v['digest'] for v in votes}),eligible=0,
                    reason='反馈未经独立复核与许可，仅作质量统计。未用于训练或自动放行。')

    @app.get('/api/trial')
    def metrics(name=Depends(user)):
        with db.tx() as sql:
            rows=list(sql('SELECT created,status,feedback FROM jobs WHERE owner=?',name))
        return dict(cycles=len(rows),active_days=len({r['created']//86400 for r in rows}),
                    finished=sum(r['status']=='done' for r in rows),feedback=sum(bool(r['feedback']) for r in rows))

    @app.post('/api/vision')
    def vision(body:Image,name=Depends(user)):
        require(body.mode!='vlm' or body.confirmed,'先确认调用视觉模型。',403)
        throttle(('vision',name),6)
        require(vision_lock.acquire(False),'图像处理忙。',429)
        try:
            from .vision import inspect_image
            return inspect_image(body.image,use_vlm=body.mode=='vlm')
        except ImportError:
            raise HTTPException(503,'尚未安装本地图像识别依赖。')
        except ValueError as error:
            raise HTTPException(422,str(error)[:200])
        finally:
            vision_lock.release()
