# import os
# from  dotenv import load_dotenv
# from langchain_groq import ChatGroq


# load_dotenv()

# def get_llm():
#     return ChatGroq(
#         model=os.getenv("MODEL_NAME", "openai/gpt-oss-120b"),
#         temperature=0.7,
#         max_retries=6,
#     )

import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()


def get_llm():
    return ChatGoogleGenerativeAI(
        model=os.environ["MODEL_NAME"],
        temperature=0.7,
        timeout=60,
        max_retries=3,
    )

def text_of(message) -> str:
    """Return plain text whether .content is a string or a list of blocks."""
    content = message.content
    if isinstance(content, str):
        return content.strip()
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
    return "".join(parts).strip()