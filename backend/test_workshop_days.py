import json
import unittest
from unittest.mock import patch

from . import service, test_batches, workshop_days as days, workshop_json


def item(number):
    return dict(text=f'题{number}', answer=f'答案{number}', explanation=f'解析{number}')


def reply(*numbers, day=11, passage='材料'):
    return json.dumps(dict(sections=[dict(heading=f'第{day}天', passage=passage,
                                          items=[item(n) for n in numbers])]), ensure_ascii=False)


class DailyTests(unittest.TestCase):
    setUp = test_batches.BatchTests.setUp
    step = test_batches.BatchTests.step

    def configure(self):
        space = self.c.get(self.url).json()
        space['files'][0]['instruction'] = '每天3题，写解析。日程与篇目：第11天甲；第12天乙；第13天丙。'
        self.c.post(self.url, json=space).raise_for_status()

    def test_trim_and_plan(self):
        text = ('需长稿，请分章，2个互补主题：第1章 甲（第11—19天）、第2章 乙（第20天）。'
                '每日结构：档案卡三栏＋3道小测共8分。日程与篇目：第11天甲；第19天丙；第20天松毛虫。'
                '梳理表两张：第11天甲表、第20天乙表，各4格。第15、20天写对照，保留解析。')
        result = days.scope(text,(20,20))
        for word in ('第2章 乙','第20天松毛虫','第20天乙表','各4格','第15、20天写对照','保留解析'):
            self.assertIn(word,result)
        for word in ('第11天甲','第19天丙','第1章'):
            self.assertNotIn(word,result)
        self.assertEqual(days.item_plan(text,20,None)[0],5)
        self.assertEqual(days.item_plan(text,19,None)[0],4)
        for unclear in ['日程：第11天甲；每次核对。','日程：第11天甲；第12天乙，每天写心得。']:
            self.assertEqual(days.scope(unclear,(11,11)),unclear)

    def test_only_structural_suffixes(self):
        raw = reply(1,2,3)
        for n in range(1,5):
            self.assertTrue(workshop_json.daily_prefix(raw[:-n],3)[1])
        self.assertFalse(workshop_json.daily_prefix(raw[:-5],3)[1])
        for bad in [raw[:-4]+',',raw[:-4]+'多余内容',raw[:-4].replace('"答案1"','""'),
                    raw[:-4].replace('"题1"','"题1","text":"题2"'),raw[:-4].replace('"解析1"','""')]:
            self.assertIsNone(workshop_json.daily_prefix(bad,3))
        self.assertIsNone(workshop_json.daily_prefix(raw[:-4],None))

    def test_structural_repair_without_extra_request(self):
        self.configure()
        with patch.object(service,'invoke',return_value=reply(1,2,3)[:-4]) as model:
            result = self.step(1)
            self.assertFalse(result['error'])
            self.assertEqual(model.await_count,1)
            self.assertNotIn('第12天乙',model.call_args.args[1][1]['content'])
            self.assertEqual(len(result['space']['files'][0]['partial'][0]['items']),3)

    def test_partial_retry_is_bounded(self):
        self.configure()
        cut = reply(1,2,3).split('解析3')[0] + '私有内容'
        with patch.object(service,'invoke',side_effect=[cut,reply(2,passage=''),reply(3,passage='')]) as model:
            result = self.step(1)
            self.assertIn('前2项',result['error'])
            self.assertNotIn('私有内容',str(result))
            self.assertEqual(model.await_count,1)
            self.assertIn('重复',self.step()['error'])
            result = self.step()
            self.assertFalse(result['error'])
            f = result['space']['files'][0]
            self.assertIsNone(f['pendingDay'])
            self.assertEqual([v['text'] for v in f['partial'][0]['items']],['题1','题2','题3'])
            self.assertEqual(f['partial'][0]['passage'],'材料')
            sent = json.loads(model.call_args.args[1][1]['content'])
            self.assertEqual(sent['本批日期'],[11])
            self.assertEqual(sent['已完成']['题面'],['题1','题2'])
            self.assertNotIn('答案1',str(sent))

    def test_bad_day_or_missing_explanation(self):
        self.configure()
        for raw in [reply(1,2,3,day=12)[:-4],reply(1,2,3).replace('解析1','')]:
            with patch.object(service,'invoke',return_value=raw):
                result = self.step(1)
                self.assertTrue(result['error'])
                self.assertFalse(result['space']['files'][0]['partial'])
