"""Subject guidance for Chinese-language teaching products in the workshop."""
import re


_SUBJECT = re.compile(r"语文|汉语|汉字|拼音|字词|识字|看图写话|习作|作文|现代文|文言文|古诗|古文|诗词|名著|病句|记叙文|议论文|说明文|散文|整本书阅读|阅读理解|阅读实战|阅读训练|阅读练习|小说阅读|阅读精练|阅读鉴赏")
_OTHER = re.compile(r"英语|英文|数学|物理|化学|生物|地理|历史|道德与法治|日语|法语")


def is_chinese(context, file_name="", instruction=""):
    brief = context.get("策划要求", {})
    title = context["商品"]
    if _OTHER.search(title) and "语文" not in title and "语文" not in file_name:
        return False
    for text in (file_name, title, instruction, brief.get("goal", ""),
                 brief.get("extra", ""), brief.get("audience", "")):
        if "语文" in text:
            return True
        if _OTHER.search(text):
            return False
        if _SUBJECT.search(text):
            return True
    return False


HANDOUT_PLAN = """仅对阅读、写作和古诗文的 document 讲义，在对应文件的 instruction 写清要讲透的问题、所用实例和关键联系，如从哪些细节推断人物、改句解决什么问题、诗中意象怎样传情。按需选用，不规定图数、图形或固定栏目，不为排版新增文件或章节。"""
HANDOUT_OUTLINE = """
将制作要求中的实例和关键联系落实到对应章的 focus。章名点明具体内容，仅在全章确为操作步骤、修改对照或一词多义时才这样命名。长篇讲解保持完整，不为配图拆章，天然简短的对照无需凑字。"""
HANDOUT_ITEMS = """以自然段讲透依据与推理。确有连续操作时，每步单独写入一个 item.text，如“【第一步 圈题眼】具体讲解”，依次编号，动作名不超过6字，详细示范照常展开。也可在长章中用一条“【审题步骤】圈题眼→辨限制→定立意”概括已有过程，两种写法选一。并列知识、原文和范文不套步骤，不凑图、不压缩正文。多列比较按需用表格，单组改句对照用相邻两条。"""
HANDOUT_EXAMPLES = {
    '阅读理解': '保留完整选文。梳理情节时用真实时间或阶段作标签；分析人物时结合细节展开讲解。',
    '写作': '保留完整范文。同一句的修改对照只用【修改前】【修改后】，修改理由在讲解中说清。',
    '古诗文': '原诗保留分行，文言原译逐句对应。鉴赏结合诗句讲清意象和情感，一词多义可按义项配语境。',
}


def handout_applies(scope):
    return (scope['subject'] == '语文'
            and (scope['topic'] in HANDOUT_EXAMPLES or (scope['scene'] == '商品策划' and not scope['topic']))
            and not re.search(r'纯文本|只用自然段|不要标签|不加标签|不用标签', scope['hints']))


PLAN = """
语文商品策划：先确定学段、使用场景和学生具体卡在哪里，再选能检验进步的任务。低年级重识读与表达，高年级重概括与段落，初高中逐步增加证据分析、比较与论证。以用户实际要求为准。
每份制作要求 写清训练点、材料类型与适龄篇幅、任务量、学生要完成的动作和评价依据。不同文件分工明确，按需组合，不固定配齐讲义、练习、答案、范文。
多篇阅读避免题材、情节、结尾和题型雷同。不规定段号或留行数。阅读按文体选能力点，如记叙文用细节推断人物，说明文辨析限定词，议论文梳理论点与证据。题量服从材料，不让每篇机械覆盖所有考点。
写作按需求选择审题、选材、构思、片段修改或整篇评价。讲评要有具体修改对照，不靠堆范文和万能开头。
古诗文区分诵读、词句理解与鉴赏；字词病句放入语境；整本书阅读围绕具体情节和证据组织。未指定教材时不声称同步某册某课。
独立答案册应从练习原稿中提取，原稿需包含评分点和解析。避免承诺自动批改、特殊格纸或未提供的插图。
"""

