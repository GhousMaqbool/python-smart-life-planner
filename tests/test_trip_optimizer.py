import pytest

from models.trip import Trip
from services.feasibility_checker import OVER_BUDGET
from utils.errors import DestinationError


@pytest.fixture
def over(trip_params):
    """Alpha costs 23,320 for this trip; budget 15,000 makes it over budget."""
    return Trip(**{**trip_params, "budget": 15000})


@pytest.fixture
def optimizer(planner):
    return planner.optimizer


def test_required_budget_and_additional(optimizer, over):
    assert optimizer.required_budget(over) == {"required": 23320, "additional": 8320}


def test_max_travellers_is_calculated(optimizer, over):
    trip, breakdown = optimizer.max_travellers(over)
    assert trip.travellers == 2 and breakdown.total == 14080     # 2 travellers: 12,800 + 1,280


def test_reduced_duration_is_calculated(optimizer, over):
    trip, breakdown = optimizer.reduced_duration(over)
    assert (trip.days, trip.nights, breakdown.total) == (1, 0, 9240)   # 2d/1n costs 16,280 > 15,000


def test_alternative_destination_only_when_fully_affordable(optimizer, over):
    names = [c.destination for c, _ in optimizer.alternative_destinations(over)]
    assert names == ["Beta"]            # Beta 12,045 fits; Gamma is dearer than Alpha


def test_adjusted_preferences_recalculate_options(optimizer, trip_params):
    trip = Trip(**{**trip_params, "budget": 16000})
    found = optimizer.adjusted_preferences(trip)
    assert [(b.transport_mode, b.accommodation_tier, b.total) for _, b in found] == [("Bus", "Budget", 15620)]


@pytest.mark.parametrize("budget", [5000, 9300, 12100, 15000, 16000, 20000, 23319])
def test_every_alternative_fits_the_budget(optimizer, trip_params, budget):
    trip = Trip(**{**trip_params, "budget": budget})
    for alt in optimizer.find_alternatives(trip, limit=50):
        assert alt.breakdown.total <= budget
        assert alt.remaining == budget - alt.breakdown.total >= 0


def test_alternatives_are_ranked_by_score(optimizer, over):
    alts = optimizer.find_alternatives(over, limit=50)
    assert alts and [a.score for a in alts] == sorted((a.score for a in alts), reverse=True)


def test_analyse_over_budget_report(optimizer, over):
    report = optimizer.analyse(over)
    assert report["feasibility"].status == OVER_BUDGET
    assert report["additional_budget"] == 8320
    assert report["max_travellers"]["travellers"] == 2
    assert report["reduced_duration"]["days"] == 1
    assert report["alternatives"]


def test_analyse_within_budget_has_no_alternatives(optimizer, trip):
    report = optimizer.analyse(trip)            # budget 30,000 > 23,320
    assert report["alternatives"] == [] and report["additional_budget"] == 0


def test_budget_insufficient_for_one_traveller(optimizer, trip_params):
    trip = Trip(**{**trip_params, "budget": 100})
    report = optimizer.analyse(trip)
    assert report["max_travellers"] is None
    assert any("even one traveller" in m for m in report["messages"])
    assert report["alternatives"] == []


def test_minimum_duration_still_unaffordable_message(optimizer, trip_params):
    trip = Trip(**{**trip_params, "budget": 100})
    assert any("shortest practical trip" in m for m in optimizer.analyse(trip)["messages"])


def test_no_destination_affordable(optimizer, trip_params):
    trip = Trip(**{**trip_params, "budget": 100})
    assert optimizer.recommend_destinations(trip) == []
    assert any("No other destination is affordable" in m for m in optimizer.analyse(trip)["messages"])


def test_emergency_allowance_can_make_trip_unaffordable(optimizer, trip_params):
    trip = Trip(**{**trip_params, "budget": 21200})          # equals the subtotal exactly
    report = optimizer.analyse(trip)
    assert report["feasibility"].status == OVER_BUDGET
    assert any("emergency allowance" in m for m in report["messages"])


def test_recommendations_filter_type_and_budget(optimizer, trip_params):
    trip = Trip(**{**trip_params, "budget": 25000})
    all_names = [r.destination.name for r in optimizer.recommend_destinations(trip, "Any")]
    assert all_names == ["Beta", "Alpha"]                    # cheapest first; Gamma too costly
    assert [r.destination.name for r in optimizer.recommend_destinations(trip, "Mountains")] == ["Alpha"]
    assert optimizer.recommend_destinations(trip, "Historical Places") == []


def test_combined_search_used_when_single_changes_fail(optimizer, trip_params):
    trip = Trip(**{**trip_params, "budget": 3000, "travellers": 10, "days": 5, "nights": 4})
    for alt in optimizer.find_alternatives(trip):
        assert alt.kind == "Combined changes" and alt.breakdown.total <= 3000


def test_unknown_destination_raises(optimizer, trip):
    with pytest.raises(DestinationError):
        optimizer.analyse(trip.with_changes(destination="Atlantis"))
