"""Local, single-server workshop queue. File checkpoints and queue updates commit together."""
import asyncio
import json
import time
import sqlite3
import re
from contextlib import closing
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import workshop as w
from .delivery import database, get, unlocked

router = APIRouter(prefix='/api/jobs')
BACKOFF = (15, 60)
ACTIVE = {'queued', 'running', 'paused', 'pausing'}


class Submission(BaseModel):
    key: int
    version: int
    file: str = ''
    parallel: int = Field(3, ge=1, le=4)
    days: int = Field(2, ge=1, le=5)


class Limits(BaseModel):
    parallel: int = Field(ge=1, le=4)


def read(db, jid):
    row = db.execute('SELECT data FROM production WHERE id=?', (jid,)).fetchone()
    if not row:
        raise HTTPException(404, '任务不存在')
    return json.loads(row[0])


def write(db, job):
    db.execute('UPDATE production SET active=?, data=? WHERE id=?',
               (job['state'] in ACTIVE, json.dumps(job, ensure_ascii=False), job['id']))


def active(db):
    return [json.loads(r[0]) for r in db.execute('SELECT data FROM production WHERE active=1 ORDER BY priority DESC,id')]


def settle(j):
    states = {f['state'] for f in j['files']}
    if 'running' in states:
        j['state'] = 'pausing' if j['state'] == 'pausing' else 'running'
    elif 'queued' not in states:
        j['state'] = 'failed' if 'failed' in states else 'done'
    elif j['state'] in ('paused', 'pausing'):
        j['state'] = 'paused'
    else:
        j['state'] = 'queued'
    if j['state'] in ('paused','done','failed','cancelled'):
        stop_clock(j)


def stop_clock(j):
    if j['started']:
        j['elapsed'] += max(0, time.time()-j['started'])
        j['started'] = 0
    j['ended'] = time.time()


def part(j, fid):
    return next(f for f in j['files'] if f['id'] == fid)


def finish(j, f, error='', more=False, retry=False):
    f.update(error=error, state='failed' if error else 'queued' if more else 'done', due=0)
    if retry and f['attempt'] < len(BACKOFF):
        f.update(state='queued', due=time.time()+BACKOFF[f['attempt']], attempt=f['attempt']+1)
    elif not error:
        f.update(attempt=0, saved=f['saved']+1)
    settle(j)


