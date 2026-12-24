from base64 import b64encode
from .illustrations import ART, picture_png
import io, re, zipfile, os, sys, shutil, threading
from html import escape
from pathlib import Path
import pymupdf as fitz
from contextlib import ExitStack
from playwright.sync_api import sync_playwright, Error as BrowserError
from docx import Document
from docx.shared import Mm, Pt, RGBColor
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
from latex2mathml.converter import convert as mathml
from mathml2omml import convert as omml
from fastapi import HTTPException
from .service import ROOT
from .models import Render
from .review import EMPHASIS, TABLE_CSS, html_table, word_table
from .exam import heading
from . import chinese_workshop as cn, templates, handout
from .layout import PAPER, SPACE, word_layout, impose, margins

KATEX = ROOT / "frontend/node_modules/katex/dist"
LOCK = threading.Lock()
MATH = re.compile(r"\$([^$\n]+)\$")


def browser_path():
    paths = [
        os.getenv("CHROME_PATH"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("chromium"),
        shutil.which("google-chrome"),
    ]
    for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.getenv(base):
            paths.extend(
                str(Path(os.environ[base]) / s)
                for s in [
                    "Google/Chrome/Application/chrome.exe",
                    "Microsoft/Edge/Application/msedge.exe",
                ]
            )
    return next((p for p in paths if p and Path(p).is_file()), None)


def figure(f):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="260" height="220" viewBox="0 0 260 220">'
    ]

    def line(x, y, u, v, c="#333"):
        parts.append(f'<path d="M{x} {y}L{u} {v}" stroke="{c}"/>')

    def label(x, y, v):
        parts.append(
            f'<text x="{x}" y="{y}" font-family="Helvetica" font-size="12">{v}</text>'
        )

    if f.type == "polygon":
        xs, ys = zip(*f.points)
        scale = min(
            200 / max(max(xs) - min(xs), 1e-9), 160 / max(max(ys) - min(ys), 1e-9)
        )
        pts = [
            (
                130 + scale * (x - (min(xs) + max(xs)) / 2),
                110 - scale * (y - (min(ys) + max(ys)) / 2),
            )
            for x, y in f.points
        ]
        for i, (x, y) in enumerate(pts):
            line(x, y, *pts[i - 1])
            label(
                x - 13 if x < 130 else x + 5, y - 5 if y < 110 else y + 14, chr(65 + i)
            )
    else:
        for n in range(-5, 6):
            p = 20 * n
            line(130 + p, 10, 130 + p, 210, "#ddd" if n else "#222")
            line(30, 110 + p, 230, 110 + p, "#ddd" if n else "#222")
            if n in (-4, -2, 2, 4):
                label(126 + p, 124, n)
                label(114, 114 - p, n)
        label(235, 109, "x")
        label(136, 12, "y")
        label(117, 123, "0")
        a, b, c = f.coefficients
        path = " ".join(
            f"{130 + 20 * x:.2f},{110 - 20 * (a * x * x + b * x + c):.3f}"
            for x in (i / 50 for i in range(-250, 251))
        )
        parts.append(
            f'<clipPath id="plot"><rect x="30" y="10" width="200" height="200"/></clipPath><polyline clip-path="url(#plot)" fill="none" stroke="#222" stroke-width="2" points="{path}"/>'
        )
    return "".join(parts) + "</svg>"


def editable_paragraphs(req):
    # Collect unmodified text so the editor can also restore saved deletions.
    paragraphs = []
    for _ in document_rows(req, paragraphs):
        pass
    return paragraphs


def rows(req):
    for kind, text, fig, key in document_rows(req):
        if kind != 'title' and not (kind == 'heading' and key in req.edits and req.edits[key].deleted):
            yield kind, text, fig


