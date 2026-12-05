import pytest

from models.trip import Trip
from services.feasibility_checker import OVER_BUDGET, WITHIN_BUDGET
from services.trip_planner import TripPlanner, generate_itinerary
from utils.errors import DestinationError, PlanError, ValidationError


def test_create_plan_computes_total_and_feasibility(planner, trip_params):
    ev = planner.create_plan(**trip_params)
    assert ev["breakdown"].total == 23320
    assert ev["feasibility"].status == WITHIN_BUDGET and ev["feasibility"].remaining == 6680


def test_one_person_trip(planner, trip_params):
    ev = planner.create_plan(**{**trip_params, "travellers": 1})
    assert ev["breakdown"].rooms == 1 and ev["breakdown"].cost_per_person == ev["breakdown"].total


def test_maximum_travellers_supported(planner, trip_params):
    ev = planner.create_plan(**{**trip_params, "travellers": 50, "budget": 10_000_000})
    assert ev["breakdown"].rooms == 25


@pytest.mark.parametrize("override", [{"travellers": 51}, {"travellers": 0}, {"days": 31}, {"nights": 4}, {"nights": -1},
                                      {"budget": 0}, {"budget": "abc"}, {"budget": ""}, {"departure_city": ""}])
def test_invalid_inputs_are_rejected(planner, trip_params, override):
    with pytest.raises(ValidationError):
        planner.create_plan(**{**trip_params, **override})


def test_unknown_destination(planner, trip_params):
    with pytest.raises(DestinationError):
        planner.create_plan(**{**trip_params, "destination": "Atlantis"})


def test_destination_lookup_is_case_insensitive(planner, trip_params):
    assert planner.create_plan(**{**trip_params, "destination": "alpha"})["destination"].name == "Alpha"


def test_planner_requires_destinations(data_manager):
    with pytest.raises(PlanError):
        TripPlanner([], None, data_manager)


def test_changes_require_a_plan(planner):
    with pytest.raises(PlanError):
        planner.propose_change(travellers=2)
    with pytest.raises(PlanError):
        planner.confirm_plan()


@pytest.mark.parametrize("changes,expected_total", [
    ({"travellers": 2}, 14080),
    ({"days": 4, "nights": 3}, None),
    ({"budget": 20000}, 23320),
    ({"destination": "Beta"}, 12045),
    ({"nights": 0}, None),
    ({"days": 4, "nights": 3, "travellers": 2, "destination": "Beta"}, 11990),   # several parameters together
])
def test_proposed_change_recalculates_all_affected_costs(planner, trip_params, changes, expected_total):
    planner.create_plan(**trip_params)
    result = planner.propose_change(**changes)
    independent = planner.evaluate(Trip(**{**trip_params, **changes}))
    assert result["after"]["breakdown"] == independent["breakdown"]
    if expected_total:
        assert result["after"]["breakdown"].total == expected_total
    assert result["before"]["breakdown"].total == 23320


def test_budget_change_updates_feasibility(planner, trip_params):
    planner.create_plan(**trip_params)
    assert planner.propose_change(budget=20000)["after"]["feasibility"].status == OVER_BUDGET


def test_cancelled_change_keeps_previous_plan(planner, trip_params, data_manager):
    planner.create_plan(**trip_params)
    planner.confirm_plan()
    before = planner.confirmed_record
    planner.propose_change(travellers=5)
    assert planner.cancel_change() is True
    assert planner.current_trip.travellers == 3 and not planner.has_pending
    assert planner.confirmed_record == before
    assert data_manager.load_trips()[0]["trip"]["travellers"] == 3
    assert planner.cancel_change() is False


def test_unconfirmed_change_does_not_overwrite_saved_plan(planner, trip_params, data_manager):
    planner.create_plan(**trip_params)
    planner.confirm_plan()
    planner.propose_change(destination="Beta", travellers=1)       # never confirmed
    assert planner.current_trip.destination == "Alpha"
    assert data_manager.load_trips()[0]["trip"]["destination"] == "Alpha"


