"""Independent course plans. Only an explicit conversion creates a workshop draft."""
import io
import uuid
import zlib
from typing import Literal

import pymupdf
from docx import Document
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, ConfigDict

from . import rule_center, workshop as w
from .delivery import Brief, NewProduct, database

router = APIRouter(prefix='/api/courses')


class Lesson(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    topic: str = Field(min_length=1,max_length=28)
    focus: str = Field(min_length=1,max_length=60)
    date: str = Field('',max_length=32)


class Outline(BaseModel):
    lessons: list[Lesson] = Field(min_length=1,max_length=40)


class Briefing(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1,max_length=36)
    subject: str = Field(min_length=1,max_length=16)
    grade: str = Field(min_length=1,max_length=16)
    minutes: Literal[90,105,120] = 90
    goal: str = Field('',max_length=500)


class Request(Briefing):
    count: int = Field(ge=1,le=40)
    previous: list[Lesson] = Field(default_factory=list,max_length=40)
    adjust: str = Field('',max_length=400)


def pacing(minutes):
    return {90:'导入5、示范20、互动练习30、讲评20、总结5、机动10',
            105:'导入5、示范25、互动练习35、讲评20、总结10、机动10',
            120:'导入10、示范25、互动练习40、讲评25、总结10、机动10'}[minutes]


@router.post('/plan')
async def plan(body: Request):
    prompt = '''你是培训机构课程设计老师。只输出家长可读的课程规划 JSON，格式为
{"lessons":[{"topic":"简短课题","focus":"具体学习活动和可观察成果"}]}。
严格按 count 输出，循序渐进，不重复。每次只教一个核心技能，用一个示例、一次实践与反馈完成，留足互动和休息。不要堆知识点，不安排整卷或额外作业。每个 topic 不超过18字，focus 不超过42字。不要生成课件、教案、正文、日期、费用、承诺提分或虚构资质。previous 是已有课表，按 adjust 修改，其余保留。'''
    if '语文' in body.subject:
        prompt += '语文按年级选择阅读、表达、古诗文等相关技能。阅读每课最多一篇短文，写作一次只练一个环节，避免阅读与整篇作文挤在同一次课。'
    prompt += rule_center.resolve(body.subject, body.grade, '课程规划', rule_center.infer(body.title + body.goal), hints=body.title + body.goal + body.adjust)[1]
    data = await w.ask(prompt,dict(**body.model_dump(), 课内分钟分配=pacing(body.minutes)),Outline)
    if len(data.lessons)!=body.count or len({x.topic for x in data.lessons})!=body.count:
        raise HTTPException(422,'返回课次不符或课题重复，请重试。原计划已保留。')
    for i,lesson in enumerate(data.lessons):
        lesson.date = body.previous[i].date if i<len(body.previous) else ''
    return data


class Course(Briefing,Outline):
    org: str = Field('',max_length=24)
    teacher: str = Field('',max_length=16)
    contact: str = Field('',max_length=32)
    logo: str = Field('',max_length=600000,pattern=r'^(data:image/png;base64,[a-zA-Z0-9+/=]+)?$')
    qr: str = Field('',max_length=600000,pattern=r'^(data:image/png;base64,[a-zA-Z0-9+/=]+)?$')
    theme: int = Field(0,ge=0,le=5)
    layout: Literal['规划长图','招生海报','上课时间表']='规划长图'


def table(db):
    db.execute('''CREATE TABLE IF NOT EXISTS courses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT,data BLOB,product INTEGER)''')


@router.get('')
def history():
    with database() as db:
        table(db)
        return [dict(r) for r in db.execute('SELECT id,title FROM courses ORDER BY id DESC')]


@router.post('')
def save(course:Course):
    with database() as db:
        table(db)
        key=db.execute('INSERT INTO courses(title,data) VALUES(?,?)',
                       (course.title,zlib.compress(course.model_dump_json().encode()))).lastrowid
        return dict(id=key)


def load(db,key):
    table(db)
    row=db.execute('SELECT c.data,g.id FROM courses c LEFT JOIN goods g ON c.product=g.id WHERE c.id=?',(key,)).fetchone()
    if not row:
        raise HTTPException(404,'未找到该课程')
    return Course.model_validate_json(zlib.decompress(row[0])),row[1]


@router.get('/{key:int}')
def detail(key:int):
    with database() as db:
        course,product=load(db,key)
        return dict(course=course,product=product)


@router.post('/{key:int}/workshop')
def transfer(key:int):
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        course,existing=load(db,key)
        if existing:
            return dict(product=existing)
        p=NewProduct(title=course.title)
        pid=db.execute('INSERT INTO goods(title,share) VALUES(?,?)',(p.title,p.share(None))).lastrowid
        brief=Brief(audience=course.grade,goal=f'{course.subject} · {course.goal}',extra='每课一份精简课堂讲义，按课次独立使用。')
        files=[]
        for i,lesson in enumerate(course.lessons,1):
            files.append(w.File(id=uuid.uuid4().hex,name=f'第{i:02d}课 · {lesson.topic}',lengthMode='short',
                lessonMinutes=course.minutes,format='both',instruction=f'{lesson.focus}。本次课{course.minutes}分钟，时间参考（分钟）：{pacing(course.minutes)}。只写本课学生讲义。'))
        w.store(db,pid,w.Workspace(brief=brief,files=files))
        db.execute('UPDATE courses SET product=? WHERE id=?',(pid,key))
        return dict(product=pid)


@router.post('/export/{fmt}')
def export(course:Course,fmt:Literal['pdf','docx']):
    info=' · '.join(filter(None,[course.org,course.grade,course.subject,f'{len(course.lessons)}次课',f'每次{course.minutes}分钟',course.teacher,course.contact]))
    if fmt=='docx':
        doc=Document()
        doc.add_heading(course.title,0)
        doc.add_paragraph(info)
        for i,l in enumerate(course.lessons,1):
            doc.add_heading(f'{i:02d}  {l.topic}',2)
            doc.add_paragraph('  '.join(filter(None,[l.date,l.focus])))
        buf=io.BytesIO()
        doc.save(buf)
        return Response(buf.getvalue(),media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
    with pymupdf.open() as doc:
        for start in range(0,len(course.lessons),7):
            page=doc.new_page()
            def line(y,text,size,width):
                for n in range(0,len(text),width):
                    page.insert_text((44,y),text[n:n+width],fontname='china-s',fontsize=size,color=(.09,.25,.32))
                    y+=size+5
            line(50,course.title,18,27)
            line(103,info,10,48)
            for i,l in enumerate(course.lessons[start:start+7]):
                y=155+i*94
                line(y,f'{start+i+1:02d}  {l.topic}',14,35)
                line(y+19,l.date,10,45)
                line(y+40,l.focus,12,40)
        return Response(doc.tobytes(),media_type='application/pdf')