def document_rows(req, editor=None):
    """Address original fields before numbering, line wrapping and pagination."""
    def deleted(key):
        return editor is None and key in req.edits and req.edits[key].deleted

    def value(key, kind, text, layout=None, **extra):
        if editor is not None:
            align = 'center' if kind in ('title', 'passage-title') else (
                layout.align if layout and kind not in ('heading', 'solution') else 'left')
            editor.append(dict(key=key, kind=kind, text=text, align=align,
                               indent=layout.indent if layout and kind == 'prose' else 0,
                               bold=kind in ('heading', 'title'), **extra))
            return text
        edit = req.edits.get(key)
        return edit.text if edit and edit.text is not None else text

    if not deleted('title'):
        yield 'title', value('title', 'title', req.material.title), None, 'title'
    exam = req.mode == "智能出卷"
    if exam:
        total = sum(i.score for n,s in enumerate(req.material.sections, 1)
                    for j,i in enumerate(s.items, 1) if not deleted(f'{n}.q{j}'))
        yield "meta", f"班级 __________    姓名 __________    满分 {total} 分", None, ''
    number = 0
    table_number = 0
    charts_by_section = handout.plan(req) if editor is None else {}
    for index, section in enumerate(req.material.sections, 1):
        layout = req.layouts.get(str(index))
        if layout and layout.id == 'reading':
            layout = req.readingLayout
        composition = layout and (cn.COMPOSITION.search(layout.kind) or cn.COMPOSITION.search(section.heading))
        key = f'{index}.heading'
        label = value(key, 'heading', section.heading)
        items = [(j, i) for j, i in enumerate(section.items, 1) if not deleted(f'{index}.q{j}')]
        heading_text = heading(index, section.model_copy(update={'heading': label, 'items': [i for _,i in items]})) if exam else label
        if layout and not layout.sectionNumbers and exam:
            heading_text = heading_text.split('、', 1)[-1]
        yield "heading", heading_text, None, key
        if section.passage:
            if section.reading:
                paragraphs = cn.paragraphs(section)
            elif layout and layout.indent and layout.kind != '古诗词':
                paragraphs = (('prose', line.lstrip()) for line in section.passage.splitlines())
            elif editor is not None or any(k.startswith(f'{index}.p') for k in req.edits):
                paragraphs = (('passage', line) for line in section.passage.splitlines())
            else:
                paragraphs = [('passage', section.passage)]
            for j, (kind, line) in enumerate(paragraphs, 1):
                key = f'{index}.p{j}'
                if not deleted(key):
                    yield kind, value(key, kind, line, layout), None, key
        style = section.reviewStyle
        if (not layout and not section.reading and req.mode == "复习资料"
                and (style == "table" or (style == "smart" and section.columns))
                and not req.has_item_edits(index)):
            table_number += 1
            caption = f"表 {table_number}　{section.caption or label}"
            if editor is not None:
                editor.append(dict(kind='table', text=caption, key=f'{index}.table'))
            yield "table", caption, section, ''
            continue
        if (
            req.mode == "幼儿早教"
            and section.pictures
            and all(name in ART for name in section.pictures)
        ):
            yield (
                "picture",
                "、".join(section.pictures),
                picture_png(
                    tuple(section.pictures),
                    section.layout == "场景",
                    section.english,
                    req.color,
                ),
                '',
            )
        charts = charts_by_section.get(index, [])
        if charts and charts[0].replace_count is None:
            for chart in charts:
                yield 'diagram', chart.description, chart, ''
            continue
        for local, (j, i) in enumerate(items, 1):
            if charts:
                chart = charts[0]
                if j == chart.at:
                    yield 'diagram', chart.description, chart, ''
                if chart.at <= j < chart.at + chart.replace_count:
                    continue
            key = f'{index}.q{j}'
            number += 1
            prefix = f"{number}. （{i.score} 分）" if exam else ""
            if (section.reading or layout) and not exam and not section.readingKey:
                prefix = f"{local}. "
            if layout and not layout.questionNumbers:
                prefix = f"（{i.score} 分）" if exam else ""
            text = value(key, 'question', i.text, layout, prefix=prefix, options=i.options,
                         cells=i.cells, figure=bool(i.figure))
            if layout and not section.readingKey and not section.reading:
                text = re.sub(r'^\s*\d+[.．、]\s+', '', text)
            if req.mode == "复习资料" and section.columns:
                text = "\n".join(
                    f"【{name}】" + EMPHASIS.sub(r"\1", value)
                    for name, value in zip(section.columns, [i.text, *i.cells])
                )
            if i.options:
                choices = []
                for k, option in enumerate(i.options):
                    label = chr(65+k)
                    if layout and layout.optionStyle == 'bracket':
                        label = f'（{label}）'
                    elif layout and layout.optionStyle == 'pause':
                        label += '、'
                    else:
                        label += '.'
                    choices.append(f'{label} {option}')
                text += "\n" + (
                    "　　" if all(len(v) <= 7 for v in choices) else "\n"
                ).join(choices)
            compact = exam and (
                i.options
                or section.heading in ("填空题", "判断题", "看拼音写词语", "古诗文默写")
            )
            if layout and (exam or not i.answer) and not req.teacher and req.space != "none":
                # Numbered writing requirements belong to one prompt and share one answer area.
                if composition:
                    count = layout.simple if layout.lines and not i.options else 0
                    yield f"reading{count}", prefix + text, i.figure, key
                    continue
                parts = cn.split_parts(text) if not i.options else None
                intro, questions = parts or ("", [text])
                for k, part in enumerate(questions):
                    lead = prefix + (intro + "\n" if intro else "") if not k else ""
                    count = cn.answer_space(part, i.options, layout)
                    if layout.lines and not i.options and layout.area not in ('line','dashed') and not re.search(r'(?:^|\s)A[.．、]',part):
                        count = count or layout.simple
                    yield f"reading{count}", lead + cn.display_numbers(part, layout), i.figure if not k else None, key
            else:
                if layout and not composition:
                    text = cn.display_numbers(text, layout)
                yield "compact" if compact else "question", prefix + text, i.figure, key
            if not exam or req.teacher:
                for code, label, solution in (('a', "参考答案  ", i.answer), ('e', "解析  ", i.explanation)):
                    field = f'{index}.{code}{j}'
                    if solution and not deleted(field):
                        solution = value(field, 'solution', solution, prefix=label, parent=key)
                        if layout and not composition:
                            solution = cn.display_numbers(solution, layout)
                        yield "solution", label + solution, None, field


