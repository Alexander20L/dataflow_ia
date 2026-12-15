F_MONO = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 19)


def console(name, lines, title):
    pad, lh = 24, 27
    w = max(int(F_MONO.getlength(line)) for line in lines + [title]) + 2 * pad
    h = len(lines) * lh + 2 * pad + 40
    img = Image.new("RGB", (w, h), (24, 28, 38))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 36], fill=(45, 52, 68))
    for i, c in enumerate([(237, 106, 94), (245, 191, 79), (98, 197, 84)]):
        d.ellipse([14 + i * 22, 11, 28 + i * 22, 25], fill=c)
    d.text((90, 8), title, font=F_MONO, fill=(200, 205, 215))
    for i, line in enumerate(lines):
        col = (134, 239, 172) if ("PASSED" in line or " passed" in line) else ((252, 165, 165) if ("FAILED" in line or "ERROR" in line) else (220, 224, 232))
        d.text((pad, 40 + pad / 2 + i * lh), line, font=F_MONO, fill=col)
    path = os.path.join(IMG, f"{name}.png")
    img.save(path)
    return path


def short(line, n=104):
    line = line.replace("apps\\api\\tests\\", "").replace("apps/api/tests/", "")
    line = re.sub(r"\s+\[\s*\d+%\]$", "", line)
    if len(line) <= n:
        return line
    m = re.search(r" (PASSED|FAILED|SKIPPED|ERROR)$", line)
    tail = m.group(0) if m else ""
    return line[: n - 1 - len(tail)] + "…" + tail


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
    grid = t._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(Cm(w).twips)))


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
                shade(cells[i], "E3F4E8" if str(v).startswith("Pasa") else "FDE2E2")
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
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
        if k in ("Prueba", "Unidad bajo prueba"):
            rr.font.name = "Consolas"
        if k == "Estado":
            rr.bold = True
            shade(cells[1], "E3F4E8" if str(v).startswith("Pasa") else "FDE2E2")
    for row in t.rows:
        row.cells[0].width = Cm(3.6)
        row.cells[1].width = Cm(12.4)
    fix_grid(t, [3.6, 12.4])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def code(path, start, end):
    lines = open(path, encoding="utf-8").read().splitlines()[start - 1 : end]
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    shade(cell, "F5F6FA")
    par = cell.paragraphs[0]
    for i, line in enumerate(lines):
        r = par.add_run(f"{start + i:>3} │ ")
        r.font.name = "Consolas"
        r.font.size = Pt(7.5)
        r.font.color.rgb = RGBColor(0x88, 0x88, 0x99)
        r2 = par.add_run(line)
        r2.font.name = "Consolas"
        r2.font.size = Pt(7.5)
        if i < len(lines) - 1:
            r2.add_break()
    rel = os.path.relpath(path, REPO).replace(os.sep, "/")
    p(f"Fuente: {rel} (líneas {start}–{end}).", italic=True, size=9)


def figure(src, caption, max_w=15.5, max_h=10.0):
    w, h = Image.open(src).size
    width = min(max_w, w / 60)
    if h / w * width > max_h:
        width = max_h * w / h
    fig_no[0] += 1
    cap = p(f"Ilustración {fig_no[0]}: {caption}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)
    cap.paragraph_format.keep_with_next = True
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.keep_with_next = True
    pic.add_run().add_picture(src, width=Cm(width))
    p(f"Fuente: DataFlow AI (elaboración propia, {FECHA})", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)


def file_cov(data, rel):
    rel = rel.replace("/", os.sep)
    for f, d in data["files"].items():
        if f.replace("/", os.sep).endswith(rel.replace("apps" + os.sep + "api" + os.sep, "")):
            return d["summary"]
    return None


def group_cov(data):
    g = collections.defaultdict(lambda: [0, 0, 0, 0])
    for f, d in data["files"].items():
        f = f.replace("\\", "/")
        m = re.search(r"dataflow/(modules/(\w+)|platform|integrations/(\w+)|bootstrap)", f)
        if not m:
            continue
        key = m.group(2) or (("integrations/" + m.group(3)) if m.group(3) else m.group(1))
        s = d["summary"]
        a = g[key]
        a[0] += s["covered_lines"]
        a[1] += s["num_statements"]
        a[2] += s["covered_branches"]
        a[3] += s["num_branches"]
    return g


def layer_cov(data):
    g = collections.defaultdict(lambda: [0, 0])
    for f, d in data["files"].items():
        stem = os.path.splitext(os.path.basename(f))[0]
        if "modules" not in f.replace("\\", "/"):
            continue
        key = stem if stem in ("domain", "application", "infrastructure", "presentation") else None
        if key:
            g[key][0] += d["summary"]["covered_lines"]
            g[key][1] += d["summary"]["num_statements"]
    return g


def pct(a, b):
    return f"{100 * a / b:.1f} %".replace(".", ",") if b else "—"


