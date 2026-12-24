"""Local, lossless diagrams for short teaching notes. No model or external assets."""
from dataclasses import dataclass
from html import escape
import re


CSS = '''
body {color:#1e3b41}
h1 {color:#123f42;text-align:left}
.heading {background:transparent;border:0;border-left:4pt solid #e38b43;color:#106b63;
 break-inside:avoid;padding:0 0 0 8pt;margin:15pt 0 8pt;line-height:1.35}
.question,.prose,.passage {orphans:2;widows:2}
.passage,.solution {padding:6pt 10pt;background:#edf6f2;border-left:2pt solid #539d93}
.solution {background:#fff4df;border-color:#e59b4c;color:#594022}
.review caption,.review strong,.review th,.review td:first-child {color:#126960}
.review th {background:#dbefe9}
.review td,.review th {border-color:#9bbdb6;padding:5pt}
.guide-map {width:100%;height:auto;break-inside:avoid;margin:7pt auto 12pt;white-space:pre}
'''
MONO = '''h1{text-align:left;border-top:1pt solid #777;padding-top:8pt}
.heading{border:0;border-left:4pt solid #444}.guide-map{width:100%;height:auto;break-inside:avoid}'''
LABEL = re.compile(r'^(?:【([^】]{1,10})】|([^：:，。！？]{1,10})[：:])\s*(.+)$')
COLORS = ('#166e70', '#457748', '#ac5025', '#735691')
INK = '#183e43'


def wrap(s, limit):
    # Reserve a full ideograph for each character, including punctuation.
    lines = [s[i:i+limit] for i in range(0, len(s), limit)]
    for i in range(1, len(lines)):
        if lines[i][0] in '。、，？！；：）”》】' or len(lines[i]) == 1:
            lines[i], lines[i-1] = lines[i-1][-1] + lines[i], lines[i-1][:-1]
    return lines


@dataclass(frozen=True)
class Diagram:
    kind: str
    entries: list[tuple[str, str]]
    start: int = 0
    # A local chart starts at a 1-based item. An overview replaces no prose.
    at: int = 1
    replace_count: int | None = None
    caption: str = ''

    @property
    def description(self):
        if self.kind == 'overview':
            return (self.caption + '：' if self.caption else '') + ' → '.join(label for label, _ in self.entries)
        return '\n'.join(f'{label}：{body}' for label, body in self.entries)


# The heading proposes a relationship. The labels must independently support it.
PROSE = re.compile('原文|原诗|诗句|诗文|译文|翻译|注释|注解|释义|范文|例题|例文|练习|练笔|试题|题干|答案|解析|赏析示例|对话|默写|朗读材料|阅读材料')
ORDER = re.compile('步骤|流程|操作顺序|解题路径|答题顺序')
ACTION = re.compile('读|审|圈|划|画|找|选|定|列|写|提|概括|归纳|整理|梳理|分析|辨|标|查|核|验|改|补|删|对照|比对|比较|联系|回|推|排|组织|构|观察|判断|明确|定位|理解|还原|朗读|复|检查|调整|收束|引用|说明|摘|积累|思考|筛|抓|看|听|表达')
TIMEPOINT = re.compile(r'起初|开端|发展|高潮|结局|结尾|开始|起点|最初|后来|最终|最后|清晨|早晨|中午|傍晚|夜晚|次日|第.+[天日年段幕]|.+[前后时]|[晨午晚夜]|\d+年')
PAIR = {('原句', '改句'), ('修改前', '修改后'), ('改写前', '改写后'), ('误区', '纠正'),
        ('错误', '正确'), ('误写', '正写'), ('原稿', '改稿'), ('旧稿', '新稿'), ('正例', '反例')}
POINTS = re.compile('知识图谱|知识结构|知识体系|核心要点|[三四五六3456]个要点|[三四五六3456]个维度|分类梳理|类型归纳|描写角度|描写手法|一词多义')


