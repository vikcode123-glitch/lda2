"""Wall-clock recurrence with calendar-month anchoring and DST handling."""
import calendar
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc


def iso(timestamp):
    if timestamp is None:
        return None
    return datetime.fromtimestamp(timestamp, UTC).isoformat().replace("+00:00", "Z")


def anchor(instant, zone_name):
    local = instant.astimezone(ZoneInfo(zone_name))
    return local.replace(tzinfo=None).isoformat(timespec="seconds"), local.fold


def occurrence_at(row, index):
    wall = datetime.fromisoformat(row["anchor_local"])
    rule = row["repeat_rule"]
    if rule == "once" and index != 0:
        raise ValueError("One-time reminder has no next occurrence")
    if rule == "daily":
        wall += timedelta(days=index)
    elif rule == "weekly":
        wall += timedelta(weeks=index)
    elif rule == "monthly":
        months = wall.year * 12 + wall.month - 1 + index
        year, month0 = divmod(months, 12)
        month = month0 + 1
        day = min(wall.day, calendar.monthrange(year, month)[1])
        wall = wall.replace(year=year, month=month, day=day)
    zone = ZoneInfo(row["timezone"])
    # Repeating occurrence in a DST fold chooses the earlier instant.
    # A DST gap shifts forward by the gap when converted through UTC.
    fold = row["anchor_fold"] if index == 0 else 0
    return int(wall.replace(tzinfo=zone, fold=fold).timestamp())


def last_due_index(row, now):
    """Find latest due occurrence without looping through years of missed jobs."""
    index = row["next_index"]
    rule = row["repeat_rule"]
    if rule == "once":
        return index
    wall = datetime.fromisoformat(row["anchor_local"])
    current = datetime.fromtimestamp(now, ZoneInfo(row["timezone"]))
    if rule == "daily":
        guess = (current.date() - wall.date()).days
    elif rule == "weekly":
        guess = (current.date() - wall.date()).days // 7
    else:
        guess = (current.year - wall.year) * 12 + current.month - wall.month
    guess = max(index, guess)
    while guess > index and occurrence_at(row, guess) > now:
        guess -= 1
    while occurrence_at(row, guess + 1) <= now:
        guess += 1
    return guess
