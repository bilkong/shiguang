import asyncio
import json
from unittest.mock import patch
from . import test_batches as fixtures, service
import unittest


class ParallelTests(unittest.TestCase):
    setUp = fixtures.BatchTests.setUp

    def set_files(self, count):
        space = self.c.get(self.url).json()
        space['files'] += [dict(id=f'd{i}', name=f'资料{i}') for i in range(count)]
        self.space = self.c.post(self.url, json=space).raise_for_status().json()

    def batch(self, *ids):
        return self.c.post('/api/workshop/batch', json=dict(key=1, version=self.space['version'],
                          file=ids[0], additional=ids[1:]))

    def test_parallel_partial_and_failure(self):
        self.set_files(2)
        started = []
        async def model(cfg, messages):
            name = json.loads(messages[1]['content'])['本次文件']
            started.append(name)
            if name == '资料1':
                return 'invalid'
            if name == '资料0':
                await asyncio.sleep(.01)
                return fixtures.reply(1)
            await asyncio.sleep(.04)
            self.assertEqual(len(started), 3)
            self.assertEqual(self.c.get(self.url).json()['version'], self.space['version'] + 2)
            return fixtures.reply(11, 12)
        with patch.object(service, 'invoke', model):
            saved = self.batch('a','d0','d1').raise_for_status().json()['space']
        self.assertEqual(saved, self.c.get(self.url).json())
        self.assertEqual(saved['version'], self.space['version'] + 3)
        a,b,c,d = saved['files']
        self.assertEqual(len(a['partial']), 2)
        self.assertIsNone(b['source'])
        self.assertEqual(c['source']['material']['title'], '资料0')
        self.assertTrue(d['error'])
        self.assertEqual(self.batch('a','d0').status_code,409)
        self.space = saved
        with patch.object(service, 'invoke', return_value=fixtures.reply(13)):
            done = self.batch('a','d1').raise_for_status().json()['space']['files']
        self.assertEqual(len(done[0]['source']['material']['sections']), 3)
        self.assertFalse(done[3]['error'])
        self.assertEqual(done[2], c)

    def test_validate_before_call(self):
        self.set_files(4)
        with patch.object(service,'invoke') as model:
            for ids in [('a','a'),('a','b'),('a','missing'),('a','d0','d1','d2','d3')]:
                self.assertIn(self.batch(*ids).status_code, [404,422])
            model.assert_not_called()
