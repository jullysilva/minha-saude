import json
from datetime import date, datetime, timedelta, timezone

import pytest

from health_core.analytics import Period
from health_core.import_service import Upload, import_uploads
from health_core.weight import (
    WeightReading,
    in_period,
    load_weight,
    moving_average,
    summarize_weight,
)

BRT = timezone(timedelta(hours=-3))
PERIOD = Period(date(2026, 12, 10), date(2026, 12, 14))


def weigh(day: int, value: float, hour: int = 7) -> WeightReading:
    return WeightReading(datetime(2026, 12, day, hour, 0, tzinfo=BRT), value)


def test_day_is_the_local_calendar_day():
    late = WeightReading(datetime(2026, 12, 10, 23, 30, tzinfo=BRT), 72)
    assert late.day == date(2026, 12, 10)  # 02:30 UTC on the 11th


class TestMovingAverage:
    def test_window_is_seven_calendar_days_including_the_padding(self):
        readings = [weigh(4, 80), weigh(5, 74), weigh(10, 72), weigh(12, 70)]
        averages = moving_average(readings, PERIOD)
        assert [a.day.day for a in averages] == [10, 11, 12, 13, 14]
        # On the 10th the window is 4th-10th: 80, 74 and 72.
        assert averages[0].mean == pytest.approx(75.333, abs=0.001)
        # On the 11th the 4th has left the window: 74 and 72.
        assert averages[1].mean == 73
        # On the 12th the window is 6th-12th, so the 5th is out: (72 + 70) / 2.
        assert averages[2].mean == 71
        assert averages[3].count == 2

    def test_several_weighings_on_one_day_all_count(self):
        averages = moving_average([weigh(10, 72, 7), weigh(10, 73, 21)], Period(date(2026, 12, 10), date(2026, 12, 10)))
        assert (averages[0].mean, averages[0].count) == (72.5, 2)

    def test_an_empty_window_has_no_average(self):
        averages = moving_average([weigh(1, 70)], PERIOD)
        assert [a.mean for a in averages] == [None] * 5


class TestSummary:
    def test_change_compares_first_and_last_averages(self):
        readings = [weigh(10, 74), weigh(11, 73), weigh(14, 72)]
        summary = summarize_weight(readings, PERIOD)
        assert summary.latest == readings[-1]
        assert summary.latest_average == pytest.approx(73)
        assert summary.change == pytest.approx(-1)
        assert (summary.change_from, summary.change_to) == (date(2026, 12, 10), date(2026, 12, 14))

    def test_no_change_with_a_single_day_of_data(self):
        summary = summarize_weight([weigh(14, 72)], PERIOD)
        assert summary.latest_average == 72
        assert summary.change is None

    def test_latest_ignores_the_padding_days(self):
        summary = summarize_weight([weigh(5, 80)], PERIOD)
        assert summary.latest is None
        assert summary.latest_average == 80  # the 5th still sits in the 10th's window

    def test_empty(self):
        summary = summarize_weight([], PERIOD)
        assert (summary.latest, summary.latest_average, summary.change) == (None, None, None)


def test_in_period_filters_by_local_day():
    readings = [weigh(9, 1), weigh(10, 2), weigh(14, 3), weigh(15, 4)]
    assert [r.value for r in in_period(readings, PERIOD)] == [2, 3]


def test_load_weight_includes_six_days_before_the_period(connection, example_payload):
    weight = next(m for m in example_payload["measurements"] if m["type"] == "weight")
    early = dict(weight, id="5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b", value=75.0,
                 startAt="2026-12-22T07:00:00-03:00", updatedAt="2026-12-22T07:00:00-03:00")
    example_payload["measurements"].append(early)
    import_uploads(connection, [Upload("x.json", json.dumps(example_payload).encode())])
    readings = load_weight(connection, Period(date(2026, 12, 28), date(2026, 12, 28)))
    assert [r.value for r in readings] == [75.0, weight["value"]]
    assert load_weight(connection, Period(date(2026, 1, 1), date(2026, 1, 2))) == []
