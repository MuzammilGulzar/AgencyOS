"""More pictures for graphics, drawn in code from basic shapes (no downloads, any size, any colour).

draw_icon(d, kind, cx, cy, r, col, col2, hole): r is the half-size in pixels, col the main ink, col2 the accent
and hole the colour of whatever is behind the icon (used to cut holes). Unknown names draw nothing and return False.
"""
import math

NAMES = ("factory", "coin", "people", "building", "globe", "scale", "up", "down", "lock", "book", "bulb", "heart",
         "shield", "cart", "house", "clock", "chart", "flag", "vote", "bread", "wrench", "brain", "neuron", "archive")


def draw_icon(d, kind, cx, cy, r, col, col2, hole) -> bool:
    w = max(2, int(r * 0.09))
    box = lambda x0, y0, x1, y1: [cx + x0 * r, cy + y0 * r, cx + x1 * r, cy + y1 * r]
    if kind == "factory":
        d.rectangle(box(-0.9, -0.05, 0.9, 0.8), fill=col)
        d.polygon([(cx - 0.9 * r, cy - 0.05 * r), (cx - 0.9 * r, cy - 0.45 * r), (cx - 0.45 * r, cy - 0.05 * r),
                   (cx - 0.45 * r, cy - 0.45 * r), (cx, cy - 0.05 * r), (cx, cy - 0.45 * r),
                   (cx + 0.45 * r, cy - 0.05 * r)], fill=col)
        d.rectangle(box(0.45, -0.85, 0.75, 0.0), fill=col)
        for k in range(3):
            d.rectangle(box(-0.7 + k * 0.5, 0.25, -0.45 + k * 0.5, 0.5), fill=hole)
    elif kind == "coin":   # a stack of coins seen from the side: reads as money at any size
        for k in range(3):
            y = 0.45 - k * 0.42
            d.ellipse(box(-0.8, y - 0.3, 0.8, y + 0.3), fill=col if k % 2 == 0 else col2)
            d.ellipse(box(-0.8, y - 0.3, 0.8, y + 0.3), outline=hole, width=w)
        d.ellipse(box(-0.45, -0.93, 0.45, -0.45), fill=col2, outline=hole, width=w)
    elif kind == "bread":
        d.rounded_rectangle(box(-0.9, -0.35, 0.9, 0.7), radius=int(r * 0.45), fill=col)
        d.ellipse(box(-0.9, -0.75, 0.9, 0.1), fill=col)
        for k in range(3):
            x = -0.45 + k * 0.45
            d.line([(cx + (x - 0.12) * r, cy - 0.25 * r), (cx + (x + 0.12) * r, cy + 0.05 * r)], fill=hole, width=w * 2)
    elif kind == "wrench":
        d.line([(cx - 0.65 * r, cy + 0.65 * r), (cx + 0.3 * r, cy - 0.3 * r)], fill=col, width=int(r * 0.36))
        d.ellipse(box(0.0, -0.9, 0.95, 0.05), fill=col)
        d.polygon([(cx + 0.5 * r, cy - 0.95 * r), (cx + 0.95 * r, cy - 0.5 * r), (cx + 0.5 * r, cy - 0.45 * r)], fill=hole)
    elif kind == "people":
        for dx, s, c in ((-0.5, 0.78, col), (0.5, 0.78, col), (0.0, 1.0, col2)):
            x, y = cx + dx * r, cy + (0.0 if s == 1.0 else 0.12) * r
            d.ellipse([x - 0.24 * r * s, y - 0.7 * r * s, x + 0.24 * r * s, y - 0.22 * r * s], fill=c)
            d.pieslice([x - 0.5 * r * s, y - 0.12 * r * s, x + 0.5 * r * s, y + 0.95 * r * s], 180, 360, fill=c)
    elif kind == "building":
        d.rectangle(box(-0.55, -0.85, 0.55, 0.85), fill=col)
        for i in range(4):
            for j in range(2):
                d.rectangle(box(-0.35 + j * 0.45, -0.65 + i * 0.35, -0.12 + j * 0.45, -0.45 + i * 0.35), fill=hole)
        d.rectangle(box(-0.15, 0.45, 0.15, 0.85), fill=hole)
    elif kind == "globe":
        d.ellipse(box(-0.9, -0.9, 0.9, 0.9), outline=col, width=w)
        d.ellipse(box(-0.38, -0.9, 0.38, 0.9), outline=col, width=w)
        d.line([(cx - 0.9 * r, cy), (cx + 0.9 * r, cy)], fill=col, width=w)
        d.arc(box(-0.8, -0.55, 0.8, 0.55), 0, 360, fill=col, width=max(1, w // 2))
    elif kind == "scale":
        d.line([(cx, cy - 0.8 * r), (cx, cy + 0.8 * r)], fill=col, width=w * 2)
        d.line([(cx - 0.8 * r, cy - 0.5 * r), (cx + 0.8 * r, cy - 0.5 * r)], fill=col, width=w * 2)
        d.rectangle(box(-0.45, 0.75, 0.45, 0.88), fill=col)
        for sx in (-0.8, 0.8):
            d.line([(cx + sx * r, cy - 0.5 * r), (cx + (sx - 0.3) * r, cy + 0.1 * r)], fill=col, width=w)
            d.line([(cx + sx * r, cy - 0.5 * r), (cx + (sx + 0.3) * r, cy + 0.1 * r)], fill=col, width=w)
            d.pieslice(box(sx - 0.3, -0.1, sx + 0.3, 0.3), 0, 180, fill=col2)
    elif kind in ("up", "down"):
        s = -1 if kind == "up" else 1
        d.polygon([(cx - 0.8 * r, cy - s * 0.1 * r), (cx + 0.8 * r, cy - s * 0.1 * r), (cx, cy + s * 0.8 * r)], fill=col2)
        d.rectangle(box(-0.3, -0.8 if s == 1 else -0.1, 0.3, 0.1 if s == 1 else 0.8), fill=col)
    elif kind == "lock":
        d.arc(box(-0.5, -0.95, 0.5, 0.05), 180, 360, fill=col, width=w * 2)
        d.line([(cx - 0.5 * r, cy - 0.45 * r), (cx - 0.5 * r, cy - 0.05 * r)], fill=col, width=w * 2)
        d.line([(cx + 0.5 * r, cy - 0.45 * r), (cx + 0.5 * r, cy - 0.05 * r)], fill=col, width=w * 2)
        d.rounded_rectangle(box(-0.8, -0.1, 0.8, 0.9), radius=int(0.12 * r), fill=col)
        d.ellipse(box(-0.14, 0.2, 0.14, 0.48), fill=hole)
        d.rectangle(box(-0.06, 0.4, 0.06, 0.7), fill=hole)
    elif kind == "book":
        d.polygon([(cx, cy - 0.55 * r), (cx - 0.9 * r, cy - 0.7 * r), (cx - 0.9 * r, cy + 0.6 * r), (cx, cy + 0.75 * r)], fill=col)
        d.polygon([(cx, cy - 0.55 * r), (cx + 0.9 * r, cy - 0.7 * r), (cx + 0.9 * r, cy + 0.6 * r), (cx, cy + 0.75 * r)], fill=col2)
        d.line([(cx, cy - 0.55 * r), (cx, cy + 0.75 * r)], fill=hole, width=w)
    elif kind == "bulb":
        d.ellipse(box(-0.6, -0.9, 0.6, 0.3), fill=col2)
        d.polygon([(cx - 0.35 * r, cy + 0.15 * r), (cx + 0.35 * r, cy + 0.15 * r), (cx + 0.22 * r, cy + 0.55 * r),
                   (cx - 0.22 * r, cy + 0.55 * r)], fill=col2)
        d.rectangle(box(-0.25, 0.6, 0.25, 0.72), fill=col)
        d.rectangle(box(-0.18, 0.76, 0.18, 0.88), fill=col)
    elif kind == "heart":
        d.ellipse(box(-0.85, -0.8, 0.05, 0.1), fill=col2)
        d.ellipse(box(-0.05, -0.8, 0.85, 0.1), fill=col2)
        d.polygon([(cx - 0.82 * r, cy - 0.2 * r), (cx + 0.82 * r, cy - 0.2 * r), (cx, cy + 0.85 * r)], fill=col2)
    elif kind == "shield":
        d.polygon([(cx - 0.75 * r, cy - 0.8 * r), (cx + 0.75 * r, cy - 0.8 * r), (cx + 0.75 * r, cy + 0.05 * r),
                   (cx, cy + 0.9 * r), (cx - 0.75 * r, cy + 0.05 * r)], fill=col)
        d.line([(cx - 0.3 * r, cy), (cx - 0.05 * r, cy + 0.28 * r), (cx + 0.38 * r, cy - 0.3 * r)], fill=hole, width=w * 2)
    elif kind == "cart":
        d.line([(cx - 0.95 * r, cy - 0.7 * r), (cx - 0.65 * r, cy - 0.7 * r), (cx - 0.4 * r, cy + 0.35 * r),
                (cx + 0.7 * r, cy + 0.35 * r)], fill=col, width=w * 2, joint="curve")
        d.polygon([(cx - 0.6 * r, cy - 0.45 * r), (cx + 0.9 * r, cy - 0.45 * r), (cx + 0.7 * r, cy + 0.2 * r),
                   (cx - 0.45 * r, cy + 0.2 * r)], fill=col)
        for dx in (-0.3, 0.55):
            d.ellipse(box(dx - 0.14, 0.5, dx + 0.14, 0.78), fill=col2)
    elif kind == "house":
        d.polygon([(cx - 0.95 * r, cy - 0.05 * r), (cx, cy - 0.85 * r), (cx + 0.95 * r, cy - 0.05 * r)], fill=col2)
        d.rectangle(box(-0.7, -0.05, 0.7, 0.85), fill=col)
        d.rectangle(box(-0.17, 0.3, 0.17, 0.85), fill=hole)
    elif kind == "clock":
        d.ellipse(box(-0.9, -0.9, 0.9, 0.9), outline=col, width=w * 2)
        d.line([(cx, cy), (cx, cy - 0.55 * r)], fill=col2, width=w * 2)
        d.line([(cx, cy), (cx + 0.4 * r, cy + 0.15 * r)], fill=col, width=w * 2)
    elif kind == "chart":
        for k, hgt in enumerate((0.4, 0.8, 0.6, 1.2)):
            x0 = -0.9 + k * 0.48
            d.rectangle(box(x0, 0.85 - hgt * 1.5, x0 + 0.34, 0.85), fill=col2 if k == 3 else col)
    elif kind == "flag":
        d.line([(cx - 0.6 * r, cy - 0.9 * r), (cx - 0.6 * r, cy + 0.9 * r)], fill=col, width=w * 2)
        d.polygon([(cx - 0.6 * r, cy - 0.85 * r), (cx + 0.85 * r, cy - 0.55 * r), (cx - 0.6 * r, cy - 0.1 * r)], fill=col2)
    elif kind == "vote":
        d.rounded_rectangle(box(-0.8, -0.1, 0.8, 0.85), radius=int(0.1 * r), fill=col)
        d.rectangle(box(-0.35, 0.1, 0.35, 0.18), fill=hole)
        d.polygon([(cx - 0.3 * r, cy - 0.15 * r), (cx + 0.3 * r, cy - 0.15 * r), (cx + 0.38 * r, cy - 0.75 * r),
                   (cx - 0.22 * r, cy - 0.82 * r)], fill=col2)
    elif kind == "phone":
        d.rounded_rectangle(box(-0.5, -0.95, 0.5, 0.95), radius=int(0.18 * r), fill=col)
        d.rounded_rectangle(box(-0.4, -0.72, 0.4, 0.62), radius=int(0.06 * r), fill=hole)
        d.ellipse(box(-0.09, 0.7, 0.09, 0.88), fill=hole)
        d.rectangle(box(-0.18, -0.55, 0.18, -0.2), fill=col2)
    elif kind == "server":
        for k in range(3):
            y = -0.85 + k * 0.62
            d.rounded_rectangle(box(-0.85, y, 0.85, y + 0.5), radius=int(0.1 * r), fill=col if k != 1 else col2)
            d.ellipse(box(0.45, y + 0.15, 0.65, y + 0.35), fill=hole)
            d.rectangle(box(-0.65, y + 0.2, -0.1, y + 0.3), fill=hole)
    elif kind == "cloud":
        d.ellipse(box(-0.95, -0.1, -0.15, 0.7), fill=col)
        d.ellipse(box(-0.45, -0.75, 0.55, 0.25), fill=col)
        d.ellipse(box(0.1, -0.3, 0.95, 0.7), fill=col)
        d.rectangle(box(-0.55, 0.1, 0.55, 0.7), fill=col)
    elif kind == "battery":
        d.rounded_rectangle(box(-0.95, -0.5, 0.75, 0.5), radius=int(0.1 * r), outline=col, width=w * 2)
        d.rectangle(box(0.75, -0.2, 0.95, 0.2), fill=col)
        for k in range(3):
            d.rectangle(box(-0.78 + k * 0.5, -0.32, -0.38 + k * 0.5, 0.32), fill=col2 if k == 2 else col)
    elif kind == "wifi":
        for k, rad in enumerate((0.95, 0.65, 0.35)):
            d.arc(box(-rad, 0.7 - rad * 1.6, rad, 0.7 + rad * 0.4), 215, 325, fill=col2 if k == 2 else col, width=w * 3)
        d.ellipse(box(-0.12, 0.55, 0.12, 0.79), fill=col2)
    elif kind == "key":
        d.ellipse(box(-0.95, -0.45, -0.1, 0.4), outline=col, width=w * 3)
        d.line([(cx - 0.1 * r, cy), (cx + 0.9 * r, cy)], fill=col, width=w * 3)
        d.line([(cx + 0.55 * r, cy), (cx + 0.55 * r, cy + 0.4 * r)], fill=col2, width=w * 3)
        d.line([(cx + 0.85 * r, cy), (cx + 0.85 * r, cy + 0.3 * r)], fill=col2, width=w * 3)
    elif kind == "eye":
        d.polygon([(cx - 0.95 * r, cy), (cx - 0.4 * r, cy - 0.5 * r), (cx + 0.4 * r, cy - 0.5 * r), (cx + 0.95 * r, cy),
                   (cx + 0.4 * r, cy + 0.5 * r), (cx - 0.4 * r, cy + 0.5 * r)], fill=col)
        d.ellipse(box(-0.3, -0.3, 0.3, 0.3), fill=hole)
        d.ellipse(box(-0.14, -0.14, 0.14, 0.14), fill=col2)
    elif kind == "brain":   # side view: a big rounded mass, a small rear lobe, a stem and curled folds
        d.ellipse(box(-0.97, -0.8, 0.97, 0.45), fill=col)
        d.ellipse(box(0.15, 0.1, 0.85, 0.65), fill=col)
        d.polygon([(cx - 0.1 * r, cy + 0.3 * r), (cx + 0.15 * r, cy + 0.3 * r), (cx + 0.05 * r, cy + 0.9 * r),
                   (cx - 0.2 * r, cy + 0.9 * r)], fill=col)
        d.arc(box(-0.7, -0.55, -0.1, 0.05), 180, 360, fill=hole, width=w * 2)
        d.arc(box(-0.25, -0.6, 0.35, 0.0), 180, 360, fill=hole, width=w * 2)
        d.arc(box(0.2, -0.5, 0.8, 0.1), 180, 360, fill=hole, width=w * 2)
        d.arc(box(-0.55, -0.15, 0.05, 0.4), 0, 180, fill=hole, width=w * 2)
        d.arc(box(-0.05, -0.15, 0.55, 0.4), 0, 180, fill=hole, width=w * 2)
    elif kind == "archive":   # a storage box with a label: stored things, memories
        d.rectangle(box(-0.95, -0.75, 0.95, -0.3), fill=col2)
        d.rectangle(box(-0.8, -0.3, 0.8, 0.85), fill=col)
        d.rounded_rectangle(box(-0.3, -0.05, 0.3, 0.2), radius=int(0.05 * r), fill=hole)
    elif kind == "neuron":   # a cell body with branches that end in dots
        for ang in (20, 90, 160, 215, 330):
            x, y = math.cos(math.radians(ang)), -math.sin(math.radians(ang))
            d.line([(cx, cy), (cx + 0.85 * x * r, cy + 0.85 * y * r)], fill=col, width=w * 2)
            d.ellipse(box(0.85 * x - 0.14, 0.85 * y - 0.14, 0.85 * x + 0.14, 0.85 * y + 0.14), fill=col2)
        d.ellipse(box(-0.33, -0.33, 0.33, 0.33), fill=col)
    else:
        return False
    return True


# Which picture goes with which idea. Plain word stems, general vocabulary (not tied to one topic).
HINTS = (
    ("archive", ("memor", "recall", "forget", "remember", "store", "stored", "storage", "record", "archiv", "retain")),
    ("brain", ("brain", "cortex", "cortic", "hippocamp", "mind", "cognit", "recall", "forget", "mental")),
    ("neuron", ("neuron", "synap", "potentiat", "dendrit", "axon", "nerve", "cell")),
    ("factory", ("factor", "industr", "manufactur", "product", "plant", "machin", "mill")),
    ("coin", ("money", "profit", "wealth", "price", "cost", "earn", "pay", "income", "wage", "cash", "dollar", "tax", "rich")),
    ("people", ("people", "worker", "communit", "societ", "everyone", "staff", "citizen", "public", "crowd", "team", "peopl")),
    ("building", ("govern", "state", "compan", "bank", "office", "institut", "corporat", "capital", "owner", "elite")),
    ("globe", ("world", "global", "countr", "nation", "international", "planet", "land", "farm")),
    ("bread", ("bread", "bak", "food", "meal", "pantry", "dough", "loaf", "harvest")),
    ("wrench", ("tool", "repair", "craft", "equipment", "hardware", "fix")),
    ("scale", ("fair", "equal", "inequal", "balanc", "law", "justice", "rights", "compare")),
    ("up", ("grow", "rise", "increas", "surplus", "gain", "boost", "more", "higher")),
    ("down", ("fall", "reduc", "declin", "less", "loss", "lower", "drop", "cut")),
    ("lock", ("private", "secret", "restrict", "control", "closed", "keep")),
    ("book", ("book", "theor", "read", "study", "learn", "history", "defin")),
    ("bulb", ("idea", "think", "innovat", "invent", "concept", "insight")),
    ("heart", ("care", "health", "love", "benefit", "welfare", "kind", "share", "sharing")),
    ("shield", ("protect", "safe", "secur", "defen", "guard", "risk")),
    ("cart", ("market", "buy", "sell", "shop", "trade", "suppl", "retail", "store", "flour")),
    ("house", ("home", "hous", "rent", "shelter", "famil")),
    ("clock", ("time", "year", "daily", "hour", "day", "period", "schedul")),
    ("chart", ("data", "number", "statist", "econom", "figure", "growth", "rate")),
    ("flag", ("flag", "politic", "party", "movement", "revolution")),
    ("phone", ("phone", "smartphone", "mobile", "device", "handset", "app")),
    ("server", ("server", "central", "database", "datacent", "backend", "node", "cluster")),
    ("cloud", ("cloud", "upload", "download", "sync", "online", "internet", "wi-fi", "wifi", "network")),
    ("battery", ("batter", "energy", "charge", "power", "electric")),
    ("wifi", ("wireless", "signal", "bandwidth", "connect")),
    ("key", ("password", "login", "access", "credential", "token", "encrypt", "permission")),
    ("eye", ("see", "watch", "monitor", "observ", "surveil", "visib", "track", "privacy")),
    ("vote", ("vote", "democra", "elect", "choose", "decid", "plan", "ballot")),
)


def icon_options(label: str) -> list:
    """Every icon whose hint words appear in the label, in order of the words."""
    out = []
    for word in label.lower().replace("-", " ").split():
        for name, stems in HINTS:
            if name not in out and any(word.startswith(st) for st in stems):
                out.append(name)
    return out


def pick_icon(label: str, fallback: str = "gear") -> str:
    """The icon whose hint words appear in the label (earliest word wins), else the fallback."""
    for word in label.lower().replace("-", " ").split():
        for name, stems in HINTS:
            if any(word.startswith(st) for st in stems):
                return name
    return fallback