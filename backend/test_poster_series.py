import json
import unittest
from unittest.mock import patch
from . import service, test_batches
from .workshop import Poster


class PosterTests(unittest.TestCase):
    def setUp(self):
        test_batches.BatchTests.setUp(self)
        state = self.c.get(self.url).json()
        state['files'][0]['source'] = dict(mode='复习资料',output='pdf',teacher=False,color=True,
            material=dict(title='阅读',sections=[dict(heading='方法',items=[dict(text='问题',answer='参考')])]))
        state['files'].append(dict(id='c',name='补充',imported='docx',content='YQ=='))
        self.state=self.c.post(self.url,json=state).raise_for_status().json()

    def generate(self, posters, style=None):
        with patch.object(service,'invoke',return_value=json.dumps(dict(posters=posters))):
            return self.c.post('/api/workshop/task',json=dict(key=1,action='images',
                version=self.state['version'],posterStyle=style)).raise_for_status().json()['posters']

    def test_fixed_directory_and_sources(self):
        sample=dict(title='精读',takes=[dict(file=x,page=4) for x in ('a','b','c','unknown')])
        result=self.generate([dict(title='主图',theme='green',style='ink'),dict(title='资料目录'),sample,sample], 'journal')
        self.assertEqual(len(result),3)
        self.assertEqual([x['catalog'] for x in result],[False,True,False])
        self.assertEqual(result[2]['takes'],[dict(file='a',page=1)])
        self.assertTrue(all(x['style']=='journal' and x['theme']=='green' for x in result))
        self.assertEqual(self.c.get(self.url).json(),self.state)
        self.state['posters']=result
        self.assertEqual(self.c.post(self.url,json=self.state).raise_for_status().json()['posters'],result)

    def test_legacy_and_cover_only(self):
        self.assertEqual(Poster(title='旧封面').style,'classic')
        result=self.generate([dict(title='诗词',style='ink')])
        self.assertEqual(len(result),2)
        self.assertEqual(result[1]['style'],'ink')
