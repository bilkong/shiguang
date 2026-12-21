import asyncio
import json
import unittest
from functools import partial
from unittest.mock import patch
import httpx
from fastapi import HTTPException
from . import service, test_batches, workshop_chapters as rules
from .workshop import File


def text(body):
    return json.dumps(dict(title='阅读', sections=[dict(heading='阅读', passage=body,
                      items=[dict(text='题目'+body[:1],answer='参考',explanation='依据')])]), ensure_ascii=False)


outline = json.dumps(dict(chapters=[dict(title='人物', focus='人物形象'), dict(title='环境', focus='环境作用')]))


class ChapterTests(unittest.TestCase):
    def setUp(self):
        test_batches.BatchTests.setUp(self)
        space = self.c.get(self.url).json()
        space['files'][0].update(name='阅读精练', instruction='选2篇文本，每篇设问')
        space['files'].append(dict(id='c',name='方法分章'))
        self.c.post(self.url, json=space).raise_for_status()

    def step(self, *additional):
        state = self.c.get(self.url).json()
        response = self.c.post('/api/workshop/batch/stream',json=dict(key=1,file='a',
                               additional=additional,version=state['version'])).raise_for_status()
        events = [json.loads(line) for line in response.iter_lines()]
        self.assertIn('result',events[-1],events)
        result = events[-1]['result']
        self.assertEqual(result['space'], self.c.get(self.url).json())
        self.events = events[:-1]
        return result['space']['files']

    def test_resume(self):
        with patch.object(service,'invoke',side_effect=[outline,text('甲'),HTTPException(504,'超时'),text('乙')]) as model:
            f = self.step()[0]
            self.assertIsNone(f['source'])
            self.assertEqual(f['partial'][0]['passage'],'甲')
            failed = self.step()[0]
            self.assertIn('第2/2章',failed['error'])
            self.assertEqual(failed['partial'],f['partial'])
            final = self.step()[0]
            self.assertEqual([s['passage'] for s in final['source']['material']['sections']],['甲','乙'])
            self.assertFalse(final['partial'] or final['chapters'] or final['error'])
            self.assertEqual(model.await_count,4)

    def test_overflow_and_edit(self):
        with patch.object(service,'invoke',side_effect=[outline,text('甲'),text('乙'*3100),text('丙'*4100)]):
            self.step()
            f = self.step()[0]
            self.assertEqual(len(f['partial']),1)
            self.assertIn('上限',f['error'])
            space = self.c.get(self.url).json()
            space['files'][0]['lengthMode']='short'
            edited = self.c.post(self.url,json=space).json()['files'][0]
            self.assertFalse(edited['partial'] or edited['chapters'])
            self.assertIn('4000',self.step()[0]['error'])

    def test_parallel(self):
        async def model(cfg,messages,notify):
            req = json.loads(messages[-1]['content'])
            if req['本次文件']=='阅读精练':
                await asyncio.sleep(.01)
            notify(chars=10)
            return outline if '本章' not in req else text(req['本次文件']+req['本章']['title'])
        with patch.object(service,'invoke',model):
            first = self.step('c')
            self.assertEqual([len(first[i]['partial']) for i in (0,2)], [1,1])
            done = self.step('c')
            for i in (0,2):
                self.assertEqual(len(done[i]['source']['material']['sections']),2)
            self.assertEqual({e['file'] for e in self.events if e.get('saved')},{'a','c'})

    def test_stream_and_fallback(self):
        calls=[]
        def send(req):
            calls.append(json.loads(req.content).get('stream',False))
            if len(calls)==1:
                return httpx.Response(400)
            if len(calls)==2:
                return httpx.Response(200,json={'choices':[{'message':{'content':outline}}]})
            event = json.dumps({'choices':[{'delta':{'content':text('甲')}}]})
            return httpx.Response(200,text='data: '+event+'\n\ndata: [DONE]\n\n',headers={'content-type':'text/event-stream'})
        with patch.object(service, 'config', return_value=dict(url='https://example.org',model='test',key='')), \
             patch.object(service.httpx,'AsyncClient',partial(httpx.AsyncClient,transport=httpx.MockTransport(send))):
            self.step()
            self.assertEqual(calls,[True,False,True])
            self.assertTrue(any(e.get('fallback') for e in self.events))
            self.assertTrue(any(e.get('chars') for e in self.events))

    def test_budget(self):
        f=File(id='a',name='阅读',chapters=[dict(title=str(i),focus='选文') for i in range(6)])
        self.assertEqual(rules.budget(f),2000)

    def test_saved_guidance_and_actual_missing_answer(self):
        old = json.dumps(dict(chapters=[
            dict(title="写景状物散文训练要领", focus="方法引导章，约1300字符，无题。示范三步答题流程。"),
            dict(title="写景训练", focus="举例分析，第1题")]))
        guide = json.dumps(dict(items=["读题时先标画关键词。", "从外在特征归纳品质。"]))
        missing = json.dumps(dict(items=[dict(text="概括作者的感情。", answer=None)]))
        with patch.object(service, "invoke", side_effect=[old, guide, missing, text("风景")]) as model:
            first = self.step()[0]
            self.assertEqual(len(first["partial"]), 1)
            self.assertIn("当前章明确无题", model.call_args.args[1][0]["content"])
            failed = self.step()[0]
            self.assertIn("练习缺少答案（第1节第1条）", failed["error"])
            self.assertEqual(first["partial"], failed["partial"])
            done = self.step()[0]
            self.assertEqual(len(done["source"]["material"]["sections"]), 2)
            self.assertEqual(model.await_count, 4)

    def test_chapter_format_variants(self):
        from .workshop import manuscript
        ctx = {"本次文件":"讲义", "本章":{"title":"知识点"}}
        material = manuscript(json.dumps(dict(sections=dict(
            passage=["第一段","第二段"], columns=["名词","说明"],
            items=[dict(cells=["导语","开头"], answer=None),
                   dict(text="主体", cells=["主体","经过"], answer=["甲","乙"])]))), ctx)
        self.assertEqual(material.title, "讲义")
        section = material.sections[0]
        self.assertEqual(section.heading, "知识点")
        self.assertEqual(section.passage, "第一段\n第二段")
        self.assertEqual(section.items[0].text, "导语")
        self.assertEqual(section.items[1].cells, ["经过"])
        self.assertEqual(section.items[1].answer, "甲\n乙")

    def test_specific_validation_error_no_private_text(self):
        with patch.object(service, "invoke", side_effect=[outline, json.dumps(dict(
                items=[dict(text="私有内容", cells=["不匹配"])]))]):
            failed = self.step()[0]
            self.assertIn("表格列数", failed["error"])
            self.assertNotIn("私有内容", failed["error"])
            self.assertFalse(failed["source"])

    def test_stream_length_reason(self):
        def send(req):
            return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"{"}}]}\n\n'
                                  'data: {"choices":[{"delta":{},"finish_reason":"length"}]}\n\n',
                                  headers={'content-type':'text/event-stream'})
        with patch.object(service, 'config', return_value=dict(url='https://example.org',model='test',key='')), \
             patch.object(service.httpx,'AsyncClient',partial(httpx.AsyncClient,transport=httpx.MockTransport(send))):
            self.assertIn("长度上限", self.step()[0]["error"])

    def test_stream_completion_metadata(self):
        for ending, transport in [('data: [DONE]\n\n','stream_done'), ('','stream_eof')]:
            events = []
            def send(req):
                chunk = {'choices':[{'delta':{'content':'测试'},'finish_reason':'stop'}]}
                return httpx.Response(200, text='data: '+json.dumps(chunk)+'\n\n'+ending,
                                      headers={'content-type':'text/event-stream'})
            with patch.object(service.httpx,'AsyncClient',partial(httpx.AsyncClient,transport=httpx.MockTransport(send))):
                raw = asyncio.run(service.invoke(dict(url='https://example.org',model='test',key=''), [],
                                                 notify=lambda **event: events.append(event)))
            self.assertEqual(raw,'测试')
            self.assertEqual([e['completion'] for e in events if 'completion' in e],
                             [dict(finish='stop',transport=transport,chars=2)])
