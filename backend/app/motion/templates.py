import math
from functools import lru_cache

from PIL import Image, ImageDraw

ImageDraw_ = ImageDraw.Draw
_draw = ImageDraw.Draw

from .icons import draw_icon, pick_icon
from .theme import TYPE, font
from .utils import (centered, ease_out, ease_out_expo, fade, key_word, layout, lerp, phase, prep,
                    text_w)


def _cue(p, key, i, default):
    """Time (seconds into the scene) when step i should appear: the moment the narrator says it.
    Falls back to the fixed schedule when the scene has no cues."""
    cs = p.get(key) or []
    return cs[i] if i < len(cs) else default


def _size(role, c):
    return int(TYPE[role]["size"] * c.u)


def _fit(d, role, text, c, max_w=None, scale=1.0):
    """Lay out text for a type role. Returns (font, lines, size)."""
    ty = TYPE[role]
    return layout(d, prep(role, text), max_w or c.col, int(_size(role, c) * scale), ty["lines"],
                  face=ty["face"])


def _lines(d, lines, x, y, f, size, fill, center=False, cx=0, spacing=1.2):
    lh = int(size * spacing)
    for i, ln in enumerate(lines):
        if center:
            centered(d, cx, y + i * lh, ln, f, fill)
        else:
            d.text((x, y + i * lh), ln, font=f, fill=fill)
    return y + len(lines) * lh


def _emph_lines(d, lines, cx, y, f, lh, base, accent, emph):
    """Centred lines where the key word is drawn in the accent colour."""
    sp = text_w(d, "a a", f) - text_w(d, "aa", f)
    for i, ln in enumerate(lines):
        words = ln.split()
        widths = [text_w(d, w, f) for w in words]
        x = cx - (sum(widths) + sp * (len(words) - 1)) / 2
        for w, wd in zip(words, widths):
            col = accent if emph and w.strip(".,!?:;\"'()").lower() == emph else base
            d.text((x, y + i * lh), w, font=f, fill=col)
            x += wd + sp
    return y + len(lines) * lh


