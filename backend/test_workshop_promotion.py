import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from . import workshop as w


class PromotionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.space = w.Workspace(
            brief=dict(extra='保留课堂活动\n小红书展示角度 · 对比（仅供推广参考，不写入交付资料）', minFiles=2),
            files=[dict(id='original', name='练习', instruction='很长的制作要求', source=dict(
                mode='复习资料', output='pdf', color=True, teacher=False,
                material=dict(title='练习', sections=[dict(heading='实际章节', items=[dict(text='题目', answer='答案')])]))),
                dict(id='key', name='答案', parent='original', kind='answers'),
                dict(id='word', name='附件', imported='docx', content='YQ=='),
                dict(id='scan', name='扫描件', imported='pdf', content='YQ=='),
                dict(id='mono', name='黑白版', parent='original', kind='mono')],
            posters=[dict(title='旧图', style='ink', takes=[dict(file='original')])])
        self.enterContext(patch.object(w, 'database'))
        self.enterContext(patch.object(w, 'load', return_value=self.space))
        self.enterContext(patch.object(w, 'get', return_value={'title':'专题'}))
        self.enterContext(patch.object(w.service, 'config', return_value={}))
        self.invoke = self.enterContext(patch.object(w.service, 'invoke'))

    async def test_copy_uses_real_catalog_once(self):
        self.invoke.return_value = '{}'
        await w.task(w.Task(key=1, version=0, action='copy'), None)
        text = self.invoke.call_args.args[1][1]['content']
        self.assertEqual(text.count('实际章节'), 1)
        for token in ('original', '内页编号', '制作要求', 'YQ==', 'minFiles'):
            self.assertNotIn(token, text)
        self.assertIn('小红书展示角度', text)
        files = json.loads(text)['真实内容']
        self.assertEqual(files[1]['原稿'], '练习')
        self.assertEqual(files[2]['格式'], 'docx')
        context = w.writing_context(self.space, '专题', self.space.files[0])
        self.assertEqual(context['策划要求']['extra'], '保留课堂活动')

    async def test_style_and_file_references(self):
        self.invoke.return_value = json.dumps({'posters':[dict(title='封面', style='classic'),
            dict(title='对照', takes=[dict(file=i) for i in ['#1','#4','#2','#3']]),
            dict(title='重复', takes=[dict(file='scan'),dict(file='original')]),
            dict(title='无效', takes=[dict(file='key'),dict(file='word'),dict(file='#99')]),
            dict(title='复印', takes=[dict(file='#5')])]})
        for style in ('folio', None):
            result = await w.task(w.Task(key=1, version=0, action='images', posterStyle=style), None)
            prompt, data = [m['content'] for m in self.invoke.call_args.args[1]]
            self.assertEqual('上次系列' in data, style is None)
            self.assertEqual('奶油拼贴' in prompt, style is None)
            self.assertTrue(all(p.style == (style or 'classic') for p in result.posters))
            self.assertTrue(result.posters[1].catalog)
            self.assertEqual([[t.file for t in p.takes] for p in result.posters],
                             [[], [], ['original','scan'], ['mono']])
            w.Workspace(files=self.space.files, posters=result.posters)

    async def test_missing_answers_still_block_promotion(self):
        self.space.files[0].source.material.sections[0].items[0].answer = ''
        with self.assertRaises(HTTPException):
            await w.task(w.Task(key=1, version=0, action='copy'), None)
        self.invoke.assert_not_called()
