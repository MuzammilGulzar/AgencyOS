from ..motion.theme import THEMES

SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080)}

# "font" is the name of a font installed on the computer (libass looks it up by name).
# For example "Montserrat ExtraBold" once Montserrat is installed in Windows.
STYLES = {
    "shorts": {"theme": "neon", "size": 80, "max_words": 3, "max_chars": 16,
               "upper": True, "margin_v": 0.30, "outline": 7},
    "doc": {"theme": "doc", "size": 54, "max_words": 7, "max_chars": 42,
            "upper": False, "margin_v": 0.07, "outline": 4},
    "ref": {"theme": "ref", "size": 84, "max_words": 3, "max_chars": 14,
            "upper": True, "margin_v": 0.30, "outline": 8, "font": "Arial"},
}

BREAKS = (".", ",", "!", "?", ";", ":")

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{size},&H00{text},&H00{text},&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{outline},0,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _bgr(rgb: tuple) -> str:
    r, g, b = rgb
    return f"{b:02X}{g:02X}{r:02X}"  # ASS stores colours as blue-green-red


def _t(sec: float) -> str:
    cs = int(round(max(sec, 0) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _phrases(words: list[dict], max_words: int, max_chars: int) -> list[list[dict]]:
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        length = len(" ".join(x["text"] for x in cur))
        too_long = nxt is not None and length + 1 + len(nxt["text"]) > max_chars
        pause = nxt is not None and nxt["start"] - w["end"] > 0.45
        punct = w["text"][-1:] in BREAKS
        if nxt is None or punct or pause or too_long or len(cur) >= max_words:
            out.append(cur)
            cur = []
    return out


def build_ass(words: list[dict], aspect: str = "9:16", style: str = "shorts") -> str:
    st = STYLES[style]
    th = THEMES[st["theme"]]
    W, H = SIZES[aspect]
    accent = _bgr(th["accent"])
    header = HEADER.format(W=W, H=H, font=st.get("font", "Arial"), size=st["size"], text=_bgr(th["text"]),
                           outline=st["outline"], margin_v=int(H * st["margin_v"]))

    def clean(t: str) -> str:
        t = t.replace("{", "(").replace("}", ")")
        return t.upper() if st["upper"] else t

    phrases = _phrases(words, st["max_words"], st["max_chars"])
    events = []
    for p, phrase in enumerate(phrases):
        next_start = phrases[p + 1][0]["start"] if p + 1 < len(phrases) else None
        for i, w in enumerate(phrase):
            t0 = w["start"]
            if i + 1 < len(phrase):
                t1 = phrase[i + 1]["start"]
            else:
                t1 = w["end"] + 0.25
                if next_start is not None:
                    t1 = min(t1, next_start)
            t1 = max(t1, t0 + 0.05)

            parts = []
            for j, x in enumerate(phrase):
                text = clean(x["text"])
                if j == i:  # the word being spoken: accent colour, pops from 118% to 100%
                    text = (f"{{\\c&H{accent}&\\fscx118\\fscy118\\t(0,140,\\fscx100\\fscy100)}}"
                            f"{text}{{\\r}}")
                parts.append(text)
            events.append(f"Dialogue: 0,{_t(t0)},{_t(t1)},Cap,,0,0,0,,{' '.join(parts)}")
    return header + "\n".join(events) + "\n"