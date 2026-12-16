import asyncio
import json

from urllib.parse import urlencode

import websockets


async def main():

    thread_id = input(
        "Enter thread ID: "
    ).strip() or "default"

    params = urlencode({
        "thread_id": thread_id
    })

    url = (
        "ws://127.0.0.1:8001/ws/chat?"
        + params
    )

    async with websockets.connect(url) as ws:

        print("\nLocal Desktop Assistant")
        print("Type exit to quit.\n")

        while True:

            message = await asyncio.to_thread(
                input,
                "You: "
            )

            if message.lower() == "exit":
                break

            await ws.send(message)

            print("Assistant: ", end="", flush=True)

            while True:

                event = json.loads(
                    await ws.recv()
                )

                event_type = event["type"]

                if event_type == "chunk":

                    print(
                        event["content"],
                        end="",
                        flush=True
                    )

                elif event_type == "done":

                    print("\n")
                    break

                elif event_type == "error":

                    print(event["message"])
                    break


if __name__ == "__main__":
    asyncio.run(main())