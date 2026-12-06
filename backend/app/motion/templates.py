import math

from .theme import font
from .utils import centered, ease_out, ease_out_expo, fade, layout, lerp, phase


def _lines(d, lines, x, y, f, size, fill, center=False, cx=0, spacing=1.2):
    lh = int(size * spacing)
    for i, ln in enumerate(lines):
        if center:
            centered(d, cx, y + i * lh, ln, f, fill)
        else:
            d.text((x, y + i * lh), ln, font=f, fill=fill)
    return y + len(lines) * lh


def title_card(img, d, t, dur, p, c):
    th, cx = c.theme, c.W // 2
    a = ease_out(phase(t, 0.0, 0.7))
    f, lines, size = layout(d, p["headline"], c.col, int(112 * c.u), 4)
    block = int(size * 1.2) * len(lines)
    y = int(c.H * 0.42 - block / 2 + (1 - a) * 40 * c.u)
    y = _lines(d, lines, 0, y, f, size, fade(th["text"], c.mid, a), center=True, cx=cx)

    bar_w = int(c.W * 0.22 * ease_out(phase(t, 0.4, 0.6)))
    by = y + int(24 * c.u)
    if bar_w >= 8:
        d.rounded_rectangle([cx - bar_w // 2, by, cx + bar_w // 2, by + int(10 * c.u)],
                            radius=min(int(5 * c.u), bar_w // 2), fill=th["accent"])
    if p["subline"]:
        a2 = ease_out(phase(t, 0.7, 0.7))
        f2, l2, s2 = layout(d, p["subline"], c.col, int(48 * c.u), 3, bold=False)
        _lines(d, l2, 0, by + int(50 * c.u) + int((1 - a2) * 20 * c.u), f2, s2,
               fade(th["muted"], c.mid, a2), center=True, cx=cx, spacing=1.3)


def big_number(img, d, t, dur, p, c):
    th, cx = c.theme, c.W // 2
    s0, s1 = float(p["number_start"]), float(p["number_end"])
    dec = 0 if (s0 == int(s0) and s1 == int(s1)) else 1
    prog = ease_out_expo(phase(t, 0.3, max(0.8, dur * 0.65)))
    val = lerp(s0, s1, prog)

    def fmt(v):
        return f"{p['prefix']}{v:,.{dec}f}{p['suffix']}"

    widest = max((fmt(s0), fmt(s1)), key=len)
    f, _, size = layout(d, widest, c.col, int(230 * c.u), 1)
    a = ease_out(phase(t, 0.0, 0.4))
    y = int(c.H * 0.34)
    centered(d, cx, y, fmt(val), f, fade(th["accent"], c.mid, a))
    y += int(size * 1.25)

    bar_w = int(c.W * 0.18 * ease_out(phase(t, 0.3, 0.6)))
    if bar_w >= 8:
        d.rounded_rectangle([cx - bar_w // 2, y, cx + bar_w // 2, y + int(8 * c.u)],
                            radius=min(int(4 * c.u), bar_w // 2), fill=th["accent2"])
    y += int(40 * c.u)

    a2 = ease_out(phase(t, 0.5, 0.6))
    if p["headline"]:
        f2, l2, s2 = layout(d, p["headline"], c.col, int(64 * c.u), 3)
        y = _lines(d, l2, 0, y, f2, s2, fade(th["text"], c.mid, a2), center=True, cx=cx)
    if p["subline"]:
        a3 = ease_out(phase(t, 0.9, 0.6))
        f3, l3, s3 = layout(d, p["subline"], c.col, int(44 * c.u), 2, bold=False)
        _lines(d, l3, 0, y + int(16 * c.u), f3, s3, fade(th["muted"], c.mid, a3), center=True, cx=cx)


def bullet_reveal(img, d, t, dur, p, c):
    th, m = c.theme, c.margin
    a = ease_out(phase(t, 0.0, 0.6))
    f, lines, size = layout(d, p["headline"], c.col, int(76 * c.u), 2)
    y = _lines(d, lines, m, int(c.H * 0.14), f, size, fade(th["accent"], c.mid, a))
    y += int(50 * c.u)

    bullets = [b for b in p["bullets"] if b][:6]
    step = max(0.5, min(1.2, (dur - 1.0) / max(len(bullets), 1)))
    for i, b in enumerate(bullets):
        ai = ease_out(phase(t, 0.6 + i * step, 0.5))
        fb, bl, bs = layout(d, b, int(c.col * 0.88), int(56 * c.u), 3, bold=False)
        x = m + int((1 - ai) * -50 * c.u)
        r = int(11 * c.u)
        cy = y + int(bs * 0.6)
        d.ellipse([x, cy - r, x + 2 * r, cy + r], fill=fade(th["accent2"], c.mid, ai))
        y = _lines(d, bl, x + 2 * r + int(24 * c.u), y, fb, bs, fade(th["text"], c.mid, ai))
        y += int(36 * c.u)


def bar_chart(img, d, t, dur, p, c):
    th, m = c.theme, c.margin
    a = ease_out(phase(t, 0.0, 0.6))
    f, lines, size = layout(d, p["headline"], c.col, int(70 * c.u), 2)
    y = _lines(d, lines, m, int(c.H * 0.12), f, size, fade(th["text"], c.mid, a))
    y += int(50 * c.u)

    n = min(len(p["labels"]), len(p["values"]), 6)
    if n == 0:
        return
    vals = [max(float(v), 0) for v in p["values"][:n]]
    vmax = max(vals) or 1
    dec = 0 if all(v == int(v) for v in vals) else 1
    area = c.col - int(240 * c.u)
    row = min(int(150 * c.u), int((c.H * 0.9 - y) / n))
    flab, fval = font(int(40 * c.u), False), font(int(44 * c.u), True)

    for i in range(n):
        g = ease_out(phase(t, 0.5 + i * 0.25, 0.9))
        txt_a = min(1.0, g * 2)
        d.text((m, y), p["labels"][i], font=flab, fill=fade(th["muted"], c.mid, txt_a))
        by, h = y + int(52 * c.u), int(44 * c.u)
        length = int(area * vals[i] / vmax * g)
        if length >= 4:
            d.rounded_rectangle([m, by, m + length, by + h], radius=min(h // 2, length // 2),
                                fill=th["accent"] if i % 2 == 0 else th["accent2"])
        d.text((m + length + int(16 * c.u), by - int(2 * c.u)),
               f"{vals[i] * g:,.{dec}f}{p['suffix']}", font=fval, fill=fade(th["text"], c.mid, txt_a))
        y += row


def cta_card(img, d, t, dur, p, c):
    th, cx = c.theme, c.W // 2
    a = ease_out(phase(t, 0.0, 0.6))
    f, lines, size = layout(d, p["headline"], c.col, int(92 * c.u), 3)
    y = int(c.H * 0.34) + int((1 - a) * 30 * c.u)
    y = _lines(d, lines, 0, y, f, size, fade(th["text"], c.mid, a), center=True, cx=cx)

    pop = ease_out(phase(t, 0.5, 0.5))
    pulse = 1 + 0.035 * math.sin((t - 1.0) * 6) if t > 1.0 else 1
    bw, bh = int(c.col * 0.62 * pop * pulse), int(150 * c.u * pop * pulse)
    by = y + int(80 * c.u)
    if bw >= 8 and bh >= 8:
        d.rounded_rectangle([cx - bw // 2, by, cx + bw // 2, by + bh], radius=bh // 2, fill=th["accent"])
        fb = font(max(8, int(60 * c.u * pop * pulse)), True)
        d.text((cx, by + bh / 2), p["subline"] or "Subscribe", font=fb, fill=th["bg_top"], anchor="mm")


TEMPLATES = {
    "title_card": title_card,
    "big_number": big_number,
    "bullet_reveal": bullet_reveal,
    "bar_chart": bar_chart,
    "cta_card": cta_card,
}