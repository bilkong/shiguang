"""Offline production queue regression tests. All records go into a temporary DB."""
import asyncio
import json
import threading
from contextlib import ExitStack
import time
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
from . import jobs, service, test_batches, test_chapters
from .main import app


class QueueTests(unittest.TestCase):
    def setUp(self):
        test_batches.BatchTests.setUp(self)
        self.enterContext(patch.object(service,'config',return_value={}))
        self.model = self.enterContext(patch.object(service,'invoke'))
        self.model.return_value = test_batches.reply(1)
        self.servers = self.enterContext(ExitStack())
        self.c = self.servers.enter_context(TestClient(app))
        self.enterContext(patch.object(jobs,'BACKOFF',(.03,.05)))

    def files(self, key, names):
        if key!=1:
            self.c.post('/api/delivery',json={'title':f'练习{key}'}).raise_for_status()
        url=f'/api/workshop/{key}'
        s=self.c.get(url).json()
        s['files']=[dict(id=n,name=n,lengthMode='short') for n in names]
        self.c.post(url,json=s).raise_for_status()

    def submit(self,key=1,**kwargs):
        v=self.c.get(f'/api/workshop/{key}').json()['version']
        return self.c.post('/api/jobs',json=dict(key=key,version=v,**kwargs)).raise_for_status().json()['id']

    def action(self,jid,action):
        return self.c.post(f'/api/jobs/{jid}/{action}',json={}).raise_for_status().json()

    def wait(self,jid,state):
        end=time.monotonic()+4
        while time.monotonic()<end:
            job=next(j for j in self.c.get('/api/jobs').json()['jobs'] if j['id']==jid)
            if job['state']==state:
                return job
            time.sleep(.01)
        self.fail(str(job))

    def test_dynamic_slots_and_merge(self):
        self.files(1,'abcd')
        gate=threading.Event()
        advanced=threading.Event()
        async def reply(cfg,messages,notify):
            name=json.loads(messages[-1]['content'])['本次文件']
            if name=='a':
                notify(chars=72)
                while not gate.is_set(): await asyncio.sleep(.005)
            if name=='c': advanced.set()
            return test_batches.reply(1)
        self.model.side_effect=reply
        jid=self.submit(parallel=2)
        self.assertTrue(advanced.wait(2))
        unit = self.wait(jid,'running')['files'][0]
        self.assertIn('72',unit['detail'])
        self.assertLessEqual(unit['requestStarted'],unit['lastChunk'])
        self.assertEqual(unit['requestStarted'],self.wait(jid,'running')['files'][0]['requestStarted'])
        s=self.c.get(self.url).json()
        self.assertEqual(self.c.post(self.url,json=s).status_code,409)
        self.assertEqual(self.c.post('/api/jobs',json=dict(key=1,version=s['version'])).status_code,409)
        self.assertEqual(self.c.post('/api/delivery/1/remove',json={}).status_code,409)
        gate.set()
        self.wait(jid,'done')
        self.assertEqual([f['source']['material']['title'] for f in self.c.get(self.url).json()['files']],list('abcd'))
        self.assertEqual(self.model.await_count,4)

    def test_pause_restart_chapter(self):
        s=self.c.get(self.url).json()
        s['files'][0].update(name='阅读精练',instruction='选2篇文本，每篇设问',lengthMode='chapters')
        self.c.post(self.url,json=s).raise_for_status()
        first=threading.Event()
        gate=threading.Event()
        async def reply(cfg,messages,notify):
            if self.model.await_count==1: return test_chapters.outline
            first.set()
            while not gate.is_set(): await asyncio.sleep(.005)
            return test_chapters.text('甲' if self.model.await_count==2 else '乙')
        self.model.side_effect=reply
        jid=self.submit()
        self.assertTrue(first.wait(2))
        self.assertEqual(self.action(jid,'pause')['state'],'pausing')
        gate.set()
        self.wait(jid,'paused')
        self.servers.close()
        self.c=self.servers.enter_context(TestClient(app))
        self.wait(jid,'paused')
        self.action(jid,'resume')
        self.wait(jid,'done')
        self.assertEqual(self.model.await_count,3)
        self.assertEqual([v['passage'] for v in self.c.get(self.url).json()['files'][0]['source']['material']['sections']],['甲','乙'])

    def test_priority_cancel_and_limit(self):
        for n,name in enumerate('abc',1): self.files(n,name)
        self.c.post('/api/jobs/limit',json={'parallel':1}).raise_for_status()
        started=[]
        async def reply(cfg,messages,notify):
            name=json.loads(messages[-1]['content'])['本次文件']
            started.append(name)
            if name=='a': await asyncio.sleep(20)
            return test_batches.reply(1)
        self.model.side_effect=reply
        a,b,c=[self.submit(n) for n in (1,2,3)]
        self.wait(b,'queued')
        self.action(c,'top')
        self.action(a,'cancel')
        self.wait(a,'cancelled')
        self.wait(b,'done')
        self.assertEqual(started,list('acb'))
        self.assertIsNone(self.c.get(self.url).json()['files'][0]['source'])

    def test_retry_only_failed(self):
        self.files(1,'ab')
        self.model.side_effect=[HTTPException(504,'超时'),test_batches.reply(2),HTTPException(504,'超时'),HTTPException(504,'超时'),test_batches.reply(1)]
        jid=self.submit(parallel=1)
        job=self.wait(jid,'failed')
        self.assertEqual([f['state'] for f in job['files']],['failed','done'])
        self.action(jid,'retry')
        self.wait(jid,'done')
        self.assertEqual(self.model.await_count,5)

    def test_paused_layout_and_retry(self):
        self.files(1,'abcd')
        gate = threading.Event()
        waiting = threading.Event()
        calls = []

        async def reply(cfg,messages,notify):
            name = json.loads(messages[-1]['content'])['本次文件']
            calls.append(name)
            if name == 'b' and calls.count('b') == 1:
                raise HTTPException(422,'缺少答案')
            if name == 'c':
                waiting.set()
                while not gate.is_set():
                    await asyncio.sleep(.01)
            return test_batches.reply(1)

        self.model.side_effect = reply
        jid = self.submit(parallel=1)
        self.assertTrue(waiting.wait(2))
        self.action(jid, 'pause')
        gate.set()
        paused = self.wait(jid, 'paused')
        self.assertEqual([f["state"] for f in paused["files"]], ["done","failed","done","queued"])
        edits = {'title': {'text': '暂停时修改的标题'}}
        body = dict(version=paused["version"], layout=dict(edits=edits))
        path = self.url+'/layout/a/save'
        saved = self.c.post(path,json=body).raise_for_status().json()
        self.assertEqual(self.c.post(path,json=body).status_code,409)
        self.assertEqual(self.c.post(self.url,json=saved).status_code,409)
        self.assertEqual(self.wait(jid,'paused')['version'],saved['version'])
        self.action(jid,'retry')
        self.wait(jid,'done')
        self.assertEqual(calls, ['a','b','c','b','d'])
        layout = self.c.get(self.url).json()['files'][0]['finishedLayout']
        self.assertEqual(layout['edits']['title']['text'], edits['title']['text'])

    def test_restart_preserves_checkpoint(self):
        started=threading.Event()
        async def reply(cfg,messages,notify):
            if self.model.await_count==1: return test_batches.reply(11,12)
            if self.model.await_count==2:
                started.set()
                await asyncio.sleep(20)
            return test_batches.reply(13)
        self.model.side_effect=reply
        jid=self.submit()
        self.assertTrue(started.wait(2))
        self.servers.close()
        self.c=self.servers.enter_context(TestClient(app))
        self.wait(jid,'done')
        self.assertEqual(self.model.await_count,3)
        self.assertEqual(len(self.c.get(self.url).json()['files'][0]['source']['material']['sections']),3)

    def test_single_scheduler(self):
        with self.assertRaisesRegex(RuntimeError,'锁定任务队列'):
            with TestClient(app):
                self.fail('第二个服务不能接管运行中的队列')

    def test_permanent_error_and_stale_retry(self):
        self.files(1,'a')
        self.model.side_effect=HTTPException(502,'AI 返回 HTTP 400，请检查地址、权限与配额')
        jid=self.submit()
        self.wait(jid,'failed')
        self.assertEqual(self.model.await_count,1)
        data=self.c.get(self.url).json()
        data['files'][0]['instruction']='修改内容'
        self.c.post(self.url,json=data).raise_for_status()
        self.assertEqual(self.c.post(f'/api/jobs/{jid}/retry',json={}).status_code,409)

    def test_cancel_keeps_saved_days(self):
        started=threading.Event()
        async def reply(cfg,messages,notify):
            if self.model.await_count==1: return test_batches.reply(11,12)
            started.set()
            await asyncio.sleep(20)
        self.model.side_effect=reply
        jid=self.submit()
        self.assertTrue(started.wait(2))
        self.action(jid,'cancel')
        self.assertEqual(len(self.c.get(self.url).json()['files'][0]['partial']),2)
        self.model.side_effect=None
        self.model.return_value=test_batches.reply(13)
        self.wait(self.submit(),'done')
        self.assertEqual(self.model.await_count,3)

    def test_resume_last_day_items_in_queue(self):
        from .test_workshop_days import reply
        space = self.c.get(self.url).json()
        space['files'][0].update(name='第11—20天', instruction='每天3题，写解析')
        saved = self.c.post(self.url, json=space).raise_for_status().json()
        previous = [json.loads(reply(1,2,3,day=n))['sections'][0] for n in range(11,20)]
        saved['files'][0]['partial'] = previous
        self.c.post(self.url,json=saved).raise_for_status()
        self.model.side_effect = [reply(1,2,3,day=20).split('解析3')[0], reply(3,day=20,passage='')]
        jid = self.submit()
        self.wait(jid,'failed')
        self.assertEqual(self.model.await_count,1)
        first = self.c.get(self.url).json()['files'][0]
        self.assertEqual(len(first['pendingDay']['items']),2)
        self.assertEqual(len(first['partial']),9)
        self.action(jid,'retry')
        self.wait(jid,'done')
        done = self.c.get(self.url).json()['files'][0]
        sections = done['source']['material']['sections']
        self.assertEqual(sections[:-1],first['partial'])
        self.assertEqual(len(sections[-1]['items']),3)
        self.assertIsNone(done['pendingDay'])
        self.assertEqual(self.model.await_count,2)

    def test_split_truncated_range_then_restore_batch_size(self):
        state = self.c.get(self.url).json()
        state['files'][0]['name'] = '第11-14天'
        self.c.post(self.url,json=state).raise_for_status()
        self.model.side_effect = ['{"sections":[{"heading":"第11天"}', test_batches.reply(11),
                                  test_batches.reply(12),test_batches.reply(13,14)]
        result = self.wait(self.submit(),'done')['files'][0]
        self.assertEqual(result['saved'],4)
        self.assertNotIn('singleThrough',result)
        self.assertEqual([json.loads(call.args[1][1]['content'])['本批日期'] for call in self.model.await_args_list],
                         [[11,12],[11],[12],[13,14]])

    def test_split_timeout_stops_on_single_failure(self):
        self.model.side_effect = [HTTPException(504,'超时'),test_batches.reply(11),HTTPException(504,'超时'),
                                  test_batches.reply(12),test_batches.reply(13)]
        jid = self.submit()
        self.assertEqual(self.wait(jid,'failed')['files'][0]['saved'],1)
        self.assertEqual(self.model.await_count,3)
        self.action(jid,'retry')
        self.wait(jid,'done')
        self.assertEqual([json.loads(call.args[1][1]['content'])['本批日期'] for call in self.model.await_args_list],
                         [[11,12],[11],[12],[12],[13]])

    def test_length_and_missing_end_marker(self):
        async def model(cfg,messages,notify):
            if self.model.await_count == 1:
                notify(completion=dict(finish='length', transport='stream', chars=2300))
                raise HTTPException(502,'AI 输出达到模型长度上限')
            notify(completion=dict(finish='missing', transport='stream_eof', chars=13))
            return '{"sections":['
        self.model.side_effect=model
        job = self.wait(self.submit(),'failed')
        self.assertEqual(self.model.await_count,2)
        self.assertIn('数据流缺少结束标记',job['files'][0]['error'])
        self.assertEqual(job['files'][0]['singleThrough'],12)
