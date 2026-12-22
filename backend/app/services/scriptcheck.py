"""Plain-code checks for a written script. No model request.

The brief for the scriptwriter asks for no filler, no generic AI language, a strong hook and a memorable ending.
A model can be told that, but only code can verify it. check_script returns a list of problems; an empty list
means the script passes.
"""
import re

GENERIC = (
    "in this video", "welcome to", "let's dive", "lets dive", "dive into", "delve", "game-changer",
    "game changer", "revolutionary", "unlock the", "in today's", "in conclusion", "it's important to note",
    "it is important to note", "buckle up", "stay tuned", "like and subscribe", "don't forget to",
    "without further ado", "tapestry", "ever-evolving", "ever evolving", "at the end of the day",
    "imagine a world", "in the realm of", "in the world of", "cutting-edge", "groundbreaking",
)
GREETING = re.compile(r"^(so|hello|hi|hey|today|welcome|okay|ok|well)\b[ ,]", re.I)
CTA = re.compile(r"\b(subscribe|follow|like this|share this|comment below)\b", re.I)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9'’-]+", text)


STOP = set("""the a an and or but so if of to in on at for with from by as is are was were be been it its this that
these those he she they them his her their you your we our i me my not no do does did has have had will would can could
should may might must than then there here what when where which who whom why how into about over under after before
also just only very more most much many some any each every other such own same too out up down off again""".split())
TURN = re.compile(r"\b(but|yet|however|instead|except|turns out|the catch|the twist|so why|so what|unless|although|"
                  r"even though|not because|the real)\b", re.I)


HEDGE = re.compile(r"\b(may|might|could|often|perhaps|possibly|arguably|somewhat|tends? to|seems? to)\b", re.I)
VAGUE = re.compile(r"\b(some aspects|many explanations|various (?:aspects|factors|ways|things)|numerous|in many ways|"
                   r"a variety of|a number of|certain aspects|the core idea|the big picture|a lot of)\b", re.I)


def stems(text: str) -> list[str]:
    """Content words reduced to their first 4 letters, so 'factories' and 'factory' match."""
    return [w.lower()[:4] for w in words(text) if len(w) > 3 and w.lower() not in STOP]


def story_checks(sents: list[str]) -> list[str]:
    """Is it a story or a survey? Plain-code signs of the survey: one repeated subject, no turn, no callback."""
    out: list[str] = []
    n = len(sents)
    if n < 6:
        return out
    # 0. hedged and vague writing: a script that never commits says nothing
    hedged = sum(1 for x in sents if HEDGE.search(x))
    if hedged >= 4 and hedged >= 0.3 * n:
        out.append(f"{hedged} of {n} sentences hedge ('may', 'might', 'could', 'often'): state plainly what the notes "
                   "support, and hedge only a claim that is really uncertain")
    vague = [x for x in sents if VAGUE.search(x)]
    if vague:
        out.append(f"vague filler that says nothing concrete: '{vague[0][:60]}'. Replace it with a specific fact "
                   "or example from the notes")
    # 1. the same word opens most sentences (the 'X does Y. Z does W.' list)
    count: dict[str, int] = {}
    for s in sents:
        for st in set(stems(" ".join(words(s)[:4]))):
            count[st] = count.get(st, 0) + 1
    top = max(count.items(), key=lambda kv: kv[1])
    if top[1] >= 5 and top[1] >= 0.4 * n:
        out.append(f"it reads like a list: '{top[0]}' opens {top[1]} of {n} sentences. Tell ONE story with a "
                   "question, an answer and a consequence; do not walk through a series of kinds or definitions")
    # 2. there is no turn after the hook
    if not any(TURN.search(s) for s in sents[1:-1]):
        out.append("there is no turn: add one 'but', 'yet' or 'so why' moment that overturns what the viewer expected")
    # 3. the ending does not come back to the hook
    hook = set(stems(sents[0]))
    tail = set(stems(" ".join(sents[-3:])))
    if len(hook) >= 2 and not (hook & tail):
        out.append("the ending never returns to the hook: close the loop by answering the opening question in "
                   "the viewer's own terms")
    return out


def check_script(script: str, target_words: int, max_sentence_words: int = 20) -> list[str]:
    problems: list[str] = []
    text = script.strip()
    sents = sentences(text)
    n = len(words(text))
    if not sents:
        return ["the script is empty"]
    if re.search(r"[#*\[\]{}<>]|•", text) or re.search(r"[\U0001F300-\U0001FAFF]", text):
        problems.append("contains markdown, brackets or emojis: it must be plain spoken words")
    if not re.search(r"[.!?]['\")]*$", text):
        problems.append("the last sentence has no closing punctuation")
    if not (0.75 * target_words <= n <= 1.25 * target_words):
        problems.append(f"{n} words; the target is about {target_words} (allowed {int(0.75 * target_words)} "
                        f"to {int(1.25 * target_words)})")
    hook = sents[0]
    if GREETING.match(hook):
        problems.append(f"the first sentence is a greeting or filler ('{hook[:40]}'): open with the hook")
    if len(words(hook)) > 16:
        problems.append(f"the hook is {len(words(hook))} words; keep it to 16 or fewer so it lands at once")
    low = text.lower()
    found = [g for g in GENERIC if g in low]
    if found:
        problems.append("generic or filler phrases: " + ", ".join(f"'{g}'" for g in found[:5]))
    seen: dict[str, int] = {}
    for i, s in enumerate(sents):
        key = " ".join(w.lower() for w in words(s))
        if key in seen:
            problems.append(f"sentence {i + 1} repeats sentence {seen[key] + 1}")
        seen[key] = i
        if len(words(s)) > max_sentence_words * 1.3:
            problems.append(f"sentence {i + 1} has {len(words(s))} words: split it")
    if len(sents) > 1 and CTA.search(sents[-1]):
        problems.append("the last line is a call to action: end on the payoff instead")
    if len(sents) > 1 and len(words(sents[-1])) > 18:
        problems.append("the closing line is too long to be memorable: make it short and final")
    problems += story_checks(sents)
    return problems