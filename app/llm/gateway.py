import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic

load_dotenv()


@lru_cache(maxsize=1)
def get_model():
    return ChatAnthropic(
        model=os.environ["ANTHROPIC_MODEL"],
        api_key=os.environ["ANTHROPIC_API_KEY"],
        temperature=0,
        max_tokens=2048,
        timeout=30,
        max_retries=1
    )