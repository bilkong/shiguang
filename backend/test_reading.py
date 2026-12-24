import io
import unittest

import pymupdf
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

from . import chinese_workshop as cn, content_rules, workshop
from .models import Render


def sample():
    source = Render(mode='复习资料', teacher=False, color=True, output='pdf', material=dict(
        title='记叙文阅读实战', sections=[dict(heading='《雨停以后》',
        passage='作答指令：建议用时15分钟；每题后留4—6行书写。\n雨停了。\n小禾把伞留在了门口。',
        items=[dict(text='1. 谁留下了伞？（留5行作答）', answer='小禾'),
               dict(text='读一读，回答问题。\n伞放在哪里？\n为什么留在那里？（留6行作答）', answer='门口。\n方便取用。'),
               dict(text='结合全文，谈谈你的理解。', answer='示例'),
               dict(text='补全线索链：下雨→（甲）→（乙）', answer='雨停、留伞'),
               dict(text='文中写到了雨。（　　）', answer='对')])]))
    root = workshop.File(id='r', name=source.material.title, kind='exercise', source=source)
    answers = workshop.File(id='a', name='参考答案', parent='r', kind='answers')
    return workshop.Workspace(files=[root, answers])


class ReadingTests(unittest.TestCase):
    def test_notes(self):
        for note in ['（留5行作答）', '(留6行作答)', '每题后留4—6行书写。', '第1—3题各留4—6行，第4题留6—8行书写区。']:
            self.assertEqual(content_rules.clean(note), '')
        for text in ['保留两行诗。', '用一句话概括，不超过30字。', '每空1分。', '请写两行诗。']:
            self.assertEqual(content_rules.clean(text), text)

    def test_scope(self):
        section = sample().files[0].source.material.sections[0]
        section.passage = '①雨停了。\n②他来了。'
        cn.prepare(section, '记叙文阅读', True)
        self.assertEqual(list(cn.paragraphs(section)), [('prose', '①雨停了。'), ('prose', '②他来了。')])
        section.heading = '古诗阅读'
        cn.prepare(section, '', True)
        self.assertEqual([k for k, _ in cn.paragraphs(section)], ['passage'] * 2)
        cn.prepare(section, '英语阅读理解', False)
        self.assertFalse(section.reading)
        self.assertIsNone(cn.split_parts('选一选（　　）\nA. 他是谁？\nB. 她是谁？'))
        self.assertEqual(cn.split_parts('回答：（1）地点？（2）时间？')[1], ['（1）地点？', '（2）时间？'])

    def test_other_subject_and_guidance(self):
        for name, heading in [('英语阅读理解', '阅读理解'), ('语文阅读训练', '阅读方法指导')]:
            root = sample().files[0]
            root.name = root.source.material.title = name
            section = root.source.material.sections[0]
            section.heading = heading
            workshop.prepare_exercise(root.source.material, root)
            self.assertFalse(section.reading)
            self.assertNotIn('留5行', section.items[0].text)

    def test_passage_title_scope(self):
        section = sample().files[0].source.material.sections[0]
        section.reading = 'prose'
        for first, second, kind in [
            ('雨停以后', '雨停了。', 'passage-title'),
            ('《一把伞》', '雨停了。', 'passage-title'),
            ('一把伞', '①雨停了。', 'passage-title'),
            ('①雨停了', '②他来了。', 'prose'),
            ('雨停了。', '他来了。', 'prose'),
            ('阅读提示：留心天气变化', '①雨停了。', 'passage'),
            ('材料一', '①雨停了。', 'passage'),
        ]:
            with self.subTest(first=first):
                section.passage = first + '\n' + second
                self.assertEqual(list(cn.paragraphs(section)), [(kind, first), ('prose', second)])
        section.passage = '《春晓》\n春眠不觉晓'
        section.reading = 'other'
        self.assertEqual([k for k, _ in cn.paragraphs(section)], ['passage', 'passage'])

    def test_passage_title_rendering(self):
        space = sample()
        root = space.files[0]
        root.name = root.source.material.title = '说明文阅读训练'
        section = root.source.material.sections[0]
        section.heading = '事物说明文《伶仃洋上的超级工程》阅读训练'
        title = '伶仃洋上的超级工程——港珠澳大桥'
        section.passage = f'　　{title}　\n①珠江口的伶仃洋上，一条银灰色的长龙横卧碧波。'
        doc = Document(io.BytesIO(workshop.output(space, root, 'docx')))
        heading, name, body = doc.paragraphs[1:4]
        self.assertEqual(heading.text, section.heading)
        self.assertEqual(name.text, title)
        self.assertEqual(name.alignment, WD_ALIGN_PARAGRAPH.CENTER)
        self.assertFalse(name.paragraph_format.first_line_indent)
        self.assertTrue(name.paragraph_format.keep_with_next)
        self.assertEqual(body.paragraph_format.first_line_indent.pt, 22)
        with pymupdf.open(stream=workshop.output(space, root, 'pdf'), filetype='pdf') as pdf:
            page = pdf[0]
            # Chrome may give the dash a separate font with different vertical metrics.
            rect, *fragments = page.search_for(title)
            for fragment in fragments:
                self.assertAlmostEqual(fragment.x0, rect.x1, delta=1)
                rect |= fragment
            self.assertAlmostEqual((rect.x0 + rect.x1) / 2, page.rect.width / 2, delta=1)
            self.assertAlmostEqual(page.search_for('①珠江口')[0].x0, 16 * 72 / 25.4 + 22, delta=1)

    def test_docx_and_answers(self):
        space = sample()
        root, answers = space.files
        original = root.source.model_dump_json()
        doc = Document(io.BytesIO(workshop.output(space, root, 'docx')))
        text = '\n'.join(p.text for p in doc.paragraphs)
        self.assertNotIn('留5行', text)
        self.assertNotIn('参考答案', text)
        self.assertNotIn('①', text)
        self.assertIn('（甲）____________', text)
        self.assertIn('（2）为什么留在那里？', text)
        self.assertEqual([p.text for p in doc.paragraphs if p.paragraph_format.first_line_indent],
                         ['雨停了。', '小禾把伞留在了门口。'])
        self.assertEqual(doc._element.xml.count('<w:pBdr>'), 7)
        key = Document(io.BytesIO(workshop.output(space, answers, 'docx')))
        self.assertNotIn('<w:pBdr>', key._element.xml)
        self.assertIn('（2）方便取用。', '\n'.join(p.text for p in key.paragraphs))
        self.assertEqual(root.source.model_dump_json(), original)

    def test_pdf(self):
        space = sample()
        with pymupdf.open(stream=workshop.output(space, space.files[0], 'pdf'), filetype='pdf') as doc:
            page = doc[0]
            self.assertAlmostEqual(page.search_for('雨停了')[0].x0 - page.search_for('作答指令')[0].x0, 22, delta=1)
            self.assertNotIn('留5行', page.get_text())
            lines = [d for d in page.get_drawings() if d['rect'].width > 400 and d['rect'].height < 2]
            self.assertEqual(len(lines), 7)
