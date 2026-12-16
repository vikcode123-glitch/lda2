import asyncio
import json
import websockets


async def main():
    url = "ws://127.0.0.1:8000/ws/chat"

    async with websockets.connect(url) as ws:

        while True:
            message = await asyncio.to_thread(
                input, "\nYou: "
            )

            if message.lower() == "exit":
                break

            await ws.send(message)

            print("Assistant: ", end="", flush=True)

            while True:
                data = json.loads(await ws.recv())

                if data["type"] == "chunk":
                    print(
                        data["content"],
                        end="",
                        flush=True,
                    )

                elif data["type"] == "done":
                    print()
                    break

                elif data["type"] == "error":
                    print(data["message"])
                    break


asyncio.run(main())