def styled_rows(req):
    index = count = 0
    layout = None
    before = False
    for kind,text,fig,key in document_rows(req):
        edit = req.edits.get(key)
        side = 0
        if kind == 'heading':
            index += 1
            count = 0
            layout = req.layouts.get(str(index))
            before = bool(layout and layout.newPage and index > 1)
            if edit and edit.deleted:
                continue
        if layout and kind.startswith('reading'):
            if layout.perPage and count >= layout.perPage:
                before = True
                count = 0
            if layout.columns == 2:
                side = 1 + count % 2
            count += 1
        yield kind, text, fig, layout, before, side, edit
        before = False


def write_text(p, text):
    for index, chunk in enumerate(MATH.split(text)):
        if index % 2:
            try:
                xml = omml(mathml(chunk)).replace(
                    "<m:oMath>",
                    '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">',
                    1,
                )
                p._p.append(parse_xml(xml))
                continue
            except Exception:
                chunk = "$" + chunk + "$"
        r = p.add_run(chunk)
        yield r


def drawing_stream(fig):
    with fitz.open(stream=figure(fig).encode(), filetype="svg") as drawing:
        return io.BytesIO(drawing[0].get_pixmap(matrix=fitz.Matrix(3, 3)).tobytes())


def word(req):
    # Rasterize only diagrams. All other Word content stays editable.
    with ExitStack() as stack:
        return _word(req, stack)