class Scheduler:
    def __init__(self):
        self.wake = asyncio.Event()
        self.tasks = {}
        self.live = {}
        self.timing = {}
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS production_limit (id INTEGER PRIMARY KEY, slots INTEGER)')
            db.execute('INSERT OR IGNORE INTO production_limit VALUES(1,3)')
            self.limit = db.execute('SELECT slots FROM production_limit WHERE id=1').fetchone()[0]
            for j in active(db):
                if j['state'] == 'paused':
                    continue
                for f in j['files']:
                    if f['state'] == 'running':
                        f.update(state='queued', detail='重启后从已保存进度继续')
                j['started'] = 0
                settle(j)
                write(db, j)

    def dispatch(self):
        delay = None
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            for j in active(db):
                if j['state'] not in ('queued','running'):
                    continue
                slots = j['parallel'] - sum(f['state']=='running' for f in j['files'])
                for f in j['files']:
                    if len(self.tasks) >= self.limit or not slots:
                        break
                    key = (j['id'], f['id'])
                    if f['state'] != 'queued' or key in self.tasks:
                        continue
                    wait = f['due'] - time.time()
                    if wait > 0:
                        delay = min(delay or wait, wait)
                        continue
                    slots -= 1
                    f.update(state='running', detail='等待模型响应', due=0, error='')
                    j.update(state='running', started=j['started'] or time.time(), ended=0)
                    write(db, j)
                    task = asyncio.create_task(self.execute(*key))
                    self.tasks[key] = task
                    task.add_done_callback(lambda t, k=key: self.release(k,t))
        return delay

    def release(self, key, task):
        self.tasks.pop(key, None)
        self.live.pop(key, None)
        self.timing.pop(key, None)
        if not task.cancelled() and task.exception():
            w.log.error('queue worker failed', exc_info=task.exception())
        self.wake.set()

    async def loop(self):
        while True:
            self.wake.clear()
            try:
                delay = self.dispatch()
                await asyncio.wait_for(self.wake.wait(), delay)
            except TimeoutError:
                continue
            except Exception:
                w.log.exception('queue scheduling error')
                await asyncio.sleep(3)

    async def execute(self, jid, fid):
        def progress(event):
            key = (jid, fid)
            now = time.time()
            if key not in self.timing or event.keys() == {'file', 'stage'}:
                self.timing[key] = {'requestStarted': now}
            text = event['stage']
            if event.get('chars'):
                self.timing[key]['lastChunk'] = now
                text += f" · 已接收 {event['chars']} 字符"
            self.live[jid,fid] = text

        def checkpoint(file, final, code, split_batch):
            # Reload the latest siblings; never replace them with this worker's snapshot.
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                j = read(db, jid)
                f = part(j, fid)
                if f['state'] != 'running':
                    raise asyncio.CancelledError()
                space = w.load(db, j['key'])
                if space.version != j['version']:
                    raise HTTPException(409,'商品已修改，已停止写入')
                space.files = [file if d.id == fid else d for d in space.files]
                if final and not file.error and not file.partial:
                    for d in space.files:
                        if d.parent == fid:
                            d.approved = False
                w.store(db, j['key'], space, worker=True)
                j['version'] = space.version
                f['detail'] = self.live.get((jid,fid),'').split(' · 已接收')[0]
                if final:
                    upstream = re.search(r'返回 HTTP (\d{3})',file.error)
                    if upstream:
                        code = int(upstream[1])
                    transient = code in (408,429,500,502,503,504) and not any(
                        word in file.error for word in ('401','403','余额','密钥','长度上限','配置'))
                    if split_batch and days:
                        # Persist the failed range, not a job-wide batch-size change.
                        f['singleThrough'] = days[1]
                        f.update(state='queued', due=0, attempt=0, detail='改为逐天制作')
                        settle(j)
                    else:
                        if days and not file.error and days[1] >= f.get('singleThrough', 0):
                            f.pop('singleThrough', None)
                        finish(j, f, file.error, bool(file.partial), transient and not f.get('singleThrough'))
                        if days and not file.error:
                            f['saved'] = days[1] - w.day_range(file)[0] + 1
                write(db, j)

        try:
            with database() as db:
                job = read(db, jid)
                if part(job,fid)['state'] != 'running':
                    return
                space = w.load(db, job['key'])
                if space.version != job['version']:
                    raise HTTPException(409,'商品已修改，请重新提交')
                file = next(d for d in space.files if d.id == fid)
            size = 1 if part(job, fid).get('singleThrough') else job['days']
            days = w.batch_range(file, size)
            await w.make_one(job['key'], space, job['title'], file, days, progress, checkpoint)
        except Exception as exc:
            w.log.exception('job %s file %s failed', jid, fid)
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                job = read(db, jid)
                file = part(job,fid)
                if file['state'] == 'running':
                    finish(job,file,str(exc.detail) if isinstance(exc,HTTPException) else '制作异常，请检查服务日志后重试')
                    write(db,job)


@asynccontextmanager
async def lifespan(app):
    # Hold an independent SQLite lock, so another local server cannot replay live jobs.
    lock = w.service.DB.with_name('production.lock')
    lock.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(lock, timeout=0)) as connection:
        try:
            connection.execute('BEGIN EXCLUSIVE')
        except sqlite3.OperationalError as exc:
            raise RuntimeError('无法锁定任务队列，请检查是否已经启动拾光教研。') from exc
        async with run_workers(app):
            yield


