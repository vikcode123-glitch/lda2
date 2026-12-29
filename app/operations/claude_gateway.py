"""Claude through the organization-provided OpenAI-compatible chat endpoint."""
import os
import re

from dotenv import dotenv_values

BASE_URL = "https://aicp.us.deloitte.com/v1"
DEFAULT_MODEL = "@anthropic/claude-fable-5"
KEY_NAME = "CLAUDE_GATEWAY_API_KEY"


def validate_model(model: str) -> str:
    # Accept gateway Claude IDs, not arbitrary URLs or direct provider IDs.
    if not re.fullmatch(r"@anthropic/claude-[a-zA-Z0-9][a-zA-Z0-9._-]*", model):
        raise ValueError("Use a gateway Claude ID, for example " + DEFAULT_MODEL)
    return model


def credential() -> str:
    # The organization gateway key must never be used for direct Anthropic.
    # Do not fall back to ANTHROPIC_API_KEY or OPENAI_API_KEY.
    value = os.environ.get(KEY_NAME) or dotenv_values(".env", interpolate=False).get(KEY_NAME)
    return str(value or "").strip()


def build(model: str = DEFAULT_MODEL, timeout: int = 30):
    model = validate_model(model)
    key = credential()
    if not key:
        raise ValueError("Missing CLAUDE_GATEWAY_API_KEY")
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=model,
        api_key=key,
        base_url=BASE_URL,
        timeout=timeout,
        max_retries=0,
        use_responses_api=False,
        streaming=False,
        disable_streaming=True,  # The supplied sample verifies non-streaming Chat Completions only.
    )
