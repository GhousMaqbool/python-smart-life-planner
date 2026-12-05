"""Classifies a trip cost against the available budget."""
from collections import namedtuple

from utils.errors import ValidationError

WITHIN_BUDGET = "Within Budget"
EXACTLY_WITHIN_BUDGET = "Exactly Within Budget"
OVER_BUDGET = "Over Budget"

FeasibilityResult = namedtuple("FeasibilityResult", ["status", "budget", "total_cost", "remaining", "shortage"])


class TripFeasibilityChecker:
    def check(self, total_cost, budget):
        for label, value in (("total cost", total_cost), ("budget", budget)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise ValidationError(f"Invalid {label}: {value!r}.")
        if total_cost < budget:
            status = WITHIN_BUDGET
        elif total_cost == budget:
            status = EXACTLY_WITHIN_BUDGET
        else:
            status = OVER_BUDGET
        return FeasibilityResult(status, budget, total_cost, max(budget - total_cost, 0), max(total_cost - budget, 0))

    @staticmethod
    def is_feasible(result):
        return result.status != OVER_BUDGET
