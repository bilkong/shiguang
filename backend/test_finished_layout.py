import io
import unittest
import pymupdf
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
        self.assertTrue(src.handout)
        self.assertEqual(section.items[0].text, '【场景】环境描写')
        self.assertEqual(section.passage, '保留选文')
        self.assertEqual(self.c.get(self.url).json(), self.state)
        self.state['files'][2]['finishedLayout'] = layout
        state = self.c.post(self.url, json=self.state).raise_for_status().json()
        self.assertFalse(state['files'][2]['approved'])
        doc = Document(io.BytesIO(self.c.get(self.url+'/file/c/docx').raise_for_status().content))
        self.assertFalse(doc.tables)
        self.assertIn('环境描写', ''.join(p.text for p in doc.paragraphs))
        self.assertEqual(self.c.post(self.url+'/layout/c/preview',json=dict(version=self.version)).status_code,409)
        state['files'][2]['source']['material']['title']='新稿'
        self.assertIsNone(self.c.post(self.url,json=state).json()['files'][2]['finishedLayout'])

    def test_answers(self):
        for mode in ('smart','text','table'):
            student = self.preview('a', dict(mode=mode))
            self.assertNotIn('独立', student.model_dump_json())
            self.assertIn('独立答案', self.preview('b', dict(mode=mode)).model_dump_json())

    def test_manual_edits_preview_save_and_export(self):
        file = self.state['files'][0]
        file['name'] = '写人记事散文阅读训练'
        section = file['source']['material']['sections'][0]
        section.update(heading='写人记事散文阅读训练·亲情篇',
                       passage='【作答提示】先通读全文。\n巷口的灯\n①那年我上初二。\n②灯亮了。')
        state = self.c.post(self.url, json=self.state).raise_for_status().json()
        self.version = state['version']
        path = self.url + '/layout/a'
        blocks = self.c.post(path+'/paragraphs', json=dict(version=self.version)).raise_for_status().json()
        self.assertNotIn('独立答案', str(blocks))
        self.assertEqual(blocks[3]['key'], '1.p2')
        self.assertEqual(blocks[3]['align'], 'center')
        edits = {'title':dict(text='亲情阅读'), '1.heading':dict(align='center'),
                 '1.p1':dict(deleted=True), '1.p2':dict(text='那盏灯', bold=True),
                 '1.p3':dict(align='center', text='灯下的背影'), '1.q1':dict(deleted=True),
                 '1.q2':dict(text='写了谁？')}
        layout = dict(mode='source', edits=edits)
        body = dict(version=self.version, layout=layout)
        preview = self.c.post(path+'/preview', json=body).raise_for_status().content
        with pymupdf.open(stream=preview, filetype='pdf') as doc:
            page = doc[0]
            for text in ('亲情阅读', section['heading'], '那盏灯', '灯下的背影'):
                # Chrome may give the middle dot a separate font and text box.
                rect, *rest = page.search_for(text)
                for fragment in rest:
                    rect |= fragment
                self.assertAlmostEqual((rect.x0+rect.x1)/2, page.rect.width/2, delta=1)
            self.assertNotIn('作答提示', page.get_text())
            self.assertNotIn('环境描写', page.get_text())
            self.assertIn('写了谁', page.get_text())
        self.assertEqual(self.c.get(self.url).json(), state)
        saved = self.c.post(path+'/save',json=body).raise_for_status().json()
        self.assertEqual(saved['files'][0]['source'], state['files'][0]['source'])
        self.assertEqual(self.c.post(path+'/save',json=body).status_code,409)
        doc = Document(io.BytesIO(self.c.get(self.url+'/file/a/docx').raise_for_status().content))
        self.assertEqual([p.alignment for p in doc.paragraphs[:4]], [1]*4)
        self.assertTrue(doc.paragraphs[2].runs[0].bold)
        self.assertFalse(doc.paragraphs[3].paragraph_format.first_line_indent)
        self.assertEqual(doc.paragraphs[4].paragraph_format.first_line_indent.pt, 22)
        self.assertIn('1. 写了谁？', [p.text for p in doc.paragraphs])
        self.version = saved['version']
        reopened = self.c.post(path+'/paragraphs', json=dict(version=self.version,
            layout=saved['files'][0]['finishedLayout'])).raise_for_status().json()
        self.assertEqual(reopened, blocks)
        self.assertIn('独立答案', self.preview('b', None).model_dump_json())
        self.assertEqual(self.c.post(path+'/save',json=dict(version=self.version,
                         layout=dict(mode='source', edits={'title':dict(align='invalid')}))).status_code,422)
        restored = self.c.post(path+'/save', json=dict(version=self.version, layout=None)).raise_for_status().json()
        self.assertEqual(restored['files'][0]['source'], state['files'][0]['source'])
        self.assertIsNone(restored['files'][0]['finishedLayout'])

    def test_manual_question_changes_keep_numbering_and_templates(self):
        from .documents import rows, styled_rows
        source = self.state['files'][2]['source']
        source.update(mode='智能出卷', material=dict(title='语文试卷', sections=[
            dict(heading='阅读理解',reading='prose',passage='第一段。', items=[
                dict(text='删除此题', score=4), dict(text='保留此题',score=6)]),
            dict(heading='作文', items=[dict(text='写一件小事。', score=30)])]))
        self.version = self.c.post(self.url, json=self.state).raise_for_status().json()['version']
        req = self.preview('c', dict(mode='source', edits={'1.q1':dict(deleted=True),
            '1.q2':dict(text='改后的题目'), '2.heading':dict(deleted=True)}))
        text = '\n'.join(t for _,t,_ in rows(req))
        self.assertIn('满分 36 分', text)
        self.assertIn('1. （6 分）改后的题目', text)
        self.assertNotIn('删除此题', text)
        self.assertNotIn('作文', text)
        self.assertEqual(list(styled_rows(req))[-1][3].id, 'essay')

    def test_legacy_layout_uses_handout_without_ai(self):
        with patch.object(service, 'invoke') as model:
            response = self.c.post(self.url+'/layout/c/suggest', json=dict(version=self.version))
            self.assertIn(response.status_code, (404, 405))
            for mode in ('source', 'ai', 'smart', 'table', 'text'):
                layout = dict(mode=mode, handout=False, tables=[dict(section=1, labels=['环境','人物'])],
                              edits={'title':dict(text='保留标题')})
                req = self.preview('c', layout)
                self.assertTrue(req.handout)
                self.assertEqual(req.edits['title'].text, '保留标题')
                self.assertFalse(req.material.sections[0].columns)
            self.assertTrue(self.preview('c', None).handout)
            self.assertFalse(self.preview('a', None).handout)
            self.assertFalse(self.preview('b', None).handout)
            model.assert_not_called()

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
