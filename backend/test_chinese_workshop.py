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
            f = plan["files"][0]
            f.source = await ws.write(context, f)
            prompt = ask.call_args.args[0]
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
