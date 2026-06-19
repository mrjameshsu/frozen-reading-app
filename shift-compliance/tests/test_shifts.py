from ca_labor.models import PunchType as PT
from ca_labor.shifts import assemble_shifts
from helpers import dt, punches


def test_clean_shift_with_meal():
    shifts, warnings = assemble_shifts(
        punches(
            (PT.CLOCK_IN, dt(h=9)),
            (PT.MEAL_OUT, dt(h=12)),
            (PT.MEAL_IN, dt(h=12, mi=30)),
            (PT.CLOCK_OUT, dt(h=17)),
        )
    )
    assert warnings == []
    assert len(shifts) == 1
    assert len(shifts[0].meals) == 1


def test_punches_sorted_before_assembly():
    # Out-of-order input is sorted by time, not trusted as-given.
    shifts, warnings = assemble_shifts(
        punches((PT.CLOCK_OUT, dt(h=17)), (PT.CLOCK_IN, dt(h=9)))
    )
    assert warnings == []
    assert len(shifts) == 1


def test_meal_in_without_meal_out_is_ignored_with_warning():
    shifts, warnings = assemble_shifts(
        punches(
            (PT.CLOCK_IN, dt(h=9)),
            (PT.MEAL_IN, dt(h=12, mi=30)),
            (PT.CLOCK_OUT, dt(h=17)),
        )
    )
    assert len(shifts) == 1
    assert shifts[0].meals == []
    assert any("no open meal" in w for w in warnings)


def test_two_shifts_in_one_list():
    shifts, warnings = assemble_shifts(
        punches(
            (PT.CLOCK_IN, dt(d=15, h=9)),
            (PT.CLOCK_OUT, dt(d=15, h=17)),
            (PT.CLOCK_IN, dt(d=16, h=9)),
            (PT.CLOCK_OUT, dt(d=16, h=17)),
        )
    )
    assert warnings == []
    assert len(shifts) == 2
