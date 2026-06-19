"""Small builders to keep the tests readable."""

from datetime import date, datetime, time, timedelta
from typing import List

from ca_labor.models import MealBreak, Punch, PunchType, Shift

EMP = "e1"


def dt(y=2026, mo=6, d=15, h=9, mi=0) -> datetime:
    return datetime(y, mo, d, h, mi)


def shift(clock_in, clock_out, meals=None, **kw) -> Shift:
    return Shift(
        employee_id=EMP,
        clock_in=clock_in,
        clock_out=clock_out,
        meals=meals or [],
        **kw,
    )


def meal(out, back) -> MealBreak:
    return MealBreak(out=out, back=back)


def punches(*events) -> List[Punch]:
    """events: tuples of (PunchType, datetime)."""
    return [Punch(employee_id=EMP, type=t, at=when) for t, when in events]


def first_sunday(on_or_after: date) -> date:
    d = on_or_after
    while d.weekday() != 6:  # Sunday
        d += timedelta(days=1)
    return d
