"""Multiple workers, transactional queue. The cache holds pointers, never authority."""
import hashlib
import json
import logging
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from argon2 import PasswordHasher
from omniagent import Table, audit, __version__

PASSWORD = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=1)
TTL = 600
SCHEMA = """
CREATE TABLE IF NOT EXISTS leases(job TEXT PRIMARY KEY, ticket TEXT NOT NULL, until_time BIGINT NOT NULL, attempts INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS accounts(owner TEXT PRIMARY KEY, pwd TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(sid TEXT PRIMARY KEY, owner TEXT NOT NULL, csrf TEXT NOT NULL, expiry BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL, created BIGINT NOT NULL,
 status TEXT NOT NULL, digest TEXT NOT NULL, payload TEXT NOT NULL, result TEXT,
 error TEXT DEFAULT '', trace TEXT DEFAULT '[]', elapsed INTEGER DEFAULT 0,
 cached INTEGER DEFAULT 0, valid_until BIGINT DEFAULT 0, feedback TEXT);
CREATE INDEX IF NOT EXISTS jobs_history ON jobs(owner,created);
CREATE INDEX IF NOT EXISTS jobs_cache ON jobs(owner,digest,valid_until);
CREATE INDEX IF NOT EXISTS pending ON jobs(status,created);
"""


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def cache_key(owner, data):
    return digest(encode([owner, __version__, 'team-audit-v1',
                          {k: v for k, v in data.items() if k != 'title'}]))


def verify(payload):
    source, claims = [Table(payload[k].encode(), k + '.csv') for k in ('source', 'claims')]
    cols = [t.info()['columns'] for t in (source, claims)]

    def pair(name):
        return [table.index(name) for table in cols]

    checked = audit(source, claims, keys=[pair(k) for k in payload['keys']],
                    value=pair(payload['value']),
                    unit=pair(payload['unit']) if payload['unit'] else None,
                    citation=cols[1].index(payload['citation']) if payload['citation'] else None)
    rows = [{k: row[k] for k in ('status', 'code', 'reason', 'source', 'suggestion')}
            for row in checked['rows']]
    passed = sum(row['status'] == 'COMPLETE' for row in rows)
    return dict(rows=rows, total=len(rows), passed=passed, allowed=bool(rows) and passed == len(rows))


