import io
import json
import unittest
from unittest.mock import patch
import pymupdf
from docx import Document
from fastapi import HTTPException
from . import test_batches, service, workshop as w, workshop_chapters as rules
from .models import Section


class CourseTests(unittest.TestCase):
    def setUp(self):
        test_batches.BatchTests.setUp(self)
        self.body=dict(title='暑期语文',subject='语文',grade='七升八',minutes=90,
                       lessons=[dict(topic=f'课题{i}',focus='读写训练') for i in range(7)])
        self.model=self.enterContext(patch.object(service,'invoke'))

    def test_independent(self):
        before=self.c.get('/api/delivery').json()
        key=self.c.post('/api/courses',json=self.body).raise_for_status().json()['id']
        self.assertEqual(self.c.get(f'/api/courses/{key}').json()['product'],None)
        self.assertEqual(self.c.get('/api/courses').json()[0]['id'],key)
        doc=self.c.post('/api/courses/export/docx',json=self.body).raise_for_status()
        self.assertIn('课题6',Document(io.BytesIO(doc.content)).paragraphs[-2].text)
        out=self.c.post('/api/courses/export/pdf',json=self.body).raise_for_status()
        with pymupdf.open(stream=out.content,filetype='pdf') as pdf:
            self.assertEqual(len(pdf),1)
            self.assertIn('课题',pdf[0].get_text())
        self.assertEqual(before,self.c.get('/api/delivery').json())
        self.model.assert_not_called()

    def test_plan_and_refine(self):
        self.model.return_value=json.dumps(self.body)
        body=dict(self.body,count=7,previous=[dict(l,date='周二') for l in self.body['lessons']],adjust='调整第3课')
        res=self.c.post('/api/courses/plan',json=body).raise_for_status().json()
        self.assertEqual(res['lessons'][2]['date'],'周二')
        self.assertEqual(self.c.get('/api/courses').json(),[])
        self.assertEqual(self.c.post('/api/courses/plan',json=dict(body,count=8)).status_code,422)
        self.assertEqual(self.c.post('/api/courses/plan',json=dict(body,count=0)).status_code,422)

    def test_opt_in_workshop(self):
        key=self.c.post('/api/courses',json=self.body).json()['id']
        path=f'/api/courses/{key}/workshop'
        pid=self.c.post(path,json={}).raise_for_status().json()['product']
        self.assertEqual(self.c.post(path,json={}).json()['product'],pid)
        self.assertEqual(self.c.get(f'/api/courses/{key}').json()['product'],pid)
        files=self.c.get(f'/api/workshop/{pid}').json()['files']
        self.assertEqual(len(files),7)
        self.assertTrue(all(f['lessonMinutes']==90 and not f['source'] for f in files))
        with w.database() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM production').fetchone()[0],0)
        self.model.assert_not_called()

    def test_caps(self):
        for minutes,chars,n in [(90,1600,3),(105,1900,3),(120,2200,4)]:
            f=w.File(id='lesson',name='阅读',lessonMinutes=minutes,lengthMode='chapters')
            self.assertFalse(rules.long_form(f))
            self.assertEqual(rules.budget(f),chars)
            s=Section(heading='示范',items=[dict(text='练习')]*n)
            rules.validate(f,[s])
            with self.assertRaises(HTTPException):rules.validate(f,[s,s])
            s.passage='甲'*chars
            with self.assertRaises(HTTPException):rules.validate(f,[s])
