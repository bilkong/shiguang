import io
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import pymupdf
from docx import Document
from . import documents, handout, test_batches
from .models import Render, ParagraphEdit


def example():
    sections = []
    for heading, labels in [
        ('材料作文的四个要点', ['读懂材料', '提出问题', '组织论证', '推敲表达']),
        ('作文步骤', ['读材料', '定立意', '排段落', '查论证']),
        ('文学阅读', ['动作', '情节']),
        ('选择题方法', ['审题干', '找依据', '辨差异']),
    ]:
        sections.append(dict(heading=heading, items=[dict(text=f'【{s}】{s}的具体做法。') for s in labels]))
    return Render(mode='复习资料', color=True, teacher=False, output='pdf',
                  material=dict(title='语文专题讲义', sections=sections))


def chapter(heading, texts):
    return Render(mode='复习资料', color=True, teacher=False, output='pdf',
                  material=dict(title='记叙文审题与立意', sections=[
                      dict(heading=heading, items=[dict(text=t) for t in texts])]))


class HandoutTests(unittest.TestCase):
    def test_overview_keeps_explanations_in_place(self):
        labels = ['逐词拆题', '分清要求', '找准隐含任务', '落到亲历写什么']
        texts = ['【完整例题】请以《这次，轮到我了》为题。'] + [
            f'【{key}】' + '结合真实经历解释具体做法。'*6 for key in labels] + ['【审题清单】检查限制。']
        req = chapter('审题拆解与清单', texts)
        rows = list(documents.rows(req))
        self.assertEqual([t for k,t,_ in rows if k=='question'], texts)
        self.assertEqual([(n,t) for n,(k,t,_) in enumerate(rows) if k=='diagram'], [(2, ' → '.join(labels))])
        req.edits = {'1.q3': ParagraphEdit(deleted=True)}
        self.assertFalse(handout.plan(req))

    def test_mixed_chapter(self):
        for title, labels in [('阅读答题', ['审题','找依据','归纳要点']), ('古诗鉴赏', ['找意象','描画面','悟情感']),
                              ('文言词句', ['通读','解释实词','补省略']), ('方法讲解', ['第一步 圈题眼','第二步 辨限制','第三步 定立意'])]:
            req = chapter(title, ['导入。'] + [f'【{key}】示例。\n接着讲解。' for key in labels])
            self.assertEqual(handout.plan(req)[1][0].kind, 'overview', title)
        req = chapter('动作描写', ['导入。', '【修改前】我很紧张。', '【修改后】我把纸捏皱了。', '用动作表现心理。'])
        rows = list(documents.rows(req))
        self.assertEqual([k for k,_,_ in rows][1:], ['question','diagram','question'])
        self.assertIn('捏皱',rows[2][1])
        self.assertEqual(sum(p['kind']=='question' for p in documents.editable_paragraphs(req)),4)

    def test_overview_exclusions(self):
        for heading, texts in [('阅读方法', ['【找依据】甲','内容分隔','【分析】乙','【写答案】丙']),
                               ('作文方法', ['【定立意】甲','【辨要求】乙','【圈题眼】丙']),
                               ('原文阅读', ['【步骤】找依据→分析人物→归纳要点']),
                               ('写作', ['导语','【第一步 读题】甲','【第三步 选材】乙','【第四步 写作】丙']),
                               ('写作', ['【情节】走进教室→坐下→开始考试'])]:
            self.assertFalse(handout.plan(chapter(heading,texts)), heading)

    def test_inline_process_export(self):
        req = chapter('分析题意', ['先读题。', '【审题步骤】圈题眼→辨限制→定立意', '从亲身经历中选材。'])
        chart = handout.plan(req)[1][0]
        self.assertEqual((chart.at,chart.replace_count), (2,1))
        with pymupdf.open(stream=documents.pdf(req),filetype='pdf') as pdf:
            text = ''.join(''.join(p.get_text() for p in pdf).split())
            for part in ['先读题','审题步骤','圈题眼','辨限制','定立意','亲身经历']:
                self.assertEqual(text.count(part),1)
        doc = Document(io.BytesIO(documents.word(req)))
        self.assertEqual(len(doc.inline_shapes),1)
        self.assertIn('定立意',doc.inline_shapes[0]._inline.docPr.get('descr'))

    def test_diagrams_and_editor(self):
        req = example()
        charts = [f for k,_,f in documents.rows(req) if k == 'diagram']
        self.assertEqual([c.kind for c in charts], ['flow'])
        self.assertEqual(len([p for p in documents.editable_paragraphs(req) if p['kind']=='question']), 13)
        req.edits = {'1.q1': ParagraphEdit(text='保留修改'), '1.q2': ParagraphEdit(deleted=True)}
        lines = [t for k,t,_ in documents.rows(req) if k=='question']
        self.assertEqual(len(lines), 8)
        self.assertIn('保留修改', lines)
        req.materialKind = 'exercise'
        self.assertFalse(any(k=='diagram' for k,_,_ in documents.rows(req)))

    def test_keep_source_when_unsuitable(self):
        req = example()
        sec = req.material.sections[0]
        for changes in [dict(answer='答案'), dict(options=['甲','乙']), dict(text='【长文】'+'字'*61),
                        dict(text='普通段落'), dict(text='【公式】$x$'), dict(explanation='解析')]:
            s = sec.model_copy(deep=True)
            s.items[0] = s.items[0].model_copy(update=changes)
            self.assertFalse(handout.diagrams(req, 1, s, s.heading))
        for flags in [dict(mode='智能出卷'), dict(materialKind='answers'), dict(materialKind='exercise'),
                      dict(layouts={'1': req.readingLayout})]:
            self.assertFalse(handout.diagrams(req.model_copy(update=flags), 1, sec, sec.heading))
        sec.items[0].text = '【<标签>】<&>测试内容'
        xml = handout.svg(handout.diagrams(req,1,sec,sec.heading)[0], False)
        self.assertNotIn('#166e70', xml)
        self.assertIn('<&>测试', ''.join(ElementTree.fromstring(xml).itertext()))

    def test_select_by_relationship(self):
        for heading, labels, kind in [
            ('词语辨析', ['甲','乙'], None), ('辨析“竟然”和“果然”', ['竟然','果然'], 'compare'),
            ('因果分析', ['原因','结果'], 'cause'), ('因果关系的含义', ['定义','作用'], None),
            ('人物情感变化', ['起初','后来','最终'], 'timeline'), ('逐层递进', ['找动作','分析','理解'], 'ladder'),
            ('写作方法', ['比喻','拟人','排比'], None), ('作文步骤', ['人物','时间','地点'], None),
            ('写作步骤', ['审题','列提纲','写作'], 'steps'), ('古诗原文', ['第一步','第二步'], None),
            ('选择题方法', ['审题干','找依据','辨差异'], None), ('阅读', ['甲','乙','丙','丁'], None),
            ('作文自查', ['用词','结构'], None), ('例题解析', ['原因','结果'], None),
            ('修改对照', ['修改前','修改后'], 'compare'), ('作文步骤', ['审题','审题'], None),
        ]:
            with self.subTest(heading=heading):
                self.assertEqual(handout.choose([(k,'具体内容的说明') for k in labels], heading), kind)
        self.assertEqual(handout.choose([('结构','是否完整？'),('选材','是否恰当？')], '习作自查'), 'checklist')

    def test_document_budget_and_priority(self):
        req = example()
        sec = req.material.sections[1]
        req.material.sections = [sec] * 12
        self.assertEqual(list(handout.plan(req)), [1])
        req.material.sections = [sec.model_copy(deep=True) for _ in range(12)]
        for i, part in enumerate(req.material.sections):
            part.items[0].text += str(i)
        self.assertEqual(list(handout.plan(req)), [1,5,9])
        req.material.sections[0].passage = '保留原文'
        req.edits = {'2.heading': ParagraphEdit(deleted=True)}
        self.assertEqual(sorted(handout.plan(req)), [3,6,9])
        req = example()
        self.assertEqual(list(handout.plan(req)), [2])
        req.material.sections[1].heading = '普通讲解'
        self.assertEqual(list(handout.plan(req)), [1])
        req.material.sections[0].heading = '阅读方法'
        self.assertFalse(handout.plan(req))

    def test_long_flow_splits_without_resetting_numbers(self):
        req = example()
        sec = req.material.sections[1]
        sec.items = [sec.items[0].model_copy(update={'text':f'【查任务{i}】说明{i}' + '内容'*15}) for i in range(1,14)]
        charts = handout.diagrams(req,2,sec,sec.heading)
        self.assertEqual([len(c.entries) for c in charts], [5,4,4])
        self.assertEqual([c.start for c in charts], [0,5,9])
        self.assertTrue(all(c.kind=='route' for c in charts))
        self.assertEqual([v for c in charts for _,v in c.entries], [f'说明{i}' + '内容'*15 for i in range(1,14)])
        self.assertIn('>13</text>',handout.svg(charts[-1],True))
        compact = example().material.sections[1]
        compact.items += [v.model_copy(update={"text":v.text.replace("】", "二】")}) for v in compact.items]
        self.assertEqual(len(handout.diagrams(req,2,compact,compact.heading)),1)
        sec.items[7].answer = '保留整节'
        self.assertFalse(handout.diagrams(req,2,sec,sec.heading))

    def test_diagram_text_and_bounds(self):
        for kind, n, count in [('flow',4,36),('radial',4,36),('steps',3,48),('grid',6,60),
                               ('compare',2,60),('timeline',6,60),('ladder',6,60),('tree',6,60),
                               ('index',6,60),('checklist',6,60),('cause',6,60),('route',6,60)]:
            body = '字'*(count-1)+'。'
            chart = handout.Diagram(kind, [('细节与人物关系',body)]*n)
            for color in (True,False):
                with self.subTest(kind=kind, color=color):
                    root = ElementTree.fromstring(handout.svg(chart,color))
                    height = int(root.attrib['height'])
                    self.assertLess(height,900)
                    self.assertEqual(''.join(root.itertext()).count('字'), (count-1)*n)
                    for tag in root.findall('{*}text'):
                        self.assertLess(int(tag.attrib['y']), height-2)
                        x = int(tag.attrib['x'])
                        scale = .5 if tag.attrib['text-anchor']=='middle' else 1
                        self.assertLessEqual(x + scale * len(tag.text) * int(tag.attrib['font-size']),680)

    def test_exports(self):
        req = example()
        with pymupdf.open(stream=documents.pdf(req), filetype='pdf') as pdf:
            text = ''.join(p.get_text() for p in pdf)
            self.assertEqual(''.join(text.split()).count('具体做法'), 13)
            self.assertTrue(all('拾光教研' in p.get_text() for p in pdf))
        doc = Document(io.BytesIO(documents.word(req)))
        self.assertEqual(len(doc.inline_shapes), 1)
        self.assertIn('查论证', doc.inline_shapes[-1]._inline.docPr.get('descr'))

    def test_workshop_roundtrip(self):
        test_batches.BatchTests.setUp(self)
        source = dict(example().model_dump(), handout=False, reviewLayout='table')
        state = self.c.get(self.url).json()
        state['files'].append(dict(id='h',name='讲义',source=source,approved=True))
        state = self.c.post(self.url,json=state).raise_for_status().json()
        path = self.url+'/layout/h'
        body = dict(version=state['version'],layout=dict(mode='text',handout=False))
        with patch('backend.main.cached_pdf',return_value=b'pdf') as render:
            self.c.post(path+'/preview',json=body).raise_for_status()
            req = Render.model_validate_json(render.call_args.args[0])
            self.assertTrue(req.handout)
            self.assertTrue(handout.plan(req))
            self.assertFalse(req.material.sections[0].columns)
            self.assertEqual(self.c.get(self.url).json(),state)
            saved = self.c.post(path+'/save',json=body).raise_for_status().json()
            self.assertFalse(saved['files'][-1]['approved'])
            self.assertEqual(state['files'][-1]['source'],saved['files'][-1]['source'])
            self.c.get(self.url+'/file/h/pdf').raise_for_status()
            self.assertTrue(Render.model_validate_json(render.call_args.args[0]).handout)
