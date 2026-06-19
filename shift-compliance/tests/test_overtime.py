from datetime import date, datetime, timedelta

from ca_labor.models import LocationConfig
from ca_labor.overtime import allocate_week, minutes_per_workday, workday_of
from helpers import first_sunday

H = 60


def iv(d, start_h, end_h):
    return (datetime(2026, 6, d, start_h), datetime(2026, 6, d, end_h))


def test_daily_ot_over_8():
    a = allocate_week([iv(15, 9, 19)], LocationConfig())  # 10h
    assert a.regular_min == 8 * H
    assert a.ot_min == 2 * H
    assert a.dt_min == 0


def test_daily_double_time_over_12():
    a = allocate_week([iv(15, 9, 22)], LocationConfig())  # 13h
    assert a.regular_min == 8 * H
    assert a.ot_min == 4 * H       # hours 8-12
    assert a.dt_min == 1 * H       # hour 13


def test_weekly_ot_pure():
    # Six 7h days, none over 8/day -> 42h, weekly OT on the 2h over 40.
    intervals = [iv(15 + i, 9, 16) for i in range(6)]
    a = allocate_week(intervals, LocationConfig())
    assert a.regular_min == 40 * H
    assert a.ot_min == 2 * H
    assert a.dt_min == 0


def test_no_pyramiding_daily_and_weekly():
    # Five 9h days = 45h. Daily OT already takes the 5 hours over 8/day;
    # straight time is exactly 40, so no additional weekly OT.
    intervals = [iv(15 + i, 9, 18) for i in range(5)]
    a = allocate_week(intervals, LocationConfig())
    assert a.regular_min == 40 * H
    assert a.ot_min == 5 * H
    assert a.dt_min == 0


def test_seventh_consecutive_day():
    sunday = first_sunday(date(2026, 6, 1))
    # Days 1-6: 5h each. Day 7: 6h -> all at 1.5x (first 8h of the 7th day).
    intervals = []
    for i in range(6):
        d = sunday + timedelta(days=i)
        intervals.append((datetime(d.year, d.month, d.day, 9),
                          datetime(d.year, d.month, d.day, 14)))  # 5h
    d7 = sunday + timedelta(days=6)
    intervals.append((datetime(d7.year, d7.month, d7.day, 9),
                      datetime(d7.year, d7.month, d7.day, 15)))    # 6h
    a = allocate_week(intervals, LocationConfig())
    assert a.regular_min == 30 * H
    assert a.ot_min == 6 * H
    assert a.dt_min == 0
    assert any(d.is_seventh_day for d in a.days)


def test_overnight_shift_splits_at_workday_boundary():
    intervals = [(datetime(2026, 6, 15, 22), datetime(2026, 6, 16, 3))]  # 5h
    per_day = minutes_per_workday(intervals, LocationConfig().workday_start)
    assert per_day[date(2026, 6, 15)] == 2 * H
    assert per_day[date(2026, 6, 16)] == 3 * H


def test_workday_of_before_custom_start():
    from datetime import time
    # Workday starts 4am: a 2am punch belongs to the previous calendar day.
    assert workday_of(datetime(2026, 6, 16, 2), time(4, 0)) == date(2026, 6, 15)
    assert workday_of(datetime(2026, 6, 16, 5), time(4, 0)) == date(2026, 6, 16)
