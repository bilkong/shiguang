import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf
from docx import Document
from fastapi.testclient import TestClient

from . import documents, service, templates, rule_center
from .main import app
from .models import ReadingLayout, Render


class TemplateTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(service, 'DB', Path(tmp) / 'settings.db'))
        self.c = TestClient(app)
        self.lib = self.c.get('/api/rules').json()['library']
        self.paper = dict(mode='智能出卷', teacher=False, color=False, output='docx', material=dict(title='综合练习',sections=[
            dict(heading='阅读理解', reading='prose', passage='雨停了。\n他把伞留在了教室。',
                 items=[dict(text='他把伞放在哪里？',score=2,answer='教室')]),
            dict(heading='计算题',ruleUse=dict(subject='数学',grade='五年级',revision=1,ids=[]),
                 items=[dict(text=f'{i}+2=',score=2,answer=str(i+2)) for i in range(1,4)]),
            dict(heading='作文',ruleUse=dict(subject='语文',grade='五年级',revision=1,ids=[]),
                 items=[dict(text='写一件有趣的事。',score=20,answer='示例')])]))

    def save(self, revision=0):
        return self.c.post('/api/rules',json=dict(library=self.lib,note='保存模板',revision=revision))

    def test_legacy(self):
        self.lib.pop('templates')
        self.lib['layout'] = {'indent':3,'spacing':28,'numbering':'circle'}
        new=self.save().raise_for_status().json()['library']
        self.assertEqual(new['layout']['indent'],3)
        self.assertEqual(new['layout']['spacing'],28)
        self.assertEqual(len(new['templates']),4)
        new['templates'].append(new['templates'][0])
        self.lib=new
        self.assertEqual(self.save(1).status_code,422)

    def test_priority(self):
        pool = self.lib['templates']
        for grade in ['五年级','小学','七年级','']:
            pool.append(dict(pool[2],id='tpl_'+str(len(pool)),grade=grade))
        self.save().raise_for_status()
        self.assertEqual(self.c.post('/api/rules/match',json=self.paper).json()['automatic'],
                         {'1':'reading','2':'tpl_4','3':'essay'})
        pool[4]['enabled']=False
        self.save(1).raise_for_status()
        library = rule_center.current()[1]
        req = Render.model_validate(self.paper)
        matched = templates.resolve(req,library,{'1':'off','2':'tpl_4','3':'english'})
        self.assertNotIn('1',matched)
        self.assertEqual(matched['2'].id,'tpl_5')
        self.assertEqual(matched['3'].id,'english')

    def test_mixed_exports(self):
        self.lib['templates'][2].update(columns=2,area='mi',simple=3,spacing=20,perPage=2)
        self.lib['templates'][1].update(newPage=True)
        self.save().raise_for_status()
        def export(**kw):
            return self.c.post('/api/render',json={**self.paper,**kw}).raise_for_status().content
        student=Document(io.BytesIO(export()))
        self.assertEqual(len(student.tables),2)
        self.assertIn('1+2=', student.tables[0].cell(0,0).text)
        self.assertIn('2+2=', student.tables[0].cell(0,1).text)
        self.assertEqual(len(student.inline_shapes),4)
        self.assertEqual(student._element.xml.count('<w:pBdr>'),1)
        self.assertNotIn('示例',student._element.xml)
        teacher=Document(io.BytesIO(export(teacher=True)))
        self.assertFalse(teacher.inline_shapes)
        self.assertIn('示例',teacher._element.xml)
        with pymupdf.open(stream=export(output='pdf'),filetype='pdf') as pdf:
            self.assertEqual(len(pdf),3)
            self.assertTrue(pdf[0].search_for('1+2='))
            self.assertTrue(pdf[1].search_for('3+2='))
            self.assertTrue(pdf[2].search_for('作文'))
            self.assertGreater(len(pdf[2].get_drawings()),25)

    def test_grid_and_fonts(self):
        for area in ['english','pinyin','grid','axis','tian','mi','essay','vertical']:
            with self.subTest(area=area):
                t = ReadingLayout(area=area, simple=3, font='楷体', size=14)
                raw = self.c.post('/api/rules/guide', json=t.model_dump()).raise_for_status().content
                self.assertIn(b'<path',raw)
                req = Render.model_validate(self.paper)
                req.readingLayout=t
                req.layouts={'1':t}
                word=Document(io.BytesIO(documents.word(req)))
                self.assertEqual(len(word.inline_shapes),1)
                self.assertIn('楷体',word._element.xml)

    def test_custom_reading_preference(self):
        self.lib['templates'].append(dict(self.lib['layout'],id='tpl_1',grade='小学',paragraphs='none'))
        self.save().raise_for_status()
        self.assertIn('原创选文不标段号',rule_center.resolve('语文','三年级','专项练习')[1])
        self.assertNotIn('原创选文不标段号',rule_center.resolve('语文','八年级','专项练习')[1])
        self.lib['templates'][-1]['enabled']=False
        self.save(1).raise_for_status()
        self.assertNotIn('原创选文不标段号',rule_center.resolve('语文','三年级','专项练习')[1])

    def test_composition_exports(self):
        section = self.paper['material']['sections'][-1]
        self.paper['material']['sections'] = [section]
        section['heading'] = '习作'
        prompt = '请以《平凡的光》为题写一篇记叙文。\n要求：\n（1）内容具体。\n（2）综合运用多种表达方式。\n（3）不得出现真实姓名。'
        section['items'][0]['text'] = prompt
        def export(**kw):
            return self.c.post('/api/render', json={**self.paper, 'paper':'A3', **kw}).raise_for_status().content
        student = Document(io.BytesIO(export()))
        self.assertEqual(len(student.inline_shapes), 1)
        self.assertTrue(any(prompt in p.text for p in student.paragraphs))
        teacher = Document(io.BytesIO(export(teacher=True)))
        self.assertFalse(teacher.inline_shapes)
        self.assertTrue(any(prompt in p.text for p in teacher.paragraphs))
        with pymupdf.open(stream=export(output='pdf'), filetype='pdf') as pdf:
            self.assertEqual(len(pdf), 1)
            end = pdf[0].search_for('真实姓名')[0]
            # Exclude the full-height divider between the two A3 columns.
            grid = [d['rect'] for d in pdf[0].get_drawings() if 250 < d['rect'].height < 350]
            self.assertEqual(len(grid), 21)
            self.assertTrue(all(line.y0 > end.y1 for line in grid))

    def test_composition_and_reading_numbering(self):
        req = Render.model_validate(self.paper)
        reading, _, essay = req.material.sections
        reading.heading = '阅读理解（写作手法）'
        reading.items[0].text = '（1）写了谁？\n（2）用了什么写作手法？'
        prompt = '以《我的____》为题。\n(1)补全题目。\n(2)综合运用多种表达方式。'
        essay.items[0].text = prompt
        essay.items.append(essay.items[0].model_copy())
        req.layouts = templates.resolve(req, rule_center.current()[1], {})
        self.assertEqual(req.layouts['1'].id, 'reading')
        for area in ('blank', 'line', 'essay'):
            req.layouts['3'] = ReadingLayout(id='copy', kind='作文', area=area, numbering='none', simple=2)
            blocks = [(k,t) for k,t,_ in documents.rows(req) if k.startswith('reading')]
            self.assertEqual([k for k,_ in blocks[:2]], ['reading1', 'reading1'])
            self.assertEqual([(k,t.endswith(prompt)) for k,t in blocks if '补全题目' in t],
                             [('reading2', True), ('reading2', True)])

    def test_standard_layout_for_legacy_material(self):
        paper = dict(self.paper,mode='复习资料',standardLayout=True,material=dict(title='五年级数学',sections=[
            dict(heading='计算题',items=[dict(text='2+3=（留2行作答）')]),
            dict(heading='积累',items=[dict(text='用两行诗回答。')])]))
        self.assertEqual(self.c.post('/api/rules/match',json=paper).json()['automatic'],{'1':'math'})
        req = Render.model_validate(paper)
        copy = templates.standardize(req)
        self.assertEqual(copy.material.sections[0].items[0].text,'2+3=')
        self.assertEqual(copy.material.sections[1].items[0].text,'用两行诗回答。')
        self.assertIn('留2行',req.material.sections[0].items[0].text)
        self.assertEqual(templates.standardize(copy),copy)
