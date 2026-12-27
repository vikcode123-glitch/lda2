"""Separate short polling task; does not replace the existing job worker."""
import asyncio
import logging

from app.reminders import service, storage

logger = logging.getLogger(__name__)


class ReminderScheduler:
    def __init__(self, interval=10):
        self.interval = interval
        self.task = None
        self.stop_event = None

    async def start(self):
        if self.task and not self.task.done():
            return
        with storage.db():
            pass
        self.stop_event = asyncio.Event()
        self.task = asyncio.create_task(self.run(), name="reminder-scheduler")

    async def run(self):
        while not self.stop_event.is_set():
            try:
                await asyncio.to_thread(service.tick)
            except Exception:
                logger.exception("Reminder scheduler tick failed")
            try:
                await asyncio.wait_for(self.stop_event.wait(), timeout=self.interval)
            except asyncio.TimeoutError:
                pass

    async def stop(self):
        if self.task:
            self.stop_event.set()
            await self.task
            self.task = None


reminder_scheduler = ReminderScheduler()
