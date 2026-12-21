"""Apply a reversible presentation layer to a private export copy."""
import re
from typing import Literal, Annotated
from pydantic import BaseModel, Field, StringConstraints
from .models import ParagraphEdits

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=18)]
PREFIX = re.compile(r'^\s*【([^】\n]{1,22})】\s*(\S.*)$', re.S)


class Table(BaseModel):
    section: int = Field(ge=1)
    labels: list[Label] = Field(min_length=2, max_length=40)


class Plan(BaseModel):
    tables: list[Table] = Field(max_length=40)


class Layout(BaseModel):
    edits: ParagraphEdits = Field(default_factory=dict)
    standardLayout: bool = False
    templateIds: dict[str, str] | None = Field(None, max_length=500)
    mode: Literal['smart', 'text', 'table', 'ai', 'source']
    tables: list[Table] = Field(default_factory=list, max_length=40)


class PreviewRequest(BaseModel):
    version: int
    layout: Layout | None = None


def eligible(section):
    return (not section.columns and not section.pictures and 2 <= len(section.items) <= 40
            and all(not (i.figure or i.options or i.score) and len(i.text) <= 500
                    for i in section.items))


def candidates(req):
    result = {}
    remaining = 16000
    for n, section in enumerate(req.material.sections, 1):
        if not eligible(section):
            continue
        sample = [i.text[:100] for i in section.items]
        cost = sum(map(len, sample)) + 100
        if cost <= remaining and len(result) < 40:
            result[n] = {'标题': section.heading[:60], '条目': sample}
            remaining -= cost
    return result


def apply_layout(req, layout, document):
    if layout:
        req.edits = layout.edits
    if not layout or layout.mode == 'source' or req.mode != '复习资料':
        return
    req.reviewLayout = 'smart' if layout.mode == 'ai' else layout.mode
    if layout.mode == 'text' or not document:
        return
    selected = {t.section: t.labels for t in layout.tables}
    for n, section in enumerate(req.material.sections, 1):
        if not eligible(section):
            continue
        # Preserve manually edited questions when switching to automatic tables.
        if req.has_item_edits(n):
            continue
        matches = [PREFIX.match(i.text) for i in section.items]
        if layout.mode == 'ai':
            labels = selected.get(n, [])
            if len(labels) != len(section.items):
                continue
        else:
            if sum(bool(m) for m in matches) * 2 < len(matches):
                continue
            labels = [f'要点 {k}' for k in range(1, len(matches)+1)]
        section.columns = ['要点', '讲解与示例']
        section.reviewStyle = 'table'
        for item, match, label in zip(section.items, matches, labels):
            # Only move an existing prefix. AI can add a label but never replace prose.
            if match and layout.mode != 'ai':
                item.text, item.cells = match[1], [match[2]]
            else:
                item.text, item.cells = label, [item.text]
