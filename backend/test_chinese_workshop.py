import unittest
from unittest.mock import patch

from . import chinese_workshop as cn, workshop as ws
from .models import Material


class ChineseWorkshopTests(unittest.IsolatedAsyncioTestCase):
    def test_subject(self):
        for title, name, expected in [
            ("八年级语文", "阅读训练", True), ("现代文阅读分层精练", "", True),
            ("考场作文", "", True), ("古诗词鉴赏", "", True),
            ("英语阅读理解", "阅读理解", False), ("数学", "应用题", False),
            ("亲子游戏", "找不同", False), ("综合复习", "文言文", True),
        ]:
            self.assertEqual(cn.is_chinese({"商品": title}, name), expected, title)

    async def test_plan_and_write(self):
        context = {"商品": "八年级语文", "策划要求": {}}
        original = ws.Plan(audience="初二", goal="人物分析", files=[
            ws.Proposal(name="现代文阅读", kind="exercise", instruction="通过细节分析人物")])
        material = Material(title="阅读", sections=[dict(heading="雨天", passage="①他把伞推向妹妹。",
            items=[dict(text="他是怎样的人？", answer="体贴。", explanation="第①段推伞的动作表现关心。")])])
        with patch.object(ws, "ask", side_effect=[original, material, material]) as ask:
            plan = await ws.plan(context)
            self.assertIn(cn.PLAN, ask.call_args.args[0])
            self.assertIn(cn.HANDOUT_PLAN, ask.call_args.args[0])
            f = plan["files"][0]
            f.source = await ws.write(context, f)
            prompt = ask.call_args.args[0]
            self.assertNotIn(cn.HANDOUT_ITEMS, prompt)
            for expected in ('引文逐字核对', '解析含依据与推理', '评分点', 'passage'):
                self.assertIn(expected, prompt)
            for irrelevant in ('作文预留', '古诗文保留', '图卡', 'polygon'):
                self.assertNotIn(irrelevant, prompt)
            self.assertIn("推向妹妹", f.source.material.sections[0].passage)
            answers = ws.File(id="a", name="答案", kind="answers", parent=f.id)
            result = ws.source_for(ws.Workspace(files=[f, answers]), answers)
            self.assertIn("推伞", result.material.sections[0].items[0].explanation)
            await ws.write(context, ws.File(id="b", name="作文讲评", kind="document"))
            self.assertNotIn('解析含依据与推理', ask.call_args.args[0])
            self.assertIn('允许不同立意', ask.call_args.args[0])

    async def test_handout_plan_to_render(self):
        from . import handout
        context = {'商品': '七年级语文', '策划要求': {'goal': '古诗鉴赏'}}
        instruction = '结合《静夜思》讲清由月色到思乡的推断过程'
        proposal = ws.Plan(audience='初一', goal='借景抒情', files=[
            ws.Proposal(name='意象讲义', kind='document', instruction=instruction)])
        material = Material(title='意象', sections=[
            dict(heading='原诗', items=[dict(text='床前明月光，疑是地上霜。\n举头望明月，低头思故乡。')]),
            dict(heading='鉴赏步骤', items=[dict(text='【找意象】找出明月。'),
                dict(text='【圈动作】圈出举头和低头。'), dict(text='【联系结句】结合思故乡理解情感。')]),
            dict(heading='举头与低头', items=[dict(text='诗人抬头望月，低头时思绪已回到故乡。')])])
        with patch.object(ws, 'ask', side_effect=[proposal, material]) as ask:
            f = (await ws.plan(context))['files'][0]
            self.assertIn(cn.HANDOUT_PLAN, ask.call_args.args[0])
            result = await ws.write(context, f)
            self.assertEqual(ask.call_count, 2)
            self.assertEqual(ask.call_args.args[1]['要求'], instruction)
            self.assertIn(cn.HANDOUT_EXAMPLES['古诗文'], ask.call_args.args[0])
            self.assertTrue(result.handout)
            charts = handout.plan(result)
            self.assertEqual(list(charts), [2])
            self.assertEqual(charts[2][0].kind, 'steps')

    async def test_chapter_outline_and_writing(self):
        f = ws.File(id='a', name='作文讲评', kind='document', lengthMode='chapters')
        space = ws.Workspace(files=[f])
        outline = ws.chapter_rules.Outline(chapters=[dict(title='动作修改对照', focus='用动作表现紧张'),
                                                     dict(title='修改理由', focus='细节与心理')])
        material = Material(title=f.name, sections=[dict(heading='对照', items=[
            dict(text='【修改前】我很紧张。'), dict(text='【修改后】我把准考证捏出了折痕。')])])
        with patch.object(ws, 'ask', side_effect=[outline, material]) as ask:
            await ws.make_one(1, space, '语文作文', f, None, persist=lambda *args: None)
            self.assertIn(cn.HANDOUT_OUTLINE, ask.call_args_list[0].args[0])
            prompt, request = ask.call_args.args[:2]
            self.assertIn(cn.HANDOUT_EXAMPLES['写作'], prompt)
            self.assertNotIn('【要点】讲解', prompt)
            self.assertEqual(request['本章']['focus'], '用动作表现紧张')
            self.assertEqual(f.partial[0].heading, '动作修改对照')

    def test_handout_scope(self):
        for title, extra in [('英语阅读理解', ''), ('语文作文', '只用自然段'), ('语文拼音', '')]:
            scope = ws.rule_center.workshop_scope({'商品': title, '策划要求': {'extra': extra}})
            self.assertFalse(cn.handout_applies(scope))
