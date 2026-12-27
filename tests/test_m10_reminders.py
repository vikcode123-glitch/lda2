"""Offline M4 scheduled-job tests using a disposable SQLite database."""
import asyncio
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from app.operations import policy, privacy, store, supervisor
from app.reminders import calendar_data, recurrence, service, storage
from app.reminders.scheduler import ReminderScheduler

UTC = timezone.utc
START = datetime(2027, 1, 31, 3, 30, tzinfo=UTC)  # 09:00 in Kolkata
T = int(START.timestamp())


class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        cfg = SimpleNamespace(settings=SimpleNamespace(data_dir=Path(self.tmp.name)))
        for module in (storage, store):
            patcher = patch.object(module, "config", cfg)
            patcher.start()
            self.addCleanup(patcher.stop)

    def create(self, repeat="once", missed_policy="coalesce", key=None):
        return service.create_reminder({
            "title": "Review", "due_at": START.isoformat(), "timezone": "Asia/Kolkata",
            "repeat": repeat, "missed_policy": missed_policy,
        }, key)

    def test_one_time_and_read(self):
        reminder = self.create()
        self.assertEqual(service.tick(T-1), 0)
        self.assertEqual(service.tick(T), 1)
        self.assertEqual(service.tick(T+60), 0)
        self.assertEqual(service.get_reminder(reminder["id"])["status"], "completed")
        n = service.list_notifications(True)[0]
        self.assertEqual(n["title"], "Review")
        service.mark_read(n["id"])
        self.assertEqual(service.list_notifications(True), [])
        self.assertEqual(len(service.list_notifications()), 1)
        self.assertEqual(service.mark_read(n["id"])["read_at"],
                         service.mark_read(n["id"])["read_at"])

    def test_idempotency(self):
        a = self.create(key="same-request")
        b = self.create(key="same-request")
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(len(service.list_reminders()), 1)
        with self.assertRaises(ValueError):
            self.create(repeat="daily", key="same-request")

    def test_parallel_ticks_do_not_duplicate(self):
        self.create()
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(lambda _: service.tick(T), range(4)))
        self.assertEqual(sum(results), 1)
        self.assertEqual(len(service.list_notifications()), 1)

    def test_missed_one_time_recovers(self):
        self.create()
        self.assertEqual(service.tick(T+3*86400), 1)
        self.assertEqual(service.list_notifications()[0]["scheduled_at"], recurrence.iso(T))

    def test_repeat_coalesces_missed_occurrences(self):
        reminder = self.create("daily")
        self.assertEqual(service.tick(T+4*86400+10), 1)
        n = service.list_notifications()[0]
        self.assertEqual(n["occurrences"], 5)
        self.assertEqual(service.get_reminder(reminder["id"])["next_at"],
                         recurrence.iso(T+5*86400))
        self.assertEqual(service.tick(T+4*86400+10), 0)

    def test_skip_missed(self):
        reminder = self.create("once", "skip")
        self.assertEqual(service.tick(T+61), 0)
        self.assertEqual(service.get_reminder(reminder["id"])["status"], "skipped")
        self.assertEqual(service.list_notifications(), [])

    def test_weekly(self):
        reminder = self.create("weekly")
        service.tick(T)
        self.assertEqual(service.get_reminder(reminder["id"])["next_at"],
                         recurrence.iso(T+7*86400))

    def test_monthly_preserves_anchor_day(self):
        reminder = self.create("monthly")
        service.tick(T)
        row = service._load(reminder["id"])
        feb = datetime.fromtimestamp(row["next_at"], ZoneInfo("Asia/Kolkata"))
        self.assertEqual((feb.month, feb.day, feb.hour), (2, 28, 9))
        service.tick(row["next_at"])
        march = datetime.fromtimestamp(service._load(reminder["id"])["next_at"],
                                       ZoneInfo("Asia/Kolkata"))
        self.assertEqual((march.month, march.day, march.hour), (3, 31, 9))

    def test_spring_dst_gap(self):
        zone = ZoneInfo("America/New_York")
        start = datetime(2027, 3, 13, 2, 30, tzinfo=zone)
        row = {"anchor_local": "2027-03-13T02:30:00", "anchor_fold": 0,
               "timezone": zone.key, "repeat_rule": "daily"}
        gap = datetime.fromtimestamp(recurrence.occurrence_at(row, 1), zone)
        next_day = datetime.fromtimestamp(recurrence.occurrence_at(row, 2), zone)
        self.assertEqual((gap.hour, gap.minute), (3, 30))
        self.assertEqual((next_day.hour, next_day.minute), (2, 30))

    def test_autumn_dst_repeat_earlier_fold(self):
        zone = ZoneInfo("America/New_York")
        row = {"anchor_local": "2027-11-06T01:30:00", "anchor_fold": 0,
               "timezone": zone.key, "repeat_rule": "daily"}
        fold = datetime.fromtimestamp(recurrence.occurrence_at(row, 1), zone)
        self.assertEqual((fold.hour, fold.minute, fold.fold), (1, 30, 0))

    def test_cancel(self):
        reminder = self.create()
        service.cancel_reminder(reminder["id"])
        self.assertEqual(service.tick(T+1), 0)
        self.assertEqual(service.get_reminder(reminder["id"])["status"], "cancelled")

    def test_calendar_reschedule(self):
        event = {"id": "event-1", "title": "Meeting",
                 "start_time": recurrence.iso(T+3600), "end_time": recurrence.iso(T+7200)}
        reader = lambda _: event
        r = service.create_calendar_reminder(
            {"event_id": "event-1", "minutes_before": 10}, event_reader=reader)
        self.assertEqual(r["next_at"], recurrence.iso(T+3000))
        event["start_time"] = recurrence.iso(T+1200)
        self.assertEqual(service.tick(T, reader), 0)
        self.assertEqual(service.get_reminder(r["id"])["next_at"], recurrence.iso(T+600))
        self.assertEqual(service.tick(T+600, reader), 1)
        self.assertEqual(service.list_notifications()[0]["event_id"], "event-1")

    def test_calendar_deleted(self):
        reader = lambda _: {"id": "x", "title": "Meeting", "start_time": recurrence.iso(T)}
        r = service.create_calendar_reminder({"event_id": "x", "minutes_before": 0},
                                             event_reader=reader)
        def removed(_):
            raise LookupError("not found")
        self.assertEqual(service.tick(T, removed), 0)
        self.assertEqual(service.get_reminder(r["id"])["status"], "cancelled")

    def test_daily_briefing(self):
        r = service.create_daily_briefing({"first_at": START.isoformat()})
        data = {"date": "2027-01-31", "event_count": 2, "task_count": 1,
                "events": [], "tasks": []}
        self.assertEqual(service.tick(T, briefing_builder=lambda z, n: data), 1)
        self.assertEqual(service.list_notifications()[0]["data"]["event_count"], 2)
        self.assertEqual(service.get_reminder(r["id"])["next_at"], recurrence.iso(T+86400))

    def test_retry_and_recovery(self):
        r = service.create_daily_briefing({"first_at": START.isoformat()})
        def fail(*args):
            raise RuntimeError("simulated read failure")
        self.assertEqual(service.tick(T, briefing_builder=fail), 0)
        self.assertEqual(service._load(r["id"])["failures"], 1)
        self.assertEqual(service.tick(T+1, briefing_builder=fail), 0)
        data = {"date": "2027-01-31", "event_count": 0, "task_count": 0}
        self.assertEqual(service.tick(T+10, briefing_builder=lambda *a: data), 1)
        self.assertEqual(service._load(r["id"])["failures"], 0)

    def test_validation(self):
        with self.assertRaises(ValueError):
            service.create_reminder({"title": "Test", "due_at": "2027-01-31T09:00:00"})
        with self.assertRaises(ValueError):
            service.create_reminder({"title": "Test", "due_at": START.isoformat(),
                                     "timezone": "Not/A_Zone"})

    def test_supervisor_and_policy(self):
        self.assertIn("reminders", supervisor.route("Remind me tomorrow"))
        self.assertIn("create_calendar_reminder", supervisor.permitted("reminders"))
        self.assertEqual(policy.decision("create_reminder"), "approval")
        self.assertEqual(policy.decision("cancel_reminder"), "approval")
        self.assertEqual(policy.decision("list_reminders"), "allow")
        self.assertEqual(policy.decision("unknown_tool"), "blocked")

    def test_iso_dates_preserved_other_pii_masked(self):
        value = "On 2027-01-31T09:00:00+05:30 email test@example.com"
        masked = privacy.mask("test", value)
        self.assertIn("2027-01-31T09:00:00+05:30", masked)
        self.assertNotIn("test@example.com", masked)
        self.assertEqual(privacy.unmask("test", masked), value)

    def test_scheduler_starts_and_stops(self):
        self.create()
        async def run():
            scheduler = ReminderScheduler(interval=0.01)
            with patch.object(service, "clock", return_value=T):
                await scheduler.start()
                for _ in range(100):
                    if service.list_notifications():
                        break
                    await asyncio.sleep(0.01)
                await scheduler.stop()
                self.assertIsNone(scheduler.task)
        asyncio.run(run())
        self.assertEqual(len(service.list_notifications()), 1)


