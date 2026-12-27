from langchain_core.tools import tool

from app.llm.gateway import get_model


@tool
def add_numbers(a: int, b: int) -> int:
    """Add two numbers and return their sum."""

    return a + b


model = get_model().bind_tools([add_numbers])

response = model.invoke(
    "Use the add_numbers tool to calculate 15 + 25."
)

print("Tool calls:", response.tool_calls)

for tool_call in response.tool_calls:

    result = add_numbers.invoke(
        tool_call["args"]
    )

    print("Tool result:", result)