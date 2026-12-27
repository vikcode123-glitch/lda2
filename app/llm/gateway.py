import os

from functools import lru_cache

from dotenv import load_dotenv

from langchain_anthropic import ChatAnthropic

from langchain_google_genai import ChatGoogleGenerativeAI


load_dotenv()


@lru_cache(maxsize=1)
def get_model():

    # =====================================
    # OPTION 1: ANTHROPIC CLAUDE
    # =====================================

    # api_key = os.getenv("ANTHROPIC_API_KEY")
    # model_name = os.getenv("ANTHROPIC_MODEL")

    # if not api_key:
    #     raise ValueError("ANTHROPIC_API_KEY is missing")

    # if not model_name:
    #     raise ValueError("ANTHROPIC_MODEL is missing")

    # return ChatAnthropic(
    #     model=model_name,
    #     api_key=api_key,
    #     temperature=0,
    #     max_tokens=2048,
    #     timeout=30,
    #     max_retries=1
    # )


    # =====================================
    # OPTION 2: GOOGLE GEMINI
    # =====================================

    api_key = os.getenv("GOOGLE_API_KEY")

    model_name = os.getenv(
        "GOOGLE_MODEL",
        "gemini-2.5-flash"
    )

    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing")

    return ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=api_key,
        temperature=0,
        max_tokens=2048,
        timeout=30,
        max_retries=1
    )