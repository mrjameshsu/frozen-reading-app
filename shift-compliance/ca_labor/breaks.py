"""California meal-period compliance.

A required meal period that is **missed, late (started after the deadline), or
short (< 30 min)** triggers one hour of premium pay. The premium is capped at
one per workday for the meal category regardless of how many meals were
mishandled — enforced in ``engine.py`` at the workday level; this module
reports the per-shift violations that feed that cap.

Rest breaks are paid and unclocked, so they cannot be verified from punch
data; we only report entitlement counts as an informational reminder.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import List

from .models import (
    MEAL1_DEADLINE_MIN,
    MEAL1_REQUIRED_AFTER_MIN,
    MEAL1_WAIVER_MAX_MIN,
    MEAL2_DEADLINE_MIN,
    MEAL2_REQUIRED_AFTER_MIN,
    MEAL2_WAIVER_MAX_MIN,
    MIN_MEAL_MINUTES,
    Shift,
)


class MealIssue(str, Enum):
    MISSED = "missed"
    LATE = "late"
    SHORT = "short"


@dataclass(frozen=True)
class MealViolation:
    meal_number: int       # 1 or 2
    issue: MealIssue
    detail: str


def _minutes_from_in(shift: Shift, when) -> int:
    return int((when - shift.clock_in).total_seconds() // 60)


def evaluate_meals(shift: Shift) -> List[MealViolation]:
    """Return the meal-period violations for a single shift (possibly empty)."""
    worked = shift.worked_minutes
    violations: List[MealViolation] = []

    # --- First meal period ---
    if worked > MEAL1_REQUIRED_AFTER_MIN:
        waived = shift.meal1_waived and worked <= MEAL1_WAIVER_MAX_MIN
        if not waived:
            if not shift.meals:
                violations.append(
                    MealViolation(1, MealIssue.MISSED, "no meal break recorded")
                )
            else:
                first = shift.meals[0]
                start = _minutes_from_in(shift, first.out)
                if start > MEAL1_DEADLINE_MIN:
                    violations.append(
                        MealViolation(
                            1,
                            MealIssue.LATE,
                            f"started {start} min into shift "
                            f"(deadline {MEAL1_DEADLINE_MIN})",
                        )
                    )
                if first.minutes < MIN_MEAL_MINUTES:
                    violations.append(
                        MealViolation(
                            1,
                            MealIssue.SHORT,
                            f"{first.minutes} min (minimum {MIN_MEAL_MINUTES})",
                        )
                    )

    # --- Second meal period ---
    if worked > MEAL2_REQUIRED_AFTER_MIN:
        meal1_taken = len(shift.meals) >= 1
        waived = (
            shift.meal2_waived
            and worked <= MEAL2_WAIVER_MAX_MIN
            and meal1_taken
        )
        if not waived:
            if len(shift.meals) < 2:
                violations.append(
                    MealViolation(2, MealIssue.MISSED, "no second meal break recorded")
                )
            else:
                second = shift.meals[1]
                start = _minutes_from_in(shift, second.out)
                if start > MEAL2_DEADLINE_MIN:
                    violations.append(
                        MealViolation(
                            2,
                            MealIssue.LATE,
                            f"started {start} min into shift "
                            f"(deadline {MEAL2_DEADLINE_MIN})",
                        )
                    )
                if second.minutes < MIN_MEAL_MINUTES:
                    violations.append(
                        MealViolation(
                            2,
                            MealIssue.SHORT,
                            f"{second.minutes} min (minimum {MIN_MEAL_MINUTES})",
                        )
                    )

    return violations


def rest_breaks_entitled(worked_minutes: int) -> int:
    """Paid 10-min rest periods owed: one per 4 hours worked or major fraction.
    0-3.5h -> 0, 3.5-6h -> 1, 6-10h -> 2, 10-14h -> 3, ... Informational only;
    rest breaks are not clocked so compliance can't be verified from punches.
    """
    if worked_minutes < 210:  # under 3.5h -> none
        return 0
    # One per full 4-hour (240 min) block, plus one more for a "major fraction"
    # of the next block (a remainder of MORE than 2 hours).
    full_blocks = worked_minutes // 240
    remainder = worked_minutes % 240
    return full_blocks + (1 if remainder > 120 else 0)