@asynccontextmanager
async def run_workers(app):
    scheduler = app.state.scheduler = Scheduler()
    loop = asyncio.create_task(scheduler.loop())
    try:
        yield
    finally:
        tasks = [loop, *scheduler.tasks.values()]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            for j in active(db):
                if j['started']:
                    stop_clock(j)
                    write(db,j)


@router.get('')
async def listing(request: Request, response: Response, before: int = 0):
    q = request.app.state.scheduler
    response.headers['Cache-Control'] = 'no-store'
    with database() as db:
        jobs = active(db) if not before else []
        for j in jobs:
            for f in j['files']:
                if f['state'] == 'running':
                    key = (j['id'], f['id'])
                    f['detail'] = q.live.get(key, f['detail'])
                    f.update(q.timing.get(key, {}))
        rows = db.execute('SELECT data FROM production WHERE active=0 AND id<? ORDER BY id DESC LIMIT 31',
                          (before or 2**63-1,)).fetchall()
        jobs += [json.loads(r[0]) for r in rows[:30]]
    return dict(jobs=jobs, parallel=q.limit, more=len(rows)>30, now=time.time())


@router.post('')
async def submit(body: Submission, request: Request):
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        unlocked(db,body.key)
        space = w.load(db,body.key)
        if space.version != body.version:
            raise HTTPException(409,'商品已更新，请刷新后提交')
        files = [dict(id=d.id,name=d.name,state='queued',attempt=0,due=0,detail='',error='',saved=len(d.partial))
                 for d in space.files if not d.parent and not d.imported and
                 (d.id == body.file if body.file else not d.source or d.partial or d.pendingDay or d.chapters)]
        if not files:
            raise HTTPException(422,'没有待制作的独立原稿')
        jid = db.execute("INSERT INTO production(product,active,priority,data) VALUES(?,1,0,'')", (body.key,)).lastrowid
        job = dict(id=jid,key=body.key,title=get(db,body.key)['title'],version=space.version,parallel=body.parallel,
                   days=body.days,files=files,state='queued',created=time.time(),started=0,ended=0,elapsed=0)
        write(db,job)
    request.app.state.scheduler.wake.set()
    return job


@router.post('/limit')
async def limit(body: Limits, request: Request):
    with database() as db:
        db.execute('UPDATE production_limit SET slots=? WHERE id=1',(body.parallel,))
    q = request.app.state.scheduler
    q.limit = body.parallel
    q.wake.set()
    return body


@router.post('/{jid:int}/{action}')
async def control(jid:int, action:Literal['pause','resume','cancel','top','retry'],request:Request):
    q = request.app.state.scheduler
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        j = read(db,jid)
        state = j['state']
        if action == 'pause' and state in ('running','queued'):
            j['state'] = 'pausing'
            settle(j)
        elif action == 'resume' and state == 'paused':
            j['state'] = 'queued'
        elif action == 'cancel' and state in ACTIVE:
            for f in j['files']:
                if f['state'] in ('running','queued'):
                    f.update(state='cancelled',due=0)
            j['state'] = 'cancelled'
            stop_clock(j)
        elif action == 'top' and state in ACTIVE:
            db.execute('UPDATE production SET priority=(SELECT MAX(priority)+1 FROM production) WHERE id=?',(jid,))
        elif action == 'retry' and state in ('failed', 'paused') and any(f['state']=='failed' for f in j['files']):
            if state == 'failed':
                unlocked(db,j['key'])
            if w.load(db,j['key']).version != j['version']:
                raise HTTPException(409,'商品已更新，请在资料制作中重新提交失败的文件')
            for f in j['files']:
                if f['state']=='failed':
                    f.update(state='queued',attempt=0,due=0,error='')
            j.update(state='queued',ended=0)
        else:
            raise HTTPException(409,'任务状态已变化，请刷新后重试')
        write(db,j)
    if action == 'cancel':
        for (job_id,_), task in list(q.tasks.items()):
            if job_id == jid:
                task.cancel()
    q.wake.set()
    return j
