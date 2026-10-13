"""Wall-clock recurrence using the host's IANA timezone database."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from branespace.plugin_api.contracts.profile.schedule_v1 import (
    ScheduleNextRequest,
    timestamp,
    utc_time,
)


def next_occurrence(request, *, context=None):
    if type(request) is not ScheduleNextRequest:
        request = ScheduleNextRequest.from_payload(request)
    rule = request.rule
    zone = ZoneInfo(rule["timezone"])
    after = utc_time(request.after)
    frequency = rule["frequency"]
    if frequency == "once":
        due = utc_time(rule["once_at"])
        return result(due if due > after else None)
    day = after.astimezone(zone).date()
    # A bounded scan covers any admitted weekly/monthly calendar rule, including
    # skipped days. It performs no inference and has no external effects.
    for offset in range(400 if frequency == "monthly" else 9):
        date = day + timedelta(days=offset)
        if frequency == "weekly" and date.weekday() != rule["weekday"]:
            continue
        if frequency == "monthly" and date.day != rule["monthday"]:
            continue
        hours = range(24) if frequency == "hourly" else (rule["hour"],)
        for hour in hours:
            local = datetime.combine(date, time(hour, rule["minute"]), tzinfo=zone)
            due = local.astimezone(UTC)
            # Round-trip rejects nonexistent local times. fold=0 above gives
            # exactly one occurrence in a repeated hour, including hourly rules.
            if due > after and due.astimezone(zone) == local:
                return result(due)
    raise ValueError("No calendar occurrence within the supported horizon.")


def result(value):
    return {"schema_version": 1, "next_at": "" if value is None else timestamp(value)}
