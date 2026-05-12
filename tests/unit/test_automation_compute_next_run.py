from datetime import datetime

import pytest

from swarm.api.services.automation import compute_next_run
from swarm.database.models.user_schedule import ScheduleFrequency


@pytest.mark.unit
def test_daily_schedule_future_hour_same_day():
    after = datetime(2026, 5, 12, 8, 0, 0)
    result = compute_next_run(frequency=ScheduleFrequency.DAILY, hour=14, day_of_week=None, after=after)
    assert result == datetime(2026, 5, 12, 14, 0, 0)


@pytest.mark.unit
def test_daily_schedule_past_hour_rolls_to_next_day():
    after = datetime(2026, 5, 12, 15, 0, 0)
    result = compute_next_run(frequency=ScheduleFrequency.DAILY, hour=9, day_of_week=None, after=after)
    assert result == datetime(2026, 5, 13, 9, 0, 0)


@pytest.mark.unit
def test_weekly_schedule_targets_correct_day_of_week():
    after = datetime(2026, 5, 12, 8, 0, 0)
    result = compute_next_run(frequency=ScheduleFrequency.WEEKLY, hour=10, day_of_week=4, after=after)
    assert result.weekday() == 4
    assert result == datetime(2026, 5, 15, 10, 0, 0)


@pytest.mark.unit
def test_weekly_schedule_past_target_rolls_to_next_week():
    after = datetime(2026, 5, 12, 11, 0, 0)
    result = compute_next_run(frequency=ScheduleFrequency.WEEKLY, hour=9, day_of_week=1, after=after)
    assert result == datetime(2026, 5, 19, 9, 0, 0)
