"""Shared review table content for PDF and editable Word exports."""
import re
from html import escape

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from .layout import PAPER, margins

EMPHASIS = re.compile(r"\*\*(.+?)\*\*", re.S)
TABLE_CSS = """
.review {width:100%; table-layout:fixed; border-collapse:collapse; font-size:10pt;
  line-height:1.5; margin-bottom:12pt; white-space:pre-wrap; overflow-wrap:anywhere}
.review caption {font-size:12pt; padding:4pt 0; break-after:avoid}
.review th,.review td {border:1px solid #222;padding:4pt 5pt;vertical-align:middle}
.review th {background:#ddd;text-align:center;font-weight:bold}
.review td:first-child {text-align:center}
.review thead {display:table-header-group;break-after:avoid}
.review tr {break-inside:avoid}
.review svg {max-width:100%;height:auto}
.review .katex {font-size:1em}
"""


def table_data(section):
    headers = section.columns
    if not headers:
        headers = ["序号", "复习内容"]
        if any(i.answer or i.explanation for i in section.items):
            headers.append("答案与解析")
    records = []
    for n, item in enumerate(section.items, 1):
        body = item.text + "".join(f"\n{chr(65 + j)}. {v}" for j, v in enumerate(item.options))
        solution = "\n".join(v for v in (item.answer, item.explanation) if v)
        if section.columns:
            cells = [body, *item.cells]
            if solution:
                cells[-1] += "\n" + solution
        else:
            cells = [str(n), body]
            if len(headers) == 3:
                cells.append(solution)
        records.append((cells, item.figure))
    if section.columns:
        widths = {2: [27, 73], 3: [19, 40, 41], 4: [18, 26, 35, 21]}[len(headers)]
    else:
        widths = [10, 90] if len(headers) == 2 else [10, 50, 40]
    return headers, widths, records


def html_table(section, caption, rich, figure):
    headers, widths, records = table_data(section)
    out = ['<table class="review"><caption>', escape(caption), '</caption><colgroup>']
    out.extend(f'<col style="width:{w}%">' for w in widths)
    out.append('</colgroup><thead><tr>')
    out.extend(f'<th>{escape(h)}</th>' for h in headers)
    out.append('</tr></thead><tbody>')
    for values, fig in records:
        out.append('<tr>')
        for col, value in enumerate(values):
            text = "".join(f"<strong>{rich(t)}</strong>" if i % 2 else rich(t)
                           for i, t in enumerate(EMPHASIS.split(value)))
            out.append(f'<td>{text}{figure(fig) if fig and col == 1 else ""}</td>')
        out.append('</tr>')
    return "".join(out) + '</tbody></table>'


def word_table(doc, req, section, caption, write_text, draw):
    headers, widths, records = table_data(section)
    label = doc.add_paragraph()
    label.alignment = 1
    label.paragraph_format.keep_with_next = True
    label.add_run(caption).font.size = Pt(12)
    table = doc.add_table(rows=0, cols=len(headers))
    table.style = "Table Grid"
    table.autofit = False
    columns = 1 if req.paper == "A4" else 2
    width = (PAPER[req.paper][0] - margins(req)) / columns - 16
    for column, percent in zip(table.columns, widths):
        column.width = Mm(width * percent / 100)
    for n, (values, fig) in enumerate([(headers, None), *records]):
        row = table.add_row()
        props = row._tr.get_or_add_trPr()
        if not n:
            props.append(OxmlElement("w:tblHeader"))
        if max(map(len, values)) < 350:
            props.append(OxmlElement("w:cantSplit"))
        for col, (cell, value) in enumerate(zip(row.cells, values)):
            cell.width = table.columns[col].width
            cell.vertical_alignment = 1
            p = cell.paragraphs[0]
            p.alignment = 1 if not n or not col else 0
            fmt = p.paragraph_format
            fmt.keep_with_next = not n
            fmt.line_spacing = 1.2
            fmt.space_before = fmt.space_after = Pt(3)
            if not n:
                shading = OxmlElement("w:shd")
                shading.set(qn("w:fill"), "DBEFE9" if req.handout and req.color else "DDDDDD")
                cell._tc.get_or_add_tcPr().append(shading)
            for index, part in enumerate(EMPHASIS.split(value)):
                for run in write_text(p, part):
                    run.font.size = Pt(10)
                    run.bold = not n or bool(index % 2)
                    if req.color and req.handout and (not n or not col or index % 2):
                        run.font.color.rgb = RGBColor.from_string('126960')
                    elif req.color and index % 2:
                        run.font.color.rgb = RGBColor.from_string("B42318")
            if fig and col == 1:
                p.add_run().add_picture(draw(fig), width=Mm(min(60, width * widths[col] / 100 - 6)))
