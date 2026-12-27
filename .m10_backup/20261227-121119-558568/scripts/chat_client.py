import asyncio
import json

from urllib.parse import quote

import websockets


async def main():

    thread_id = (
        input("Thread ID: ").strip()
        or "default"
    )

    safe_thread_id = quote(
        thread_id,
        safe=""
    )

    url = (
        f"ws://localhost:8000/ws/chat/"
        f"{safe_thread_id}"
    )

    async with websockets.connect(
        url
    ) as websocket:

        print("Connected to assistant.")

        while True:

            message = await asyncio.to_thread(
                input,
                "\nYou: "
            )

            if message.lower() in [
                "exit",
                "quit"
            ]:

                break

            await websocket.send(message)

            print(
                "Assistant: ",
                end="",
                flush=True
            )

            while True:

                raw = await websocket.recv()

                event = json.loads(raw)

                event_type = event.get("type")

                if event_type == "start":

                    continue

                elif event_type == "chunk":

                    print(
                        event.get("content", ""),
                        end="",
                        flush=True
                    )

                elif event_type == "tool_requested":

                    print(
                        f"\n[Tool requested: "
                        f"{event.get('tool')}]"
                    )

                elif event_type == "tool_result":

                    print(
                        f"\n[Tool returned: "
                        f"{event.get('tool')} | "
                        f"{event.get('status')}]"
                    )

                elif event_type == "done":

                    print()

                    break

                elif event_type == "error":

                    print(
                        "\nError:",
                        event.get("message")
                    )

                    break


if __name__ == "__main__":

    asyncio.run(main())