"""Core domain types and California rule constants.

Time math is done in **integer minutes** everywhere to avoid float drift;
hours and dollars are only materialized as `Decimal` at the reporting edge
(see ``engine.py``). Datetimes are treated as naive local wall-clock time for
a single location — DST and multi-timezone handling is a deliberate v1
omission (see README "Known simplifications").
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from typing import List, Optional


# --- California rule constants (minutes / hours) ---------------------------

DAILY_OT_AFTER_MIN = 8 * 60        # hours over 8/workday -> 1.5x
DAILY_DT_AFTER_MIN = 12 * 60       # hours over 12/workday -> 2x
WEEKLY_OT_AFTER_MIN = 40 * 60      # straight-time hours over 40/week -> 1.5x

# Meal periods.
MEAL1_REQUIRED_AFTER_MIN = 5 * 60          # owed a 1st meal once work exceeds 5h
MEAL1_DEADLINE_MIN = 5 * 60                # must START before end of the 5th hour
MEAL1_WAIVER_MAX_MIN = 6 * 60              # 1st meal waivable only if shift <= 6h
MEAL2_REQUIRED_AFTER_MIN = 10 * 60         # owed a 2nd meal once work exceeds 10h
MEAL2_DEADLINE_MIN = 10 * 60               # must START before end of the 10th hour
MEAL2_WAIVER_MAX_MIN = 12 * 60             # 2nd meal waivable only if shift <= 12h
MIN_MEAL_MINUTES = 30                      # a meal shorter than this is a violation

PREMIUM_HOURS = Decimal("1.0")             # 1 hour of pay per meal violation, /day cap

OT_MULTIPLIER = Decimal("1.5")
DT_MULTIPLIER = Decimal("2.0")


class PunchType(str, Enum):
    CLOCK_IN = "clock_in"
    MEAL_OUT = "meal_out"
    MEAL_IN = "meal_in"
    CLOCK_OUT = "clock_out"


class PunchSource(str, Enum):
    PHONE = "phone"
    STATION_TABLET = "station_tablet"
    MANAGER_EDIT = "manager_edit"


@dataclass(frozen=True)
class Punch:
    """A single clock event. The atomic, audited unit of wage data."""

    employee_id: str
    type: PunchType
    at: datetime
    source: PunchSource = PunchSource.PHONE


@dataclass(frozen=True)
class Employee:
    employee_id: str
    name: str
    pay_rate: Decimal  # straight-time hourly rate


@dataclass(frozen=True)
class LocationConfig:
    """Employer-defined workday/workweek boundaries — every OT calc depends on
    these. California lets the employer fix them; defaults match the common
    midnight workday / Sunday workweek."""

    # Time of day a workday begins (24h period). Default midnight.
    workday_start: time = time(0, 0)
    # Python weekday the workweek begins on (Mon=0 .. Sun=6). Default Sunday.
    workweek_start_weekday: int = 6


@dataclass
class MealBreak:
    out: datetime
    back: datetime

    @property
    def minutes(self) -> int:
        return int((self.back - self.out).total_seconds() // 60)


@dataclass
class Shift:
    """A continuous work period: one CLOCK_IN .. CLOCK_OUT, with zero or more
    meal breaks carved out. Rest breaks are paid and not clocked, so they are
    never represented here — they remain inside worked time."""

    employee_id: str
    clock_in: datetime
    clock_out: datetime
    meals: List[MealBreak] = field(default_factory=list)
    # Recorded employee waivers (require a signed/affirmed waiver upstream).
    meal1_waived: bool = False
    meal2_waived: bool = False

    @property
    def worked_minutes(self) -> int:
        gross = int((self.clock_out - self.clock_in).total_seconds() // 60)
        return gross - sum(m.minutes for m in self.meals)

    def worked_intervals(self) -> List[tuple[datetime, datetime]]:
        """The paid intervals, with unpaid meal periods removed. Used to
        attribute minutes to workdays for overtime bucketing."""
        cuts: List[datetime] = [self.clock_in]
        for m in self.meals:
            cuts.append(m.out)
            cuts.append(m.back)
        cuts.append(self.clock_out)
        intervals = []
        for i in range(0, len(cuts), 2):
            start, end = cuts[i], cuts[i + 1]
            if end > start:
                intervals.append((start, end))
        return intervals