class Store:
    def __init__(self, path, redis_url=None):
        self.path = str(path)
        self.pg = self.path.startswith(('postgresql://', 'postgres://'))
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.redis = None
        if redis_url:
            import redis
            self.redis = redis.Redis.from_url(redis_url, socket_timeout=.25,
                                              socket_connect_timeout=.25, retry_on_timeout=False,
                                              decode_responses=True)
        if not self.pg:
            Path(path).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.tx() as sql:
            for statement in SCHEMA.strip().strip(';').split(';'):
                sql(statement)

    @contextmanager
    def tx(self):
        if self.pg:
            import psycopg
            from psycopg.rows import dict_row
            db = psycopg.connect(self.path, row_factory=dict_row, connect_timeout=4)
        else:
            db = sqlite3.connect(self.path, timeout=5)
            db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("SELECT pg_advisory_xact_lock(781356)" if self.pg else "BEGIN IMMEDIATE")
                yield lambda s, *a: db.execute(s.replace('?', '%s') if self.pg else s, a)
        finally:
            db.close()

    def account(self, owner, password, replace=False):
        if not re.fullmatch('[a-zA-Z0-9_.-]{3,48}', owner) or not 12 <= len(password) <= 128:
            raise ValueError('账号需3–48位字母、数字、点、下划线或短横，密码需12–128字符。')
        hashed = PASSWORD.hash(password)
        with self.tx() as sql:
            if replace:
                if not sql('UPDATE accounts SET pwd=? WHERE owner=?', hashed, owner).rowcount:
                    raise ValueError('账号不存在')
                sql('DELETE FROM sessions WHERE owner=?', owner)
            else:
                if not sql('INSERT INTO accounts VALUES (?,?) ON CONFLICT DO NOTHING', owner, hashed).rowcount:
                    raise ValueError('账号已存在')

    def notify(self):
        self.wake.set()
        if self.redis:
            try:
                # Opaque wake-up messages. SQL is the durable queue.
                self.redis.pipeline().lpush('oa:wake', '1').ltrim('oa:wake', 0, 511).execute()
            except Exception:
                logging.warning('Queue notification skipped, polling remains enabled')

    @staticmethod
    def reclaim(sql, now):
        sql("""UPDATE jobs SET status='failed',error='任务多次中断，请确认后重试。'
               WHERE status='running' AND id IN (SELECT job FROM leases WHERE until_time<=? AND attempts>=3)""", now)
        sql("""UPDATE jobs SET status='queued' WHERE status='running'
               AND NOT EXISTS(SELECT 1 FROM leases WHERE job=jobs.id AND until_time>?)""",now)
        sql("DELETE FROM leases WHERE NOT EXISTS (SELECT 1 FROM jobs WHERE id=leases.job AND status IN ('queued','running'))")

    def claim(self):
        with self.tx() as sql:
            now = int(time.time())
            self.reclaim(sql, now)
            row = sql("SELECT * FROM jobs WHERE status='queued' ORDER BY created,id LIMIT 1").fetchone()
            if not row:
                return None
            owner, jid = row['owner'], row['id']
            payload = json.loads(row['payload'])
            key = cache_key(owner, payload)
            ticket = secrets.token_hex(16)
            sql("UPDATE jobs SET status='running',digest=? WHERE id=?", key, jid)
            sql("""INSERT INTO leases VALUES(?,?,?,1) ON CONFLICT(job) DO UPDATE SET
                   ticket=excluded.ticket,until_time=excluded.until_time,attempts=leases.attempts+1""",jid,ticket,now+90)
            return owner,jid,payload,key,ticket

    def run_once(self):
        claimed = self.claim()
        if not claimed:
            return False
        owner,jid,payload,key,ticket = claimed
        now = int(time.time())
        start = time.monotonic()
        pointer = None
        if self.redis:
            try:
                pointer = self.redis.get('oa:v1:' + key)
            except Exception:
                logging.warning("Redis unavailable, using database")
        with self.tx() as sql:
            prev = sql("""SELECT result FROM jobs WHERE owner=? AND digest=? AND status='done'
                          AND valid_until>? AND cached=0""" + (" AND id=?" if pointer else "") +
                       " ORDER BY created DESC LIMIT 1", owner, key, now, *([pointer] if pointer else [])).fetchone()
        trace = [dict(step='复用本人核验记录' if prev else '读取两张表与核验规则', ms=round((time.monotonic()-start)*1000))]
        result, error = None, ''
        try:
            result = prev['result'] if prev else encode(verify(payload))
            if len(result.encode()) > 2_500_000:
                raise ValueError()
        except ValueError:
            error = '请检查 CSV 表头、列映射、行数与内容大小。键、数值、单位和引用列必须互不重复。'
        except Exception:
            error = '本次核验未完成，请联系管理员。'
            logging.error('Audit failed for job %s', jid)
        elapsed = round((time.monotonic()-start)*1000)
        trace.append(dict(step='核验失败' if error else '逐条核验完成', ms=elapsed))
        with self.tx() as sql:
            if not sql('DELETE FROM leases WHERE job=? AND ticket=? AND until_time>?',jid,ticket,int(time.time())).rowcount:
                return True
            saved = sql("""UPDATE jobs SET result=?,status=?,error=?,trace=?,elapsed=?,cached=?,valid_until=?
                          WHERE id=? AND owner=? AND status='running'""",
                        result, 'failed' if error else 'done', error, encode(trace), elapsed,
                        int(bool(prev)), 0 if prev or error else int(time.time())+TTL, jid, owner).rowcount
        if self.redis and saved and not prev and not error:
            try:
                self.redis.setex('oa:v1:' + key, TTL, jid)
            except Exception:
                logging.warning('Skipping Redis cache write')
        return True

    def run(self):
        while not self.stop.is_set():
            try:
                if self.run_once():
                    continue
            except Exception:
                logging.error('Worker storage error, recovering pending work')
                self.stop.wait(1)
                try:
                    self.recover()
                except Exception:
                    continue
            if self.redis:
                try:
                    if self.redis.rpop('oa:wake'):
                        continue
                except Exception:
                    pass
            self.wake.wait(1)
            self.wake.clear()

    def recover(self):
        with self.tx() as sql:
            self.reclaim(sql,int(time.time()))
            sql('DELETE FROM sessions WHERE expiry<=?', int(time.time()))
