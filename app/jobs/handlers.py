import asyncio


class JobCancelled(Exception):
    pass


async def demo_job(payload, report_progress):
    steps = payload.get("steps", 5)

    if type(steps) is not int or not 1 <= steps <= 100:
        raise ValueError("Steps must be between 1 and 100")

    for step in range(1, steps + 1):
        await asyncio.sleep(1)

        await report_progress(
            int(step / steps * 100)
        )

    return {
        "message": "Job completed successfully",
        "steps": steps,
    }


async def failing_job(payload, report_progress):
    await asyncio.sleep(1)

    raise RuntimeError("Simulated job failure")


HANDLERS = {
    "demo": demo_job,
    "failing": failing_job,
}