def _word(req, stack):
    chart_page = None
    browser_failed = False
    styled = req.handout
    doc = Document()
    page = doc.sections[0]
    word_layout(page, req)
    if styled:
        page.header_distance = Mm(6)
        brand = page.header.paragraphs[0].add_run('拾光教研    /    专题讲义')
        brand.bold = True
        brand.font.size = Pt(9)
        if req.color:
            brand.font.color.rgb = RGBColor.from_string('126961')
    space = SPACE[req.space] if req.mode == "智能出卷" and not req.teacher else 0
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(
        qn("w:eastAsia"),
        "Microsoft YaHei" if sys.platform == "win32" else "PingFang SC",
    )
    pair = None
    if styled:
        normal.paragraph_format.space_after = Pt(4)
        if sys.platform == 'darwin':
            normal.element.rPr.rFonts.set(qn('w:eastAsia'), 'Hiragino Sans GB')
    for kind, text, fig, layout, before, side, edit in styled_rows(req):
        if kind == "table":
            word_table(doc, req, fig, text, write_text, drawing_stream)
            continue
        target = doc
        if side:
            if side == 1:
                if before:
                    doc.add_page_break()
                pair = doc.add_table(rows=1, cols=2)
                pair.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
            target = pair.cell(0,side-1)
            p = target.paragraphs[0]
        else:
            p = doc.add_paragraph()
        fmt = p.paragraph_format
        if before and not side:
            fmt.page_break_before = True
        if kind == 'diagram':
            fmt.line_spacing = 1.0
            fmt.space_after = Pt(3)
            if not browser_failed:
                try:
                    if chart_page is None:
                        pw = stack.enter_context(sync_playwright())
                        browser = pw.chromium.launch(executable_path=browser_path())
                        stack.callback(browser.close)
                        chart_page = browser.new_page(device_scale_factor=3)
                    chart_page.set_content('<style>body{margin:0}svg{white-space:pre}</style>' + handout.svg(fig, req.color))
                    png = chart_page.locator('svg').screenshot(timeout=8000)
                    width = (PAPER[req.paper][0] - margins(req)) / (1 if req.paper == 'A4' else 2) - 16
                    p.alignment = 1
                    shape = p.add_run().add_picture(io.BytesIO(png), width=Mm(width))
                    shape._inline.docPr.set('descr', text)
                    continue
                except BrowserError:
                    # Word export also works on hosts without a browser.
                    browser_failed = True
            p.add_run(text)
            continue
        if kind == "picture":
            p.alignment = 1
            fmt.keep_with_next = True
            fmt.space_after = Pt(2)
            shape = p.add_run().add_picture(io.BytesIO(fig), width=Mm(150))
            shape._inline.docPr.set("descr", text)
            continue
        fmt.line_spacing = layout.leading/100 if layout else (1.2 if styled else 1.4)
        if layout and kind not in ('heading','solution'):
            p.alignment = {'left':0,'center':1,'right':2,'justify':3}[layout.align]
            if kind in ('prose','passage','passage-title'):
                fmt.space_after = Pt(layout.paragraphGap)
            else:
                fmt.space_before = Pt(layout.gap)
        fmt.keep_with_next = kind in ("title", "heading", "passage-title") or bool(fig)
        fmt.keep_together = len(text) < 450
        if kind == "prose" and not (edit and edit.align):
            fmt.first_line_indent = Pt(layout.size * layout.indent if layout else 0)
        if kind in ("title", "meta", "passage-title"):
            p.alignment = 1
        if styled and kind == 'title':
            p.alignment = 0
        if styled and kind == 'heading':
            border = 'DD833A' if req.color else '444444'
            fmt.left_indent = Pt(8)
            fmt.space_before = Pt(8)
            fmt.space_after = Pt(5)
            props = p._p.get_or_add_pPr()
            props.insert_element_before(parse_xml(
                f'<w:pBdr {nsdecls("w")}><w:left w:val="single" w:sz="24" w:space="6" w:color="{border}"/></w:pBdr>'
            ), 'w:spacing', 'w:ind')
        if styled and req.color and kind in ('passage', 'solution'):
            shade = OxmlElement('w:shd')
            shade.set(qn('w:fill'), 'EDF6F2' if kind == 'passage' else 'FFF3DD')
            p._p.get_or_add_pPr().insert_element_before(shade, 'w:spacing', 'w:ind')
        if edit and edit.align:
            p.alignment = {'left':0,'center':1,'right':2}[edit.align]
        if kind == "question" and not fig and space:
            fmt.space_after = Mm(space)
        for r in write_text(p, text):
            if layout:
                r.font.size = Pt(layout.size)
                if layout.font != '默认':
                    r.font.name = layout.font
                    r._element.rPr.rFonts.set(qn('w:eastAsia'), layout.font)
            if kind in ("heading", "title"):
                r.bold = True
                r.font.size = Pt(18 if kind == "title" else 14)
            if edit and edit.bold is not None:
                r.bold = edit.bold
            if req.color and kind in ("heading", "title", "solution"):
                r.font.color.rgb = RGBColor.from_string(
                    ('694423' if kind == 'solution' else '116960') if styled else
                    ('077668' if kind == 'solution' else '2055AA')
                )
        if fig:
            picture = target.add_paragraph()
            picture.add_run().add_picture(drawing_stream(fig), width=Mm(54 if side else 65))
            picture.alignment = 1
            fmt = picture.paragraph_format
            if space and kind == "question":
                fmt.space_after = Mm(space)
        if kind.startswith('reading'):
            count = int(kind[7:])
            spacing = layout.spacing + (5 if req.space == 'large' else 0)
            if count and layout.area not in ('line','dashed','blank'):
                svg,width,_ = templates.guide(layout,count,spacing)
                fmt.keep_with_next = True
                with fitz.open(stream=svg.encode(),filetype='svg') as drawing:
                    image = drawing[0].get_pixmap(matrix=fitz.Matrix(2,2)).tobytes()
                target.add_paragraph().add_run().add_picture(io.BytesIO(image),width=Pt(width))
                continue
            for _ in range(count):
                fmt.keep_with_next = True
                fmt.space_after = Pt(0)
                line = target.add_paragraph()
                fmt = line.paragraph_format
                fmt.line_spacing = Pt(spacing)
                if layout.area == 'blank':
                    continue
                borders = OxmlElement('w:pBdr')
                for edge in ('bottom', 'between'):
                    rule = OxmlElement('w:' + edge)
                    rule.set(qn('w:val'), 'dashed' if layout.area == 'dashed' else 'single')
                    rule.set(qn('w:sz'), '4')
                    borders.append(rule)
                line._p.get_or_add_pPr().insert_element_before(borders, 'w:spacing')
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def rich(text):
    return "".join(
        f'<span class="math">{escape(t)}</span>' if n % 2 else escape(t)
        for n, t in enumerate(MATH.split(text))
    )


