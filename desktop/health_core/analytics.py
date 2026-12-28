"""Glucose analytics for the dashboard pages: pure functions over stored readings.

Decisions (project document, F2):
- fasting and pre-meal readings use the fasting range; post-meal goes from the fasting
  minimum to the post-meal maximum; bedtime, other and readings without context use
  the wide range (fasting minimum to post-meal maximum).
- With spot readings the metric is "% of readings in range", never Time in Range.
- SD and CV only from MIN_READINGS_FOR_VARIABILITY readings on.
- Hour-of-day uses the wall-clock time the reading was taken at (original offset).
"""

from __future__ import annotations

import sqlite3
import statistics
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal

from health_core.settings import Settings

MIN_READINGS_FOR_VARIABILITY = 10
Classification = Literal["below", "in_range", "above"]
CONTEXT_ORDER = ("fasting", "pre_meal", "post_meal", "bedtime", "other", None)


@dataclass(frozen=True)
class Period:
    """Inclusive range of local calendar days."""

    start: date
    end: date

    @classmethod
    def last_days(cls, days: int, today: date) -> Period:
        return cls(start=today - timedelta(days=days - 1), end=today)

    def utc_bounds(self) -> tuple[str, str]:
        """[start, end) as UTC ISO strings, comparable with the stored *_utc columns."""
        start = datetime.combine(self.start, time.min).astimezone()
        end = datetime.combine(self.end + timedelta(days=1), time.min).astimezone()
        return start.astimezone(UTC).isoformat(), end.astimezone(UTC).isoformat()


@dataclass(frozen=True)
class GlucoseReading:
    taken_at: datetime  # aware, in the offset the reading was taken at
    value: float
    context: str | None
    source: str

    @property
    def hour_of_day(self) -> float:
        return self.taken_at.hour + self.taken_at.minute / 60


def load_glucose(connection: sqlite3.Connection, period: Period) -> list[GlucoseReading]:
    start, end = period.utc_bounds()
    rows = connection.execute(
        "SELECT start_at, value, context, source FROM measurements"
        " WHERE type = 'glucose' AND deleted_at IS NULL AND start_at_utc >= ? AND start_at_utc < ?"
        " ORDER BY start_at_utc",
        (start, end),
    ).fetchall()
    return [GlucoseReading(datetime.fromisoformat(r[0]), r[1], r[2], r[3]) for r in rows]


def target_range(context: str | None, settings: Settings) -> tuple[float, float]:
    if context in ("fasting", "pre_meal"):
        return settings.fasting_min, settings.fasting_max
    return settings.fasting_min, settings.post_meal_max


def classify(reading: GlucoseReading, settings: Settings) -> Classification:
    low, high = target_range(reading.context, settings)
    if reading.value < low:
        return "below"
    if reading.value > high:
        return "above"
    return "in_range"


@dataclass(frozen=True)
class GlucoseSummary:
    count: int
    mean: float | None
    in_range: int
    below: int
    above: int
    sd: float | None
    cv: float | None  # percent

    @property
    def pct_in_range(self) -> float | None:
        return 100 * self.in_range / self.count if self.count else None


def summarize_glucose(readings: list[GlucoseReading], settings: Settings) -> GlucoseSummary:
    classes = [classify(r, settings) for r in readings]
    values = [r.value for r in readings]
    mean = statistics.fmean(values) if values else None
    sd = cv = None
    if len(values) >= MIN_READINGS_FOR_VARIABILITY and mean:
        sd = statistics.stdev(values)
        cv = 100 * sd / mean
    return GlucoseSummary(
        count=len(values),
        mean=mean,
        in_range=classes.count("in_range"),
        below=classes.count("below"),
        above=classes.count("above"),
        sd=sd,
        cv=cv,
    )


@dataclass(frozen=True)
class ContextMean:
    context: str | None
    count: int
    mean: float
    target: tuple[float, float]


def means_by_context(readings: list[GlucoseReading], settings: Settings) -> list[ContextMean]:
    """One row per context present, in the fixed CONTEXT_ORDER."""
    result: list[ContextMean] = []
    for context in CONTEXT_ORDER:
        values = [r.value for r in readings if r.context == context]
        if values:
            result.append(ContextMean(context, len(values), statistics.fmean(values), target_range(context, settings)))
    return result
