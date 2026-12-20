from base64 import b64encode
from .illustrations import ART, picture_png
import io, re, zipfile, os, sys, shutil, threading
from html import escape
from pathlib import Path
import pymupdf as fitz
from playwright.sync_api import sync_playwright
from docx import Document
from docx.shared import Mm, Pt, RGBColor
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from latex2mathml.converter import convert as mathml
from mathml2omml import convert as omml
from fastapi import HTTPException
from .service import ROOT
from .models import Render
from .review import EMPHASIS, TABLE_CSS, html_table, word_table
from .exam import heading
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


def rows(req):
    exam = req.mode == "智能出卷"
    if exam:
        total = sum(i.score for s in req.material.sections for i in s.items)
        yield "meta", f"班级 __________    姓名 __________    满分 {total} 分", None
    number = 0
    table_number = 0
    for index, section in enumerate(req.material.sections, 1):
        yield "heading", heading(index, section) if exam else section.heading, None
        if section.passage:
            yield "passage", section.passage, None
        style = section.reviewStyle if req.reviewLayout == "smart" else req.reviewLayout
        if req.mode == "复习资料" and (style == "table" or (style == "smart" and section.columns)):
            table_number += 1
            yield "table", f"表 {table_number}　{section.caption or section.heading}", section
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
            )
        for i in section.items:
            number += 1
            prefix = f"{number}. （{i.score} 分）" if exam else ""
            text = i.text
            if req.mode == "复习资料" and section.columns:
                text = "\n".join(
                    f"【{name}】" + EMPHASIS.sub(r"\1", value)
                    for name, value in zip(section.columns, [i.text, *i.cells])
                )
            if i.options:
                choices = [
                    f"{chr(65 + k)}. {option}" for k, option in enumerate(i.options)
                ]
                text += "\n" + (
                    "　　" if all(len(v) <= 7 for v in choices) else "\n"
                ).join(choices)
            compact = exam and (
                i.options
                or section.heading in ("填空题", "判断题", "看拼音写词语", "古诗文默写")
            )
            yield "compact" if compact else "question", prefix + text, i.figure
            if not exam or req.teacher:
                if i.answer:
                    yield "solution", "参考答案  " + i.answer, None
                if i.explanation:
                    yield "solution", "解析  " + i.explanation, None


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
    doc = Document()
    page = doc.sections[0]
    word_layout(page, req)
    space = SPACE[req.space] if req.mode == "智能出卷" and not req.teacher else 0
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(
        qn("w:eastAsia"),
        "Microsoft YaHei" if sys.platform == "win32" else "PingFang SC",
    )
    for kind, text, fig in [("title", req.material.title, None), *rows(req)]:
        if kind == "table":
            word_table(doc, req, fig, text, write_text, drawing_stream)
            continue
        p = doc.add_paragraph()
        fmt = p.paragraph_format
        if kind == "picture":
            p.alignment = 1
            fmt.keep_with_next = True
            fmt.space_after = Pt(2)
            shape = p.add_run().add_picture(io.BytesIO(fig), width=Mm(150))
            shape._inline.docPr.set("descr", text)
            continue
        fmt.line_spacing = 1.4
        fmt.keep_with_next = kind in ("title", "heading") or bool(fig)
        fmt.keep_together = len(text) < 450
        if kind in ("title", "meta"):
            p.alignment = 1
        if kind == "question" and not fig and space:
            fmt.space_after = Mm(space)
        for r in write_text(p, text):
            if kind in ("heading", "title"):
                r.bold = True
                r.font.size = Pt(18 if kind == "title" else 14)
            if req.color and kind in ("heading", "title", "solution"):
                r.font.color.rgb = RGBColor.from_string(
                    "077668" if kind == "solution" else "2055AA"
                )
        if fig:
            doc.add_picture(drawing_stream(fig), width=Mm(65))
            doc.paragraphs[-1].alignment = 1
            if space and kind == "question":
                doc.paragraphs[-1].paragraph_format.space_after = Mm(space)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def rich(text):
    return "".join(
        f'<span class="math">{escape(t)}</span>' if n % 2 else escape(t)
        for n, t in enumerate(MATH.split(text))
    )


def pdf(req):
    body = f"<h1>{rich(req.material.title)}</h1>"
    for kind, text, fig in rows(req):
        if kind == "table":
            body += html_table(fig, text, rich, figure)
            continue
        if kind == "picture":
            encoded = b64encode(fig).decode("ascii")
            body += f'<img alt="{escape(text)}" style="display:block;width:150mm;max-width:100%;margin:3mm auto;break-after:avoid" src="data:image/png;base64,{encoded}">'
            continue
        body += f'<div class="{kind}">{rich(text)}{figure(fig) if fig else ""}</div>'
    css = """body{font:11.5pt/1.75 "PingFang SC","Microsoft YaHei",sans-serif;color:#181818;white-space:pre-wrap;overflow-wrap:anywhere;margin:0}
    h1,.meta{text-align:center;break-after:avoid}h1{font-size:19pt;margin:0 0 12pt}.heading{font-size:14pt;font-weight:bold;border-bottom:1px solid;padding:4px 8px;margin:14pt 0 6pt;break-after:avoid}
    .solution{font-size:10.5pt;padding:5px 10px;background:#f6f6f6}.passage{font-size:11pt;line-height:1.8;margin:6pt 0}.question,.compact{margin:9pt 0 4pt;break-inside:avoid}.space{height:34pt}svg{display:block;margin:10px auto}.katex{white-space:normal}"""
    if req.mode == "复习资料" and req.reviewLayout != "text":
        css += TABLE_CSS
        if req.color:
            css += ".review strong{color:#b42318}"
    if req.mode == "智能出卷" and not req.teacher:
        css += ".question{padding-bottom:" + str(SPACE[req.space]) + "mm}"
    if req.color:
        css += "h1,.heading{color:#1950a0}.heading{background:#edf5ff;border:0;border-left:4px solid #387ee8}.solution{color:#10685e;background:#effbf6}"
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
