import json
from datetime import date, datetime, timedelta, timezone

import pytest

from health_core.analytics import (
    MIN_READINGS_FOR_VARIABILITY,
    GlucoseReading,
    Period,
    classify,
    load_glucose,
    means_by_context,
    summarize_glucose,
    target_range,
)
from health_core.import_service import Upload, import_uploads
from health_core.settings import Settings

BRT = timezone(timedelta(hours=-3))
SETTINGS = Settings()  # fasting 70-99, post-meal up to 140


def reading(value: float, context: str | None = "fasting", hour: int = 7) -> GlucoseReading:
    return GlucoseReading(datetime(2026, 12, 28, hour, 30, tzinfo=BRT), value, context, "manual")


class TestPeriod:
    def test_last_days_includes_today(self):
        assert Period.last_days(7, date(2026, 12, 28)) == Period(date(2026, 12, 22), date(2026, 12, 28))

    def test_utc_bounds_cover_whole_local_days(self, monkeypatch):
        monkeypatch.setenv("TZ", "America/Sao_Paulo")
        import time

        time.tzset()
        try:
            start, end = Period(date(2026, 12, 28), date(2026, 12, 28)).utc_bounds()
        finally:
            monkeypatch.delenv("TZ")
            time.tzset()
        assert (start, end) == ("2026-12-28T03:00:00+00:00", "2026-12-29T03:00:00+00:00")


class TestTargets:
    @pytest.mark.parametrize(
        ("context", "expected"),
        [
            ("fasting", (70, 99)),
            ("pre_meal", (70, 99)),
            ("post_meal", (70, 140)),
            ("bedtime", (70, 140)),
            ("other", (70, 140)),
            (None, (70, 140)),
        ],
    )
    def test_range_per_context(self, context, expected):
        assert target_range(context, SETTINGS) == expected

    @pytest.mark.parametrize(
        ("value", "context", "expected"),
        [
            (69, "fasting", "below"),
            (70, "fasting", "in_range"),
            (99, "fasting", "in_range"),
            (100, "fasting", "above"),
            (130, "post_meal", "in_range"),
            (141, "bedtime", "above"),
            (105, "pre_meal", "above"),
        ],
    )
    def test_boundaries_are_inclusive(self, value, context, expected):
        assert classify(reading(value, context), SETTINGS) == expected


class TestSummary:
    def test_empty(self):
        summary = summarize_glucose([], SETTINGS)
        assert (summary.count, summary.mean, summary.pct_in_range, summary.sd) == (0, None, None, None)

    def test_counts_and_mean(self):
        summary = summarize_glucose([reading(60), reading(90), reading(120), reading(130, "post_meal")], SETTINGS)
        assert (summary.count, summary.below, summary.in_range, summary.above) == (4, 1, 2, 1)
        assert summary.mean == 100
        assert summary.pct_in_range == 50

    def test_variability_needs_enough_readings(self):
        few = [reading(90 + i) for i in range(MIN_READINGS_FOR_VARIABILITY - 1)]
        assert summarize_glucose(few, SETTINGS).sd is None
        enough = few + [reading(150)]
        summary = summarize_glucose(enough, SETTINGS)
        # Hand-computed: mean 99.6, sum of squared deviations 2882.4, sample SD sqrt(2882.4 / 9)
        assert summary.sd == pytest.approx(17.896, abs=0.001)
        assert summary.cv == pytest.approx(100 * summary.sd / summary.mean)


def test_means_by_context_follow_a_fixed_order():
    readings = [reading(150, "post_meal"), reading(90), reading(130, "post_meal"), reading(110, None)]
    rows = means_by_context(readings, SETTINGS)
    assert [(r.context, r.count, r.mean) for r in rows] == [("fasting", 1, 90), ("post_meal", 2, 140), (None, 1, 110)]
    assert rows[1].target == (70, 140)


def test_hour_of_day_uses_the_local_wall_clock():
    taken = GlucoseReading(datetime(2026, 12, 28, 7, 45, tzinfo=BRT), 90, "fasting", "manual")
    assert taken.hour_of_day == 7.75


def test_load_glucose_filters_type_period_and_deletions(connection, example_payload):
    import_uploads(connection, [Upload("x.json", json.dumps(example_payload).encode())])
    everything = Period(date(2026, 1, 1), date(2027, 1, 1))
    readings = load_glucose(connection, everything)
    assert [r.value for r in readings] == [98, 142]
    assert readings[0].taken_at.utcoffset() == timedelta(hours=-3)
    assert load_glucose(connection, Period(date(2025, 1, 1), date(2025, 1, 2))) == []


def test_reading_period_bounds_match_stored_format(connection, example_payload):
    import_uploads(connection, [Upload("x.json", json.dumps(example_payload).encode())])
    first_id = example_payload["measurements"][0]["id"]
    stored = connection.execute("SELECT start_at_utc FROM measurements WHERE id = ?", (first_id,)).fetchone()[0]
    start, _ = Period(date(2026, 12, 28), date(2026, 12, 28)).utc_bounds()
    # Bounds are compared as text in SQL, so both sides must share one exact format.
    assert stored == "2026-12-28T10:02:00+00:00"
    assert start.endswith(":00+00:00") and len(start) == len(stored)
