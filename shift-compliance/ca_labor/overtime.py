"""California overtime allocation, in integer minutes.

California pays the *greater* of daily or weekly overtime, never both
("no pyramiding"). The DLSE method we implement:

1.  Attribute every paid minute to the **workday** it was worked in. A shift
    spanning the workday boundary (e.g. a bar closing past midnight) is split.
2.  Per workday, bucket minutes into straight (<=8h), daily OT (8-12h), and
    daily DT (>12h). The **7th consecutive worked day** of the workweek
    overrides this: its first 8h are OT and everything beyond is DT, and none
    of it counts as straight time.
3.  Weekly OT = straight-time minutes over 40h across the week. Because daily
    OT/DT minutes were never counted as straight, they can't be paid twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Dict, List, Tuple

from .models import (
    DAILY_DT_AFTER_MIN,
    DAILY_OT_AFTER_MIN,
    WEEKLY_OT_AFTER_MIN,
    LocationConfig,
)


def workday_of(ts: datetime, workday_start: time) -> date:
    """The workday (a calendar date label) a timestamp falls in, given the
    employer's workday start time."""
    if ts.time() >= workday_start:
        return ts.date()
    return (ts - timedelta(days=1)).date()


def _next_boundary(ts: datetime, workday_start: time) -> datetime:
    """The first workday boundary strictly after ``ts``."""
    today_boundary = datetime.combine(ts.date(), workday_start)
    if ts < today_boundary:
        return today_boundary
    return today_boundary + timedelta(days=1)


def minutes_per_workday(
    intervals: List[Tuple[datetime, datetime]], workday_start: time
) -> Dict[date, int]:
    """Split paid intervals at workday boundaries and total minutes per
    workday."""
    totals: Dict[date, int] = {}
    for start, end in intervals:
        cursor = start
        while cursor < end:
            boundary = _next_boundary(cursor, workday_start)
            segment_end = min(end, boundary)
            wd = workday_of(cursor, workday_start)
            minutes = int((segment_end - cursor).total_seconds() // 60)
            totals[wd] = totals.get(wd, 0) + minutes
            cursor = segment_end
    return totals


@dataclass
class DayAllocation:
    workday: date
    worked_min: int
    straight_min: int
    ot_min: int
    dt_min: int
    is_seventh_day: bool


@dataclass
class WeekAllocation:
    days: List[DayAllocation]
    regular_min: int
    ot_min: int
    dt_min: int

    @property
    def worked_min(self) -> int:
        return sum(d.worked_min for d in self.days)


def _split_day(minutes: int, seventh_day: bool) -> Tuple[int, int, int]:
    """Return (straight, ot, dt) minutes for one workday."""
    if seventh_day:
        # 7th consecutive day: first 8h at 1.5x, beyond 8h at 2x, no straight.
        ot = min(minutes, DAILY_OT_AFTER_MIN)
        dt = max(0, minutes - DAILY_OT_AFTER_MIN)
        return 0, ot, dt
    straight = min(minutes, DAILY_OT_AFTER_MIN)
    ot = min(max(minutes - DAILY_OT_AFTER_MIN, 0), DAILY_DT_AFTER_MIN - DAILY_OT_AFTER_MIN)
    dt = max(minutes - DAILY_DT_AFTER_MIN, 0)
    return straight, ot, dt


def _seventh_day_workday(worked_days: List[date], config: LocationConfig) -> date | None:
    """If the employee worked all 7 days of a single workweek, return the
    chronologically last one (the 7th consecutive day). v1 only detects the
    all-7-within-one-fixed-workweek case; see README."""
    if not worked_days:
        return None
    by_week: Dict[date, List[date]] = {}
    for d in worked_days:
        # Map each workday to the start date of its workweek.
        offset = (d.weekday() - config.workweek_start_weekday) % 7
        week_start = d - timedelta(days=offset)
        by_week.setdefault(week_start, []).append(d)
    for week_start, days in by_week.items():
        unique = sorted(set(days))
        if len(unique) == 7:
            return unique[-1]
    return None


def allocate_week(
    intervals: List[Tuple[datetime, datetime]], config: LocationConfig
) -> WeekAllocation:
    per_day = minutes_per_workday(intervals, config.workday_start)
    seventh = _seventh_day_workday(list(per_day.keys()), config)

    days: List[DayAllocation] = []
    for wd in sorted(per_day):
        minutes = per_day[wd]
        is_seventh = wd == seventh
        straight, ot, dt = _split_day(minutes, is_seventh)
        days.append(
            DayAllocation(
                workday=wd,
                worked_min=minutes,
                straight_min=straight,
                ot_min=ot,
                dt_min=dt,
                is_seventh_day=is_seventh,
            )
        )

    total_straight = sum(d.straight_min for d in days)
    weekly_ot = max(0, total_straight - WEEKLY_OT_AFTER_MIN)
    regular = total_straight - weekly_ot
    ot_total = sum(d.ot_min for d in days) + weekly_ot
    dt_total = sum(d.dt_min for d in days)

    return WeekAllocation(days=days, regular_min=regular, ot_min=ot_total, dt_min=dt_total)
