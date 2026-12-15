"""Gráficos estáticos (PNG) para el documento, con Pillow. Paleta de referencia en orden fijo."""

from PIL import Image, ImageDraw, ImageFont

S = 2  # escala para nitidez
F = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 13 * S)
FS = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 11 * S)
FB = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 13 * S)
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
TEXT = "#191919"
TEXT2 = "#666666"
GRID = "#e6e6e6"
CRIT = "#dc3c3d"


def nice_max(v):
    if v <= 0:
        return 1
    import math

    e = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * e:
            return m * e
    return 10 * e


def fmt(v):
    return f"{v:,.0f}".replace(",", " ") if v >= 10 or v == int(v) else f"{v:.1f}".replace(".", ",")


def frame(title, ylabel, w=760, h=330):
    im = Image.new("RGB", (w * S, h * S), "white")
    d = ImageDraw.Draw(im)
    d.text((14 * S, 10 * S), title, font=FB, fill=TEXT)
    d.text((14 * S, 30 * S), ylabel, font=FS, fill=TEXT2)
    box = (62 * S, 56 * S, (w - 20) * S, (h - 48) * S)
    return im, d, box


def yaxis(d, box, ymax, ticks=4):
    x0, y0, x1, y1 = box
    for k in range(ticks + 1):
        v = ymax * k / ticks
        y = y1 - (y1 - y0) * k / ticks
        d.line((x0, y, x1, y), fill=GRID if k else "#bbbbbb", width=S)
        tw = d.textlength(fmt(v), font=FS)
        d.text((x0 - 8 * S - tw, y - 7 * S), fmt(v), font=FS, fill=TEXT2)


def legend(d, box, names, y=None):
    x = box[0]
    y = y or box[3] + 26 * S
    for i, n in enumerate(names):
        d.rounded_rectangle((x, y + 3 * S, x + 12 * S, y + 15 * S), radius=2 * S, fill=SERIES[i])
        d.text((x + 18 * S, y), n, font=FS, fill=TEXT)
        x += 18 * S + d.textlength(n, font=FS) + 22 * S


def lines(path, title, ylabel, xs, series, xlabel="", marks=None, ymax=None, label_last=True):
    """series: [(nombre, [valores])]. xs: valores numéricos del eje X."""
    im, d, box = frame(title, ylabel)
    x0, y0, x1, y1 = box
    top = ymax or nice_max(max(v for _, vals in series for v in vals if v is not None) * 1.1)
    yaxis(d, box, top)
    xmin, xmax = min(xs), max(xs)
    px = lambda x: x0 + (x1 - x0) * ((x - xmin) / (xmax - xmin) if xmax > xmin else 0.5)  # noqa: E731
    py = lambda v: y1 - (y1 - y0) * min(v, top) / top  # noqa: E731
    for a, b, lab in marks or []:
        d.line((px(a), y0, px(a), y1), fill="#cccccc", width=S)
        d.text((px(a) + 4 * S, y0 - 2 * S), lab, font=FS, fill=TEXT2)
    for i, (name, vals) in enumerate(series):
        pts = [(px(x), py(v)) for x, v in zip(xs, vals) if v is not None]
        if len(pts) > 1:
            d.line(pts, fill=SERIES[i], width=2 * S, joint="curve")
        for p in pts if len(pts) <= 16 else []:
            d.ellipse((p[0] - 4 * S, p[1] - 4 * S, p[0] + 4 * S, p[1] + 4 * S), fill=SERIES[i], outline="white", width=2 * S)
        if label_last and pts:
            last = [v for v in vals if v is not None][-1]
            d.text((pts[-1][0] - 40 * S, pts[-1][1] - 20 * S), fmt(last), font=FS, fill=TEXT)
    ticks = sorted(set(xs)) if len(set(xs)) <= 12 else [xmin + (xmax - xmin) * k / 6 for k in range(7)]
    for t in ticks:
        s = fmt(t)
        d.text((px(t) - d.textlength(s, font=FS) / 2, y1 + 6 * S), s, font=FS, fill=TEXT2)
    d.text((x1 - d.textlength(xlabel, font=FS), y1 + 22 * S), xlabel, font=FS, fill=TEXT2)
    if len(series) > 1:
        legend(d, box, [n for n, _ in series], y=y1 + 22 * S)
    im.save(path)


def bars(path, title, ylabel, cats, values, colors=None, annot=None):
    im, d, box = frame(title, ylabel)
    x0, y0, x1, y1 = box
    top = nice_max(max(values) * 1.15)
    yaxis(d, box, top)
    n = len(cats)
    slot = (x1 - x0) / n
    bw = min(slot * 0.55, 70 * S)
    for i, (c, v) in enumerate(zip(cats, values)):
        cx = x0 + slot * (i + 0.5)
        h = (y1 - y0) * v / top
        col = (colors or [SERIES[0]] * n)[i]
        d.rounded_rectangle((cx - bw / 2, y1 - h, cx + bw / 2, y1), radius=4 * S, fill=col, corners=(True, True, False, False))
        s = annot[i] if annot else fmt(v)
        d.text((cx - d.textlength(s, font=FS) / 2, y1 - h - 18 * S), s, font=FS, fill=TEXT)
        d.text((cx - d.textlength(c, font=FS) / 2, y1 + 6 * S), c, font=FS, fill=TEXT2)
    im.save(path)


def gantt(path, title, rows, total):
    """rows: [(etiqueta, inicio_espera, inicio_proceso, fin)]."""
    h = 70 + 26 * len(rows) + 50
    im = Image.new("RGB", (760 * S, h * S), "white")
    d = ImageDraw.Draw(im)
    d.text((14 * S, 10 * S), title, font=FB, fill=TEXT)
    x0, x1 = 90 * S, 740 * S
    y = 50 * S
    top = nice_max(total)
    px = lambda t: x0 + (x1 - x0) * t / top  # noqa: E731
    for k in range(6):
        t = top * k / 5
        d.line((px(t), y - 4 * S, px(t), y + 26 * S * len(rows)), fill=GRID, width=S)
        s = fmt(t) + " s"
        d.text((px(t) - d.textlength(s, font=FS) / 2, y + 26 * S * len(rows) + 4 * S), s, font=FS, fill=TEXT2)
    for lab, a, b, c in rows:
        d.text((14 * S, y + 4 * S), lab, font=FS, fill=TEXT)
        if b > a:
            d.rounded_rectangle((px(a), y + 5 * S, px(b), y + 19 * S), radius=3 * S, fill="#cfd8e3")
        d.rounded_rectangle((px(b), y + 3 * S, max(px(c), px(b) + 3 * S), y + 21 * S), radius=4 * S, fill=SERIES[0])
        y += 26 * S
    legend(d, (x0, 0, 0, 0), ["En proceso"], y=y + 24 * S)
    d.rounded_rectangle((x0 + 130 * S, y + 27 * S, x0 + 142 * S, y + 39 * S), radius=2 * S, fill="#cfd8e3")
    d.text((x0 + 148 * S, y + 24 * S), "En cola", font=FS, fill=TEXT)
    im.save(path)
