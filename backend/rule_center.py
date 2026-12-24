"""Local teaching rules. The editor, prompt builder and scope preview share one resolver."""
import json
import re
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import chinese_workshop as cn, content_rules
from .models import ReadingLayout, RuleUse, MaterialRequest
from . import templates, teaching_methods as tm

router = APIRouter(prefix='/api/rules')
SUBJECTS = ['语文','数学','英语','道德与法治','科学','历史','地理','生物','物理','化学','音乐','美术','体育','信息科技']
GRADES = [c + '年级' for c in '一二三四五六七八九']
SCENES = ['智能出卷','备课资料','复习资料','幼儿早教','专项练习','教学讲义','商品策划','课程规划']
TOPICS = ['阅读理解','基础知识','古诗文','写作','答案与解析']


class Rule(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    id: str = Field(pattern=r'^[a-z0-9_-]{1,64}$')
    name: str = Field(min_length=1, max_length=50)
    text: str = Field(min_length=1, max_length=2000)
    enabled: bool = True
    kind: Literal['rule','method'] = 'rule'
    level: Literal['必须','建议'] = '必须'
    description: str = Field('', max_length=4000)
    stage: str = ''
    condition: str = ''
    subject: str = ''
    grade: str = ''
    scene: str = ''
    topic: str = ''

    @model_validator(mode='after')
    def scope(self):
        if (self.stage and self.stage not in tm.STAGES) or (self.condition and self.condition not in tm.CONDITIONS):
            raise ValueError('未知阶段或生效条件')
        if self.kind == 'rule' and (self.stage or self.condition or self.description):
            raise ValueError('内容规范不能设置方法字段')
        if self.stage and self.scene and not tm.valid_stage(self.scene, self.stage):
            raise ValueError('生成阶段与资料类型不匹配')
        for key, options in OPTIONS.items():
            if getattr(self, key) and getattr(self, key) not in options:
                raise ValueError('未知适用范围')
        return self


OPTIONS = dict(subject=SUBJECTS, grade=GRADES, scene=SCENES, topic=TOPICS)
DEFAULTS = []
GROUPS = {}


def group(key, text, names, subject='', scene=''):
    for i, (line, name) in enumerate(zip(text.strip().splitlines(), names, strict=True)):
        rid = f'{key}_{i}'
        GROUPS[rid] = key
        level = '建议' if key in ('practice', 'review', 'handout', 'lesson') else '必须'
        DEFAULTS.append(Rule(id=rid, name=name, text=line, subject=subject, scene=scene, level=level))


group('common', content_rules.COMMON, ['成品文字与作答要求', '材料完整与答案核对'])
group('reading', cn.READING, ['正文与段落序号','文体与段落格式','引文核对与选材','小问与答案编号','答题空间'], '语文')
group('write', cn.WRITE, ['学段与讲解示例','阅读选文与题组','写作与讲评','基础知识与仿写','古诗文与出处'], '语文')
group('exercise', cn.EXERCISE, ['参考答案与评分依据'], '语文', '专项练习')
group('plan', cn.PLAN, ['策划目标','文件分工','阅读题材','写作训练','古诗文与名著','独立答案册'], '语文', '商品策划')
for suffix, name, scene, topic, text in [
    ('plan', '拾光讲义 · 策划与实例', '商品策划', '', cn.HANDOUT_PLAN),
    ('items', '拾光讲义 · 正文与短要点', '教学讲义', '', cn.HANDOUT_ITEMS),
    ('reading', '拾光讲义 · 情节与人物', '教学讲义', '阅读理解', cn.HANDOUT_EXAMPLES['阅读理解']),
    ('writing', '拾光讲义 · 修改对照', '教学讲义', '写作', cn.HANDOUT_EXAMPLES['写作']),
    ('classics', '拾光讲义 · 诗词鉴赏与文言词义', '教学讲义', '古诗文', cn.HANDOUT_EXAMPLES['古诗文']),
]:
    rid = 'cn_handout_' + suffix
    GROUPS[rid] = 'cn_handout'
    DEFAULTS.append(Rule(id=rid, name=name, subject='语文', scene=scene, topic=topic, level='建议', text=text))
for key, scene, name, text in [
    ('exam','智能出卷','试卷难度与分值','按学段、考查范围和分值安排难度梯度，避免题目之间互相提示。'),
    ('lesson','备课资料','课堂活动','课堂活动写清教师引导、学生任务和可观察的学习结果。'),
    ('review','复习资料','复习重点','突出核心考点与易错点，用具体例子说明辨析方法。'),
    ('practice','专项练习','练习梯度','围绕训练目标安排有梯度的练习，不机械重复同一题型。'),
    ('handout','教学讲义','讲义结构','讲清概念与适用条件，用例子说明方法和常见误区。'),
    ('course','课程规划','课次衔接','按能力递进安排课次，每节聚焦一个技能，给出可观察的学习成果。'),
    ('early','幼儿早教','适龄活动','使用孩子能听懂的短句，每个步骤只安排一个清楚的动作。'),
]:
    group(key, text, [name], scene=scene)
for key, name, scope, description, text in tm.METHODS:
    DEFAULTS.append(Rule(id='method_' + key, kind='method', name=name, description=description,
                         text=text, **{'stage':'原稿制作', **scope}))
BUILTIN = {rule.id: rule for rule in DEFAULTS}
LOCKED = ['模型需按指定的字段和数据类型返回完整资料。', '试卷须符合已选题数和总分，练习题必须有题干与答案。',
          '学生版隐藏独立答案和解析。成品会清理明确的留行制作指令。',
          '复习资料和商品讲义统一采用拾光讲义。系统只将关系明确的短条目转为图示，保留原文和练习。停用讲义建议不会关闭成品排版。',
          '语文阅读的选文、题干和解析分开存储。现代文篇名单独一行居中，正文按模板排版。系统统一生成题号和答题区。']


# Give existing libraries room for the new defaults, even at the old quota.
HANDOUT_DEFAULTS = [r for r in DEFAULTS if GROUPS.get(r.id) == 'cn_handout']


class Library(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schemaVersion: Literal[1] = 1
    rules: list[Rule] = Field(max_length=300 + len(HANDOUT_DEFAULTS))
    layout: ReadingLayout
    templates: list[ReadingLayout] = Field(default_factory=templates.defaults, max_length=100)

    @model_validator(mode='after')
    def check(self):
        templates.validate(self.layout, self.templates, SUBJECTS, GRADES)
        ids = set()
        for rule in self.rules:
            if rule.id in ids:
                raise ValueError('规则编号重复')
            ids.add(rule.id)
            if rule.id in BUILTIN:
                base = BUILTIN[rule.id]
                if any(getattr(rule, k) != getattr(base, k) for k in (*OPTIONS, 'kind', 'stage', 'condition')):
                    raise ValueError('内置范围不可更改')
            elif not rule.id.startswith('custom_'):
                raise ValueError('未知规则')
        self.rules.extend(r for r in DEFAULTS if r.id not in ids)
        for kind, maximum in [('rule', 200 + len(HANDOUT_DEFAULTS)), ('method', 100)]:
            allowance = sum(len(r.text) for r in HANDOUT_DEFAULTS) if kind == 'rule' else 0
            entries = [r for r in self.rules if r.kind == kind]
            if len(entries) > maximum or sum(len(r.text) for r in entries if r.enabled) > 32000 + allowance:
                raise ValueError('规则内容过长')
        return self


class Save(BaseModel):
    revision: int
    library: Library
    note: str = Field(min_length=1, max_length=100)


def database(write=False):
    from .service import settings_db
    return settings_db(write)


def latest(db, revision=None):
    db.execute('CREATE TABLE IF NOT EXISTS rule_versions (id INTEGER PRIMARY KEY, saved TEXT, note TEXT, library TEXT)')
    if revision == 0:
        return 0, Library(rules=list(DEFAULTS), layout=ReadingLayout())
    row = (db.execute('SELECT id,library FROM rule_versions ORDER BY id DESC LIMIT 1') if revision is None
           else db.execute('SELECT id,library FROM rule_versions WHERE id=?', (revision,))).fetchone()
    if row:
        return row[0], Library.model_validate_json(row[1])
    if revision is not None:
        raise HTTPException(404, '未找到该历史版本')
    return latest(db, 0)


def current():
    with database() as db:
        return latest(db)


@router.get('')
def state():
    with database() as db:
        revision, library = latest(db)
        history = [dict(revision=i, saved=t, note=n) for i,t,n in db.execute(
            'SELECT id,saved,note FROM rule_versions ORDER BY id DESC')]
        return dict(revision=revision, library=library, history=history, defaults=latest(db, 0)[1],
                    options=OPTIONS, stages=tm.STAGES, conditions=tm.CONDITIONS, locked=LOCKED, groups=GROUPS)


@router.get('/version/{revision}')
def version(revision: int):
    with database() as db:
        return latest(db, revision)[1]


@router.post('')
def save(body: Save):
    with database(True) as db:
        if latest(db)[0] != body.revision:
            raise HTTPException(409, '规范已在其他页面更新，请刷新后再编辑。')
        db.execute('INSERT INTO rule_versions(saved,note,library) VALUES(?,?,?)',
                   (datetime.now(timezone.utc).isoformat(), body.note, body.library.model_dump_json()))
    return state()


def infer(text):
    if re.search('古诗|文言|诗词|古文', text):
        return '古诗文'
    if re.search('作文|习作|写话', text):
        return '写作'
    if re.search('阅读|名著|整本书|昆虫记|记叙文|散文|小说|说明文|现代文|议论文', text):
        return '阅读理解'
    if re.search('写作', text):
        return '写作'
    if re.search('字词|汉字|拼音|基础知识|病句|识字', text):
        return '基础知识'
    if re.search('答案与解析|参考答案', text):
        return '答案与解析'
    return ''


DAILY_REQUEST = r"(?:第\s*)?[零一二三四五六七八九十百两\d]+\s*天|每日|每天|按天|日练|按日|逐日|第\s*[\d一二三四五六七八九十]+\s*日|日打卡|(?i:Day\s*\d+)"


def requested(hints, pattern):
    for clause in reversed(re.split(r"[，。；,;\n]", hints)):
        if re.search(pattern, clause):
            return not re.search(r"不要|不需要|无需|取消|去掉|删除|去除|不用|不含|不加|不按|不做|移除|不再|不设|别加|不安排", clause)
    return False


def workshop_scope(context, file=None, exercise=False):
    brief = context.get('策划要求', {})
    name = file.name if file else ''
    instruction = file.instruction if file else ''
    text = ' '.join([name, context['商品'], brief.get('audience',''), instruction,
                     brief.get('goal',''), brief.get('extra','')])
    # Explicit file subjects and grade/subject labels outrank incidental prose.
    subjects = '|'.join(SUBJECTS)
    label = re.search(r'(?:年级|初[一二三]|学科[：:])\s*(' + subjects + ')', text)
    named = re.search(subjects, name)
    match = named or re.search(subjects, text)
    subject = match.group() if match else ''
    if label and not named:
        subject = label[1]
    if not subject and '英文' in text:
        subject = '英语'
    if not subject and cn.is_chinese(context, name, instruction):
        subject = '语文'
    if not subject and tm.applies('整本书', '', text):
        subject = '语文'
    for alias, label in [('初一','七年级'), ('初二','八年级'), ('初三','九年级')]:
        text = text.replace(alias, label)
    match = re.search('|'.join(GRADES) + r'|[1-9]年级', text)
    grade = match.group() if match else ''
    if grade and grade[0].isdigit():
        grade = GRADES[int(grade[0])-1]
    scene = ('专项练习' if exercise else '教学讲义') if file else '商品策划'
    hints = '\n'.join([context['商品'], brief.get('goal',''), brief.get('extra',''), name, instruction,
                       *context.get('调整记录', [])])
    return dict(subject=subject, grade=grade, scene=scene, topic=infer(name) or infer(text), hints=hints)


# Only unchanged built-ins can use abbreviated wording. User edits always win.
SHORT_RULES = {
    'common_0':'成品不写留行、横线、分页等制作指令，保留限字、分值。',
    'common_1':'材料、选项、条件齐全，不引用缺失标记。区分讲义练习，核对题目、答案与解析。',
    'reading_0':'原文按自然段换行。无段号用自然段或原句定位，不让学生重复编号。',
    'reading_1':'诗文、书信、通知保留文体格式，导读、备选词、知识点与选文分开。',
    'reading_2':'篇名不泄题，多篇选文兼顾题材、叙事、情感、难度变化。核对引文与设问依据，无画线加点时直接引原句。',
    'reading_3':'多问分行编号，答案解析逐问对应，单问不标小问号。',
    'reading_4':'简答匹配书写区，不画整行横线或注明留行。填空按答案长度留横线，选择判断留（　　）。',
    'write_0':'按学段文体和本稿目标编写，讲义示范方法和易错点，必读正文放题面。',
    'write_1':'选文与练习成组，标题含篇名，多则材料编号。原文完整不省略，设问有据，引文逐字核对，不引用缺失图表。',
    'exercise_0':'答案可核对，解析含依据与推理。阅读主观题说明段落、关键词与结论的联系，开放题给示例、替代答案和判分边界，选择题辨析干扰项。计分时题干标分，解析逐点赋分并核总分。题目和标题不泄题。',
}
SPECIALTIES = {'write_1': {'阅读理解','古诗文'}, 'write_2': {'写作'},
               'write_3': {'基础知识','写作'}, 'write_4': {'古诗文','基础知识'}}


def structural_prompt(lib, scope, reading):
    subject, scene, grade = scope['subject'], scope['scene'], scope['grade']
    prompt = ''
    if subject == '语文' and scene == '商品策划':
        prompt += '独立答案关联 exercise 原稿。\n'
    if subject == '语文' and scene == '专项练习':
        prompt += '选择题选项写进 text。\n'
    if reading and subject == '语文' and scene in ('专项练习','智能出卷'):
        prompt += ('仅阅读组设 section.reading，现代文 prose，诗歌、文言、书信、通知等 other。'
                   '完整选文放 passage，每题一个 item，主序号由系统添加。\n'
                   '现代文有篇名时，passage 首行单列完整篇名（含副标题），正文另起一行。'
                   '若 heading 未用书名号标明篇名，首行用《》标明。系统自动居中篇名，无需空格。\n')
        layout = templates.for_reading(lib, grade)
        if layout is None:
            return prompt
        prompt += {'auto':'按原文和定位需要决定段号。','none':'原创选文不标段号，用自然段或原句定位。',
                   'numbered':'原创现代文各段按①②③连续编号，核对引用。'}[layout.paragraphs]
        prompt += f'\n阅读简答最多{layout.maximum}行，小问用（1）（2）。\n'
    return prompt


SCOPE_LABELS = dict(subject='学科', grade='年级', scene='资料类型', topic='训练主题')


def exclusion(r, scope, stage, hints, focused, reading, allow_handout):
    if not r.enabled:
        return '已停用'
    for k, value in scope.items():
        if getattr(r, k) and getattr(r, k) != value:
            return f'{SCOPE_LABELS[k]}需为{getattr(r, k)}'
    if r.stage and r.stage != stage:
        return f'仅用于{r.stage}'
    scene = scope['scene']
    if not tm.applies(r.condition, scene, hints):
        return '未满足条件 · ' + r.condition
    key = GROUPS.get(r.id)
    if key == 'cn_handout':
        if not allow_handout or stage == '资料修改':
            return '仅用于讲义策划和原稿制作'
        if scene == '商品策划' and requested(hints, DAILY_REQUEST):
            return '按日训练沿用日程结构'
        if not cn.handout_applies(dict(scope, hints=hints)):
            return '仅用于阅读、写作和古诗文讲义，尊重纯文本要求'
    if key == 'write' and scene not in ('专项练习','教学讲义'):
        return '仅用于专项练习或教学讲义'
    if key == 'reading' and scene not in ('专项练习','智能出卷'):
        return '仅用于专项练习或智能出卷'
    if r.id in BUILTIN and r.text == BUILTIN[r.id].text:
        if focused and r.id in SPECIALTIES and scope['topic'] not in SPECIALTIES[r.id]:
            return '已按训练主题筛除'
        if not reading and key == 'reading':
            return '当前主题不涉及阅读'
    return ''


def conflicts(entries):
    # Conservative, literal opposites only. Never silently rewrite user instructions.
    seen, warnings = {}, []
    for r, text in entries:
        for clause in re.split(r'[。；;，,\n]', text):
            match = re.fullmatch(r'\s*(必须|应当|务必|需要|禁止|不要|不得|不允许|无需)(.{2,})', clause.strip())
            if not match:
                continue
            positive = match[1] in ('必须','应当','务必','需要')
            target = match[2].strip()
            other = seen.get((target, not positive))
            if other:
                warnings.append(f'「{other}」和「{r.name}」对“{target}”的要求可能冲突，请核对。')
            seen[target, positive] = r.name
    return warnings


def evaluate(subject='', grade='', scene='', topic='', hints='', stage='', *, allow_handout=True):
    revision, lib = current()
    stage = stage or tm.stage_for(scene)
    scope = dict(subject=subject, grade=grade, scene=scene, topic=topic)
    focused = scene in ('专项练习','教学讲义') and topic in ('阅读理解','古诗文','基础知识','写作')
    reading = not focused or topic in ('阅读理解','古诗文')
    buckets = {'必须': [], '教研方法': [], '建议': []}
    skipped, matched, seen = [], [], {}
    for r in lib.rules:
        reason = exclusion(r, scope, stage, hints, focused, reading, allow_handout)
        if reason:
            skipped.append(dict(id=r.id, reason=reason))
            continue
        buckets['教研方法' if r.kind == 'method' else r.level].append(r)
    # A verbatim copy of a built-in supersedes its automatic abbreviation.
    verbatim = {r.text for rules in buckets.values() for r in rules
                if r.id not in BUILTIN or r.text != BUILTIN[r.id].text}
    lines, entries = [], []
    duplicates = 0
    for group, rules in buckets.items():
        group_lines = []
        for r in rules:
            text = r.text if r.text in verbatim else SHORT_RULES.get(r.id, r.text)
            if text in seen:
                duplicates += 1
                skipped.append(dict(id=r.id, reason='执行指令重复 · 已采用「' + seen[text] + '」'))
                continue
            seen[text] = r.name
            group_lines.append(text)
            entries.append((r, text))
            matched.append(dict(id=r.id, group=group, text=text, reason=' · '.join(filter(None,
                [r.subject, r.grade, r.scene, r.topic, r.stage, r.condition])) or '通用'))
        if group_lines:
            lines.extend(['【' + group + '】', *group_lines])
    structural = structural_prompt(lib, scope, reading)
    prompt = '\n'.join(lines)
    if prompt:
        prompt = '\n优先级：系统格式＞本次明确要求＞以下各组（依次）。\n' + prompt + '\n'
    if structural:
        prompt = '\n【系统格式】' + structural + prompt
    usage = RuleUse(revision=revision, ids=[r.id for r, _ in entries], **scope)
    return dict(usage=usage, stage=stage, matched=matched, skipped=skipped, duplicates=duplicates,
                warnings=conflicts(entries), prompt=prompt, characters=len(prompt))


class Simulation(BaseModel):
    subject: str = ''
    grade: str = ''
    scene: str = ''
    topic: str = ''
    stage: str = ''
    hints: str = Field('', max_length=4000)


@router.post('/preview')
def simulate(body: Simulation):
    args = body.model_dump()
    if any(args[k] and args[k] not in options for k, options in OPTIONS.items()):
        raise HTTPException(422, '未知适用范围')
    if body.stage and not tm.valid_stage(body.scene, body.stage):
        raise HTTPException(422, '阶段与资料类型不匹配')
    args['topic'] = body.topic or infer(body.hints)
    return evaluate(**args)


def resolve(subject='', grade='', scene='', topic='', hints='', stage='', *, allow_handout=True):
    result = evaluate(subject, grade, scene, topic, hints, stage, allow_handout=allow_handout)
    return result['usage'], result['prompt']


@router.get('/preview')
def preview(subject: str='', grade: str='', scene: str='', topic: str='', hints: str=''):
    return resolve(subject, grade, scene, topic, hints)[0]


@router.post('/match')
def match_templates(req: MaterialRequest):
    lib = current()[1]
    assigned = templates.resolve(templates.standardize(req), lib, {})
    return dict(choices=[dict(id=t.id, name=t.name) for t in [lib.layout, *lib.templates] if t.enabled],
                automatic={i: t.id for i, t in assigned.items()})


@router.post('/guide')
def guide_preview(t: ReadingLayout):
    return Response(templates.guide(t,t.simple,t.spacing)[0], media_type='image/svg+xml')