def choose(entries, heading):
    labels = [k for k, _ in entries]
    n = len(labels)
    if (n < 2 or len(set(labels)) != n or PROSE.search(heading)
            or any(PROSE.match(k) for k in labels)):
        return None
    if tuple(labels) in PAIR:
        return 'compare'
    if n == 2 and re.search('对照|对比|辨析|区别|易混', heading):
        # Verify both actual comparison subjects, not just a word like 对比手法.
        if all(k in heading for k in labels) and not any(k in ('方法','作用','定义','示例') for k in labels):
            return 'compare'
    if n <= 6 and re.search('自查|自检|检查清单|自评表', heading):
        return 'checklist' if all(re.search('是否|有没有|能否|[？?]$', v) for _,v in entries) else None
    if any(re.search('[？?]', v) for _,v in entries):
        return None
    if labels[0] in ('起因','原因','诱因') and labels[-1] in ('结果','后果','影响'):
        if n <= 5 and all(k in ('经过','作用','过程','变化','选择','中间环节','直接原因') for k in labels[1:-1]):
            return 'cause'
    if 3 <= n <= 6 and re.search('时间轴|时间线|情节发展|事件经过|情感变化|心情变化|故事脉络', heading):
        return 'timeline' if sum(bool(TIMEPOINT.fullmatch(k)) for k in labels) >= n-1 else None
    if 3 <= n <= 5 and re.search('递进|进阶|由浅入深', heading):
        if all(ACTION.match(k) or re.match('基础|提升|进阶|拓展|第.+层', k) for k in labels):
            return 'ladder'
    numbered = all(k.startswith(f'第{i}步') or (i <= 10 and k.startswith('第' + '一二三四五六七八九十'[i-1] + '步'))
                   for i, k in enumerate(labels, 1))
    if numbered or (ORDER.search(heading) and all(ACTION.match(k) for k in labels)):
        if n == 3 and all(len(k)<=8 and len(v)<=48 for k,v in entries):
            return 'steps'
        if n <= 4 and all(len(k)<=8 and len(v)<=36 for k,v in entries):
            return 'flow'
        return 'route'
    if 3 <= n <= 6 and POINTS.search(heading) and not ORDER.search(heading):
        if not all(6 <= len(v) <= 48 for _, v in entries):
            return None
        if '一词多义' in heading:
            return 'index'
        if re.search('分类梳理|类型归纳|描写角度|描写手法', heading) and n % 2 == 0:
            return 'grid'
        if n == 4 and all(len(k)<=9 and len(v)<=36 for k,v in entries):
            return 'radial'
        return 'tree'
    return None


STEP = re.compile(r'^第([一二三四五六七1-7])步[ ·、：:—-]*(.*)$')
LOCAL_LABEL = re.compile(LABEL.pattern, re.S)
# A sequence of at least three *different, ordered* teaching actions. Mere
# proximity of labels such as 方法、示例、提醒 is not evidence of a process.
PATHS = [
    ('审题|立意|选材|作文|写作', ('读题|审题|逐词拆题|圈.*题眼|找.*题眼|拆题', '分清要求|辨.*要求|明确.*要求|圈.*限制|审.*限制',
        '找.*任务|明确.*任务|定.*立意|确定.*中心|明确.*中心', '落到亲历|选材|选.*素材|筛.*素材|选.*事例', '列.*提纲|排.*详略|安排.*详略', '写.*初稿|修改.*稿')),
    ('阅读|概括|人物|答题', ('读题|审题|圈.*关键词', '定位|找.*依据|找.*细节|圈.*语句|摘.*原句', '分析|推断|概括|归纳', '组织.*答案|写.*答案|核对.*答案')),
    ('古诗|诗词|诗歌|鉴赏|赏析', ('读.*诗|读.*题', '找.*意象|圈.*景物|抓.*意象', '描.*画面|想象.*画面|辨.*手法|分析.*手法', '体会.*情|悟.*情|概括.*情|联系.*情')),
    ('文言|古文', ('读.*句|通读|断句', '找.*词|释词|解释.*词', '补.*省略|调.*语序|连词成句', '核对.*句|检查.*句')),
]


