"""Runnable example: one messy California workweek through the engine.

    python3 demo.py
"""

from datetime import datetime
from decimal import Decimal

from ca_labor import Employee, Punch, PunchType as PT, compute_week


def at(d, h, mi=0):
    return datetime(2026, 6, d, h, mi)


emp = Employee(employee_id="e1", name="Jordan", pay_rate=Decimal("22.00"))

punches = [
    # Mon: clean 8h with an on-time meal.
    Punch(emp.employee_id, PT.CLOCK_IN, at(15, 9)),
    Punch(emp.employee_id, PT.MEAL_OUT, at(15, 13)),
    Punch(emp.employee_id, PT.MEAL_IN, at(15, 13, 30)),
    Punch(emp.employee_id, PT.CLOCK_OUT, at(15, 17, 30)),
    # Tue: 10h, meal taken LATE (6h in) -> daily OT + meal premium.
    Punch(emp.employee_id, PT.CLOCK_IN, at(16, 9)),
    Punch(emp.employee_id, PT.MEAL_OUT, at(16, 15)),
    Punch(emp.employee_id, PT.MEAL_IN, at(16, 15, 30)),
    Punch(emp.employee_id, PT.CLOCK_OUT, at(16, 19, 30)),
    # Wed: bar shift past midnight into Thu, no meal recorded.
    Punch(emp.employee_id, PT.CLOCK_IN, at(17, 20)),
    Punch(emp.employee_id, PT.CLOCK_OUT, at(18, 2)),
]

r = compute_week(emp, punches)

print(f"Employee: {r.employee_id}")
print(f"  worked:   {r.worked_hours} h")
print(f"  regular:  {r.regular_hours} h  -> ${r.regular_pay}")
print(f"  overtime: {r.ot_hours} h  -> ${r.ot_pay}")
print(f"  dbl-time: {r.dt_hours} h  -> ${r.dt_pay}")
print(f"  meal premiums: {r.meal_premium_hours} h -> ${r.premium_pay}")
print(f"  GROSS:    ${r.gross_pay}")
print()
for d in r.days:
    flag = " (7th day)" if d.is_seventh_day else ""
    prem = f"  +{d.meal_premium_hours}h premium" if d.meal_premium_hours else ""
    print(f"  {d.workday}{flag}: {d.worked_hours}h "
          f"(reg {d.regular_hours} / ot {d.ot_hours} / dt {d.dt_hours}){prem}")
print()
for s in r.shifts:
    if s.meal_violations:
        for v in s.meal_violations:
            print(f"  ! {s.workday} meal {v.meal_number} {v.issue.value}: {v.detail}")
for w in r.warnings:
    print(f"  ~ warning: {w}")
