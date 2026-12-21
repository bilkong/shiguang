import json
import unittest
from unittest.mock import patch

from . import service, test_batches, workshop_json


class DecodeTests(unittest.TestCase):
    def test_valid_text_is_unchanged(self):
        content = {"text": '请比较“材料一”，“材料二”：\n"导语"，逗号,}、,] 和公式 $\\frac{1}{2}$'}
        self.assertEqual(workshop_json.decode(json.dumps(content, ensure_ascii=False)), content)

    def test_punctuation_and_escapes(self):
        raw = r'{"items"：[{"text":"概括"材料三"的趋势"，"answer":"增加\约一倍",}{"text":"指出"导语"" "answer":"开头"},],}'
        self.assertEqual(workshop_json.decode(raw), {"items": [
            {"text": '概括"材料三"的趋势', "answer": r"增加\约一倍"},
            {"text": '指出"导语"', "answer": "开头"}]})
        self.assertEqual(workshop_json.decode('{"text":"段落一\r\n段落二\t示例"}')["text"], "段落一\r\n段落二\t示例")

    def test_no_silent_data_loss(self):
        for raw in ('{"text":"截断', '{"items":[{"text":"内容"}', '{"text":"甲","text":"乙"}',
                    '{"text":"题目","answer":}', '{"text":"一"}{"text":"二"}',
                    '{"text":"段落' + '\n' * 80 + '"}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                workshop_json.decode(raw)


class ResumeTests(unittest.TestCase):
    setUp = test_batches.BatchTests.setUp

    def test_partial_is_retained_and_only_last_chapter_is_retried(self):
        original = "引言" * 60 + "材料三：产值上升"
        space = self.c.get(self.url).json()
        space["files"][0].update(name="新闻类文本阅读训练", instruction="分章制作")
        space = self.c.post(self.url, json=space).raise_for_status().json()
        space["files"][0].update(chapters=[
            dict(title="第1～3题", focus="三则材料"), dict(title="第4～6题", focus="承接第一章三则材料")],
            partial=[dict(heading="第1～3题", passage=original, items=[
                dict(text="原题", answer="旧答案不作为材料发送")])])
        saved = self.c.post(self.url, json=space).raise_for_status().json()
        replies = ['{"items":[{"text":"私有内容","answer":"截断',
                   '{"items":[{"text":"第4题","answer":null,}]}',
                   '{"items":[{"text":"概括"材料三"的趋势","answer":"上升","explanation":"数据\\n变化",},]}']
        with patch.object(service, "invoke", side_effect=replies) as model:
            for attempt in range(3):
                result = self.c.post("/api/workshop/batch", json={
                    "key": 1, "version": saved["version"], "file": "a"}).raise_for_status().json()
                saved = result["space"]
                f = saved["files"][0]
                context = json.loads(model.call_args.args[1][1]["content"])
                self.assertEqual(context["前章材料"][0]["原文"], original)
                self.assertNotIn("旧答案", str(context))
                if attempt < 2:
                    self.assertIn("JSON" if not attempt else "练习缺少答案", f["error"])
                    self.assertNotIn("私有内容", f["error"])
                    self.assertEqual(f["partial"][0]["passage"], original)
                    self.assertFalse(f["source"])
            self.assertEqual(model.await_count, 3)
            sections = f["source"]["material"]["sections"]
            self.assertEqual(sections[0]["passage"], original)
            self.assertEqual(sections[1]["items"][0]["text"], '概括"材料三"的趋势')
            self.assertFalse(f["error"])
