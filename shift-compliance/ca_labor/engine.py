"""Top-level orchestration: punches + config -> a payroll-ready WeekResult.

This is the function the rest of the system calls. It is deterministic and
side-effect-free: same punches in, same numbers out, every dollar traceable to
a shift.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List

from .breaks import MealViolation, evaluate_meals, rest_breaks_entitled
from .models import (
    DT_MULTIPLIER,
    OT_MULTIPLIER,
    PREMIUM_HOURS,
    Employee,
    LocationConfig,
    Punch,
    Shift,
)
from .overtime import allocate_week, workday_of
from .shifts import assemble_shifts

_CENTS = Decimal("0.01")
_HOURS = Decimal("0.01")


def _hours(minutes: int) -> Decimal:
    return (Decimal(minutes) / Decimal(60)).quantize(_HOURS, rounding=ROUND_HALF_UP)


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(_CENTS, rounding=ROUND_HALF_UP)


@dataclass
class ShiftResult:
    workday: date
    worked_hours: Decimal
    meal_violations: List[MealViolation]
    rest_breaks_entitled: int
    meal_premium_hours: Decimal  # 0 or 1 (per-shift, before per-day cap)


@dataclass
class DayResult:
    workday: date
    worked_hours: Decimal
    regular_hours: Decimal
    ot_hours: Decimal
    dt_hours: Decimal
    is_seventh_day: bool
    meal_premium_hours: Decimal  # capped at 1/workday


@dataclass
class WeekResult:
    employee_id: str
    regular_hours: Decimal
    ot_hours: Decimal
    dt_hours: Decimal
    worked_hours: Decimal
    meal_premium_hours: Decimal
    # Dollar breakdown.
    regular_pay: Decimal
    ot_pay: Decimal
    dt_pay: Decimal
    premium_pay: Decimal
    gross_pay: Decimal
    # Detail / audit.
    days: List[DayResult]
    shifts: List[ShiftResult]
    warnings: List[str] = field(default_factory=list)


def compute_week(
    employee: Employee, punches: List[Punch], config: LocationConfig | None = None
) -> WeekResult:
    config = config or LocationConfig()

    shifts, warnings = assemble_shifts(punches)

    # Per-shift meal compliance, plus the intervals feeding overtime.
    shift_results: List[ShiftResult] = []
    all_intervals = []
    premium_by_day: Dict[date, Decimal] = {}

    for s in shifts:
        violations = evaluate_meals(s)
        premium = PREMIUM_HOURS if violations else Decimal("0")
        wd = workday_of(s.clock_in, config.workday_start)
        # Meal premium is capped at one hour per workday for the meal category.
        premium_by_day[wd] = min(
            PREMIUM_HOURS, premium_by_day.get(wd, Decimal("0")) + premium
        )
        shift_results.append(
            ShiftResult(
                workday=wd,
                worked_hours=_hours(s.worked_minutes),
                meal_violations=violations,
                rest_breaks_entitled=rest_breaks_entitled(s.worked_minutes),
                meal_premium_hours=premium,
            )
        )
        all_intervals.extend(s.worked_intervals())

    alloc = allocate_week(all_intervals, config)

    day_results: List[DayResult] = []
    for d in alloc.days:
        day_results.append(
            DayResult(
                workday=d.workday,
                worked_hours=_hours(d.worked_min),
                regular_hours=_hours(d.straight_min),
                ot_hours=_hours(d.ot_min),
                dt_hours=_hours(d.dt_min),
                is_seventh_day=d.is_seventh_day,
                meal_premium_hours=premium_by_day.get(d.workday, Decimal("0")),
            )
        )

    regular_h = _hours(alloc.regular_min)
    ot_h = _hours(alloc.ot_min)
    dt_h = _hours(alloc.dt_min)
    worked_h = _hours(alloc.worked_min)
    premium_h = sum(premium_by_day.values(), Decimal("0"))

    rate = employee.pay_rate
    regular_pay = _money(regular_h * rate)
    ot_pay = _money(ot_h * rate * OT_MULTIPLIER)
    dt_pay = _money(dt_h * rate * DT_MULTIPLIER)
    premium_pay = _money(premium_h * rate)
    gross = _money(regular_pay + ot_pay + dt_pay + premium_pay)

    return WeekResult(
        employee_id=employee.employee_id,
        regular_hours=regular_h,
        ot_hours=ot_h,
        dt_hours=dt_h,
        worked_hours=worked_h,
        meal_premium_hours=premium_h,
        regular_pay=regular_pay,
        ot_pay=ot_pay,
        dt_pay=dt_pay,
        premium_pay=premium_pay,
        gross_pay=gross,
        days=day_results,
        shifts=shift_results,
        warnings=warnings,
    )
