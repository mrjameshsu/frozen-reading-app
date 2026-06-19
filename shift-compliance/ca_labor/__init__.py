"""California labor-compliance rules engine.

Pure-Python, dependency-free. Given an employee's clock punches for a
California workweek plus a location configuration, it computes:

  * regular / overtime (1.5x) / double-time (2x) hours, with no pyramiding
  * the 7th-consecutive-workday premium
  * meal-period compliance and the 1-hour premium owed for missed/late/short
    meal breaks
  * a payroll-ready dollar breakdown

The engine is the system of record for wages, so every number it produces is
traceable back to the punches that created it. UI, persistence, and payroll
export live in other layers and consume `WeekResult`.
"""

from .models import (
    Employee,
    LocationConfig,
    Punch,
    PunchType,
    Shift,
)
from .engine import compute_week, WeekResult, DayResult, ShiftResult
from .breaks import MealViolation

__all__ = [
    "Employee",
    "LocationConfig",
    "Punch",
    "PunchType",
    "Shift",
    "compute_week",
    "WeekResult",
    "DayResult",
    "ShiftResult",
    "MealViolation",
]