def local_chart(items, heading):
    """Find one coherent span without treating its surrounding text as nodes."""
    if PROSE.search(heading):
        return []
    entries = []
    for item in items:
        match = LOCAL_LABEL.fullmatch(item.text.strip())
        entries.append((match[1] or match[2], match[3]) if match else ('', ''))
    for i, ((left, a), (right, b)) in enumerate(zip(entries, entries[1:])):
        if ((left, right) in PAIR and a != b and max(len(a), len(b)) <= 60
                and not any(c in a+b for c in ('**', '$', '\t', '\n', '\r'))):
            return [Diagram('compare', entries[i:i+2], at=i+1, replace_count=2)]

    def overview(i, labels, caption=''):
        if (3 <= len(labels) <= 6 and len(set(labels)) == len(labels)
                and all(re.fullmatch(r'[\u4e00-\u9fffA-Za-z0-9]{2,10}', k) and not PROSE.match(k) for k in labels)):
            return [Diagram('overview', [(k, '') for k in labels], at=i+1,
                            replace_count=1 if caption else 0, caption=caption)]
        return []

    for i, (label, body) in enumerate(entries):
        if ORDER.search(label) and not PROSE.search(label) and '→' in body:
            chart = overview(i, [s.strip() for s in body.rstrip('。').split('→')], label)
            if chart:
                return chart
        if not label:
            continue
        labels = []
        for key, detail in entries[i:i+7]:
            step = STEP.match(key)
            if not step:
                break
            if step[1] not in (str(len(labels)+1), '一二三四五六七'[len(labels)]):
                labels.clear()
                break
            labels.append(step[2] or re.split(r'[。；：，\n]',detail,1)[0].strip())
        chart = overview(i, labels)
        if chart:
            return chart
    if ORDER.search(heading):
        labels = [key for key, _ in entries]
        if all(ACTION.match(key) for key in labels):
            return overview(0, labels)
    for topic, stages in PATHS:
        if not re.search(topic, heading):
            continue
        ranks = [next((n for n, pattern in enumerate(stages) if re.match(pattern, key)), -1) for key, _ in entries]
        for i, rank in enumerate(ranks):
            if rank < 0:
                continue
            end = i+1
            while end < len(ranks) and ranks[end] > ranks[end-1]:
                end += 1
            chart = overview(i, [key for key, _ in entries[i:end]])
            if chart:
                return chart
    return []


def diagrams(req, index, section, heading):
    """Return a sequence of page-sized groups, or leave the entire section intact."""
    if (not req.handout
            or str(index) in req.layouts or section.reviewStyle != 'smart'
            or section.passage or section.columns or section.reading or section.readingKey or section.pictures
            or req.has_item_edits(index)
            or any(i.options or i.figure or i.answer or i.explanation or i.score or i.cells for i in section.items)):
        return []
    entries = []
    for item in section.items:
        match = LABEL.fullmatch(item.text.strip())
        if not match or len(match[3]) > 60 or any(c in item.text for c in ('$', '**', '\n', '\r', '\t')):
            return local_chart(section.items, heading)
        entries.append((match[1] or match[2], match[3]))

    kind = choose(entries, heading)
    if not kind:
        return local_chart(section.items, heading)
    # Balance long lists instead of leaving a single point on the next page.
    # A long sequence keeps its visual language and numbering across page breaks.
    length = len(entries)
    compact = kind == 'route' and all(len(body) <= 24 for _, body in entries)
    capacity = 10 if compact else 6
    groups = (length + capacity - 1) // capacity
    size, extra = divmod(length, groups)
    result = []
    start = 0
    for group in range(groups):
        end = start + size + (group < extra)
        chunk = entries[start:end]
        result.append(Diagram(kind, chunk, start))
        start = end
    return result


