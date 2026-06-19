"""Assemble raw punches into validated shifts.

The real world is messy: forgotten scans, a meal-in with no meal-out, a shift
left open at close. Rather than crash a whole weekly report on one bad
sequence, we assemble best-effort and return human-readable warnings the
manager console can surface for correction. Anything we cannot safely
interpret is skipped, never guessed.
"""

from __future__ import annotations

from typing import List, Tuple

from .models import MealBreak, Punch, PunchType, Shift


def assemble_shifts(punches: List[Punch]) -> Tuple[List[Shift], List[str]]:
    """Group an employee's punches into shifts.

    Returns ``(shifts, warnings)``. Punches are sorted by time first; we do
    not assume the caller ordered them.
    """
    ordered = sorted(punches, key=lambda p: p.at)
    shifts: List[Shift] = []
    warnings: List[str] = []

    clock_in = None
    meal_out = None
    meals: List[MealBreak] = []

    def fmt(p: Punch) -> str:
        return p.at.isoformat()

    for p in ordered:
        if p.type == PunchType.CLOCK_IN:
            if clock_in is not None:
                warnings.append(
                    f"CLOCK_IN at {fmt(p)} while a shift opened at "
                    f"{clock_in.isoformat()} is still open; previous shift dropped."
                )
                meals = []
                meal_out = None
            clock_in = p.at

        elif p.type == PunchType.MEAL_OUT:
            if clock_in is None:
                warnings.append(f"MEAL_OUT at {fmt(p)} with no open shift; ignored.")
                continue
            if meal_out is not None:
                warnings.append(
                    f"MEAL_OUT at {fmt(p)} before prior meal closed; ignored."
                )
                continue
            meal_out = p.at

        elif p.type == PunchType.MEAL_IN:
            if clock_in is None or meal_out is None:
                warnings.append(f"MEAL_IN at {fmt(p)} with no open meal; ignored.")
                continue
            meals.append(MealBreak(out=meal_out, back=p.at))
            meal_out = None

        elif p.type == PunchType.CLOCK_OUT:
            if clock_in is None:
                warnings.append(f"CLOCK_OUT at {fmt(p)} with no open shift; ignored.")
                continue
            if meal_out is not None:
                warnings.append(
                    f"Shift opened {clock_in.isoformat()} clocked out at {fmt(p)} "
                    f"with an unclosed meal; meal dropped."
                )
                meal_out = None
            shifts.append(
                Shift(
                    employee_id=p.employee_id,
                    clock_in=clock_in,
                    clock_out=p.at,
                    meals=meals,
                )
            )
            clock_in = None
            meals = []

    if clock_in is not None:
        warnings.append(
            f"Shift opened {clock_in.isoformat()} was never clocked out; dropped."
        )

    return shifts, warnings