def title_card(img, d, t, dur, p, c):
    th, cx, u = c.theme, c.W // 2, c.u
    a = ease_out(phase(t, 0.0, 0.5))
    f, lines, size = _fit(d, "headline", p["headline"], c)
    lh = int(size * 1.1)
    sub = None
    if p["subline"]:
        sub = _fit(d, "subtitle", p["subline"], c)
    bar_gap = int(34 * u)
    total = lh * len(lines) + bar_gap + int(10 * u)
    if sub:
        total += int(34 * u) + int(sub[2] * 1.3) * len(sub[1])
    icon = p.get("icon") or "none"
    ih = int(300 * u) if icon != "none" else 0   # an optional picture above the words
    total += ih
    y = int(c.zone_mid - total / 2 + (1 - a) * 40 * u)
    if ih:
        _icon(d, icon, cx, y + ih // 2, int(110 * u), fade(th["text"], c.mid, a),
              fade(th["accent"], c.mid, a), fade(th["bg_top"], c.mid, a))
        y += ih
    y = _emph_lines(d, lines, cx, y, f, lh, fade(th["text"], c.mid, a), fade(th["accent"], c.mid, a),
                    key_word(prep("headline", p["headline"])))

    bar_w = int(c.W * 0.2 * ease_out(phase(t, 0.35, 0.5)))
    by = (y - lh) + d.textbbox((0, 0), lines[-1], font=f)[3] + int(34 * u)  # below the real glyph bottoms
    if bar_w >= 8:
        d.rounded_rectangle([cx - bar_w // 2, by, cx + bar_w // 2, by + int(10 * u)],
                            radius=min(int(5 * u), bar_w // 2), fill=th["accent"])
    if sub:
        a2 = ease_out(phase(t, 0.6, 0.6))
        _lines(d, sub[1], 0, by + int(44 * u) + int((1 - a2) * 20 * u), sub[0], sub[2],
               fade(th["muted"], c.mid, a2), center=True, cx=cx, spacing=1.3)


def big_number(img, d, t, dur, p, c):
    th, cx, u = c.theme, c.W // 2, c.u
    s0, s1 = float(p["number_start"]), float(p["number_end"])
    dec = 0 if (s0 == int(s0) and s1 == int(s1)) else 1
    is_year = not p["prefix"] and not p["suffix"] and s1 == int(s1) and 1000 <= s1 <= 2100
    prog = 1.0 if is_year else ease_out_expo(phase(t, 0.3, max(0.8, dur * 0.65)))
    val = lerp(s0, s1, prog)

    def fmt(v):
        if is_year:  # a year is shown as it is, never counted up, no thousands comma
            return str(int(s1))
        return f"{p['prefix']}{v:,.{dec}f}{p['suffix']}"

    widest = max((fmt(s0), fmt(s1)), key=len)
    f, _, size = layout(d, widest, c.col, _size("stat", c), 1, face="display")
    head = _fit(d, "label", p["headline"], c) if p["headline"] else None
    sub = _fit(d, "subtitle", p["subline"], c, scale=0.9) if p["subline"] else None
    total = int(size * 1.2) + int(60 * u)
    if head:
        total += int(head[2] * 1.2) * len(head[1])
    if sub:
        total += int(20 * u) + int(sub[2] * 1.3) * len(sub[1])
    a = ease_out(phase(t, 0.0, 0.4))
    y = int(c.zone_mid - total / 2)
    centered(d, cx, y, fmt(val), f, fade(th["accent"], c.mid, a))
    y += d.textbbox((0, 0), widest, font=f)[3] + int(26 * u)  # below the real glyph bottoms

    bar_w = int(c.W * 0.18 * ease_out(phase(t, 0.3, 0.6)))
    if bar_w >= 8:
        d.rounded_rectangle([cx - bar_w // 2, y, cx + bar_w // 2, y + int(8 * u)],
                            radius=min(int(4 * u), bar_w // 2), fill=th["accent2"])
    y += int(48 * u)
    if head:
        a2 = ease_out(phase(t, 0.5, 0.6))
        y = _lines(d, head[1], 0, y, head[0], head[2], fade(th["text"], c.mid, a2), center=True, cx=cx)
    if sub:
        a3 = ease_out(phase(t, 0.9, 0.6))
        _lines(d, sub[1], 0, y + int(20 * u), sub[0], sub[2], fade(th["muted"], c.mid, a3),
               center=True, cx=cx, spacing=1.3)


def bullet_reveal(img, d, t, dur, p, c):
    """A heading and up to four points, each on its own panel that slides in."""
    th, m, u = c.theme, c.margin, c.u
    bullets = [b for b in p["bullets"] if b][:4]
    scale, pad, gap = 1.0, int(26 * u), int(22 * u)
    while True:  # shrink the list until it fits the graphics zone
        hf, hl, hs = _fit(d, "title", p["headline"], c, scale=scale)
        items = []
        y = c.zone_top + int(hs * 1.15) * len(hl) + int(48 * u)
        for b in bullets:
            bf, bl, bs = layout(d, b, c.col - 2 * pad - int(20 * u), int(_size("bullet", c) * scale), 2,
                                face=TYPE["bullet"]["face"])
            h = int(bs * 1.25) * len(bl) + 2 * pad
            items.append((bf, bl, bs, y, h))
            y += h + gap
        if y - gap <= c.zone_bottom or scale <= 0.55:
            break
        scale -= 0.08

    a = ease_out(phase(t, 0.0, 0.5))
    _lines(d, hl, m, c.zone_top + int((1 - a) * -30 * u), hf, hs, fade(th["accent"], c.mid, a), spacing=1.15)
    step = max(0.45, min(1.0, (dur - 1.0) / max(len(bullets), 1)))
    for i, (bf, bl, bs, y0, h) in enumerate(items):
        ai = ease_out(phase(t, _cue(p, "cues", i, 0.5 + i * step), 0.45))
        x = m + int((1 - ai) * -90 * u)
        d.rounded_rectangle([x, y0, x + c.col, y0 + h], radius=int(22 * u),
                            fill=fade(th["panel"], c.mid, ai))
        d.rounded_rectangle([x, y0, x + int(12 * u), y0 + h], radius=int(6 * u),
                            fill=fade(th["accent"] if i % 2 == 0 else th["accent2"], c.mid, ai))
        _lines(d, bl, x + pad + int(20 * u), y0 + pad, bf, bs, fade(th["text"], c.mid, ai), spacing=1.25)


def bar_chart(img, d, t, dur, p, c):
    th, m, u = c.theme, c.margin, c.u
    a = ease_out(phase(t, 0.0, 0.5))
    f, lines, size = _fit(d, "title", p["headline"], c)
    y = _lines(d, lines, m, c.zone_top, f, size, fade(th["text"], c.mid, a), spacing=1.15)
    y += int(40 * u)

    n = min(len(p["labels"]), len(p["values"]), 6)
    if n == 0:
        return
    vals = [max(float(v), 0) for v in p["values"][:n]]
    vmax = max(vals) or 1
    dec = 0 if all(v == int(v) for v in vals) else 1
    area = c.col - int(260 * u)
    row = min(int(160 * u), int((c.zone_bottom - y) / n))
    flab, fval = font(int(_size("chart", c) * 0.95), face="body"), font(_size("chart", c), face="body_bold")

    for i in range(n):
        g = ease_out(phase(t, _cue(p, "cues", i, 0.5 + i * 0.25), 0.9))
        txt_a = min(1.0, g * 2)
        d.text((m, y), p["labels"][i], font=flab, fill=fade(th["muted"], c.mid, txt_a))
        by, h = y + int(52 * u), int(46 * u)
        length = int(area * vals[i] / vmax * g)
        if length >= 4:
            d.rounded_rectangle([m, by, m + length, by + h], radius=min(h // 2, length // 2),
                                fill=th["accent"] if i % 2 == 0 else th["accent2"])
        d.text((m + length + int(16 * u), by - int(2 * u)),
               f"{vals[i] * g:,.{dec}f}{p['suffix']}", font=fval, fill=fade(th["text"], c.mid, txt_a))
        y += row


def cta_card(img, d, t, dur, p, c):
    th, cx, u = c.theme, c.W // 2, c.u
    a = ease_out(phase(t, 0.0, 0.5))
    f, lines, size = _fit(d, "headline", p["headline"], c, scale=0.85)
    lh = int(size * 1.1)
    total = lh * len(lines) + int(70 * u) + int(150 * u)
    y = int(c.zone_mid - total / 2 + (1 - a) * 30 * u)
    y = _emph_lines(d, lines, cx, y, f, lh, fade(th["text"], c.mid, a), fade(th["accent"], c.mid, a),
                    key_word(prep("headline", p["headline"])))

    pop = ease_out(phase(t, 0.5, 0.5))
    pulse = 1 + 0.035 * math.sin((t - 1.0) * 6) if t > 1.0 else 1
    bw, bh = int(c.col * 0.8 * pop * pulse), int(150 * u * pop * pulse)
    by = y + int(70 * u)
    if bw >= 8 and bh >= 8:
        d.rounded_rectangle([cx - bw // 2, by, cx + bw // 2, by + bh], radius=bh // 2, fill=th["accent"])
        fb = font(max(8, int(50 * u * pop * pulse)), face="display")
        d.text((cx, by + bh / 2), prep("title", p["subline"] or "Subscribe"), font=fb,
               fill=th["bg_top"], anchor="mm")


# ---------------------------------------------------------------- diagrams (icons are drawn in code)

@lru_cache(maxsize=64)
def _load_photo(path: str):
    from PIL import Image
    try:
        return Image.open(path).convert("RGB")
    except Exception:
        return None


def _photo(d, path, cx, cy, r, alpha, circle):
    """A real image, cover-cropped to a square of half-size r with a round or rounded-square edge. False if the file
    cannot be read (the drawn icon is used instead)."""
    from PIL import Image, ImageDraw
    src = _load_photo(path)
    if src is None or alpha <= 0:
        return src is not None
    side = max(8, int(2 * r))
    w, h = src.size
    k = min(w, h)
    sq = src.crop(((w - k) // 2, (h - k) // 2, (w - k) // 2 + k, (h - k) // 2 + k)).resize((side, side))
    mask = Image.new("L", (side, side), 0)
    md = ImageDraw.Draw(mask)
    if circle:
        md.ellipse([0, 0, side - 1, side - 1], fill=int(255 * min(alpha, 1.0)))
    else:
        md.rounded_rectangle([0, 0, side - 1, side - 1], radius=side // 7, fill=int(255 * min(alpha, 1.0)))
    d._image.paste(sq, (int(cx - side // 2), int(cy - side // 2)), mask)
    return True


def _icon(d, kind, cx, cy, r, col, col2, hole, alpha=1.0, circle=False):
    """Small pictures built from basic shapes. r is the half-size in pixels. A kind written "img:<file>|<icon>" is a
    real image (see services/images.py); if the file is missing the drawn <icon> is used."""
    if isinstance(kind, str) and kind.startswith("img:"):
        path, _, fallback = kind[4:].partition("|")
        if _photo(d, path, cx, cy, r * (1.0 if circle else 1.15), alpha, circle):
            return
        kind = fallback or "bulb"
    w = max(2, int(r * 0.09))
    if kind == "tree":  # a tiny decision tree: root, two branches, four leaves
        root, kids = (cx, cy - 0.7 * r), [(cx - 0.55 * r, cy), (cx + 0.55 * r, cy)]
        leaves = [(cx - 0.8 * r, cy + 0.75 * r), (cx - 0.3 * r, cy + 0.75 * r),
                  (cx + 0.3 * r, cy + 0.75 * r), (cx + 0.8 * r, cy + 0.75 * r)]
        for i, k in enumerate(kids):
            d.line([root, k], fill=col, width=w)
            for lf in leaves[2 * i:2 * i + 2]:
                d.line([k, lf], fill=col, width=w)
        for (x, y), rad, fill in [(root, 0.2, col2)] + [(k, 0.17, col) for k in kids] + [(lf, 0.15, col2) for lf in leaves]:
            d.ellipse([x - rad * r, y - rad * r, x + rad * r, y + rad * r], fill=fill)
    elif kind == "data":  # a table: three rows
        for k in range(3):
            y = cy - 0.75 * r + k * 0.55 * r
            d.rounded_rectangle([cx - 0.85 * r, y, cx + 0.85 * r, y + 0.4 * r], radius=int(0.1 * r), outline=col, width=w)
            d.rectangle([cx - 0.7 * r, y + 0.1 * r, cx - 0.4 * r, y + 0.3 * r], fill=col2)
    elif kind == "person":
        d.ellipse([cx - 0.3 * r, cy - 0.8 * r, cx + 0.3 * r, cy - 0.2 * r], fill=col)
        d.pieslice([cx - 0.65 * r, cy - 0.05 * r, cx + 0.65 * r, cy + 1.2 * r], 180, 360, fill=col)
    elif kind == "gear":
        for k in range(8):
            a = k * math.pi / 4
            x, y = cx + 0.82 * r * math.cos(a), cy + 0.82 * r * math.sin(a)
            d.ellipse([x - 0.2 * r, y - 0.2 * r, x + 0.2 * r, y + 0.2 * r], fill=col)
        d.ellipse([cx - 0.7 * r, cy - 0.7 * r, cx + 0.7 * r, cy + 0.7 * r], fill=col)
        d.ellipse([cx - 0.3 * r, cy - 0.3 * r, cx + 0.3 * r, cy + 0.3 * r], fill=hole)
    elif kind == "check":
        d.ellipse([cx - 0.9 * r, cy - 0.9 * r, cx + 0.9 * r, cy + 0.9 * r], outline=col, width=w)
        d.line([(cx - 0.42 * r, cy + 0.02 * r), (cx - 0.1 * r, cy + 0.38 * r), (cx + 0.46 * r, cy - 0.32 * r)],
               fill=col2, width=w * 2, joint="curve")
    elif not draw_icon(d, kind, cx, cy, r, col, col2, hole):
        d.ellipse([cx - 0.3 * r, cy - 0.3 * r, cx + 0.3 * r, cy + 0.3 * r], fill=col)


def _arrow(d, x0, y0, x1, y1, prog, color, width, head):
    if prog <= 0:
        return
    x, y = lerp(x0, x1, prog), lerp(y0, y1, prog)
    d.line([(x0, y0), (x, y)], fill=color, width=width)
    if prog >= 0.98:
        a = math.atan2(y1 - y0, x1 - x0)
        pts = [(x1, y1)] + [(x1 - head * math.cos(a + s * 0.5), y1 - head * math.sin(a + s * 0.5)) for s in (-1, 1)]
        d.polygon(pts, fill=color)


def _node(d, c, box, label, icon, a, active, vertical):
    """A rounded panel with an icon and a label. vertical=True puts the icon on the left."""
    th, u = c.theme, c.u
    x, y, w, h = box
    d.rounded_rectangle([x, y, x + w, y + h], radius=int(26 * u), fill=fade(th["panel"], c.mid, a),
                        outline=fade(th["accent"], c.mid, a) if active else None, width=int(5 * u))
    ink, ink2, hole = fade(th["text"], c.mid, a), fade(th["accent"], c.mid, a), fade(th["panel"], c.mid, a)
    if vertical:
        r = int(h * 0.3)
        _icon(d, icon, x + int(h * 0.5), y + h // 2, r, ink, ink2, hole, alpha=a)
        lw = w - h - int(24 * u)
        f, lines, size = layout(d, label, lw, int(_size("label", c) * 0.9), 2, face="body_bold", min_size=30)
        ty = y + (h - int(size * 1.2) * len(lines)) // 2
        _lines(d, lines, x + h, ty, f, size, ink, spacing=1.2)
    else:
        r = int(min(w * 0.22, h * 0.22))
        _icon(d, icon, x + w // 2, y + int(h * 0.34), r, ink, ink2, hole, alpha=a)
        f, lines, size = layout(d, label, w - int(20 * u), int(_size("label", c) * 0.8), 3, face="body_bold", min_size=28)
        _lines(d, lines, 0, y + int(h * 0.62), f, size, ink, center=True, cx=x + w // 2, spacing=1.15)


def _flow(d, t, dur, p, c, top):
    u, m = c.u, c.margin
    items = [i for i in p["items"] if i][:5]
    n = len(items)
    vertical = c.portrait
    if vertical:
        gap = int(56 * u)
        nh = min(int(210 * u), (c.zone_bottom - top - gap * (n - 1)) // n)
        y0 = top + max(0, (c.zone_bottom - top - (n * nh + gap * (n - 1))) // 2)
        boxes = [(m, y0 + i * (nh + gap), c.col, nh) for i in range(n)]
    else:
        gap = int(64 * u)
        nw = (c.col - gap * (n - 1)) // n
        nh = min(int(320 * u), c.zone_bottom - top)
        y0 = top + (c.zone_bottom - top - nh) // 2
        boxes = [(m + i * (nw + gap), y0, nw, nh) for i in range(n)]
    step = max(0.5, min(1.1, (dur - 0.8) / n))
    starts = [_cue(p, "cues", i, 0.4 + i * step) for i in range(n)]
    shown = max([i for i in range(n) if t >= starts[i]] or [-1])
    given = list(p.get("icons") or [])
    base = p["icon"] if p.get("icon") not in (None, "none", "") else None
    for i, (b, label) in enumerate(zip(boxes, items)):
        a = ease_out(phase(t, starts[i], 0.4))
        if a > 0:   # each box gets its own picture: the planner's icon, else the one that matches its label
            _node(d, c, b, label, given[i] if i < len(given) and given[i] else pick_icon(label, base or "bulb"),
                  a, i == shown, vertical)
        if i + 1 < n:
            x, y, w, h = b
            nx, ny, nw2, nh2 = boxes[i + 1]
            prog = ease_out(phase(t, starts[i + 1] - 0.25, 0.3))
            col = fade(c.theme["accent2"], c.mid, prog)
            if vertical:
                _arrow(d, x + w // 2, y + h + int(6 * u), nx + nw2 // 2, ny - int(6 * u), prog, col, int(6 * u), int(22 * u))
            else:
                _arrow(d, x + w + int(6 * u), y + h // 2, nx - int(6 * u), ny + nh2 // 2, prog, col, int(6 * u), int(22 * u))


def _fan_in(d, t, dur, p, c, top):
    """Several inputs feed one result: the shape of voting, averaging and combining."""
    th, u, cx = c.theme, c.u, c.W // 2
    items = [i for i in p["items"] if i][:5]
    n = len(items)
    res = (p["items2"][:1] or ["Result"])[0]
    cell = min(c.col // n, int(260 * u))
    r = int(min(cell * 0.32, 90 * u))
    x0 = cx - cell * n // 2
    lab_h = int(_size("label", c) * 0.8 * 1.2) * 2
    res_h = int(150 * u)
    total = 2 * r + int(20 * u) + lab_h + int(130 * u) + res_h
    y0 = top + max(0, (c.zone_bottom - top - total) // 2)
    cy_icon = y0 + r
    label_bottom = cy_icon + r + int(20 * u) + lab_h
    res_top = label_bottom + int(130 * u)
    appear = [_cue(p, "cues", i, 0.3 + i * 0.22) for i in range(n)]
    pop_at = _cue(p, "cues2", 0, appear[-1] + 1.0)  # the result appears when it is spoken
    t_lines = max(appear[-1] + 0.3, pop_at - 0.5)
    for i, label in enumerate(items):
        a = ease_out(phase(t, appear[i], 0.4))
        if a <= 0:
            continue
        icx = x0 + cell * i + cell // 2
        _icon(d, p["icon"], icx, cy_icon + int((1 - a) * -30 * u), r, fade(th["text"], c.mid, a),
              fade(th["accent"], c.mid, a), fade(th["bg_top"], c.mid, a))
        f, lines, size = layout(d, label, cell - int(10 * u), int(_size("label", c) * 0.8), 2,
                                face="body_bold", min_size=28)
        _lines(d, lines, 0, cy_icon + r + int(20 * u), f, size, fade(th["text"], c.mid, a), center=True, cx=icx)
        lp = ease_out(phase(t, t_lines + i * 0.08, 0.5))
        tx = cx + (icx - cx) * 0.4  # spread the landing points so the arrowheads do not pile up
        _arrow(d, icx, label_bottom + int(8 * u), tx, res_top - int(8 * u), lp,
               fade(th["accent2"], c.mid, lp), int(5 * u), 0 if lp < 0.98 else int(20 * u))
    pop = ease_out(phase(t, pop_at, 0.5))
    if pop > 0:
        bw, bh = int(c.col * (0.8 if c.portrait else 0.5) * pop), int(res_h * pop)
        if bw >= 8 and bh >= 8:
            d.rounded_rectangle([cx - bw // 2, res_top, cx + bw // 2, res_top + bh], radius=bh // 2, fill=th["accent"])
            f, lines, size = layout(d, prep("title", res), int(c.col * 0.7), int(_size("title", c) * 0.7), 1,
                                    face="display", min_size=30)
            d.text((cx, res_top + bh / 2), lines[0], font=f, fill=th["bg_top"], anchor="mm")


def _fan_out(d, t, dur, p, c, top):
    """One source splits into several outputs: bagging, branching, splitting."""
    th, u, cx = c.theme, c.u, c.W // 2
    items = [i for i in p["items"] if i][:5]
    n = len(items)
    src = (p["items2"][:1] or ["Source"])[0]
    cell = min(c.col // n, int(260 * u))
    r = int(min(cell * 0.32, 90 * u))
    x0 = cx - cell * n // 2
    lab_h = int(_size("label", c) * 0.8 * 1.2) * 2
    src_h = int(150 * u)
    total = src_h + int(130 * u) + 2 * r + int(20 * u) + lab_h
    y0 = top + max(0, (c.zone_bottom - top - total) // 2)
    src_bottom, icon_cy = y0 + src_h, y0 + src_h + int(130 * u) + r
    pop = ease_out(phase(t, _cue(p, "cues2", 0, 0.2), 0.5))
    if pop > 0:
        bw, bh = int(c.col * (0.8 if c.portrait else 0.5) * pop), int(src_h * pop)
        if bw >= 8 and bh >= 8:
            d.rounded_rectangle([cx - bw // 2, y0, cx + bw // 2, y0 + bh], radius=bh // 2, fill=th["accent"])
            f, lines, size = layout(d, prep("title", src), int(c.col * 0.7), int(_size("title", c) * 0.7), 1,
                                    face="display", min_size=30)
            d.text((cx, y0 + bh / 2), lines[0], font=f, fill=th["bg_top"], anchor="mm")
    for i, label in enumerate(items):
        icx = x0 + cell * i + cell // 2
        ci = _cue(p, "cues", i, 1.2 + i * 0.2)
        lp = ease_out(phase(t, ci - 0.4, 0.45))
        tx = cx + (icx - cx) * 0.4
        _arrow(d, tx, src_bottom + int(8 * u), icx, icon_cy - r - int(10 * u), lp,
               fade(th["accent2"], c.mid, lp), int(5 * u), 0 if lp < 0.98 else int(20 * u))
        a = ease_out(phase(t, ci, 0.4))
        if a <= 0:
            continue
        _icon(d, p["icon"], icx, icon_cy + int((1 - a) * 30 * u), r, fade(th["text"], c.mid, a),
              fade(th["accent"], c.mid, a), fade(th["bg_top"], c.mid, a))
        f, lines, size = layout(d, label, cell - int(10 * u), int(_size("label", c) * 0.8), 2,
                                face="body_bold", min_size=28)
        _lines(d, lines, 0, icon_cy + r + int(20 * u), f, size, fade(th["text"], c.mid, a), center=True, cx=icx)


def _pick(d, t, dur, p, c, top):
    """A set of options, then a few of them light up: random subsets, sampling, selection."""
    th, u, m = c.theme, c.u, c.margin
    items = [i for i in p["items"] if i][:8]
    chosen = {x.strip().lower() for x in p["items2"] if x}
    cols = 2 if c.portrait else 4
    rows = -(-len(items) // cols)
    gap = int(24 * u)
    cw = (c.col - gap * (cols - 1)) // cols
    ch = min(int(130 * u), (c.zone_bottom - top - gap * (rows - 1)) // rows)
    y0 = top + max(0, (c.zone_bottom - top - (rows * ch + gap * (rows - 1))) // 2)
    t_pick = 0.3 + len(items) * 0.12 + 0.4
    lit_at = {}  # item index -> time it lights up (when the narrator says it)
    for j, lab in enumerate(p["items2"]):
        for i, x in enumerate(items):
            if x.strip().lower() == lab.strip().lower() and i not in lit_at:
                lit_at[i] = _cue(p, "cues2", j, t_pick + len(lit_at) * 0.3)
    for i, label in enumerate(items):
        a = ease_out(phase(t, 0.3 + i * 0.12, 0.35))
        if a <= 0:
            continue
        x, y = m + (i % cols) * (cw + gap), y0 + (i // cols) * (ch + gap)
        lit = ease_out(phase(t, lit_at[i], 0.3)) if i in lit_at else 0
        fill = fade(tuple(int(lerp(th["panel"][k], th["accent"][k], lit)) for k in range(3)), c.mid, a)
        d.rounded_rectangle([x, y, x + cw, y + ch], radius=int(24 * u), fill=fill)
        f, lines, size = layout(d, label, cw - int(30 * u), int(_size("label", c) * 0.85), 2,
                                face="body_bold", min_size=28)
        ink = tuple(int(lerp(th["text"][k], th["bg_top"][k], lit)) for k in range(3))
        _lines(d, lines, 0, y + (ch - int(size * 1.2) * len(lines)) // 2, f, size, fade(ink, c.mid, a),
               center=True, cx=x + cw // 2, spacing=1.2)


def _compare(d, t, dur, p, c, top):
    th, u, m = c.theme, c.u, c.margin
    cols = [[x for x in p["items"] if x][:4], [x for x in p["items2"] if x][:4]]
    tint = [th["accent"], th["accent2"]]
    pad, gap = int(28 * u), int(70 * u)
    pts = max(len(cols[0]), len(cols[1]), 2) - 1
    need = 2 * pad + int(_size("title", c) * 0.72 * 1.45) + pts * int(_size("bullet", c) * 0.8 * 1.5) + int(20 * u)
    if c.portrait:
        bw = c.col
        bh = min(need, (c.zone_bottom - top - gap) // 2)
        y0 = top + max(0, (c.zone_bottom - top - (2 * bh + gap)) // 2)
        boxes = [(m, y0, bw, bh), (m, y0 + bh + gap, bw, bh)]
    else:
        bw = (c.col - gap) // 2
        bh = min(need, c.zone_bottom - top)
        y0 = top + (c.zone_bottom - top - bh) // 2
        boxes = [(m, y0, bw, bh), (m + bw + gap, y0, bw, bh)]
    for k, ((x, y, w, h), col) in enumerate(zip(boxes, cols)):
        if not col:
            continue
        ck = "cues" if k == 0 else "cues2"
        a = ease_out(phase(t, _cue(p, ck, 0, 0.3 + k * 0.45), 0.45))
        d.rounded_rectangle([x, y, x + w, y + h], radius=int(26 * u), fill=fade(th["panel"], c.mid, a))
        d.rounded_rectangle([x + int(26 * u), y, x + w - int(26 * u), y + int(10 * u)], radius=int(5 * u), fill=fade(tint[k], c.mid, a))
        tf, tl, ts = layout(d, prep("title", col[0]), w - 2 * pad, int(_size("title", c) * 0.72), 1, face="display", min_size=30)
        ty = y + pad + int(8 * u)
        d.text((x + pad, ty), tl[0], font=tf, fill=fade(tint[k], c.mid, a))
        yy = ty + int(ts * 1.4)
        for j, pt in enumerate(col[1:]):
            aj = ease_out(phase(t, _cue(p, ck, j + 1, 0.7 + k * 0.45 + j * 0.3), 0.4))
            bf, bl, bs = layout(d, pt, w - 2 * pad - int(30 * u), int(_size("bullet", c) * 0.8), 2, face="body_bold", min_size=30)
            d.ellipse([x + pad, yy + int(bs * 0.45), x + pad + int(14 * u), yy + int(bs * 0.45) + int(14 * u)],
                      fill=fade(tint[k], c.mid, aj))
            yy = _lines(d, bl, x + pad + int(34 * u), yy, bf, bs, fade(th["text"], c.mid, aj), spacing=1.2) + int(12 * u)
    pv = ease_out(phase(t, 0.55, 0.4))  # the "VS" badge between the two boxes
    if pv > 0:
        r = int(46 * u * pv)
        if c.portrait:
            bx, by = c.W // 2, boxes[0][1] + boxes[0][3] + gap // 2
        else:
            bx, by = boxes[0][0] + bw + gap // 2, boxes[0][1] + boxes[0][3] // 2
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=th["accent"])
        d.text((bx, by), "VS", font=font(max(10, int(40 * u * pv)), face="display"), fill=th["bg_top"], anchor="mm")


def diagram(img, d, t, dur, p, c):
    head = p["headline"].strip().lower()
    if p.get("layout") != "compare" and head:
        # never show the same words twice: drop matching nodes, or the header if the result pill says it
        res = [x.strip().lower() for x in p["items2"][:1]]
        p = {**p, "items": [x for x in p["items"] if x.strip().lower() != head]}
        if head in res:
            p = {**p, "headline": ""}
    top = c.zone_top
    a = ease_out(phase(t, 0.0, 0.4))
    if p["headline"]:
        f, lines, size = _fit(d, "title", p["headline"], c, scale=0.8)
        top = _lines(d, lines, c.margin, c.zone_top, f, size, fade(c.theme["accent"], c.mid, a), spacing=1.15) + int(36 * c.u)
    layout_name = p.get("layout", "none")
    # Short scenes: play the animation faster so it always finishes before the scene ends.
    need = 0 if p.get("cues") or p.get("cues2") else {"fan_in": 2.6, "fan_out": 2.6, "pick": 2.6, "compare": 2.6}.get(layout_name, 0)
    speed = max(1.0, need / max(dur - 0.6, 0.8))
    t, dur = t * speed, dur * speed
    n = len([i for i in p["items"] if i])
    if layout_name == "fan_in" and n >= 2:
        _fan_in(d, t, dur, p, c, top)
    elif layout_name == "fan_out" and n >= 2:
        _fan_out(d, t, dur, p, c, top)
    elif layout_name == "pick" and n >= 3:
        _pick(d, t, dur, p, c, top)
    elif layout_name == "compare" and p["items"] and p["items2"]:
        _compare(d, t, dur, p, c, top)
    elif n >= 2:
        _flow(d, t, dur, p, c, top)
    else:  # nothing to draw: fall back to a plain statement rather than an empty frame
        title_card(img, d, t, dur, {**p, "headline": p["headline"] or "Key idea"}, c)


# ---------------------------------------------------------------- data graphics (data is checked upstream)

def _num(v, suffix=""):
    return (f"{int(v):,}" if v == int(v) else f"{v:,.1f}") + suffix


def _header(d, t, p, c):
    """Optional title above a data graphic. Returns the y where the graphic may start."""
    if not p["headline"]:
        return c.zone_top
    a = ease_out(phase(t, 0.0, 0.4))
    f, lines, size = _fit(d, "title", p["headline"], c, scale=0.8)
    return _lines(d, lines, c.margin, c.zone_top, f, size, fade(c.theme["accent"], c.mid, a),
                  spacing=1.15) + int(36 * c.u)


def timeline(img, d, t, dur, p, c):
    th, u, m = c.theme, c.u, c.margin
    top = _header(d, t, p, c)
    n = min(len(p["labels"]), len(p["values"]), 5)
    ev = sorted(zip(p["labels"][:n], p["values"][:n]), key=lambda x: x[1])
    if n < 2:
        return
    step_t = max(0.5, min(1.1, (dur - 1.0) / n))
    starts = [_cue(p, "cues", i, 0.4 + i * step_t) for i in range(n)]
    ysize, lsize = int(_size("stat", c) * 0.3), int(_size("label", c) * 0.85)
    marks = [x for x in (p.get("items2") or []) if x]      # words instead of years ("seconds", "hours", "years")

    def mark(v):
        return marks[int(v)] if marks and 0 <= int(v) < len(marks) else str(int(v))
    if marks:
        ysize = int(ysize * 1.2)
    if marks:      # long words must fit the line: the longest one sets the size
        wide = (c.col - int(110 * u)) if c.portrait else (c.col // max(n, 1) - int(24 * u))
        while ysize > 28 and max(d.textlength(m_, font=font(ysize, face="display")) for m_ in marks[:n]) > wide:
            ysize -= 4
    fy = font(ysize, face="display")
    if c.portrait:
        avail = c.zone_bottom - top
        if marks:      # same spacing whatever the count, so a growing timeline never jumps
            step = min(int(300 * u), (avail - int(150 * u)) // 4)      # room for four marks, always
            y0 = top + int(100 * u)
        else:
            step = min(int(260 * u), (avail - int(200 * u)) // max(n - 1, 1))
            y0 = top + max(0, (avail - (step * (n - 1) + int(160 * u))) // 2) + int(40 * u)
        x_line = m + int(30 * u)
        d.line([(x_line, y0), (x_line, y0 + step * (n - 1))], fill=fade(th["muted"], c.mid, 0.35), width=int(6 * u))
        prog = max(i / (n - 1) * ease_out(phase(t, starts[i] - 0.35, 0.35)) for i in range(n))  # line reaches each event as it is spoken
        d.line([(x_line, y0), (x_line, y0 + int(step * (n - 1) * prog))], fill=th["accent2"], width=int(6 * u))
        for i, (label, yr) in enumerate(ev):
            a = ease_out(phase(t, starts[i], 0.4))
            if a <= 0:
                continue
            y = y0 + i * step
            r = int(22 * u * (0.6 + 0.4 * a))
            d.ellipse([x_line - r, y - r, x_line + r, y + r], fill=th["accent"])
            tx = x_line + int(60 * u)
            d.text((tx, y - int(ysize * 0.62)), mark(yr), font=fy, fill=fade(th["accent"], c.mid, a))
            if marks and label.strip().lower() == mark(yr).strip().lower():
                continue      # no event words given: the mark stands alone
            lf, ll, ls = layout(d, label, c.col - int(110 * u), lsize, 2, face="body_bold", min_size=30)
            _lines(d, ll, tx, y + int(ysize * 0.66), lf, ls, fade(th["text"], c.mid, a), spacing=1.2)
    else:
        y_line = top + (c.zone_bottom - top) // 2
        cell = c.col // n
        d.line([(m, y_line), (m + c.col, y_line)], fill=fade(th["muted"], c.mid, 0.35), width=int(6 * u))
        prog = max(i / (n - 1) * ease_out(phase(t, starts[i] - 0.35, 0.35)) for i in range(n))
        d.line([(m, y_line), (m + int(c.col * prog), y_line)], fill=th["accent2"], width=int(6 * u))
        for i, (label, yr) in enumerate(ev):
            a = ease_out(phase(t, starts[i], 0.4))
            if a <= 0:
                continue
            x = m + cell * i + cell // 2
            r = int(22 * u * (0.6 + 0.4 * a))
            d.ellipse([x - r, y_line - r, x + r, y_line + r], fill=th["accent"])
            centered(d, x, y_line - int(ysize * 1.5), mark(yr), fy, fade(th["accent"], c.mid, a))
            lf, ll, ls = layout(d, label, cell - int(24 * u), lsize, 3, face="body_bold", min_size=28)
            _lines(d, ll, 0, y_line + int(44 * u), lf, ls, fade(th["text"], c.mid, a), center=True, cx=x, spacing=1.2)


def donut(img, d, t, dur, p, c):
    th, u, cx = c.theme, c.u, c.W // 2
    top = _header(d, t, p, c)
    n = min(len(p["labels"]), len(p["values"]), 5)
    if n < 1:
        return
    vals = [max(float(v), 0) for v in p["values"][:n]]
    total = sum(vals)
    if total > 100:  # never draw more than a whole ring
        vals = [v * 100 / total for v in vals]
    palette = [th["accent"], th["accent2"], (255, 120, 90), (170, 130, 255), (120, 220, 160)]
    legend_h = n * int(66 * u)
    R = int(min(c.col * 0.3, (c.zone_bottom - top - legend_h - int(50 * u)) * 0.5))
    R = max(R, int(120 * u))
    block = 2 * R + int(40 * u) + legend_h
    cy = top + max(0, (c.zone_bottom - top - block) // 2) + R
    S, w = 2, int(R * 0.34)
    size = (2 * R + 8) * S
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ld = ImageDraw_(layer)
    box = [4 * S, 4 * S, size - 4 * S, size - 4 * S]
    ld.arc(box, 0, 360, fill=(*th["panel"], 255), width=w * S)
    prog = ease_out(phase(t, _cue(p, "cues", 0, 0.2), 1.1))
    drawn, a0 = 360 * sum(vals) / 100 * prog, -90.0
    for i, v in enumerate(vals):
        span = 360 * v / 100
        end = min(a0 + span, -90 + drawn)
        if p.get("cues"):  # each slice sweeps as its name is spoken
            end = a0 + span * ease_out(phase(t, _cue(p, "cues", i, 0.2), 0.7))
        if end > a0 + 0.2:
            ld.arc(box, a0, max(a0 + 0.3, end - (1.5 if span > 6 else 0)), fill=(*palette[i], 255), width=w * S)
        a0 += span
    layer = layer.resize((size // S, size // S), Image.LANCZOS)
    img.paste(layer, (cx - layer.width // 2, cy - layer.height // 2), layer)
    d2 = _draw(img)
    f, _, _ = layout(d2, _num(vals[0], p["suffix"]), int(R * 0.95), int(R * 0.6), 1, face="display")
    centered(d2, cx, cy - int(R * 0.32), _num(vals[0] * (ease_out(phase(t, _cue(p, "cues", 0, 0.2), 0.7)) if p.get("cues") else prog), p["suffix"]), f, th["text"])
    y = cy + R + int(40 * u)
    lf = font(int(_size("label", c) * 0.85), face="body_bold")
    for i in range(n):
        a = ease_out(phase(t, _cue(p, "cues", i, 0.6 + i * 0.2), 0.4))
        if a <= 0:
            continue
        x = c.margin + int(c.col * 0.14)
        d2.ellipse([x, y + int(10 * u), x + int(30 * u), y + int(40 * u)], fill=fade(palette[i], c.mid, a))
        d2.text((x + int(50 * u), y), f"{p['labels'][i]}  {_num(p['values'][i], p['suffix'])}", font=lf,
                fill=fade(th["text"], c.mid, a))
        y += int(66 * u)


def line_chart(img, d, t, dur, p, c):
    th, u, m = c.theme, c.u, c.margin
    top = _header(d, t, p, c)
    n = min(len(p["labels"]), len(p["values"]), 6)
    if n < 3:
        return
    vals, labels = [float(v) for v in p["values"][:n]], p["labels"][:n]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.18 or max(abs(hi) * 0.1, 1)
    lo, hi = lo - pad, hi + pad
    h = min(int((c.zone_bottom - top) * 0.62), int(720 * u))
    y_top = top + max(0, (c.zone_bottom - top - h - int(80 * u)) // 2) + int(40 * u)
    x0, x1 = m + int(40 * u), m + c.col - int(40 * u)
    for k in range(4):  # faint grid
        y = y_top + h * k // 3
        d.line([(m, y), (m + c.col, y)], fill=fade(th["muted"], c.mid, 0.18), width=int(3 * u))
    pts = [(x0 + (x1 - x0) * i // (n - 1), y_top + int(h * (1 - (v - lo) / (hi - lo)))) for i, v in enumerate(vals)]
    if p.get("cues"):  # the line reaches each point as it is spoken
        cs = [_cue(p, "cues", i, 0.3 + i * 0.5) for i in range(n)]
        prog = sum(ease_out(phase(t, cs[i + 1] - 0.5, 0.5)) for i in range(n - 1))
        prog = max(prog, 0.0) if t >= cs[0] - 0.1 else -1.0
    else:
        prog = ease_out(phase(t, 0.3, max(1.0, dur * 0.5))) * (n - 1)
    lw = int(9 * u)
    for i in range(n - 1):
        seg = max(0.0, min(1.0, prog - i))
        if seg <= 0:
            break
        (xa, ya), (xb, yb) = pts[i], pts[i + 1]
        d.line([(xa, ya), (lerp(xa, xb, seg), lerp(ya, yb, seg))], fill=th["accent"], width=lw)
    fl, fv = font(int(_size("chart", c) * 0.95), face="body"), font(_size("chart", c), face="body_bold")
    for i, ((x, y), v, lab) in enumerate(zip(pts, vals, labels)):
        if prog < i - 0.05:
            break
        r = int(15 * u)
        d.ellipse([x - r, y - r, x + r, y + r], fill=th["accent"], outline=th["bg_top"], width=int(4 * u))
        centered(d, x, y - int(70 * u), _num(v, p["suffix"]), fv, th["text"])
        lf, ll, ls = layout(d, lab, (x1 - x0) // max(n - 1, 1) + int(40 * u), int(_size("chart", c) * 0.9), 1,
                            face="body", min_size=26)
        centered(d, x, y_top + h + int(34 * u), ll[0], lf, th["muted"])


# ---------------------------------------------------------------- icon graphics and b-roll callouts

def _back(x):
    """Ease with a small overshoot: things pop into place."""
    x = max(0.0, min(1.0, x))
    c1 = 1.9
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def icon_row(img, d, t, dur, p, c):
    """One to three big round badges with a picture and a short label, joined by an arrow, a plus or VS.
    Each badge pops in when the narrator says its word, so the picture meets the voice."""
    th, u = c.theme, c.u
    items = [x for x in p["items"] if x][:3]
    n = len(items)
    if n == 0:
        return title_card(img, d, t, dur, {**p, "headline": p["headline"] or "Key idea"}, c)
    icons = list(p.get("icons") or [])
    icons = [(icons[i] if i < len(icons) and icons[i] else (p.get("icon") if p.get("icon") not in (None, "none") else pick_icon(items[i])))
             for i in range(n)]
    top = c.zone_top
    if p["headline"]:
        a0 = ease_out(phase(t, 0.0, 0.4))
        f, lines, size = _fit(d, "title", p["headline"], c, scale=0.8)
        top = _lines(d, lines, c.margin, c.zone_top, f, size, fade(th["accent"], c.mid, a0), spacing=1.15) + int(30 * u)
    conn = p.get("layout") if p.get("layout") in ("arrow", "plus", "versus") else ("arrow" if n > 1 else "none")
    span = int(c.W * 0.92) if n > 1 else c.col
    left = (c.W - span) // 2
    slot = span // n
    badge = int(min(slot * (0.78 if n > 1 and conn != "none" else 0.86), c.zone_h * 0.62, 640 * u))
    gap_label = int(24 * u)
    f, lines, size = layout(d, "word " * 3, slot - int(16 * u), int(_size("label", c) * (1.15 if n == 1 else 0.95)), 2,
                            face="body_bold", min_size=30)
    label_h = int(size * 1.2) * 2
    total_h = badge + gap_label + label_h
    y0 = top + max(0, (c.zone_bottom - top - total_h) // 2)
    cy = y0 + badge // 2
    step = max(0.5, min(1.0, (dur - 0.8) / n))
    starts = [_cue(p, "cues", i, 0.3 + i * step) for i in range(n)]
    shown = max([i for i in range(n) if t >= starts[i]] or [-1])
    for i, label in enumerate(items):
        cx = left + slot * i + slot // 2
        a = phase(t, starts[i], 0.45)
        if a <= 0:
            continue
        k = _back(a)
        r = max(4, int(badge / 2 * k))
        bob = math.sin(t * 2.4 + i) * 6 * u if a >= 1 else 0
        fa = ease_out(a)
        ring = th["accent"] if i == shown else th["accent2"]
        d.ellipse([cx - r, cy - r + bob, cx + r, cy + r + bob], fill=fade(th["panel"], c.mid, fa),
                  outline=fade(ring, c.mid, fa), width=max(3, int(7 * u)))
        draw_icon_any = _icon
        real = str(icons[i]).startswith("img:")
        draw_icon_any(d, icons[i], cx, cy + bob, int(r * (0.9 if real else 0.58)), fade(th["text"], c.mid, fa),
                      fade(th["accent"], c.mid, fa), fade(th["panel"], c.mid, fa), alpha=fa, circle=True)
        lf, ll, lsize = layout(d, label, slot - int(16 * u), int(_size("label", c) * (1.15 if n == 1 else 0.95)), 2,
                               face="body_bold", min_size=30)
        _lines(d, ll, 0, cy + badge // 2 + gap_label, lf, lsize, fade(th["text"], c.mid, fa), center=True, cx=cx,
               spacing=1.2)
        if i > 0 and conn != "none":
            pa = ease_out(phase(t, starts[i] - 0.2, 0.3))
            px = left + slot * i
            col = fade(th["accent"], c.mid, pa)
            if conn == "arrow":
                half = int(min(slot * 0.16, 70 * u))
                _arrow(d, px - half, cy, px + half, cy, pa, col, int(8 * u), int(30 * u))
            elif conn == "plus":
                q = int(34 * u * pa)
                d.line([(px - q, cy), (px + q, cy)], fill=col, width=int(12 * u))
                d.line([(px, cy - q), (px, cy + q)], fill=col, width=int(12 * u))
            else:
                vf, vl, vs = layout(d, "VS", int(160 * u), int(70 * u), 1, face="display", min_size=30)
                d.rounded_rectangle([px - int(60 * u), cy - int(38 * u), px + int(60 * u), cy + int(38 * u)],
                                    radius=int(20 * u), fill=fade(th["accent"], c.mid, pa))
                centered(d, px, cy - int(vs * 0.62), "VS", vf, fade((10, 14, 24), c.mid, pa))


def broll(img, d, t, dur, p, c):
    """Clean footage with one small label that slides in at the spoken word (the backdrop is the picture)."""
    text = (p.get("headline") or "").strip()
    if not text:
        return
    th, u = c.theme, c.u
    start = _cue(p, "cues", 0, 0.5)
    a = ease_out(phase(t, start, 0.35)) * (1 - ease_out(phase(t, dur - 0.3, 0.3)))
    if a <= 0:
        return
    icon = p.get("icon") if p.get("icon") not in (None, "none") else pick_icon(text, "")
    f, lines, size = layout(d, text.upper(), int(c.col * 0.62), int(70 * u), 1, face="display", min_size=34)
    h = int(size * 1.0) + int(46 * u)
    pad = int(26 * u)
    iw = h if icon else 0
    w = text_w(d, lines[0], f) + pad * 2 + iw
    x0 = c.margin - int((1 - a) * 160 * u)
    y0 = c.zone_top
    d.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=int(h * 0.3), fill=fade(th["panel"], c.mid, a),
                        outline=fade(th["accent"], c.mid, a), width=max(3, int(5 * u)))
    if icon:
        _icon(d, icon, x0 + h // 2, y0 + h // 2, int(h * 0.32), fade(th["text"], c.mid, a),
              fade(th["accent"], c.mid, a), fade(th["panel"], c.mid, a))
    d.text((x0 + iw + pad // 2, y0 + (h - size) // 2 - int(size * 0.08)), lines[0], font=f,
           fill=fade(th["text"], c.mid, a))



# ------------------------------------------------------------------------------------------ explainer pictures
# chat, panel and checklist show the actual words of an example. Each element appears when it is spoken; with
# params["carry"] = k the first k elements are already on screen (the picture builds up across a story part).

def _bubble_colors(role, th):
    if role == "wrong":
        return (255, 90, 110), (70, 22, 34)
    if role == "right":
        return (70, 220, 140), (18, 62, 44)
    if role == "reply":
        return th["accent2"], th["panel"]
    return None, th["panel"]


def chat(img, d, t, dur, p, c):
    """A conversation: the question on the left, the answers on the right (red when the answer is wrong, green when right)."""
    th, u = c.theme, c.u
    msgs = [x for x in p["items"] if x][:5]
    roles = list(p.get("icons") or [])
    drop = int(c.zone_h * 0.10)      # a fixed start, so elements carried over never move when more are added
    roles = [roles[i] if i < len(roles) and roles[i] else ("ask" if i % 2 == 0 else "reply") for i in range(len(msgs))]
    top = c.zone_top + drop
    if p["headline"]:
        a0 = ease_out(phase(t, 0.0, 0.4))
        f, lines, size = _fit(d, "title", p["headline"], c, scale=0.7)
        top = _lines(d, lines, c.margin, c.zone_top, f, size, fade(th["accent"], c.mid, a0), spacing=1.15) + int(26 * u)
    maxw, pad, gap = int(c.col * 0.86), int(28 * u), int(26 * u)
    boxes, y = [], top
    for m, r in zip(msgs, roles):
        f, lines, size = layout(d, m, maxw - 2 * pad, int(_size("bullet", c) * 1.12), 3, face="body_bold", min_size=34)
        w = min(maxw, max(text_w(d, ln, f) for ln in lines) + 2 * pad)
        h = int(size * 1.25) * len(lines) + 2 * pad
        boxes.append((f, lines, size, w, h, y))
        y += h + gap
    shrink = min(1.0, (c.zone_bottom - top) / max(y - gap - top, 1))
    step = max(0.6, min(1.2, (dur - 0.8) / max(len(msgs), 1)))
    for i, ((f, lines, size, w, h, y0), r) in enumerate(zip(boxes, roles)):
        a = ease_out(phase(t, _cue(p, "cues", i, 0.3 + i * step), 0.4))
        if a <= 0:
            continue
        y0 = top + int((y0 - top) * shrink)
        h = int(h * shrink) if shrink < 1 else h
        left = r in ("ask",)
        x = c.margin + (0 if left else c.col - w)
        x += int((1 - a) * (-70 if left else 70) * u)
        edge, fill = _bubble_colors(r, th)
        d.rounded_rectangle([x, y0, x + w, y0 + h], radius=int(34 * u), fill=fade(fill, c.mid, a),
                            outline=fade(edge, c.mid, a) if edge else None, width=int(6 * u))
        _lines(d, lines, x + pad, y0 + pad * (0.9 if shrink < 1 else 1), f, int(size * (shrink if shrink < 1 else 1)),
               fade(th["text"], c.mid, a), spacing=1.25)


def panel(img, d, t, dur, p, c):
    """A window (an app, a prompt, a note) whose lines appear one by one; the key line is highlighted in the accent colour."""
    th, u = c.theme, c.u
    lines_in = [x for x in p["items"] if x][:7]
    hot = {x.lower() for x in p.get("items2") or []}
    x0, w = c.margin, c.col
    bar = int(64 * u)
    top = c.zone_top + int(c.zone_h * 0.10)
    pad = int(26 * u)
    size0 = int(_size("bullet", c) * 1.05)
    rows, y = [], top + bar + pad
    for ln in lines_in:
        f, wl, size = layout(d, ln, w - 2 * pad - int(10 * u), size0, 2, face="body_bold", min_size=30)
        h = int(size * 1.25) * len(wl) + int(18 * u)
        rows.append((f, wl, size, y, h, ln.lower() in hot))
        y += h + int(8 * u)
    bottom = min(max(y + pad, top + bar + int(300 * u)), c.zone_bottom)
    squeeze = min(1.0, (bottom - top - bar - 2 * pad) / max(y - top - bar - pad, 1))
    a0 = ease_out(phase(t, 0.0, 0.4))
    d.rounded_rectangle([x0, top, x0 + w, bottom], radius=int(26 * u), fill=fade(th["panel"], c.mid, a0),
                        outline=fade(th["accent2"], c.mid, a0), width=int(4 * u))
    for k, col in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        cx = x0 + int((34 + 34 * k) * u)
        d.ellipse([cx - int(10 * u), top + bar // 2 - int(10 * u), cx + int(10 * u), top + bar // 2 + int(10 * u)],
                  fill=fade(col, c.mid, a0))
    if p["headline"]:
        hf, hl, hs = layout(d, p["headline"], w - int(200 * u), int(_size("subtitle", c) * 0.85), 1, face="body_bold",
                            min_size=28)
        d.text((x0 + int(150 * u), top + (bar - hs) // 2 - int(4 * u)), hl[0] if hl else "", font=hf,
               fill=fade(th["muted"], c.mid, a0))
    step = max(0.5, min(1.0, (dur - 0.8) / max(len(rows), 1)))
    for i, (f, wl, size, y1, h, is_hot) in enumerate(rows):
        a = ease_out(phase(t, _cue(p, "cues", i, 0.3 + i * step), 0.35))
        if a <= 0:
            continue
        yy = top + bar + pad + int((y1 - top - bar - pad) * squeeze)
        sz = int(size * squeeze)
        hh = int(h * squeeze)
        if is_hot:
            d.rounded_rectangle([x0 + int(14 * u), yy - int(4 * u), x0 + w - int(14 * u), yy + hh - int(8 * u)],
                                radius=int(12 * u), fill=fade(th["accent"], c.mid, a))
        ink = (12, 16, 28) if is_hot else th["text"]
        _lines(d, wl, x0 + pad, yy, f if squeeze >= 1 else layout(d, " ".join(wl), w, sz, 2, face="body_bold", min_size=24)[0],
               sz, fade(ink, c.mid, a), spacing=1.25)


def checklist(img, d, t, dur, p, c):
    """Rows that get ticked (or crossed) one by one."""
    th, u = c.theme, c.u
    rows_in = [x for x in p["items"] if x][:6]
    roles = list(p.get("icons") or [])
    top = c.zone_top + int(c.zone_h * 0.10)
    if p["headline"]:
        a0 = ease_out(phase(t, 0.0, 0.4))
        f, lines, size = _fit(d, "title", p["headline"], c, scale=0.75)
        top = _lines(d, lines, c.margin, c.zone_top, f, size, fade(th["accent"], c.mid, a0), spacing=1.15) + int(26 * u)
    n = max(len(rows_in), 1)
    gap = int(18 * u)
    rh = min(int(150 * u), (c.zone_bottom - top - gap * (n - 1)) // n)
    step = max(0.5, min(1.0, (dur - 0.8) / n))
    for i, row in enumerate(rows_in):
        a = ease_out(phase(t, _cue(p, "cues", i, 0.3 + i * step), 0.4))
        if a <= 0:
            continue
        y0 = top + i * (rh + gap)
        bad = i < len(roles) and roles[i] in ("no", "wrong")
        d.rounded_rectangle([c.margin, y0, c.margin + c.col, y0 + rh], radius=int(24 * u),
                            fill=fade(th["panel"], c.mid, a), outline=fade((255, 90, 110) if bad else th["accent2"], c.mid, a),
                            width=int(4 * u))
        r = int(rh * 0.30)
        cx, cy = c.margin + int(rh * 0.55), y0 + rh // 2
        colr = (255, 90, 110) if bad else (70, 220, 140)
        k = _back(phase(t, _cue(p, "cues", i, 0.3 + i * step) + 0.1, 0.35))
        rr = max(2, int(r * k))
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=fade(colr, c.mid, a))
        if k > 0.6:
            q = rr * 0.5
            if bad:
                d.line([(cx - q, cy - q), (cx + q, cy + q)], fill=fade((20, 20, 30), c.mid, a), width=max(3, int(8 * u)))
                d.line([(cx - q, cy + q), (cx + q, cy - q)], fill=fade((20, 20, 30), c.mid, a), width=max(3, int(8 * u)))
            else:
                d.line([(cx - q, cy), (cx - q * 0.2, cy + q * 0.8), (cx + q, cy - q * 0.7)],
                       fill=fade((20, 20, 30), c.mid, a), width=max(3, int(8 * u)), joint="curve")
        f, wl, size = layout(d, row, c.col - int(rh * 1.1) - int(20 * u), int(_size("bullet", c) * 1.1), 2,
                             face="body_bold", min_size=30)
        ty = y0 + (rh - int(size * 1.2) * len(wl)) // 2
        _lines(d, wl, c.margin + int(rh * 1.0), ty, f, size, fade(th["text"], c.mid, a), spacing=1.2)


TEMPLATES = {
    "title_card": title_card,
    "big_number": big_number,
    "bullet_reveal": bullet_reveal,
    "bar_chart": bar_chart,
    "cta_card": cta_card,
    "diagram": diagram,
    "timeline": timeline,
    "donut": donut,
    "line_chart": line_chart,
    "icon_row": icon_row,
    "broll": broll,
    "chat": chat,
    "panel": panel,
    "checklist": checklist,
}