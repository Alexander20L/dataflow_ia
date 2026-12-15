import collections
import json
import os
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image
FECHA = "11/12/2026"
# ------------------------------------------------------------------ documento
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.5)
sec.top_margin = sec.bottom_margin = Cm(2.3)
st = doc.styles["Normal"]
st.font.name = "Arial"
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
st.font.size = Pt(10.5)
st.paragraph_format.space_after = Pt(4)
st.paragraph_format.line_spacing = 1.15
for name, size, color in (("Heading 1", 15, "1F2A44"), ("Heading 2", 12.5, "4F46E5")):
    h = doc.styles[name]
    h.font.name = "Arial"
    h.element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    h.element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    h.font.size = Pt(size)
    h.font.bold = True
    h.font.color.rgb = RGBColor.from_string(color)
    h.paragraph_format.space_before = Pt(12)
    h.paragraph_format.space_after = Pt(6)
    h.paragraph_format.keep_with_next = True
fig_no = [0]


def p(text="", bold=False, italic=False, align=None, size=None, color=None):
    par = doc.add_paragraph()
    for k, part in enumerate(text.split("**")):
        if part:
            r = par.add_run(part)
            r.bold = bold or k % 2 == 1
            r.italic = italic
            if size:
                r.font.size = Pt(size)
            if color:
                r.font.color.rgb = RGBColor.from_string(color)
    if align is not None:
        par.alignment = align
    return par


def bullets(items):
    for it in items:
        par = doc.add_paragraph(style="List Bullet")
        for k, part in enumerate(it.split("**")):
            if part:
                par.add_run(part).bold = k % 2 == 1


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), color)
    tcPr.append(sh)


def fix_grid(t, widths):
    t.autofit = False
    for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(Cm(w).twips)))
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)


def status_fill(v):
    s = str(v)
    if s.startswith("Pasa con"):
        return "FFF4D6"
    return "E3F4E8" if s.startswith("Pasa") else "FDE2E2"


def verdict(ok):
    return ok if isinstance(ok, str) else ("Pasa" if ok else "No pasa")


def table(head, rows, widths, status_col=None, bold_last=False, size=9):
    t = doc.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(head):
        c = t.rows[0].cells[i]
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(c, "1F2A44")
    for k, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(size)
            if bold_last and k == len(rows) - 1:
                r.bold = True
            if i == status_col:
                r.bold = True
                shade(cells[i], status_fill(v))
    fix_grid(t, widths)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def case_table(rows):
    t = doc.add_table(rows=0, cols=2)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for k, v in rows:
        cells = t.add_row().cells
        r = cells[0].paragraphs[0].add_run(k)
        r.bold = True
        r.font.size = Pt(9)
        shade(cells[0], "EEF0FF")
        rr = cells[1].paragraphs[0].add_run(str(v))
        rr.font.size = Pt(9)
        if k == "Estado":
            rr.bold = True
            shade(cells[1], status_fill(v))
    fix_grid(t, [3.6, 12.4])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(src, caption, width=15.0):
    fig_no[0] += 1
    cap = p(f"Ilustración {fig_no[0]}: {caption}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)
    cap.paragraph_format.keep_with_next = True
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.keep_with_next = True
    w, h = Image.open(src).size
    pic.add_run().add_picture(src, width=Cm(min(width, 22.0 * w / h)))
    p(f"Fuente: DataFlow AI (elaboración propia, {FECHA})", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)


def img(name):
    return os.path.join(IMG, name)


