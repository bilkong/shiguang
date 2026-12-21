"""Conservative scoping of explicitly enumerated daily production instructions."""
import re


SCHEDULE = re.compile(r'((?:日程与篇目|日程安排|每日安排|每日主题|每日任务|日程)[：:])([^。\n]+)')
TABLES = re.compile(r'梳理表[一二两三四五六七八九十\d]+张[：:]([^，。\n]+)(，各[^。\n]+)')
CHAPTERS = re.compile(r'(?:需长稿，)?请分章，[0-9]+个互补主题[：:]([^。\n]+)')


def entries(text, separator):
    rows = {}
    for part in text.split(separator):
        match = re.fullmatch(r'\s*第\s*(\d+)\s*天(?!\s*[至到—–~-]).+', part)
        if not match or int(match[1]) in rows:
            return {}
        rows[int(match[1])] = part
    return rows


def scope(instruction, days):
    start, end = days
    selected = range(start, end + 1)

    def schedule(m):
        rows = entries(m[2], '；')
        if not all(d in rows for d in selected) or any(
                re.search(r'全册|每天|每日|各天|所有|统一|第\d+天', row.split('天', 1)[-1]) for row in rows.values()):
            return m[0]
        return m[1] + '；'.join(rows[d] for d in selected)

    def chapters(m):
        kept = []
        for part in m[1].split('、'):
            match = re.fullmatch(r'第\d+章\s*[^（）]+（第(\d+)(?:[—–至~-](\d+))?天）', part)
            if not match:
                return m[0]
            if int(match[1]) <= end and int(match[2] or match[1]) >= start:
                kept.append(part)
        return '本批主题：' + '、'.join(kept) if kept else m[0]

    def tables(m):
        rows = entries(m[1], '、')
        if not rows:
            return m[0]
        kept = [rows[d] for d in selected if d in rows]
        return '梳理表：' + '、'.join(kept) + m[2] if kept else '本批无梳理表'

    text = SCHEDULE.sub(schedule, instruction)
    text = CHAPTERS.sub(chapters, text)
    return TABLES.sub(tables, text)


def item_plan(instruction, day, count):
    """Count quiz questions separately from the card and date-specific table."""
    if count:
        return count, ''
    quiz = re.search(r'每日结构[^。\n]*档案卡[^。\n]*[＋+]\s*(\d+)道小测', instruction)
    if not quiz:
        return None, ''
    tables = TABLES.search(instruction)
    rows = entries(tables[1], '、') if tables else {}
    if '梳理表' in instruction and (not rows or len(TABLES.findall(instruction)) != 1):
        return None, ''
    extra = '、梳理表1项' if day in rows else ''
    return int(quiz[1]) + 1 + int(day in rows), f'档案卡1项{extra}、小测{quiz[1]}题，按此顺序，卡表不计入小测分值'
