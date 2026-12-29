"""Opt-in smoke test using synthetic text and a harmless tool schema only."""
import argparse
from app.operations import store, model_runtime as m, claude_gateway as gateway

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--consent", action="store_true", help="Allow two live gateway requests.")
    parser.add_argument("--model", default=gateway.DEFAULT_MODEL)
    args = parser.parse_args()
    if not args.consent:
        parser.error("Pass --consent to send two synthetic requests to your organization gateway.")
    from langchain_core.messages import HumanMessage
    from langchain_core.tools import tool

    @tool
    def gateway_echo(value: str) -> str:
        """Echo a harmless synthetic test value."""
        return value

    spec = m.ModelSpec(provider="claude_gateway", model=args.model).model_dump()
    spec["id"] = "claude-gateway-smoke"
    issue = m.availability(spec)
    if issue:
        parser.error(issue)
    run = store.new_run("model_probe", "", {"model_id": spec["model"]})
    failed = True
    try:
        text = m.attempt(run, "model_probe", spec, [HumanMessage(content="Reply with OK.")],
                         [], lambda: None, "User-approved synthetic gateway smoke test")
        text_ok = bool(text.content) and not bool(getattr(text, "tool_calls", []))
        print("Text response:", "PASS" if text_ok else "FAIL")
        if not text_ok:
            return 1
        response = m.attempt(run, "model_probe", spec,
                             [HumanMessage(content="Call gateway_echo exactly once with value LUMI_TEST. Do not answer in prose.")],
                             [gateway_echo], lambda: None, "User-approved synthetic tool call test")
        calls = getattr(response, "tool_calls", [])
        valid = len(calls) == 1 and calls[0].get("name") == "gateway_echo" and calls[0].get("args") == {"value": "LUMI_TEST"}
        print("Tool call:", "PASS" if valid else "FAIL (gateway did not return the expected structured tool call)")
        failed = not valid
        return 1 if failed else 0
    except Exception as exc:
        print("Gateway test failed:", str(exc) if isinstance(exc, m.AttemptFailed) else m.safe_error(exc))
        return 1
    finally:
        store.set_run(run, "failed" if failed else "completed")
        print("Local run ID:", run)

if __name__ == "__main__":
    raise SystemExit(main())
