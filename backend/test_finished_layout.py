import io
import json
import unittest
from unittest.mock import patch
from docx import Document
from . import service, test_batches
from .models import Render


class LayoutTests(unittest.TestCase):
    def setUp(self):
        test_batches.BatchTests.setUp(self)
        state = self.c.get(self.url).json()
        src = dict(mode='复习资料', output='pdf', color=True, teacher=False,
                   material=dict(title='阅读', sections=[dict(heading='方法', passage='保留选文', items=[
                       dict(text='【场景】环境描写', answer='独立答案', explanation='独立解析'),
                       dict(text='【人物】动作描写')])]))
        state['files'][0]['source'] = src
        state['files'].append(dict(id='c', name='讲义', source=src, approved=True))
        self.state = self.c.post(self.url, json=state).raise_for_status().json()
        self.version = self.state['version']

    def preview(self, fid, layout):
        with patch('backend.main.cached_pdf', return_value=b'pdf') as render:
            self.c.post(self.url + '/layout/' + fid + '/preview', json=dict(
                version=self.version, layout=layout)).raise_for_status()
            return Render.model_validate_json(render.call_args.args[0])

    def test_preview_save_and_reset(self):
        layout = dict(mode='smart', tables=[])
        src = self.preview('c', layout)
        section = src.material.sections[0]
        self.assertEqual(section.items[0].cells, ['环境描写'])
        self.assertEqual(section.passage, '保留选文')
        self.assertEqual(self.c.get(self.url).json(), self.state)
        self.state['files'][2]['finishedLayout'] = layout
        state = self.c.post(self.url, json=self.state).raise_for_status().json()
        self.assertFalse(state['files'][2]['approved'])
        doc = Document(io.BytesIO(self.c.get(self.url+'/file/c/docx').raise_for_status().content))
        self.assertEqual(doc.tables[0].cell(1,0).text, '场景')
        self.assertEqual(self.c.post(self.url+'/layout/c/preview',json=dict(version=self.version)).status_code,409)
        state['files'][2]['source']['material']['title']='新稿'
        self.assertIsNone(self.c.post(self.url,json=state).json()['files'][2]['finishedLayout'])

    def test_answers(self):
        for mode in ('smart','text','table'):
            student = self.preview('a', dict(mode=mode))
            self.assertNotIn('独立', student.model_dump_json())
            self.assertIn('独立答案', self.preview('b', dict(mode=mode)).model_dump_json())

    def test_ai(self):
        url = self.url+'/layout/c/suggest'
        def suggest(section):
            return json.dumps(dict(tables=[dict(section=section,labels=['环境','人物'])]))
        with patch.object(service, 'invoke', side_effect=[suggest(1), suggest(2)]) as model:
            plan = self.c.post(url,json=dict(version=self.version)).raise_for_status().json()
            self.assertNotIn('独立答案',model.call_args.args[1][1]['content'])
            self.assertEqual(self.c.post(url,json=dict(version=self.version)).status_code,422)
        item = self.preview('c',plan).material.sections[0].items[0]
        self.assertEqual((item.text, item.cells),('环境',['【场景】环境描写']))
        self.assertEqual(self.preview('c',None).material.sections[0].columns,[])

    def test_standard_layout_for_saved_exam(self):
        source = self.state['files'][2]['source']
        source.update(mode='智能出卷', templateIds={'1':'off'}, material=dict(title='旧试卷', sections=[
            dict(heading='阅读理解', passage='雨停了。', items=[dict(text='谁来了？\n他去了哪里？（留5行作答）', score=4)]),
            dict(heading='习作', items=[dict(text='写一件小事。\n（1）内容具体。\n（2）感情真实。', score=30)])]))
        state = self.c.post(self.url, json=self.state).raise_for_status().json()
        self.version = state['version']
        layout = dict(mode='source', standardLayout=True, templateIds={})
        rendered = self.preview('c', layout)
        self.assertEqual([t.id for t in rendered.layouts.values()], ['reading','essay'])
        self.assertEqual(rendered.material.sections[0].items[0].text,'（1）谁来了？\n（2）他去了哪里？')
        self.assertIn('留5行',self.preview('c',None).material.sections[0].items[0].text)
        self.assertEqual(self.c.get(self.url).json(),state)
        saved = self.c.post(self.url+'/layout/c/save', json=dict(version=self.version,layout=layout)).raise_for_status().json()
        self.assertEqual(saved['files'][2]['source'], state['files'][2]['source'])
        doc = Document(io.BytesIO(self.c.get(self.url+'/file/c/docx').raise_for_status().content))
        self.assertEqual(len(doc.inline_shapes),1)
        self.assertEqual(doc._element.xml.count('<w:pBdr>'),2)
        self.assertNotIn('留5行',doc._element.xml)
