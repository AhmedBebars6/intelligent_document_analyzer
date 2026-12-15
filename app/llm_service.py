"""Groq chat model used for all generated answers and analyses."""
from functools import lru_cache

from app import config


@lru_cache(maxsize=1)
def get_llm():
    if not config.GROQ_API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Add it to your .env file "
            "(create a key at https://console.groq.com/keys)."
        )
    from langchain_groq import ChatGroq

    # max_retries lets the client wait and retry when Groq's rate limit is hit.
    return ChatGroq(
        model=config.GROQ_MODEL,
        temperature=0,
        api_key=config.GROQ_API_KEY,
        max_retries=6,
    )


def ask_llm(prompt: str) -> str:
    """Send one prompt and return the answer text."""
    return get_llm().invoke(prompt).content
