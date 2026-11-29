"""The entity read's recent block and history-day documents (design D5 and D12).

Only numeric readings count. Points are ``[time, state]`` text pairs; when a
window holds more readings than its bound, evenly spaced readings are kept,
always including the first and the last, and ``truncated`` says so. The
summary is computed over every numeric reading of the window.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from ha_runtime.records import utc_text
from ha_runtime.scope import MAX_SHORT_BYTES, clean_text, parse_number

RECENT_WINDOW_SECONDS = 24 * 60 * 60
RECENT_POINTS = 96
HISTORY_DAY_POINTS = 200
HISTORY_DAYS = 7
_DAY_SECONDS = 24 * 60 * 60


def numeric_points(rows: Sequence[tuple[float, str]]) -> list[tuple[int, str, float]]:
    points = []
    for seconds, state in rows:
        number = parse_number(state)
        if number is not None:
            points.append((int(seconds), clean_text(state, MAX_SHORT_BYTES), number))
    return points


def summary(points: Sequence[tuple[int, str, float]]) -> dict[str, str]:
    if not points:
        return {"count": "0", "first": "", "last": "", "max": "", "min": ""}
    lowest = min(points, key=lambda point: point[2])
    highest = max(points, key=lambda point: point[2])
    return {
        "count": str(len(points)),
        "first": points[0][1],
        "last": points[-1][1],
        "max": highest[1],
        "min": lowest[1],
    }


def sampled(points: Sequence[tuple[int, str, float]], bound: int) -> tuple[list[list[str]], bool]:
    if len(points) <= bound:
        chosen = list(points)
    else:
        indexes = sorted({round(index * (len(points) - 1) / (bound - 1)) for index in range(bound)})
        chosen = [points[index] for index in indexes]
    return [[utc_text(seconds), text] for seconds, text, _number in chosen], len(points) > bound


def recent_block(rows: Sequence[tuple[float, str]], *, unit: str) -> dict[str, Any]:
    points = numeric_points(rows)
    pairs, truncated = sampled(points, RECENT_POINTS)
    block: dict[str, Any] = {"points": pairs, "summary": summary(points), "truncated": truncated}
    if unit:
        block["unit"] = unit
    return block


def history_day_document(
    rows: Sequence[tuple[float, str]], *, name: str, entity_id: str, date: str, unit: str
) -> dict[str, Any]:
    points = numeric_points(rows)
    pairs, truncated = sampled(points, HISTORY_DAY_POINTS)
    document: dict[str, Any] = {
        "date": date,
        "entity_id": entity_id,
        "name": name,
        "points": pairs,
        "summary": summary(points),
        "truncated": truncated,
    }
    if unit:
        document["unit"] = unit
    return document


def recent_window(observed_seconds: int) -> tuple[int, int]:
    return max(0, observed_seconds - RECENT_WINDOW_SECONDS), observed_seconds


def history_dates(observed_seconds: int) -> tuple[str, ...]:
    """Today and the previous six UTC dates, newest first."""
    today = datetime.fromtimestamp(observed_seconds, UTC).date()
    return tuple((today - timedelta(days=offset)).isoformat() for offset in range(HISTORY_DAYS))


def day_window(date: str, observed_seconds: int) -> tuple[int, int]:
    start = int(datetime.fromisoformat(date).replace(tzinfo=UTC).timestamp())
    return start, min(start + _DAY_SECONDS, max(start + 1, observed_seconds))


__all__ = (
    "HISTORY_DAYS",
    "HISTORY_DAY_POINTS",
    "RECENT_POINTS",
    "RECENT_WINDOW_SECONDS",
    "day_window",
    "history_dates",
    "history_day_document",
    "numeric_points",
    "recent_block",
    "recent_window",
    "sampled",
    "summary",
)
