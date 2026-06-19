from decimal import Decimal

from ca_labor.engine import compute_week
from ca_labor.models import Employee, PunchType as PT
from helpers import dt, punches

EMP = Employee(employee_id="e1", name="Pat", pay_rate=Decimal("20.00"))


def test_clean_8h_day_pays_straight_time():
    p = punches(
        (PT.CLOCK_IN, dt(h=9)),
        (PT.MEAL_OUT, dt(h=12)),
        (PT.MEAL_IN, dt(h=12, mi=30)),
        (PT.CLOCK_OUT, dt(h=17, mi=30)),
    )
    r = compute_week(EMP, p)
    assert r.regular_hours == Decimal("8.00")
    assert r.ot_hours == Decimal("0.00")
    assert r.meal_premium_hours == Decimal("0")
    assert r.gross_pay == Decimal("160.00")
    assert r.warnings == []


def test_missed_meal_adds_one_hour_premium():
    # 7h straight shift, no meal -> 7h regular + 1h premium.
    p = punches((PT.CLOCK_IN, dt(h=9)), (PT.CLOCK_OUT, dt(h=16)))
    r = compute_week(EMP, p)
    assert r.regular_hours == Decimal("7.00")
    assert r.meal_premium_hours == Decimal("1.0")
    assert r.premium_pay == Decimal("20.00")
    assert r.gross_pay == Decimal("160.00")  # 140 + 20


def test_meal_premium_capped_at_one_per_workday():
    # 11h, no meals -> both meal1 and meal2 violated, but premium caps at 1h.
    p = punches((PT.CLOCK_IN, dt(h=9)), (PT.CLOCK_OUT, dt(h=20)))
    r = compute_week(EMP, p)
    assert r.meal_premium_hours == Decimal("1.0")


def test_overtime_dollar_breakdown():
    # 10h worked (with compliant 30m meal) -> 8h reg + 2h OT.
    p = punches(
        (PT.CLOCK_IN, dt(h=9)),
        (PT.MEAL_OUT, dt(h=13)),
        (PT.MEAL_IN, dt(h=13, mi=30)),
        (PT.CLOCK_OUT, dt(h=19, mi=30)),
    )
    r = compute_week(EMP, p)
    assert r.regular_hours == Decimal("8.00")
    assert r.ot_hours == Decimal("2.00")
    assert r.regular_pay == Decimal("160.00")
    assert r.ot_pay == Decimal("60.00")        # 2 * 20 * 1.5
    assert r.meal_premium_hours == Decimal("0")
    assert r.gross_pay == Decimal("220.00")


def test_missing_clock_out_warns_and_drops_shift():
    p = punches((PT.CLOCK_IN, dt(h=9)))  # never clocked out
    r = compute_week(EMP, p)
    assert r.worked_hours == Decimal("0.00")
    assert any("never clocked out" in w for w in r.warnings)
