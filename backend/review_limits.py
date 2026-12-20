"""Bound review generation while keeping questions, answers and table rows intact."""
import json
import re

from fastapi import HTTPException

from .models import Material, Section

MAX_CHARS = 22000
MAX_TOKENS = 8192
MAX_RAW = 16000  # Includes JSON syntax, escapes and field names.
MAX_SECONDS = 1200

FOCUS = f"""
按重要性从高到低组织，挑选最值得掌握的核心考点和高频易错点，讲清关键方法和易错原因。
即使范围为全册，也只精选有代表性的内容，不逐课罗列。不写目录、复习计划、开场白、长篇原文或重复总结。
按需配少量典型例子或练习，答案和简短解析紧跟题目，不另出练习集。
按实际范围灵活分节。单个知识点简明讲透即可，单元或专题建议 1000–1800 字，期中、期末、全册、中考等综合复习全篇目标约 20000 字。
按用户指定的范围和篇幅调整，不凑字数。包括标题、表格、答案与解析在内不超过 {MAX_CHARS} 字。
各节先写标题和适用的列名，最后写 items，优先保证每条完整。"""

FIRST_BATCH = """
先写整份资料的 title，再写顶层字段 batches（按顺序列出各批主题的字符串数组，含本批），最后写 sections。
综合复习请规划 5 批互补的主题，每批约 4000 字，本次只写第一批的完整内容。各批内自由分节，不在正文标注批次。
若用户要求较短或范围小，按需减少批次，单元、单个知识点通常一次写完，batches 写空数组。"""


def review_batches(raw):
    try:
        data, _ = json.JSONDecoder().raw_decode(raw, raw.index("{"))
    except ValueError:
        return []
    topics = data.get("batches") if isinstance(data, dict) else None
    if not isinstance(topics, list) or not all(isinstance(t, str) and t.strip() for t in topics):
        return []
    return list(dict.fromkeys(t.strip()[:200] for t in topics))[:5]


def partial_section(tail, decoder):
    """A long first table may hit the limit before the section itself closes."""
    match = re.search(r'"items"\s*:\s*\[', tail)
    if not match:
        return None
    section = json.loads(tail[:match.end()] + "]}")
    tail = tail[match.end():].lstrip()
    while tail.startswith("{"):
        try:
            item, end = decoder.raw_decode(tail)
        except ValueError:
            break
        section["items"].append(item)
        tail = tail[end:].lstrip()
        if not tail.startswith(","):
            break
        tail = tail[1:].lstrip()
    return Section.model_validate(section) if section["items"] else None


def completed_sections(raw):
    """Recover only closed JSON objects when a provider cuts off mid-section."""
    match = re.search(r'"sections"\s*:\s*\[', raw)
    if not match:
        raise ValueError("missing sections")
    prefix = json.loads(raw[:match.end()] + "]}")
    tail = raw[match.end():].lstrip()
    decoder = json.JSONDecoder()
    while tail.startswith("{"):
        try:
            section, end = decoder.raw_decode(tail)
            prefix["sections"].append(Section.model_validate(section))
        except json.JSONDecodeError:
            if not prefix["sections"]:
                section = partial_section(tail, decoder)
                if section:
                    prefix["sections"].append(section)
            break
        except ValueError:
            break
        tail = tail[end:].lstrip()
        if not tail.startswith(","):
            break
        tail = tail[1:].lstrip()
    return Material.model_validate(prefix)


def concise_review(raw):
    # Only stream transport needs a cut-off. Parse complete JSON responses as
    # received, since escaped Chinese characters can take six bytes each.
    reduced = False
    try:
        start = raw.index("{")
        data, _ = json.JSONDecoder().raw_decode(raw, start)
        doc = Material.model_validate(data)
    except ValueError:
        try:
            doc = completed_sections(raw[raw.index("{"):])
            reduced = True
        except ValueError:
            raise HTTPException(422, "未收到完整的复习小节，已停止生成。请缩小范围后重试。")

    return limit_review(doc, reduced)


def limit_review(doc, reduced=False):
    remaining = MAX_CHARS - len(doc.title)
    sections = []
    for section in doc.sections:
        header = sum(map(len, [section.heading, section.caption, section.passage, *section.columns]))
        items = []
        for item in section.items:
            size = sum(map(len, [item.text, *item.cells, *item.options, item.answer, item.explanation]))
            cost = size + (0 if items else header)
            if cost > remaining:
                reduced = True
                break
            remaining -= cost
            items.append(item)
        if items:
            sections.append(section.model_copy(update={"items": items}))
    if not sections:
        raise HTTPException(422, "单条复习内容过长，已停止生成。请指定更小的知识点后重试。")
    return doc.model_copy(update={"sections": sections}), reduced