def pdf(req):
    body = ""
    pair = False
    for kind, text, fig, layout, before, side, edit in styled_rows(req):
        if pair and side != 2:
            body += '</div>'
            pair = False
        style = 'break-before:page;' if before else ''
        if side == 1:
            body += f'<div style="{style}display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12pt;break-inside:avoid">'
            pair = True
            style = ''
        if layout:
            if layout.font != '默认':
                style += f'font-family:{layout.font};'
            if kind not in ('heading','solution'):
                style += f'font-size:{layout.size}pt;line-height:{layout.leading/100};text-align:{layout.align};'
                if kind in ('prose','passage','passage-title'):
                    style += f'margin:0 0 {layout.paragraphGap}pt;'
                else:
                    style += f'margin-top:{layout.gap}pt;'
                if kind == 'prose':
                    style += f'text-indent:{layout.indent}em;'
        if kind == 'passage-title':
            style += 'text-align:center;break-after:avoid;'
        if edit and edit.align:
            style += f'text-align:{edit.align};text-indent:0;'
            if kind == 'heading' and req.color and edit.align == 'center':
                style += 'padding-right:12px;'
        if edit and edit.bold is not None:
            style += 'font-weight:bold;' if edit.bold else 'font-weight:normal;'
        if kind == 'title':
            body += f'<h1 style="{style}">{rich(text)}</h1>'
            continue

        if kind == 'diagram':
            body += handout.svg(fig, req.color)
            continue
        if kind == "table":
            body += html_table(fig, text, rich, figure)
            continue
        if kind == "picture":
            encoded = b64encode(fig).decode("ascii")
            body += f'<img alt="{escape(text)}" style="display:block;width:150mm;max-width:100%;margin:3mm auto;break-after:avoid" src="data:image/png;base64,{encoded}">'
            continue
        if kind.startswith('reading'):
            count = int(kind[7:])
            spacing = layout.spacing + (5 if req.space == 'large' else 0)
            if layout.area in ('line','blank','dashed'):
                edge = {'line':'solid','blank':'none','dashed':'dashed'}[layout.area]
                lines = f'<div style="height:{spacing}pt;border-bottom:0.5pt {edge} #555"></div>' * count
            elif count:
                svg,width,height = templates.guide(layout,count,spacing)
                lines = svg.replace('<svg ',f'<svg style="width:{width}pt;height:auto;max-width:100%;margin:4pt 0" ')
            else:
                lines = ''
            body += f'<div class="compact" style="{style}">{rich(text)}{figure(fig) if fig else ""}{lines}</div>'
        else:
            body += f'<div class="{kind}" style="{style}">{rich(text)}{figure(fig) if fig else ""}</div>'
    if pair:
        body += '</div>'
    css = """body{font:11.5pt/1.75 "PingFang SC","Microsoft YaHei",sans-serif;color:#181818;white-space:pre-wrap;overflow-wrap:anywhere;margin:0}
    h1,.meta{text-align:center;break-after:avoid}h1{font-size:19pt;margin:0 0 12pt}.heading{font-size:14pt;font-weight:bold;border-bottom:1px solid;padding:4px 8px;margin:14pt 0 6pt;break-after:avoid}
    .solution{font-size:10.5pt;padding:5px 10px;background:#f6f6f6}.passage{font-size:11pt;line-height:1.8;margin:6pt 0}.question,.compact{margin:9pt 0 4pt;break-inside:avoid}.space{height:34pt}svg{display:block;margin:10px auto}.katex{white-space:normal}"""
    css += '.prose{orphans:2;widows:2}svg{max-width:100%}'
    if req.mode == "复习资料":
        css += TABLE_CSS
        if req.color:
            css += ".review strong{color:#b42318}"
    if req.mode == "智能出卷" and not req.teacher:
        css += ".question{padding-bottom:" + str(SPACE[req.space]) + "mm}"
    if req.color:
        css += "h1,.heading{color:#1950a0}.heading{background:#edf5ff;border:0;border-left:4px solid #387ee8}.solution{color:#10685e;background:#effbf6}"
    styled = req.handout
    if styled:
        css += handout.CSS if req.color else handout.MONO
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=browser_path())
        try:
            page = browser.new_page()
            page.goto((KATEX / "katex.min.css").as_uri())
            page.set_content(
                '<!doctype html><meta charset="utf-8"><style>'
                + css
                + "</style><body>"
                + body
                + "</body>"
            )
            page.add_style_tag(url=(KATEX / "katex.min.css").as_uri())
            page.add_script_tag(path=str(KATEX / "katex.min.js"))
            page.evaluate(
                """async()=>{for(const el of document.querySelectorAll('.math')) katex.render(el.textContent,el,{throwOnError:false,trust:false});document.body.offsetHeight;await document.fonts.ready}"""
            )
            width, height = PAPER[req.paper]
            columns = 1 if req.paper == "A4" else 2
            options = dict(
                width=f"{(width - margins(req)) / columns}mm",
                height=f"{height}mm",
                print_background=True,
                margin=dict(top="16mm", bottom="18mm", left="8mm", right="8mm"),
            )
            if styled:
                ink = '#146b67' if req.color else '#333'
                options.update(display_header_footer=True, footer_template='<span></span>',
                               header_template=f'<div style="margin:0 8mm;width:100%;font: bold 12px sans-serif;color:{ink};border-bottom:1px solid #bbb;padding-bottom:4px">拾光教研　 /　 专题讲义</div>')
            data = page.pdf(**options)
            with LOCK, fitz.open(stream=data, filetype="pdf") as src:
                short = columns == 2 and len(src) == 1
            if short:
                # Balance short papers at an item boundary, keeping headings with their first item.
                page.evaluate("""()=>{const items=document.querySelectorAll('.question,.compact,.review');if(items.length<2)return;
                  const item=items[Math.ceil(items.length/2)],prev=item.previousElementSibling;
                  (prev?.classList.contains('passage')?prev.previousElementSibling:prev?.classList.contains('heading')?prev:item).style.breakBefore='page'}""")
                data = page.pdf(**options)
            with LOCK:
                return impose(data, req)
        finally:
            browser.close()


def images(data, page=None):
    with LOCK, fitz.open(stream=data, filetype="pdf") as doc:
        if page:
            if page > len(doc):
                raise HTTPException(400, f"共 {len(doc)} 页，请重新选择页码")
            return doc[page - 1].get_pixmap(dpi=220).tobytes()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for i, p in enumerate(doc):
                z.writestr(f"{i + 1:03}.png", p.get_pixmap(dpi=220).tobytes())
        return buf.getvalue()
