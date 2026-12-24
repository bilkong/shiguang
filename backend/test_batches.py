"""Tiny offline fixtures for workshop checkpoints and AI transport errors."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock
from functools import partial

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient

from . import netdisk, service
from .main import app
from .workshop import File, day_range, daily_count


def reply(*days):
    return json.dumps(dict(title="加法",sections=[
        dict(heading=f"第{day}天",items=[dict(text=f"{day}+1",answer=str(day+1))]) for day in days
    ]))


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(service,"DB",Path(tmp)/"settings.db"))
        self.enterContext(patch("backend.workshop.log"))
        self.enterContext(patch.object(netdisk,"protect",lambda data,decrypt=False:data))
        self.c = TestClient(app)
        self.c.post("/api/delivery",json={"title":"加法"}).raise_for_status()
        self.url="/api/workshop/1"
        self.c.post(self.url,json={"files":[
            dict(id="a",kind="exercise",name="第11-13天",instruction="每天1页1题"),
            dict(id="b",kind="answers",name="答案",parent="a")
        ]}).raise_for_status()

    def step(self,days=2):
        version=self.c.get(self.url).json()["version"]
        return self.c.post("/api/workshop/batch",json=dict(
            key=1,version=version,file="a",days=days)).raise_for_status().json()

    def test_plan_stream_and_adjustment(self):
        body = dict(key=1, version=self.c.get(self.url).json()['version'], action='plan', stream=True)
        output = json.dumps(dict(audience='学生',goal='加法',files=[dict(name='例题',kind='document',instruction='讲解')]))
        calls = []
        def provider(request):
            calls.append(json.loads(request.content).get('stream',False))
            self.assertEqual(request.extensions['timeout']['read'],360)
            if len(calls)==2:
                return httpx.Response(405)
            if len(calls)==3:
                return httpx.Response(200,json={'choices':[{'message':{'content':output}}]})
            if len(calls)==4:
                raise httpx.ReadTimeout('private')
            event = json.dumps({'choices':[{'delta':{'content':output,'reasoning_content':'private'}}]})
            return httpx.Response(200,text='data: '+event+'\n\ndata: [DONE]\n\n',headers={'content-type':'text/event-stream'})
        def send():
            response=self.c.post('/api/workshop/task',json=body).raise_for_status()
            self.assertNotIn('private',response.text)
            return [json.loads(line) for line in response.iter_lines()]
        with patch.object(service,'config',return_value=dict(url='https://example.org',model='mock',key='')), \
             patch.object(service.httpx,'AsyncClient',partial(httpx.AsyncClient,transport=httpx.MockTransport(provider))):
            events=send()
            self.assertTrue(any(e.get('connected') for e in events))
            self.assertTrue(any(e.get('chars')==len(output) for e in events))
            self.assertNotIn('例题',str(events[:-1]))
            body.update(draft=events[-1]['result'],changes=['微调'])
            events=send()
            self.assertTrue(any(e.get('fallback') for e in events))
            self.assertEqual(events[-1]['result']['goal'],'加法')
            error=send()[-1]['error']
            self.assertIn('6分钟',error)
            self.assertIn('记录号',error)
            self.assertEqual(calls,[True,True,False,True])

    def test_topic_plan_rejects_unrequested_schedule(self):
        body=dict(key=1,version=self.c.get(self.url).json()["version"],action="plan")
        def proposed(instruction):
            return json.dumps(dict(audience="学生",goal="加法专题",files=[
                dict(name="例题",kind="document",instruction=instruction),
                dict(name="打卡表",kind="tracker",instruction="记录"),
                dict(name="荣誉证书",kind="award",instruction="奖励")]))
        bad=proposed("第1-10天每天4题")
        with patch.object(service,"invoke",AsyncMock(side_effect=[bad,proposed("按题型讲解"),bad,bad])) as model:
            result=self.c.post("/api/workshop/task",json=body).raise_for_status().json()
            self.assertEqual([f["name"] for f in result["files"]],["例题"])
            self.assertEqual(result["files"][0]["instruction"],"按题型讲解")
            self.assertNotIn("第11-13天",model.call_args.args[1][1]["content"])
            self.assertEqual(self.c.post("/api/workshop/task",json=body).status_code,422)

    def test_mono_depends_on_print_needs(self):
        body = dict(key=1, version=self.c.get(self.url).json()["version"], action="plan")
        proposed = dict(audience="学生", goal="阅读", files=[
            dict(name="阅读精练", kind="exercise", instruction="A4打印"),
            dict(name="黑白打印版", kind="mono", parent="阅读精练", instruction="省墨"),
            dict(name="参考答案", kind="answers", parent="阅读精练", instruction="答案")])
        with patch.object(service, "invoke", AsyncMock(return_value=json.dumps(proposed))):
            for changes, expected in [([], False), (["A4打印"], False), (["全班复印"], True),
                                      (["另附黑白版"], True), (["另附黑白版", "去掉黑白版"], False),
                                      (["全班复印，不需要黑白版"], False)]:
                params = dict(body, draft=proposed,
                              changes=changes) if changes else body
                files = self.c.post("/api/workshop/task", json=params).raise_for_status().json()["files"]
                self.assertEqual([f["kind"] for f in files],
                                 ["exercise"] + (["mono"] if expected else []) + ["answers"], changes)
                self.assertTrue(all(f["parent"] == files[0]["id"] for f in files[1:]))

    def test_reading_plan_replaces_mono_to_meet_minimum(self):
        core = [dict(name=f"阅读专题{i}", kind="exercise", instruction="练习") for i in range(6)]
        def proposal(files):
            return json.dumps(dict(audience="八年级", goal="语文阅读", files=files))
        for kind in ("mono", "document"):
            copy = dict(name="阅读理解专题练习_黑白打印版", kind=kind, parent="阅读专题0", instruction="同题")
            body = dict(key=1, version=self.c.get(self.url).json()["version"], action="plan",
                        draft=json.loads(proposal(core[:5]+[copy])), changes=["加强阅读训练"],
                        brief=dict(minFiles=6, maxFiles=10))
            with patch.object(service, "invoke", AsyncMock(side_effect=[proposal(core[:5]+[copy]), proposal(core)])):
                result = self.c.post("/api/workshop/task", json=body).raise_for_status().json()
                self.assertEqual([f["name"] for f in result["files"]], [f["name"] for f in core])

    def test_planning_range(self):
        space = self.c.get(self.url).json()
        for low, high in [(3,2),(0,1),(1,41),(1.5,2)]:
            space["brief"].update(minFiles=low,maxFiles=high)
            self.assertEqual(self.c.post(self.url,json=space).status_code,422)
        space["brief"].update(minFiles=2,maxFiles=3)
        saved = self.c.post(self.url,json=space).raise_for_status().json()
        body=dict(key=1,version=saved["version"],action="plan")
        def proposed(n):
            return json.dumps(dict(audience="学生",goal="计算",files=[
                dict(name=f"专题{i}",kind="document",instruction="讲解") for i in range(n)]))
        with patch.object(service,"invoke",AsyncMock(side_effect=list(map(proposed,[1,2,4,4])))) as model:
            draft=self.c.post("/api/workshop/task",json=body).raise_for_status().json()
            self.assertEqual(len(draft["files"]),2)
            self.assertIn("2 至 3 份",model.call_args.args[1][0]["content"])
            body.update(draft=draft,changes=["细分"],brief=dict(minFiles=3,maxFiles=3))
            response=self.c.post("/api/workshop/task",json=body)
            self.assertEqual(response.status_code,422)
            self.assertIn("要求 3 份",response.json()["detail"])
            self.assertEqual(self.c.get(self.url).json(),saved)

    def test_resume(self):
        with patch.object(service,"invoke", AsyncMock(side_effect=[reply(11,12),reply(12),reply(13)])) as model:
            self.assertTrue(self.step()["more"])
            failed=self.step()
            self.assertIn("第 13 天",failed["error"])
            self.assertIsNone(failed["space"]["files"][0]["source"])
            self.assertEqual(len(self.c.get(self.url).json()["files"][0]["partial"]),2)
            done=self.step(1)
            file=done["space"]["files"][0]
            self.assertFalse(file["partial"])
            self.assertEqual([s["heading"] for s in file["source"]["material"]["sections"]],
                             ["第11天","第12天","第13天"])
            self.assertEqual(model.await_count,3)
            self.assertIn("第13至第13天",model.await_args.args[1][0]["content"])

    def test_wrong_count_and_edit(self):
        with patch.object(service,"invoke",AsyncMock(side_effect=[reply(11),reply(11)])):
            self.assertIn("返回 1 节",self.step()["error"])
            space=self.step(1)["space"]
            space["files"][0]["instruction"]="每天2题"
            self.assertFalse(self.c.post(self.url,json=space).json()["files"][0]["partial"])

    def test_range(self):
        f=File(id="a",name="第11-20天 规律",kind="exercise",instruction="覆盖第11–20天，每天1页4题")
        self.assertEqual(day_range(f),(11,20))
        self.assertEqual(daily_count(f),4)


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_transport(self):
        for result,expected in [(httpx.ReadTimeout("private"),"超时"),
                                (httpx.Response(200,json={}),"字段"),
                                (httpx.Response(200,text="not json"),"JSON"),
                                (httpx.Response(200,json={"choices":[{"finish_reason":"length"}]}),"长度上限")]:
            def provider(request):
                if isinstance(result,Exception):
                    raise result
                return result
            with patch.object(service.httpx,"AsyncClient",partial(httpx.AsyncClient,transport=httpx.MockTransport(provider))):
                with self.assertRaises(HTTPException) as error:
                    await service.invoke(dict(url="https://example.org",model="mock",key=""),[])
                self.assertIn(expected,error.exception.detail)
                self.assertNotIn("private",error.exception.detail)
