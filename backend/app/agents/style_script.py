from langchain_core.messages import HumanMessage, SystemMessage

from ..core.llm import get_llm, text_of


def write_script(topic: str, research: str, style: dict) -> str:
    s = style["script"]
    system = (
        "You write narration for a faceless vertical short video. Output ONLY the spoken words, "
        "as plain text. "
        f"Length: about {s['words_target']} words. "
        f"Sentences average {s['avg_sentence_words']} words and never exceed {s['max_sentence_words']}. "
        "Start with the hook in the very first sentence: no greeting, no 'in this video', "
        "no channel introduction. "
        "Every sentence makes exactly one point and ends with a full stop, question mark or "
        "exclamation mark. "
        f"Tone: {s['tone']}. "
        "Use only facts found in the research notes. Do not invent numbers, names, dates or claims. "
        "If the notes are empty, keep claims general and widely known. "
        "No headings, no markdown, no bracketed cues, no emojis, no hashtags. "
        "End on a strong closing line."
    )
    return text_of(
        get_llm().invoke(
            [
                SystemMessage(content=system),
                HumanMessage(content=f"Topic: {topic}\n\nResearch notes:\n{research}"),
            ]
        )
    )