WRITE = """
语文原稿：按指定学段、文体和本文件目标选择下列适用规则，不添加无关板块。讲义和范例展示方法、具体示例和易错辨析，必读正文不要放进参考答案。
阅读题组：每篇选文与对应练习组成一组，标题含篇名，完整呈现原文。多则材料分别标号。不得只给梗概、写“原文略”或引用不存在的段落、图表。依据文本设问，核对题干引用与原文逐字一致。
写作：给具体情境、对象和任务。讲评展示原句、修改句及表达效果；练习提供可行构思和分档评价依据，允许不同立意，不把示例当唯一答案。原创示例不冒称考场真文。
基础练习：拼音对准书写位置，选词填空给全词库，仿写提供例句。未提供图时不出看图题。半命题作文预留补题空位。
古诗文保留分行，默写处留空，注释与原文对应，断句明确范围。核对篇名、作者、原句、释义，区分原文与改写，不编造名句、出处或真题。字音字形、成语和病句用完整语境，核对多音字与可接受的多种改法。
"""

EXERCISE = """
每题给出可直接核对的参考答案，解析写明依据和推理。阅读主观题指出段落、关键词句及其与结论的关系；开放题给示例、可接受的替代表述和判分边界。要求计分时在题干标分，解析逐点赋分并核对总分。选择题解析说明干扰项错因。题干、篇名和小节标题不得提前给出答案。
"""

READING = """
语文阅读：自然段换行，尊重原文。未标段号时可引用自然段或原句。不要让学生重复标号。
现代文按自然段组织，诗歌、文言文、书信、通知等保留各自的文体格式。导读、备选词和知识点与选文分开。
篇名不泄题。多篇选文兼顾题材、叙事方式、情感与难度变化。逐字核对引文、段落和设问依据。无实际加点、画线时直接引用目标字句。
多个独立小问各占一行，依次编号，参考答案和解析与小问逐一对应。只有一问时不用小问编号。
简答篇幅与设置的书写区相匹配，勿写留行要求或自行画整行横线。填空在题干用足够长的下划线，按预计答案长度设置。选择、判断提供（　　）。
"""

COMPOSITION = re.compile(r'作文|习作|写作(?!手法|技巧|特色|方法|特点|意图|背景|思路|目的|指导)|看图写话')
_SPECIAL = re.compile('古诗|诗歌|诗词|文言|古文|书信|通知|邀请函|现代诗|诗选')
_READING = re.compile('阅读|记叙文|议论文|说明文|散文|小说|现代文|文言文|诗词鉴赏|古诗鉴赏')
_INSTRUCTION = re.compile(r'^(?:【?(?:作答指令|阅读提示|答题要求|导读|提示|注释|作者)】?[：: ]?|请?阅读(?:下面|下列|短文|文章)|材料[一二三四五六七八九十1-9]|《[^》]+》$|【[^】]+】$)')
_MAIN = re.compile(r'^\s*(?:第\s*\d+\s*题(?:[：:、.]|\s+)|\d+[．、]|\d+\.(?!\d))\s*')
_SUB = re.compile(r'^[（(]\s*\d+\s*[）)](?!\s*分)')


def prepare(section, title, chinese):
    """Classify only Chinese reading exercises, including older workshop drafts."""
    if (not chinese or not section.passage.strip() or section.columns or section.pictures
            or COMPOSITION.search(section.heading)):
        section.reading = ''
        return
    if not section.reading:
        if re.search('导读|方法指导|知识点|选项池|写作指导|答题技巧', section.heading):
            return
        if not _READING.search(title + section.heading) and '《' not in section.heading:
            return
    if _SPECIAL.search(section.heading) or (not section.reading and _SPECIAL.search(title)):
        section.reading = 'other'
    elif not section.reading:
        section.reading = 'prose'
    passage = section.passage
    if re.search(r'(?m)^\s*①', passage):
        passage = re.sub(r'先?在原文标出段(?:落)?序(?:号)?[①-⑳—–至~～\-]*[，,；;]?', '', passage)
    section.passage = re.sub(r'(?m)^【?作答指令】?[：:]?[。 ]*$', '', passage).strip('\n')
    for item in section.items:
        item.text = _MAIN.sub('', item.text)
        if '→' in item.text or '线索链' in item.text:
            item.text = re.sub(r'（([甲乙丙丁])）(?![ \t]*[_＿])', r'（\1）____________', item.text)
            item.text = re.sub(r'(?<=[）)])_{2,8}(?=\s*(?:→|[。；;]|$))', '____________', item.text)
        if not item.options:
            item.text = re.sub(r'\n[ \t]*[_＿]{12,}[ \t]*(?=\n|$)', '', item.text)
        parts = split_parts(item.text) if not item.options else None
        if (not parts and re.match(r'^[（(]1[）)](?!\s*[_＿→])', item.text)
                and not re.search(r'[（(]2[）)]', item.text)):
            for field in ('text', 'answer', 'explanation'):
                setattr(item, field, re.sub(r'^[（(]1[）)]\s*', '', getattr(item, field)))
        if parts:
            intro, questions = parts
            item.text = '\n'.join(filter(None, [intro, *questions]))
            for field in ('answer', 'explanation'):
                value = getattr(item, field)
                lines = value.strip().splitlines()
                if len(lines) == len(questions):
                    setattr(item, field, '\n'.join(f'（{n}）{_SUB.sub("", s.strip())}'
                                                   for n, s in enumerate(lines, 1)))


