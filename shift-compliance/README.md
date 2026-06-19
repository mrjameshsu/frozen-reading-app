# California labor-compliance rules engine

The first build of the break-and-overtime compliance product: a pure-Python,
dependency-free engine that turns an employee's clock punches for a workweek
into payroll-ready hours and dollars, with California meal/overtime rules
baked in. **No UI, no database, no web framework** — those layers consume the
engine's output. Because the QR clock is the system of record for wages, every
number here is deterministic and traceable to the punches that produced it.

## Run

```bash
# from this directory
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python pytest
.venv/bin/python -m pytest        # 26 tests
.venv/bin/python demo.py          # worked example
```

The engine itself needs only the standard library; pytest is for the tests.

## What it computes

```python
from decimal import Decimal
from ca_labor import Employee, Punch, PunchType, compute_week

emp = Employee("e1", "Jordan", pay_rate=Decimal("22.00"))
result = compute_week(emp, punches)   # punches: list[Punch] for one workweek
# -> WeekResult: regular/ot/dt hours, meal premiums, dollar breakdown,
#    per-day and per-shift detail, and warnings for malformed punch sequences
```

### California rules implemented

| Rule | Behavior |
|------|----------|
| Daily overtime | Hours over 8 in a workday → 1.5× |
| Daily double-time | Hours over 12 in a workday → 2× |
| Weekly overtime | Straight-time hours over 40 in a workweek → 1.5× |
| **No pyramiding** | Pays the greater of daily/weekly OT; daily-OT minutes never re-counted toward the 40h weekly threshold |
| 7th consecutive day | All 7 workdays worked in a workweek → 7th day's first 8h at 1.5×, beyond at 2× |
| Meal period 1 | Owed once work exceeds 5h; must **start before the end of the 5th hour**; ≥30 min. Waivable only if shift ≤6h |
| Meal period 2 | Owed once work exceeds 10h; must start before end of the 10th hour. Waivable if shift ≤12h and meal 1 was taken |
| Meal premium | Any missed / late / short required meal → **1 hour of pay at the regular rate**, capped at one per workday |
| Rest breaks | Entitlement count reported (1 per 4h or major fraction). Informational only — rest breaks are paid and unclocked, so compliance can't be verified from punches |

### Engine design

- **Integer minutes internally**, `Decimal` only at the reporting edge — no float drift in wage math.
- **Workday/workweek boundaries are configurable** (`LocationConfig`); defaults are a midnight workday and a Sunday workweek. Overnight shifts (a bar closing past midnight) are split at the boundary and attributed to the correct workday.
- **Punch assembly is forgiving**: out-of-order, unpaired, or unclosed punches produce human-readable `warnings` for the manager console rather than crashing a weekly report. Nothing ambiguous is ever guessed.

## Module map

| File | Responsibility |
|------|----------------|
| `ca_labor/models.py` | Domain types, CA rule constants |
| `ca_labor/shifts.py` | Punches → validated shifts (+ warnings) |
| `ca_labor/breaks.py` | Meal-period compliance, rest-break entitlement |
| `ca_labor/overtime.py` | Workday bucketing + daily/weekly/7th-day allocation |
| `ca_labor/engine.py` | Orchestration → `WeekResult` with dollars |

## Known v1 simplifications (deliberate, documented for the next pass)

- **Naive local time.** Datetimes are treated as wall-clock for a single
  location; DST transitions and multi-timezone are not handled.
- **Regular rate of pay = base hourly rate.** The "regular rate" used for
  OT and premiums does not yet blend in nondiscretionary bonuses or multiple
  pay rates in a week.
- **7th-day detection is within a single fixed workweek.** Seven consecutive
  days that straddle the workweek boundary aren't yet flagged.
- **Alternative workweek schedules** (e.g. 4×10) and split-shift premiums are
  not modeled.
- **Rest-break premiums** aren't computed (not derivable from punch data).

These are correctness scope limits, not bugs — each is a candidate for the
next iteration and has a natural home in the existing module layout.
