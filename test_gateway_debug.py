from openai import OpenAI
from app.operations.claude_gateway import (
    BASE_URL,
    DEFAULT_MODEL,
    credential,
    build,
)

key = credential()

print("API key configured:", bool(key))
print("Base URL:", BASE_URL)
print("Model:", DEFAULT_MODEL)

if not key:
    raise SystemExit("Gateway key missing")


def show_error(error):
    visited = set()

    while error and id(error) not in visited:
        visited.add(id(error))

        print("Error type:", type(error).__name__)

        if hasattr(error, "verify_message"):
            print("Certificate error:", error.verify_message)

        if getattr(error, "status_code", None):
            print("HTTP status:", error.status_code)

        error = error.__cause__ or error.__context__


# Test 1: Original OpenAI SDK approach
print("\n--- OPENAI SDK TEST ---")

try:
    client = OpenAI(
        api_key=key,
        base_url=BASE_URL,
        timeout=30,
        max_retries=0,
    )

    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {"role": "user", "content": "Reply with OK"}
        ],
    )

    print("PASS:", response.choices[0].message.content)

except Exception as e:
    show_error(e)


# Test 2: Lumi's LangChain integration
print("\n--- LANGCHAIN TEST ---")

try:
    model = build(DEFAULT_MODEL, 30)
    response = model.invoke("Reply with OK")

    print("PASS:", response.content)

except Exception as e:
    show_error(e)