def test_confirmed_change_is_applied_and_saved(planner, trip_params, data_manager):
    planner.create_plan(**trip_params)
    planner.confirm_plan()
    planner.propose_change(travellers=4)
    record = planner.confirm_change()
    saved = data_manager.load_trips()
    assert len(saved) == 1                                  # same plan replaced, not duplicated
    assert saved[0]["trip"]["travellers"] == 4 and saved[0]["costs"]["total"] == record["costs"]["total"]
    assert planner.current_trip.travellers == 4


def test_repeated_budget_changes(planner, trip_params):
    planner.create_plan(**trip_params)
    for budget in (10000, 50000, 23320, 23319):
        planner.propose_change(budget=budget)
        planner.confirm_change()
    assert planner.current_trip.budget == 23319
    assert planner.evaluate(planner.current_trip)["feasibility"].status == OVER_BUDGET


def test_destination_change_after_recommendations(planner, trip_params):
    ev = planner.create_plan(**{**trip_params, "budget": 25000})
    names = [r.destination.name for r in planner.recommend(ev["trip"], "Any")]
    result = planner.propose_change(destination=names[0])
    assert result["after"]["trip"].destination == names[0]


def test_invalid_change_leaves_state_untouched(planner, trip_params):
    planner.create_plan(**trip_params)
    for bad in ({"days": 1}, {"destination": "Atlantis"}, {"travellers": -2}):    # days=1 < nights=2
        with pytest.raises((ValidationError, DestinationError)):
            planner.propose_change(**bad)
    assert not planner.has_pending and planner.current_trip.days == 3


def test_confirm_change_without_pending(planner, trip_params):
    planner.create_plan(**trip_params)
    with pytest.raises(PlanError):
        planner.confirm_change()


def test_new_plan_does_not_replace_previous_confirmed_record(planner, trip_params):
    planner.create_plan(**trip_params)
    first = planner.confirm_plan()
    planner.create_plan(**{**trip_params, "travellers": 1})
    assert planner.confirmed_record["plan_id"] == first["plan_id"]


def test_save_failure_is_reported_not_raised(destinations, trip_params, tmp_path):
    from utils.data_manager import DataManager
    blocker = tmp_path / "blocked"
    blocker.write_text("i am a file, not a folder")
    planner = TripPlanner(destinations, None, DataManager(blocker / "data", tmp_path / "config"))
    planner.create_plan(**trip_params)
    assert planner.confirm_plan()["confirmed"] is True
    assert planner.last_save_error


def test_history_is_a_bounded_deque(planner, trip_params):
    planner.create_plan(**trip_params)
    for i in range(40):
        planner.propose_change(budget=1000 + i)
    assert len(planner.history) == planner.history.maxlen == 25


# ---- itinerary ----------------------------------------------------------------
@pytest.mark.parametrize("days,nights", [(1, 0), (2, 1), (3, 2), (3, 3), (5, 1), (10, 9)])
def test_itinerary_matches_days_and_nights(planner, trip_params, days, nights):
    planner.create_plan(**{**trip_params, "days": days, "nights": nights})
    plan = planner.build_record()["itinerary"]
    assert [d["day"] for d in plan] == list(range(1, days + 1))
    stays = sum(any("accommodation" in line for line in d["details"]) for d in plan)
    assert stays == nights
    assert "Depart from Lahore" in plan[0]["details"][0]
    assert any("Return journey" in line for line in plan[-1]["details"])


def test_zero_night_itinerary_has_no_accommodation(planner, trip_params):
    planner.create_plan(**{**trip_params, "days": 1, "nights": 0})
    plan = planner.build_record()["itinerary"]
    text = " ".join(" ".join(d["details"]) for d in plan)
    assert "accommodation" not in text and plan[0]["title"].startswith("Day Trip")
