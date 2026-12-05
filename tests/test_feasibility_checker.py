import pytest

from services.feasibility_checker import (EXACTLY_WITHIN_BUDGET, OVER_BUDGET, WITHIN_BUDGET, TripFeasibilityChecker)
from utils.errors import ValidationError

checker = TripFeasibilityChecker()


@pytest.mark.parametrize("total,budget,status,remaining,shortage", [
    (23320, 23321, WITHIN_BUDGET, 1, 0),           # PKR 1 above the cost
    (23320, 23320, EXACTLY_WITHIN_BUDGET, 0, 0),    # exact
    (23320, 23319, OVER_BUDGET, 0, 1),              # PKR 1 below the cost
    (100, 50000, WITHIN_BUDGET, 49900, 0),
    (50000, 100, OVER_BUDGET, 0, 49900),
])
def test_classification_and_amounts(total, budget, status, remaining, shortage):
    result = checker.check(total, budget)
    assert (result.status, result.remaining, result.shortage) == (status, remaining, shortage)


@pytest.mark.parametrize("total,budget", [(-1, 100), (100, -1), ("a", 100), (100, None), (True, 100)])
def test_invalid_values_rejected(total, budget):
    with pytest.raises(ValidationError):
        checker.check(total, budget)


def test_is_feasible():
    assert checker.is_feasible(checker.check(10, 10))
    assert not checker.is_feasible(checker.check(11, 10))


def test_planner_boundaries_use_complete_cost(planner, trip_params):
    """Budget == total (23,320) is exact; one rupee less is over budget."""
    exact = planner.create_plan(**{**trip_params, "budget": 23320})["feasibility"].status
    below = planner.create_plan(**{**trip_params, "budget": 23319})["feasibility"].status
    above = planner.create_plan(**{**trip_params, "budget": 23321})["feasibility"].status
    assert (exact, below, above) == (EXACTLY_WITHIN_BUDGET, OVER_BUDGET, WITHIN_BUDGET)
