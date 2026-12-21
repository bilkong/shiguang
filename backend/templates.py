"""Section-level layout selection shared by preview and printable formats."""
import re
from .models import ReadingLayout
from .chinese_workshop import COMPOSITION
from . import chinese_workshop, content_rules


def defaults():
    return [
        ReadingLayout(id='poem', name='古诗词排版', kind='古诗词', indent=0),
        ReadingLayout(id='essay', name='作文排版', kind='作文', indent=0, area='essay', cells=20,
                      simple=15, analysis=15, maximum=15),
        ReadingLayout(id='math', name='数学计算排版', subject='数学', kind='计算题', indent=0,
                      area='blank', simple=2, analysis=2, maximum=3),
        ReadingLayout(id='english', name='英语阅读排版', subject='英语', kind='阅读理解', indent=0,
                      font='Times New Roman', size=12),
    ]


def validate(reading, others, subjects, grades):
    ids = {reading.id}
    if not reading.name.strip() or reading.id != 'reading' or reading.subject != '语文' or reading.kind != '阅读理解':
        raise ValueError('语文阅读模板标识无效')
    for t in others:
        if t.id == 'off' or t.id in ids or not t.name.strip() or not t.kind.strip() or t.subject not in subjects:
            raise ValueError('模板名称、学科、题型或编号无效')
        ids.add(t.id)
    if any(t.grade and t.grade not in [*grades, '小学', '初中'] for t in [reading,*others]):
        raise ValueError('模板适用年级无效')
    if not {t.id for t in defaults()} <= ids:
        raise ValueError('内置模板不能删除')


ALIASES = {
    '阅读理解': '阅读|短文|现代文|散文|记叙文|议论文|说明文|小说', '古诗词': '古诗|诗词|诗歌|古诗文',
    '作文': COMPOSITION.pattern, '计算题': '计算|口算|竖式|脱式|算式|四则运算',
    '应用题': '应用题|解决问题|实际问题', '选择题': '选择|单选|多选', '填空题': '填空',
    '判断题': '判断', '简答题': '简答|问答题', '字词练习': '字词|写词语|汉字|练字',
    '单词书写': '单词|抄写|拼写', '图形与坐标': '坐标|作图|画图',
}


def grade_priority(t, grade):
    from .rule_center import GRADES
    if not t.grade:
        return 0
    if grade == t.grade:
        return 2
    if grade in GRADES and t.grade == ('小学' if grade in GRADES[:6] else '初中'):
        return 1
    return -1


def for_reading(lib, grade):
    candidates = [(grade_priority(t, grade), i, t) for i,t in enumerate((lib.layout,*lib.templates))
                  if t.enabled and t.subject == '语文' and t.kind == '阅读理解' and grade_priority(t, grade) >= 0]
    return max(candidates)[-1] if candidates else None


def standardize(req):
    """Reflow an export copy. Keep the saved source and its generation history intact."""
    if not req.standardLayout or req.mode == '幼儿早教':
        return req
    req = req.model_copy(deep=True)
    for section in req.material.sections:
        if section.columns or section.pictures:
            continue
        content_rules.clean_section(section)
        if section.readingKey:
            continue
        subject = subject_for(section, req.material.title, True)
        if subject == '语文':
            chinese_workshop.prepare(section, req.material.title, True)
    return req


def subject_for(section, title, standard):
    from .rule_center import SUBJECTS
    if section.ruleUse and section.ruleUse.subject:
        return section.ruleUse.subject
    if section.reading or section.readingKey:
        return '语文'
    explicit = next((v for v in SUBJECTS if v in section.heading + ' ' + title), '')
    if explicit or not standard:
        return explicit
    if re.search('作文|习作|看图写话|古诗|现代文|文言文|语文阅读', section.heading):
        return '语文'
    if re.search(ALIASES['计算题'], section.heading):
        return '数学'
    if '阅读' in section.heading and re.search('[一-龥]', section.passage):
        return '语文'
    return ''


def resolve(req, lib, overrides):
    from .rule_center import GRADES
    pool = [t for t in (lib.layout,*lib.templates) if t.enabled]
    result = {}
    for i, s in enumerate(req.material.sections, 1):
        key = str(i)
        if s.columns or s.pictures:
            continue
        chosen = overrides.get(key)
        if chosen == 'off':
            continue
        explicit = next((t for t in pool if t.id == chosen), None)
        if explicit:
            result[key] = explicit
            continue
        usage = s.ruleUse
        if not (req.standardLayout or s.reading or s.readingKey or req.mode == '智能出卷' or usage and usage.scene == '专项练习'):
            continue
        title = s.heading + ' ' + req.material.title
        subject = subject_for(s, req.material.title, req.standardLayout)
        grade = (usage and usage.grade) or next((v for v in GRADES if v in title), '')
        candidates = []
        for index, t in enumerate(pool):
            rank = grade_priority(t, grade)
            if t.subject != subject or rank < 0:
                continue
            kind = t.kind
            if kind == '全部题型':
                specific = 0
            elif re.search(ALIASES.get(kind, re.escape(kind)), s.heading):
                specific = 3 if kind != '阅读理解' else 2
            elif kind == '阅读理解' and (s.reading or s.readingKey):
                specific = 1
            elif (len(req.material.sections) == 1 or usage and usage.scene == '专项练习') and re.search(ALIASES.get(kind, re.escape(kind)), req.material.title):
                specific = 1
            else:
                continue
            candidates.append((specific, rank, index, t))
        if candidates:
            result[key] = max(candidates)[-1]
    return result


def guide(t, count, spacing):
    """Vector writing guide in points. The same paths are rasterized for Word."""
    width = 184 if t.columns == 2 else 408
    height = spacing * count
    parts = []

    def line(x,y,a,b,dash=False,bold=False):
        attr = ' stroke-dasharray="3 2"' if dash else ''
        parts.append(f'<path d="M{x:g} {y:g}L{a:g} {b:g}" stroke="{"#333" if bold else "#929ba5"}" stroke-width="{1 if bold else .55}"{attr}/>')

    if t.area == 'blank':
        pass
    elif t.area == 'dashed':
        for j in range(1,count+1):
            line(0,j*spacing-1,width,j*spacing-1,True)
    elif t.area in ('english','pinyin'):
        for j in range(count):
            for k in range(4):
                y = spacing*(j+.12+k*.24)
                line(0,y,width,y,k in (1,2))
    else:
        cols = t.cells
        cell = min(width/cols,spacing)
        height = count*cell+2
        width = cols*cell+2
        for j in range(count+1):
            y = 1+j*cell
            line(1,y,width-1,y,bold=t.area=='vertical' and j==2)
            if j<count and t.area in ('tian','mi'):
                line(1,y+cell/2,width-1,y+cell/2,True)
        for i in range(cols+1):
            x = 1+i*cell
            line(x,1,x,height-1)
            if i<cols and t.area in ('tian','mi'):
                line(x+cell/2,1,x+cell/2,height-1,True)
                if t.area=='mi':
                    for j in range(count):
                        y = 1+j*cell
                        line(x,y,x+cell,y+cell,True)
                        line(x,y+cell,x+cell,y,True)
        if t.area == 'axis':
            x,y = 1+cols//2*cell, 1+(count+1)//2*cell
            line(x,1,x,height-1,bold=True)
            line(1,y,width-1,y,bold=True)
            for d in [-3,3]:
                line(x,1,x+d,6,bold=True)
                line(width-1,y,width-6,y+d,bold=True)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{height:g}" viewBox="0 0 {width:g} {height:g}">' + ''.join(parts) + '</svg>'
    return svg,width,height
