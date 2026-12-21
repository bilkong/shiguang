"""Keep paper structure, numbering and scoring under teacher control."""

import re
from fastapi import HTTPException
from .models import Material, RequestData

PLAN_PROMPT = """严格逐项执行 plan，禁止自行合并、改名、调序或增加大题。每项对应一个 section，heading 原样复制，不加序号和分值。count 是 items 数量，每小题独立一个 item，points 是整道大题的分数。程序将按 scores 依次赋分，请按各题分值设计难度和评分要点，省略 item.score。不要在题干写题号、分值或答案。
题型必须符合 heading。选择题题干保留（　　），在该 item 的 options 字段返回四个不同的选项字符串数组，不要写字母序号，不能混入其他题型。填空题用 ______ 标出空位，看拼音写词语每题一个词。阅读题或完形填空必须在 section 的 passage 字段写出完整原创材料，items 只写针对材料的问题，每道阅读小题单列。每道习作的情境、题目、字数和分行要求放在同一 item.text，附示例与评分标准。"""


def check_plan(req: RequestData):
    if req.plan is None:
        return
    if req.mode != "智能出卷" or sum(p.points for p in req.plan) != req.score:
        raise HTTPException(422, "请检查试卷结构，大题合计分值须与试卷总分一致。")
    if any(not p.heading.strip() or p.points < p.count for p in req.plan):
        raise HTTPException(422, "请填写每道大题的题型，并为每小题至少分配 1 分。")


def apply_plan(req: RequestData, doc: Material):
    if not req.plan:
        return
    if len(doc.sections) != len(req.plan):
        raise ValueError(f"需要 {len(req.plan)} 道大题，收到 {len(doc.sections)} 道")
    for n, (part, section) in enumerate(zip(req.plan, doc.sections), 1):
        title = part.heading.strip()
        if section.heading.strip() != title or len(section.items) != part.count:
            raise ValueError(
                f"第 {n} 大题应为「{title}」{part.count} 小题，实际为「{section.heading[:32]}」{len(section.items)} 小题"
            )
        section.heading = title
        if ("阅读" in title or "完形填空" in title) and not section.passage.strip():
            raise ValueError(f"第 {n} 大题缺少阅读材料 passage")
        for index, (item, points) in enumerate(zip(section.items, part.scores()), 1):
            item.score = points
            if "选择" in title and "非选择" not in title or item.options:
                options = [
                    re.sub(r"^[A-D][.、．:：]\s*", "", v.strip()) for v in item.options
                ]
                if len(options) != 4 or len(set(options)) != 4 or not all(options):
                    raise ValueError(
                        f"第 {n} 大题第 {index} 小题需要四个不同的 options 选项"
                    )
                item.options = options
            if (
                not item.text.strip()
                or not item.answer.strip()
                or not item.explanation.strip()
            ):
                raise ValueError(f"第 {n} 大题第 {index} 小题缺少题干、答案或解析")
    suffix = "" if req.kind.endswith(("卷", "练习")) else "卷"
    doc.title = f"{req.grade}{req.subject}{req.volume} · {req.kind}{suffix}"


def heading(number, section):
    digits = "零一二三四五六七八九"
    tens, ones = divmod(number, 10)
    index = ((digits[tens] if tens > 1 else "") + "十" if tens else "") + (
        digits[ones] if ones else ""
    )
    values = [item.score for item in section.items]
    detail = (
        f"，每题 {values[0]} 分" if len(set(values)) == 1 and len(values) > 1 else ""
    )
    return (
        f"{index}、{section.heading}（{len(values)} 小题{detail}，共 {sum(values)} 分）"
    )
