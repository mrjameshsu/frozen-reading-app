from datetime import datetime

from ca_labor.breaks import MealIssue, evaluate_meals, rest_breaks_entitled
from helpers import dt, meal, shift


def test_compliant_8h_shift_no_violation():
    s = shift(dt(h=9), dt(h=17, mi=30), [meal(dt(h=12), dt(h=12, mi=30))])
    assert s.worked_minutes == 8 * 60
    assert evaluate_meals(s) == []


def test_missed_meal_on_7h_shift():
    s = shift(dt(h=9), dt(h=16))  # 7h, no meal
    v = evaluate_meals(s)
    assert len(v) == 1
    assert v[0].meal_number == 1
    assert v[0].issue == MealIssue.MISSED


def test_late_first_meal():
    # 9h shift, meal starts 6h in -> past the 5h deadline.
    s = shift(dt(h=9), dt(h=18), [meal(dt(h=15), dt(h=15, mi=30))])
    v = evaluate_meals(s)
    assert [x.issue for x in v] == [MealIssue.LATE]


def test_short_first_meal():
    s = shift(dt(h=9), dt(h=17, mi=20), [meal(dt(h=12), dt(h=12, mi=20))])
    v = evaluate_meals(s)
    assert [x.issue for x in v] == [MealIssue.SHORT]


def test_no_meal_required_under_5h():
    s = shift(dt(h=9), dt(h=13, mi=30))  # 4.5h
    assert evaluate_meals(s) == []


def test_first_meal_waiver_valid_under_6h():
    s = shift(dt(h=9), dt(h=15), meal1_waived=True)  # exactly 6h
    assert evaluate_meals(s) == []


def test_first_meal_waiver_invalid_over_6h():
    # 7h shift cannot waive the first meal.
    s = shift(dt(h=9), dt(h=16), meal1_waived=True)
    v = evaluate_meals(s)
    assert [x.issue for x in v] == [MealIssue.MISSED]


def test_second_meal_required_and_missed():
    # 11h gross, one 30m meal -> 10.5h worked, second meal owed and missing.
    s = shift(dt(h=9), dt(h=20), [meal(dt(h=12), dt(h=12, mi=30))])
    v = evaluate_meals(s)
    assert len(v) == 1
    assert v[0].meal_number == 2
    assert v[0].issue == MealIssue.MISSED


def test_second_meal_waiver_valid():
    s = shift(
        dt(h=9), dt(h=20), [meal(dt(h=12), dt(h=12, mi=30))], meal2_waived=True
    )
    assert evaluate_meals(s) == []


def test_rest_break_entitlement_boundaries():
    assert rest_breaks_entitled(180) == 0       # 3h
    assert rest_breaks_entitled(210) == 1       # 3.5h
    assert rest_breaks_entitled(360) == 1       # exactly 6h -> still 1
    assert rest_breaks_entitled(361) == 2       # just over 6h
    assert rest_breaks_entitled(600) == 2       # 10h
    assert rest_breaks_entitled(601) == 3       # just over 10h
