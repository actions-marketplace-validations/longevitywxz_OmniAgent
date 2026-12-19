"""Private host binding and verification endpoints. Persist only compact receipts."""
import base64
import json
import secrets
import threading
import time

from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from omniagent.delivery import bind_task, inspect_bytes


class HostInput(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    policy: str
    orders: str
    rates: str


class Candidate(HostInput):
    id: str = Field(pattern='^[a-f0-9]{32}$')
    files: dict[str,str] = Field(max_length=4)


def _decode(field, limit=1048576):
    if len(field)>4*((limit+2)//3):
        raise HTTPException(413,'文件过大。策略上限 64 KiB，其余单个文件上限 1 MiB。')
    try:
        raw = base64.b64decode(field,validate=True)
    except ValueError:
        raise HTTPException(422,'文件需要不带前缀的有效 Base64。') from None
    if len(raw)>limit:
        raise HTTPException(413,'文件过大。策略上限 64 KiB，其余单个文件上限 1 MiB。')
    return raw


def _inputs(body):
    return _decode(body.policy,65536),dict(orders=_decode(body.orders),rates=_decode(body.rates))


def install(app,db,user,require,throttle):
    slots = threading.BoundedSemaphore(2)
    with db.tx() as sql:
        sql("""CREATE TABLE IF NOT EXISTS delivery_tasks(
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, task_sha TEXT NOT NULL, created BIGINT NOT NULL,
            checks INTEGER NOT NULL DEFAULT 0, latest TEXT)""")
        sql('CREATE INDEX IF NOT EXISTS delivery_history ON delivery_tasks(owner,created)')

    @app.post('/api/deliveries/bind')
    def bind(body:HostInput,name=Depends(user)):
        throttle(('delivery-bind',name),15)
        require(slots.acquire(False),'核验繁忙，请稍后重试。',429)
        try:
            task = bind_task(*_inputs(body))
        except ValueError as exc:
            raise HTTPException(422,'无法绑定，请核对策略与两张原表。'+str(exc)) from None
        finally:
            slots.release()
        did = secrets.token_hex(16)
        with db.tx() as sql:
            count = sql('SELECT COUNT(*) AS n FROM delivery_tasks WHERE owner=?',name).fetchone()['n']
            require(count<50,'最多绑定 50 个任务，请先删除不再需要的记录。',429)
            sql('INSERT INTO delivery_tasks(id,owner,task_sha,created) VALUES(?,?,?,?)',
                did,name,task,int(time.time()))
        return dict(id=did,task_sha=task)

    @app.post('/api/deliveries/check')
    def check(body:Candidate,name=Depends(user)):
        throttle(('delivery-check',name),20)
        with db.tx() as sql:
            row = sql('SELECT task_sha FROM delivery_tasks WHERE id=? AND owner=?',body.id,name).fetchone()
            require(row)
            pin = row['task_sha']
        require(slots.acquire(False),'核验繁忙，请稍后重试。',429)
        try:
            files = {k:_decode(v) for k,v in body.files.items()}
            result = inspect_bytes(*_inputs(body),files,expected_task_sha=pin)
        finally:
            slots.release()
        receipt = {k:result[k] for k in ('allowed','code','bundle_sha') if k in result}
        with db.tx() as sql:
            saved = sql("""UPDATE delivery_tasks SET checks=checks+1,latest=?
                           WHERE id=? AND owner=? AND task_sha=?""",json.dumps(receipt),body.id,name,pin)
            require(saved.rowcount)
        return result

    @app.get('/api/deliveries')
    def history(name=Depends(user)):
        with db.tx() as sql:
            items = [dict(row) for row in sql("""SELECT id,task_sha,created,checks,latest FROM delivery_tasks
                                                  WHERE owner=? ORDER BY created DESC,id DESC""",name)]
        for item in items:
            if item['latest'] is not None:
                item['latest'] = json.loads(item['latest'])
        return dict(items=items)

    @app.post('/api/deliveries/{did}/delete')
    def delete(did:str,name=Depends(user)):
        with db.tx() as sql:
            require(sql('DELETE FROM delivery_tasks WHERE id=? AND owner=?',did,name).rowcount)
        return dict(ok=True)
