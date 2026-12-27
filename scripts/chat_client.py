import asyncio
import json
from urllib.parse import quote

import websockets

from app.operations.access import local_token


async def main():
    thread_id = input("Thread ID [default]: ").strip() or "default"
    url = f"ws://localhost:8000/ws/chat/{quote(thread_id, safe='')}"
    async with websockets.connect(
        url, subprotocols=["assistant.v1", local_token()]
    ) as ws:
        while True:
            message = await asyncio.to_thread(input, "\nYou: ")
            if message.lower() == "exit":
                break
            if message.lower() == "/resume":
                await ws.send(json.dumps({"type": "resume"}))
            elif message.startswith("/preview "):
                await ws.send(json.dumps({"message": message[9:], "dry_run": True}))
            else:
                await ws.send(message)
            while True:
                data = json.loads(await ws.recv())
                kind = data["type"]
                if kind == "chunk":
                    print(data["content"], end="", flush=True)
                elif kind == "approval_required":
                    print("\nApproval needed:", json.dumps(data["approvals"], indent=2))
                    print("Decide via REST or CLI, then type /resume.")
                elif kind in {"tool_requested", "tool_result", "run"}:
                    print("\n", kind, data.get("tool", data.get("agent", "")))
                elif kind == "error":
                    print("\nError:", data["message"])
                elif kind == "done":
                    print("\nStatus:", data.get("status"))
                    break


if __name__ == "__main__":
    asyncio.run(main())
