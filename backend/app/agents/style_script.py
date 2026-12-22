from langchain_core.messages import HumanMessage, SystemMessage

from ..core.llm import get_llm, text_of
from ..services.scriptcheck import check_script

LANGUAGES = {"en": "English", "hinglish": "Hinglish: Hindi written in Roman letters, mixed naturally with English"}
WORDS_PER_SEC = 2.4  # narration speed of the current voice

# The story shape for a Short. The word shares are a guide for the writer, not a hard rule.
SHORT_STAGES = (
    "SCOPE: tell ONE story, not a survey. If the topic has many kinds, schools or parts, do not walk through "
    "them one by one. Find the single question, contrast or mechanism that explains the most, build the whole "
    "script on it, and mention at most three kinds in one sentence. A viewer must be able to retell it in one "
    "breath.\n"
    "Shape the story in this order, with no headings and no labels:\n"
    "1. HOOK (first sentence, at most 14 words): a question, a surprising fact or a contradiction that makes "
    "the viewer need the answer. No greeting, no 'in this video'.\n"
    "2. CURIOSITY (1 to 2 sentences): widen the gap. Say what makes it puzzling or why the obvious answer is "
    "not enough, without giving the answer yet.\n"
    "3. CONTEXT (2 to 3 sentences): the one thing the viewer must know first, in plain words.\n"
    "4. REVELATION (the biggest part, about 40 percent of the words): start with a TURN, a sentence with 'but', "
    "'yet' or 'so why' that overturns what the viewer expected. Then show how and why it really works, one idea "
    "per sentence, each step needing the one before it, with one concrete everyday example or comparison that "
    "makes it click. Never a chain of 'X is Y. Z is W.' definitions.\n"
    "5. PAYOFF (1 to 2 sentences): answer the hook's own question, using its own key words, and say why it "
    "matters to the viewer. Do not restate a definition you already gave.\n"
    "6. ENDING (one short, memorable closing line, at most 12 words): something the viewer repeats to a friend. "
    "Not a call to action.\n"
)

CRAFT = (
    "Write like a documentary narrator talking to one curious person: conversational, natural, easy to follow, "
    "and never like a textbook. Use a story, not a list of facts: raise a question, then answer it, then use "
    "the answer to raise the next. Make transitions logical, so each sentence needs the one before it. "
    "For contested, political or moral topics, attribute every claim to the people who hold it ('supporters "
    "argue', 'critics reply') and give each side its strongest honest case; take no side yourself. "
    "Be surprising only when the facts are surprising: no artificial drama, no clickbait, no exaggeration. "
    "Avoid filler and generic AI language such as 'delve', 'in today's world', 'game-changer', 'revolutionary', "
    "'it is important to note', 'let's dive in'. Do not repeat an explanation you already gave. "
    "Before you answer, silently check your draft against this list and fix it: Is the hook strong? Does every "
    "sentence move the story forward? Would a viewer keep watching at each sentence? Is every fact in the "
    "notes? Does it sound natural when spoken aloud? Does it end well? Then output only the final script."
)


def tidy(text: str) -> str:
    """Fonts and the voice do badly with special hyphens and dashes, so use plain ones."""
    for bad in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2212"):
        text = text.replace(bad, "-")
    return text.replace("\u2014", ", ").replace("\u2026", "...").strip()


def target_words(s: dict) -> int:
    """Words to write: from duration_sec if the style sets one, else words_target."""
    if s.get("duration_sec"):
        return int(round(s["duration_sec"] * WORDS_PER_SEC))
    return int(s["words_target"])


def build_system(style: dict, kind: str = "short") -> str:
    s = style["script"]
    audience = s.get("audience", "curious general viewers with no background in the topic")
    return (
        "You write narration for a faceless vertical short video. Output ONLY the spoken words, "
        "as plain text. "
        f"Length: about {target_words(s)} words. "
        f"Audience: {audience}. "
        f"Sentences average {s['avg_sentence_words']} words, ranging from {s.get('min_sentence_words', 3)} "
        f"to {s['max_sentence_words']}. Mix short punchy sentences with longer ones, and never write "
        "three sentences in a row of similar length. "
        "Every sentence makes one point and ends with a full stop, question mark or exclamation mark. "
        f"Language: {LANGUAGES.get(style.get('language', 'en'), 'English')}. "
        f"Tone: {s['tone']}. "
        f"{SHORT_STAGES}"
        f"Extra direction: {s.get('structure', '')} "
        f"Focus: {s.get('focus', '')} "
        "One central idea only. "
        f"{CRAFT} "
        "Use ONLY facts from the research notes. Every number, date and name must appear in the notes. "
        "Never invent statistics. Separate fact from assumption: when a simple explanation is a loose "
        "analogy, say so with words like 'roughly' or 'loosely'. Do not overstate: avoid 'always', 'exactly' "
        "and 'perfectly'. Leave out the source tags like [S1]. "
        "No headings, no markdown, no bracketed cues, no emojis, no hashtags."
    )


def write_script(topic: str, research: str, style: dict, kind: str = "short") -> str:
    if kind != "short":
        raise NotImplementedError("long-form scripts arrive in Phase 4")
    s = style["script"]
    system = build_system(style, kind)
    prompt = f"Topic: {topic}\n\nResearch notes:\n{research}"
    script = text_of(get_llm().invoke([SystemMessage(content=system), HumanMessage(content=prompt)]))
    problems = check_script(script, target_words(s), s["max_sentence_words"])
    if problems:  # one repair pass, only when the checks fail (this is the only extra request)
        print("          script checks:", "; ".join(problems[:4]), flush=True)
        fix = "Rewrite the script and fix every one of these problems, keeping the facts:\n- " + "\n- ".join(problems)
        script2 = text_of(get_llm().invoke([
            SystemMessage(content=system), HumanMessage(content=prompt),
            HumanMessage(content=f"Your draft:\n{script}\n\n{fix}\n\nOutput only the corrected script."),
        ]))
        if len(check_script(script2, target_words(s), s["max_sentence_words"])) <= len(problems):
            script = script2
    return tidy(script)