class ReminderApiTests(unittest.TestCase):
    def test_auth_and_notification_polling(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.api.reminders import router
        from app.operations import access
        with tempfile.TemporaryDirectory() as temp:
            cfg = SimpleNamespace(settings=SimpleNamespace(data_dir=Path(temp)))
            with patch.object(storage, "config", cfg), patch.object(access, "config", cfg):
                app = FastAPI()
                app.add_middleware(access.LocalAccessMiddleware)
                app.include_router(router)
                token = access.local_token()
                headers = {"X-Assistant-Token": token, "Idempotency-Key": "api-test"}
                client = TestClient(app)
                self.assertEqual(client.get("/api/notifications").status_code, 401)
                body = {"title": "API test", "due_at": START.isoformat(), "timezone": "UTC"}
                created = client.post("/api/reminders", json=body, headers=headers)
                self.assertEqual(created.status_code, 201, created.text)
                self.assertEqual(client.post("/api/reminders", json=body, headers=headers)
                                 .json()["id"], created.json()["id"])
                self.assertEqual(client.post("/api/reminders", json={**body,"title":"different"},
                                             headers=headers).status_code, 409)
                service.tick(T)
                response = client.get("/api/notifications?unread_only=true", headers=headers)
                self.assertEqual(response.status_code, 200)
                notification = response.json()[0]
                self.assertEqual(client.post("/api/notifications/"+notification["id"]+"/read",
                                             headers=headers).status_code, 200)
                self.assertEqual(client.get("/api/notifications?unread_only=true",
                                            headers=headers).json(), [])


if __name__ == "__main__":
    unittest.main()