def plan(req):
    """Reserve space for the clearest examples before rendering either format."""
    if not req.handout:
        return {}
    candidates = {}
    sections = req.material.sections
    for index, section in enumerate(sections, 1):
        edit = req.edits.get(f'{index}.heading')
        if edit and (edit.deleted or edit.text is not None):
            continue
        charts = diagrams(req, index, section, section.heading)
        if charts:
            kind = charts[0].kind
            priority = 2 if kind in ('radial', 'grid', 'tree', 'index') else 1 if kind == 'checklist' else 0
            candidates.setdefault((index-1)//4, []).append((priority, index, charts))
    budget = (len(sections) + 3) // 4
    selected = {}
    seen = set()
    # Give each part of the manuscript a first choice before spending spare
    # capacity on a second diagram near the beginning.
    ranked = [(rank, *candidate) for group in candidates.values()
              for rank, candidate in enumerate(sorted(group))]
    for _, _, index, charts in sorted(ranked):
        if len(charts) > budget or index-1 in selected or index+1 in selected:
            continue
        signature = tuple(entry for chart in charts for entry in chart.entries)
        if signature in seen or any(selected[k][0].kind == charts[0].kind for k in (index-2, index+2) if k in selected):
            continue
        seen.add(signature)
        selected[index] = charts
        budget -= len(charts)
        if not budget:
            break
    return selected


def svg(chart, color):
    ink = INK if color else '#202020'
    parts = []
    def rect(x,y,w,h,c,r=12,opacity=1):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}" fill-opacity="{opacity}" stroke="{c}" stroke-opacity=".45"/>')
    def text(x,y,t,size=16,c=ink,bold=False,center=False):
        parts.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{"middle" if center else "start"}">{escape(t)}</text>')
    def path(d,c,w=3,fill='none'):
        parts.append(f'<path d="{d}" fill="{fill}" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
    def book(x,y):
        parts.append(f'<g transform="translate({x} {y})">')
        sun = '#ea9944' if color else '#777'
        parts.append(f'<circle cy="-12" r="22" fill="{sun}"/>')
        path('M0 -44v-9 M-29 -32l-6 -7 M29 -32l6 -7',sun,4)
        path('M-42 -8 Q-20 -10 0 4 Q20 -10 42 -8 V24 Q20 22 0 34 Q-20 22 -42 24 Z',ink,2,ink)
        path('M-37 -15 Q-15 -13 0 0 Q15 -13 37 -15 V16 Q16 17 0 27 Q-16 17 -37 16 Z M0 0 V27',ink,2,'white')
        path('M-29 -4l18 7 M-29 5l18 7 M29 -4l-18 7 M29 5l-18 7', ink,1.5)
        parts.append('</g>')

    def finish(height):
        return (f'<svg class="guide-map" xmlns="http://www.w3.org/2000/svg" width="680" height="{height}" '
                f'viewBox="0 0 680 {height}" style="font-family:PingFang SC,Microsoft YaHei,sans-serif">'
                + ''.join(parts) + '</svg>')

    def accent(i):
        return COLORS[(i + chart.start) % len(COLORS)] if color else '#444'

    def paragraph(x, y, lines):
        for j, line in enumerate(lines):
            text(x, y + j * 24, line)

    kind = chart.kind
    if kind == 'overview':
        if chart.caption:
            text(5, 19, chart.caption, 17, ink, True)
        top = 31 if chart.caption else 4
        width = 678 // len(chart.entries)
        labels = [wrap(k, (width-30)//16) for k, _ in chart.entries]
        height = 24 + 22 * max(map(len, labels))
        for i, lines in enumerate(labels):
            x = 2 + width*i
            c = accent(i)
            rect(x, top, width-22, height, c, 8, .08)
            y = top + height//2 + 6
            for j, line in enumerate(lines):
                text(x+(width-22)//2, y+22*j-11*(len(lines)-1), line, 16, c, True, True)
            if i+1 < len(labels):
                path(f'M{x+width-17} {y-6} h12 m-5 -5 l5 5 -5 5', ink, 2)
        return finish(top+height+4)

    if kind == 'flow':
        # The labels form one continuous horizontal arrow. The explanations
        # below the arrow retain the same left-to-right order.
        width = 672 // len(chart.entries)
        rows = [wrap(v, (width-24)//16) for _, v in chart.entries]
        h = 70 + 24 * max(map(len, rows))
        for i, (label, _) in enumerate(chart.entries):
            x = 3 + width*i
            c = accent(i)
            path(f'M{x} 4 h{width-16} l12 20 -12 20 H{x} l12 -20 Z', c, 1, c)
            text(x+width//2, 30, label, 16, 'white', True, True)
            if i:
                path(f'M{x} 57 V{h-5}', '#c3d4d2' if color else '#bbb', 1)
            for j, line in enumerate(rows[i]):
                text(x+10, 74+j*24, line, 15)
        return finish(h)

    if kind in ('compare', 'grid'):
        # Pair only parallel points. A comparison has facing panels and a split
        # marker, while categories use a compact two-column reference grid.
        compare = kind == 'compare'
        y = 4
        for pair in range(0, len(chart.entries), 2):
            lines = [wrap(v, 17) for _, v in chart.entries[pair:pair+2]]
            h = 62 + 24 * max(map(len, lines))
            for col, row in enumerate(lines):
                i = pair + col
                label = chart.entries[i][0]
                x = 3 + col * 346
                c = accent(i)
                if compare:
                    rect(x, y, 328, h, c, 9, .055)
                    rect(x, y, 328, 40, c, 8)
                    text(x+164, y+27, label, 18, 'white', True, True)
                else:
                    path(f'M{x+3} {y+5} h319', c, 3)
                    path(f'M{x+14} {y+28} l6 -6 6 6 -6 6 Z', c, 1, c)
                    text(x+36, y+35, label, 18, c, True)
                paragraph(x+16, y+65, row)
            if compare:
                rect(320, y+1, 40, 38, ink, 19)
                path(f'M329 {y+20} h22 m-6 -6 l6 6 -6 6 M335 {y+14} l-6 6 6 6', 'white', 2)
            y += h + 7
        return finish(y)

    if kind in ('route', 'ladder', 'timeline', 'checklist', 'index', 'cause'):
        y = 6
        last = len(chart.entries) - 1
        for i, (label, body) in enumerate(chart.entries):
            c = accent(i)
            number = f'{chart.start+i+1:02}'
            more = i != last
            if kind in ('index', 'checklist', 'timeline'):
                lines = wrap(body, 24)
                h = 26 + len(lines)*24
                mid = y + h//2
                if kind == 'timeline':
                    path(f'M23 {y if i else mid} V{y+h if more else mid}', ink, 2)
                    rect(15, mid-8, 16, 16, c, 8)
                    path(f'M36 {mid} h12', c, 2)
                elif kind == 'checklist':
                    rect(12, mid-11, 22, 22, c, 4, .03)
                    path(f'M12 {mid-7} q0 -4 4 -4 h14 q4 0 4 4 v14 q0 4 -4 4 h-14 q-4 0 -4 -4 Z', c, 1.8)
                else:
                    rect(5, y+3, 230, h-6, c, 5, .085)
                    path(f'M7 {y+5} v{h-10}', c, 4)
                text(56 if kind != 'index' else 22, mid+6, label, 17, c, True)
                paragraph(255, mid+6-12*(len(lines)-1), lines)
                if more and kind != 'timeline':
                    path(f'M245 {y+h} H673', '#bbc7c5' if color else '#aaa', 1)
                y += h
            elif kind == 'ladder':
                x = 5 + i*30
                lines = wrap(body, (620-x)//16)
                h = 48 + len(lines)*24
                path(f'M{x} {y+h} V{y} H674', c, 3)
                rect(x, y, 49, 35, c, 3)
                text(x+24, y+24, number, 17, 'white', True, True)
                text(x+64, y+26, label, 18, c, True)
                paragraph(x+15, y+57, lines)
                y += h
            elif kind == 'cause':
                lines = wrap(body, 26)
                h = 28 + len(lines)*24
                rect(4, y, 671, h, c, 9, .065)
                rect(4, y, 199, h, c, 9)
                text(103, y+h//2+6, label, 17, 'white', True, True)
                paragraph(221, y+32, lines)
                y += h
                if more:
                    path(f'M103 {y+3} v16 m-6 -6 l6 6 6 -6', ink, 2)
                    y += 23
            else:
                inline = len(body) <= 24
                lines = wrap(body, 34)
                h = 57 if inline else 53 + len(lines)*24
                if more:
                    path(f'M32 {y+36} V{y+h+3}', c, 2)
                    path(f'M27 {y+h-7} l5 6 5 -6', c, 2)
                rect(12, y, 40, 40, c, 20)
                text(32, y+27, number, 16, 'white', True, True)
                text(74, y+25, label, 18, c, True)
                paragraph(263 if inline else 74, y+(25 if inline else 53), lines)
                y += h
        return finish(y+5)
    limit = {'radial': 13, 'steps': 10}.get(kind, 31)
    lines = [wrap(body, limit) for _, body in chart.entries]
    longest = max(map(len, lines))
    if kind == 'radial':
        card = 92 + 24 * (longest - 1)
        height = 2 * card + 28
        for x in (264, 416):
            for y in (3 + card//2, height - 3 - card//2):
                path(f'M{x} {y} Q340 {y} 340 {height//2}',ink,2)
        book(340, height//2 + 6)
    elif kind == 'steps':
        height = 143 + 24 * (longest - 1)
        path('M110 26 H570',ink,2)
    else:
        offsets = [0]
        for row in lines:
            offsets.append(offsets[-1] + 74 + 24 * (len(row) - 1))
        height = offsets[-1]
        mid = height//2
        for start, end in zip(offsets, offsets[1:]):
            y = (start + end)//2
            path(f'M57 {mid} C104 {mid} 76 {y} 122 {y}',ink,2)
        book(51,mid+6)
    for i,(label,_) in enumerate(chart.entries):
        c = accent(i)
        if kind == 'radial':
            x,y = 3+411*(i%2), 3+(card+22)*(i//2)
            rect(x,y,263,card,c,16,.06)
            rect(x+12,y+12,202,35,c,17)
            text(x+28,y+36,label,18,'white',True)
            left,top = x+16,y+73
        elif kind == 'steps':
            x = 4+i*228
            rect(x,26,216,height-29,c,15,.06)
            rect(x+84,2,48,48,c,24)
            text(x+108,33,f'{i+1:02}',19,'white',True,True)
            text(x+108,83,label,18,c,True,True)
            left,top = x+12,119
        else:
            y = 4+offsets[i]
            rect(119,y,558,offsets[i+1]-offsets[i]-8,c,13,.06)
            text(136,y+24,label,17,c,True)
            left,top = 136,y+50
        paragraph(left, top, lines[i])
    return finish(height)