def _is_passage_title(line, heading, body):
    if re.fullmatch(r'《[^》]+》', line):
        return True
    # A section heading may quote only the main title, omitting the subtitle.
    main = line.partition('——')[0].strip()
    if any(name and (name == heading or f'《{name}》' in heading) for name in (line, main)):
        return True
    # Older drafts sometimes have a generic heading and a title before paragraph ①.
    return (body.startswith('①') and len(line) <= 40 and not _INSTRUCTION.match(line)
            and not re.match(r'[①-⑳（(\d]', line)
            and not re.search(r'[。！？；：，,.!?;:]', line))


def paragraphs(section):
    lines = section.passage.splitlines()
    before_body = section.reading == 'prose'
    for index, line in enumerate(lines):
        text = line.strip()
        if before_body and text:
            if re.match(r'^【?(?:作答提示|作答指令|阅读提示|答题要求|导读)】?[：: ]?', text):
                yield 'passage', line
                continue
            before_body = False
            following = next((s.strip() for s in lines[index+1:] if s.strip()), '')
            if following and _is_passage_title(text, section.heading, following):
                yield 'passage-title', text
                continue
        prose = section.reading == 'prose' and text and not _INSTRUCTION.match(text)
        yield ('prose', line.lstrip()) if prose else ('passage', line)


def split_parts(text):
    # Restrict automatic splitting to explicit markers or separate question lines.
    if re.search(r'[（(]1[）)].*?[（(]2[）)]', text) and not re.search(r'[_＿]|→', text):
        text = re.sub(r'(?<!^)(?<!\n)(?=[（(]\d+[）)])', '\n', text)
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    marked = [k for k, s in enumerate(lines) if _SUB.match(s)]
    if re.search(r'[_＿]{2,}|→', text) or re.search(r'(?:^|\s)A[.．、]', text):
        return None
    if len(marked) >= 2:
        starts = marked
    elif len(lines) >= 2 and all(s.endswith(('？', '?')) for s in lines[-2:]):
        starts = [k for k, s in enumerate(lines) if s.endswith(('？', '?'))]
    else:
        return None
    questions = []
    for n, start in enumerate(starts, 1):
        part = '\n'.join(lines[start:starts[n] if n < len(starts) else None])
        questions.append(f'（{n}）' + _SUB.sub('', part).lstrip())
    return '\n'.join(lines[:starts[0]]), questions


def answer_space(text, options, layout):
    if not layout.lines or options or re.search(r'(?:^|\s)A[.．、]|[（(]\s*[）)]|_{2,}|＿{2,}|在文中(?:画|圈|标)', text):
        return 0
    if re.search('综合|结合全文|分别|两个方面|三个方面|联系生活|谈谈|至少两点', text):
        return layout.maximum
    if re.search('赏析|分析|作用|理由|概括|为什么|说明依据|好处|理解|含义', text):
        return layout.analysis
    return layout.simple


def display_numbers(text, layout):
    if layout.numbering == 'full':
        return text
    def replace(match):
        if layout.numbering == 'none':
            return match[1]
        n = int(match[2])
        if layout.numbering == 'circle' and 1 <= n <= 20:
            return match[1] + chr(0x245f + n)
        return match[1] + f'({n})'
    return re.sub(r'(?m)^([0-9]{1,3}\. |)（([0-9]{1,3})）', replace, text)
