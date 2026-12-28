"""Weight analytics: readings, 7-calendar-day moving average and period change.

Decisions (project document, F2):
- The moving average is per local calendar day over the last 7 days (that day and the
  6 before it), not over the last 7 weighings: weighings are irregular, and 7 weighings
  could span weeks. A day whose window holds no weighing has no average (the line breaks).
- The period change compares the 7-day average at the first and last day that have one,
  so a single high or low weighing at either end does not decide it.
"""

from __future__ import annotations

import sqlite3
import statistics
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from health_core.analytics import Period

MOVING_AVERAGE_DAYS = 7


@dataclass(frozen=True)
class WeightReading:
    taken_at: datetime  # aware, in the offset the weighing was taken at
    value: float

    @property
    def day(self) -> date:
        return self.taken_at.date()  # local calendar day of the weighing


def load_weight(connection: sqlite3.Connection, period: Period) -> list[WeightReading]:
    """Weighings in the period plus the 6 days before it, so the first day's average is complete."""
    padded = Period(period.start - timedelta(days=MOVING_AVERAGE_DAYS - 1), period.end)
    start, end = padded.utc_bounds()
    rows = connection.execute(
        "SELECT start_at, value FROM measurements"
        " WHERE type = 'weight' AND deleted_at IS NULL AND start_at_utc >= ? AND start_at_utc < ?"
        " ORDER BY start_at_utc",
        (start, end),
    ).fetchall()
    return [WeightReading(datetime.fromisoformat(r[0]), r[1]) for r in rows]


def in_period(readings: list[WeightReading], period: Period) -> list[WeightReading]:
    return [r for r in readings if period.start <= r.day <= period.end]


@dataclass(frozen=True)
class DailyAverage:
    day: date
    mean: float | None  # None: no weighing in the 7-day window
    count: int


def moving_average(readings: list[WeightReading], period: Period) -> list[DailyAverage]:
    """One entry per day of the period; `readings` should include the 6 days before it."""
    result: list[DailyAverage] = []
    day = period.start
    while day <= period.end:
        window_start = day - timedelta(days=MOVING_AVERAGE_DAYS - 1)
        values = [r.value for r in readings if window_start <= r.day <= day]
        result.append(DailyAverage(day, statistics.fmean(values) if values else None, len(values)))
        day += timedelta(days=1)
    return result


@dataclass(frozen=True)
class WeightSummary:
    latest: WeightReading | None
    latest_average: float | None
    change: float | None  # last minus first 7-day average in the period
    change_from: date | None
    change_to: date | None


def summarize_weight(readings: list[WeightReading], period: Period) -> WeightSummary:
    current = in_period(readings, period)
    averages = [a for a in moving_average(readings, period) if a.mean is not None]
    change = change_from = change_to = None
    if len(averages) >= 2 and averages[0].day != averages[-1].day:
        first, last = averages[0], averages[-1]
        change, change_from, change_to = last.mean - first.mean, first.day, last.day  # type: ignore[operator]
    return WeightSummary(
        latest=current[-1] if current else None,
        latest_average=averages[-1].mean if averages else None,
        change=change,
        change_from=change_from,
        change_to=change_to,
    )
