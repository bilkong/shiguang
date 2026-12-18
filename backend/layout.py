"""Physical sheet sizes in millimetres. PDF columns flow top to bottom before imposition."""

from io import BytesIO
import pymupdf as fitz
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.shared import Mm

PAPER = {"A4": (210, 297), "A3": (420, 297), "8K": (390, 270)}
SPACE = {"none": 0, "normal": 12, "large": 28}
PT = 72 / 25.4


def margins(req):
    return 30 if req.seal and req.binding else 23 if req.seal or req.binding else 16


def draw_lines(sheet, req):
    for label, x, enabled in [
        ("装订线", 10, req.binding),
        ("密封线", 18 if req.binding else 10, req.seal),
    ]:
        if not enabled:
            continue
        mid = sheet.rect.height / 2
        for y1, y2 in [(15 * PT, mid - 32), (mid + 32, sheet.rect.height - 15 * PT)]:
            sheet.draw_line(
                (x * PT, y1),
                (x * PT, y2),
                width=0.65,
                color=(0.35,) * 3,
                dashes="[4 3] 0" if label == "密封线" else "[1 3] 0",
            )
        for i, c in enumerate(label):
            sheet.insert_text(
                (x * PT - 5, mid - 14 + 18 * i), c, fontname="china-s", fontsize=10
            )


def line_strip(req, height):
    with fitz.open() as layer:
        strip = layer.new_page(width=22 * PT, height=height * PT)
        draw_lines(strip, req)
        return strip.get_pixmap(dpi=220, alpha=True).tobytes()


def impose(data, req):
    width, height = PAPER[req.paper]
    columns = 1 if req.paper == "A4" else 2
    left = margins(req)
    png = line_strip(req, height) if req.seal or req.binding else None
    slot = (width - left - 16 + 16) / columns
    with fitz.open(stream=data, filetype="pdf") as source, fitz.open() as out:
        for first in range(0, len(source), columns):
            sheet = out.new_page(width=width * PT, height=height * PT)
            for col in range(min(columns, len(source) - first)):
                x = left - 8 + col * slot
                sheet.show_pdf_page(
                    fitz.Rect(x * PT, 0, (x + slot) * PT, height * PT),
                    source,
                    first + col,
                )
            if columns == 2:
                x = (left - 8 + slot) * PT
                sheet.draw_line(
                    (x, 16 * PT), (x, (height - 16) * PT), color=(0.75,) * 3, width=0.5
                )
            if png:
                sheet.insert_image(fitz.Rect(0, 0, 22 * PT, height * PT), stream=png)
            if req.numbering:
                label = (
                    f"{first // columns + 1} / {(len(source) + columns - 1) // columns}"
                )
                sheet.insert_text(
                    (
                        (width * PT - fitz.get_text_length(label, fontsize=10)) / 2,
                        (height - 9) * PT,
                    ),
                    label,
                    fontsize=10,
                )
        return out.tobytes(garbage=3, deflate=True)


def word_layout(page, req):
    width, height = PAPER[req.paper]
    if req.paper != "A4":
        page.orientation = WD_ORIENT.LANDSCAPE
    page.page_width, page.page_height = Mm(width), Mm(height)
    page.left_margin = Mm(margins(req))
    page.right_margin = page.top_margin = Mm(16)
    page.bottom_margin = Mm(18)
    cols = page._sectPr.find(qn("w:cols"))
    cols.set(qn("w:num"), "1" if req.paper == "A4" else "2")
    cols.set(qn("w:space"), str(Mm(16).twips))
    if req.paper != "A4":
        cols.set(qn("w:sep"), "1")
    if req.numbering:
        page.footer_distance = Mm(8)
        footer = page.footer.paragraphs[0]
        footer.alignment = 1
        for field in ["PAGE", "NUMPAGES"]:
            if field == "NUMPAGES":
                footer.add_run(" / ")
            element = OxmlElement("w:fldSimple")
            element.set(qn("w:instr"), field)
            footer._p.append(element)
    if not (req.seal or req.binding):
        return
    # A transparent strip in the repeating header keeps the marks clear of editable text.
    png = line_strip(req, height)
    inline = (
        page.header.paragraphs[0]
        .add_run()
        .add_picture(BytesIO(png), width=Mm(22), height=Mm(height))
        ._inline
    )
    anchor = parse_xml(f"""<wp:anchor {nsdecls("wp")} distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0" behindDoc="1" locked="1" layoutInCell="1" allowOverlap="1">
    <wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH><wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV></wp:anchor>""")
    for child in list(inline):
        anchor.append(child)
        if child.tag == qn("wp:extent"):
            anchor.append(OxmlElement("wp:wrapNone"))
    inline.getparent().replace(inline, anchor)
