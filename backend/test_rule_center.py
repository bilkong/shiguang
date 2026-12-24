import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from . import rule_center as rc, service, workshop, documents
from .main import app
from .models import Render, Material


class RuleTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(service, 'DB', Path(tmp) / 'settings.db'))
        self.client = TestClient(app)
        self.initial = self.client.get('/api/rules').raise_for_status().json()
        self.lib = self.initial['library']

    def save(self, rev=0):
        return self.client.post('/api/rules', json=dict(library=self.lib, revision=rev, note='测试'))

    def test_versions(self):
        self.lib['rules'][0]['enabled'] = False
        self.lib['layout']['indent'] = 3
        self.assertEqual(self.save().json()['revision'], 1)
        self.assertEqual(self.save().status_code, 409)
        self.assertEqual(self.client.get('/api/rules/version/1').json(), self.lib)
        self.assertEqual(self.client.get('/api/rules/version/0').json(), self.initial['defaults'])
        self.lib = self.initial['defaults']
        self.assertEqual(self.save(1).json()['revision'], 2)
        self.assertEqual(rc.current()[1].layout.indent, 2)
        self.lib['rules'].append(self.lib['rules'][0])
        self.assertEqual(self.save(2).status_code, 422)
        self.assertEqual(rc.current()[0], 2)

    def test_workshop(self):
        self.lib['rules'].append(dict(id='custom_one',name='选材',text='使用校园故事',subject='语文',
                                      scene='专项练习',grade='八年级',topic='阅读理解'))
        self.lib['rules'][0]['enabled'] = False
        self.save().raise_for_status()
        context = {'商品':'八年级语文', '策划要求':{}}
        f = workshop.File(id='r', kind='exercise', name='阅读理解')
        scope = rc.workshop_scope(context, f, True)
        expected = self.client.get('/api/rules/preview', params=scope).json()
        self.assertIn('custom_one', expected['ids'])
        for field, other in [('subject','英语'), ('scene','智能出卷'), ('grade','七年级'), ('topic','写作')]:
            self.assertNotIn('使用校园故事', rc.resolve(**{**scope, field:other})[1])
        material = Material(title='题', sections=[dict(heading='阅读理解',passage='雨停了。',
            items=[dict(text='天气怎样？', answer='雨停了。',explanation='见原文')])])
        with patch.object(workshop, 'ask', AsyncMock(return_value=material)) as ask:
            import asyncio
            result = asyncio.run(workshop.write(context, f))
            self.assertIn('使用校园故事', ask.call_args.args[0])
            self.assertIn('passage 首行单列完整篇名', ask.call_args.args[0])
            self.assertNotIn(self.lib['rules'][0]['text'], ask.call_args.args[0])
            self.assertEqual(result.material.sections[0].ruleUse.model_dump(), expected)

    def test_cache_layout(self):
        req = dict(mode='智能出卷', output='pdf', teacher=False, color=True, material=dict(title='试题',
            sections=[dict(heading='阅读理解',reading='prose',passage='第一段。',items=[dict(text='概括文章。')])]))
        with patch('backend.main.cached_pdf', return_value=b'pdf') as cache:
            self.client.post('/api/render',json=req).raise_for_status()
            first = cache.call_args.args[0]
            self.lib['layout'].update(indent=4, analysis=3, numbering='circle')
            self.save().raise_for_status()
            self.client.post('/api/render',json=req).raise_for_status()
            second = cache.call_args.args[0]
            self.assertNotEqual(first,second)
            obj=Render.model_validate_json(second)
            self.assertEqual(obj.readingLayout.indent,4)
            self.assertEqual(list(documents.rows(obj))[-1][0], 'reading3')
            obj.readingLayout.lines=False
            self.assertEqual(list(documents.rows(obj))[-1][0], 'reading0')

    def test_exam_generation(self):
        self.lib['rules'][0]['text']='使用浅显的语言。'
        self.save().raise_for_status()
        data = dict(mode='智能出卷',subject='数学',grade='五年级',kind='单元测试',volume='上册',
                    edition='人教版',scope='加法',score=5,difficulty='容易',extra='',online=False)
        raw=json.dumps(dict(title='计算',sections=[dict(heading='口算',items=[dict(text='1+1',score=5,answer='2',explanation='相加')])]))
        with patch.object(service, 'config',return_value={'url':'test','model':'test'}), patch.object(service,'invoke',AsyncMock(return_value=raw)) as model:
            result=self.client.post('/api/generate',json=data).raise_for_status().json()
            prompt=model.call_args.args[1][0]['content']
            self.assertIn('使用浅显的语言。',prompt)
            self.assertNotIn('语文阅读：',prompt)
            self.assertEqual(result['material']['sections'][0]['ruleUse']['revision'],1)

    def test_focus_keeps_user_edits_and_grade_subject(self):
        context = {'商品':'昆虫记', '策划要求':{'extra':'八年级语文'}}
        file = workshop.File(id='last',name='第21—30天',instruction='科学方法与文学语言，阅读理解')
        scope = rc.workshop_scope(context,file,True)
        self.assertEqual(scope['subject'],'语文')
        self.assertNotIn('write_2',rc.resolve(**scope)[0].ids)
        next(r for r in self.lib['rules'] if r['id']=='write_2')['text']='保留老师修改的规则。'
        self.save().raise_for_status()
        use, prompt = rc.resolve(**scope)
        self.assertIn('write_2',use.ids)
        self.assertIn('保留老师修改的规则。',prompt)
        self.assertIn('polygon',service.subject_format('数学',''))
        self.assertNotIn('polygon',service.subject_format('语文','记叙文'))

    def test_method_matching_and_preview(self):
        fields = dict(subject='语文', grade='八年级', scene='专项练习', hints='昆虫记整本书阅读，含选择题')
        with patch.object(service, 'invoke') as model:
            result = self.client.post('/api/rules/preview', json=fields).raise_for_status().json()
            model.assert_not_called()
        usage, prompt = rc.resolve(**fields, topic='阅读理解')
        self.assertEqual(result['usage'], usage.model_dump())
        self.assertEqual(result['prompt'], prompt)
        self.assertEqual(result['characters'], len(prompt))
        self.assertTrue({'method_options','method_book','method_reading'} <= set(usage.ids))
        self.assertNotIn('method_writing', usage.ids)
        self.assertNotIn('method_sequence', usage.ids)
        self.assertNotIn('method_options', rc.resolve(**dict(fields, hints='选择题，取消选择题'))[0].ids)
        self.assertNotIn('method_book', rc.resolve(**dict(fields, subject='英语'))[0].ids)
        self.assertNotIn('method_book', rc.resolve(**fields, stage='资料修改')[0].ids)
        self.assertIn('method_sequence', rc.resolve(scene='商品策划', hints='30天阅读')[0].ids)
        self.assertNotIn('method_sequence', rc.resolve(scene='商品策划', hints='阅读')[0].ids)
        self.assertEqual(self.client.post('/api/rules/preview',json=dict(fields,stage='商品策划')).status_code,422)

    def test_method_priority_dedup_conflicts_and_notes(self):
        self.lib['rules'].extend([
            dict(id='custom_low', name='弱', text='必须标注出处', level='建议'),
            dict(id='custom_method', kind='method', name='教师指导', description='绝不外发的备注',
                 text='必须标注出处', stage='原稿制作', grade='八年级'),
            dict(id='custom_high', name='强', text='必须标注出处'),
            dict(id='custom_opposite', name='冲突', text='禁止标注出处', level='建议'),
            dict(id='custom_copy', name='副本', text=self.lib['rules'][0]['text'])])
        self.save().raise_for_status()
        result = rc.evaluate('语文','八年级','专项练习','阅读理解')
        self.assertEqual(result['duplicates'], 3)
        self.assertEqual(result['prompt'].count('必须标注出处'),1)
        self.assertEqual(result['prompt'].count(self.lib['rules'][0]['text']),1)
        self.assertNotIn('绝不外发的备注',result['prompt'])
        self.assertIn('custom_high',result['usage'].ids)
        self.assertNotIn('custom_method',result['usage'].ids)
        self.assertTrue(result['warnings'])
        self.assertLess(result['prompt'].index('【教研方法】'),result['prompt'].index('【建议】'))

    def test_legacy_library_and_method_versions(self):
        legacy = [{k:v for k,v in r.items() if k not in ('kind','stage','condition','level','description')}
                  for r in self.lib['rules'] if r['kind']=='rule']
        legacy[0].update(text='旧规范',enabled=False)
        self.lib['rules'] = legacy
        saved = self.save().raise_for_status().json()['library']
        self.assertEqual(len([r for r in saved['rules'] if r['kind']=='method']),10)
        self.assertFalse(saved['rules'][0]['enabled'])
        self.assertEqual(saved['rules'][0]['text'],'旧规范')
        self.lib = saved
        method = next(r for r in saved['rules'] if r['id']=='method_reading')
        method.update(text='修改后的方法',description='内部说明')
        self.save(1).raise_for_status()
        use, prompt = rc.resolve('语文','八年级','专项练习','阅读理解')
        self.assertEqual(use.revision,2)
        self.assertIn('修改后的方法',prompt)
        self.assertNotIn('内部说明',prompt)
        self.assertNotIn('修改后的方法',self.client.get('/api/rules/version/1').text)
        method['enabled']=False
        self.save(2).raise_for_status()
        self.assertNotIn('修改后的方法',rc.resolve('语文','八年级','专项练习','阅读理解')[1])

    def test_handout_preview_and_saved_overrides(self):
        import asyncio
        context = {'商品':'初中语文作文', '策划要求':{}}
        f = workshop.File(id='draft', kind='document', name='作文讲评')
        scope = rc.workshop_scope(context, f)
        self.lib['rules'] = [r for r in self.lib['rules'] if not r['id'].startswith('cn_handout_')]
        self.lib['rules'][0].update(enabled=False, text='之前保存的规范')
        self.lib = self.save().raise_for_status().json()['library']
        self.assertFalse(self.lib['rules'][0]['enabled'])
        self.assertEqual(self.lib['rules'][0]['text'], '之前保存的规范')
        rules = {r['id']:r for r in self.lib['rules'] if r['id'].startswith('cn_handout_')}
        self.assertEqual(len(rules), 5)
        rules['cn_handout_items']['enabled'] = False
        rules['cn_handout_writing']['text'] = '结合两次修改说明语气差别。'
        self.save(1).raise_for_status()
        preview = self.client.post('/api/rules/preview', json=scope).raise_for_status().json()
        material = Material(title=f.name, sections=[dict(heading='语气',items=[dict(text='试读两句话。')])])
        with patch.object(workshop, 'ask', AsyncMock(return_value=material)) as ask:
            result = asyncio.run(workshop.write(context, f))
            prompt = ask.call_args.args[0]
        self.assertIn(preview['prompt'], prompt)
        self.assertEqual(result.material.sections[0].ruleUse.model_dump(), preview['usage'])
        self.assertEqual(prompt.count('结合两次修改说明语气差别。'), 1)
        self.assertNotIn('【修改前】', prompt)
        self.assertNotIn('【短标签】', prompt)

    def test_handout_matching(self):
        def matches(scene='教学讲义', topic='阅读理解', hints='', subject='语文', stage=''):
            ids = rc.resolve(subject, '', scene, topic, hints, stage)[0].ids
            return {i.removeprefix('cn_handout_') for i in ids if i.startswith('cn_handout_')}
        self.assertEqual(matches('商品策划'), {'plan'})
        self.assertEqual(matches('商品策划', hints='每日阅读'), set())
        self.assertEqual(matches('商品策划', hints='每日阅读，取消每日训练'), {'plan'})
        self.assertEqual(matches(), {'items','reading'})
        self.assertEqual(matches(topic='古诗文'), {'items','classics'})
        self.assertEqual(matches(topic='写作'), {'items','writing'})
        for fields in [dict(scene='专项练习'), dict(subject='英语'), dict(hints='只用自然段'),
                       dict(stage='资料修改'), dict(topic='基础知识')]:
            self.assertFalse(matches(**fields))
