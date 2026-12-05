import json

import pytest

from models.destination import Destination
from utils.data_manager import DataManager
from utils.errors import DataFileError, DestinationError

GOOD = {"name": "Testville", "region": "Punjab", "category": "Mountains",
        "transport_cost_per_person": {"Bus": 1000}, "accommodation_cost_per_room_night": {"Standard": 2000},
        "food_cost_per_person_day": 500, "activities_cost_per_person_day": 100,
        "miscellaneous_cost_per_person_day": 50, "room_capacity": 2}


def test_missing_file_returns_default_without_warning(data_manager):
    assert data_manager.read_json(data_manager.trips_path, "fallback") == "fallback"
    assert data_manager.load_trips() == [] and data_manager.load_budgets() == [] and data_manager.warnings == []


@pytest.mark.parametrize("content", ["", "   \n"])
def test_empty_file_returns_default(data_manager, content):
    data_manager.data_dir.mkdir(parents=True)
    data_manager.budgets_path.write_text(content)
    assert data_manager.load_budgets() == []


@pytest.mark.parametrize("content", ["{not json", "[1, 2", "null}", '{"budgets": "oops"}', "[]"])
def test_corrupted_or_wrong_structure_is_handled(data_manager, content):
    data_manager.data_dir.mkdir(parents=True)
    data_manager.budgets_path.write_text(content)
    assert data_manager.load_budgets() == []
    assert data_manager.warnings


def test_corrupted_file_is_backed_up(data_manager):
    data_manager.data_dir.mkdir(parents=True)
    data_manager.trips_path.write_text("{broken")
    data_manager.load_trips()
    assert (data_manager.data_dir / "trips.json.corrupt").read_text() == "{broken"


def test_save_and_load_budgets_round_trip(data_manager, budget):
    data_manager.save_budgets([budget.to_dict()])
    assert data_manager.load_budgets() == [budget.to_dict()]


def test_save_creates_missing_directories(tmp_path):
    dm = DataManager(tmp_path / "a" / "b", tmp_path / "c")
    dm.save_budgets([])
    assert dm.budgets_path.exists()


def test_save_trip_inserts_then_replaces_same_plan_id(data_manager):
    data_manager.save_trip({"plan_id": "P1", "v": 1})
    data_manager.save_trip({"plan_id": "P2", "v": 1})
    data_manager.save_trip({"plan_id": "P1", "v": 2})
    assert {t["plan_id"]: t["v"] for t in data_manager.load_trips()} == {"P1": 2, "P2": 1}


def test_trip_without_plan_id_rejected(data_manager):
    with pytest.raises(DataFileError):
        data_manager.save_trip({"no": "id"})


def test_corrupted_saved_trips_do_not_crash_planner_flow(data_manager, planner, trip_params):
    data_manager.data_dir.mkdir(parents=True)
    data_manager.trips_path.write_text('{"trips": [1, "x", {"no_id": true}]}')
    assert data_manager.load_trips() == []
    planner.create_plan(**trip_params)
    planner.confirm_plan()                           # overwrites safely
    assert len(data_manager.load_trips()) == 1


def test_unwritable_location_raises_data_file_error(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    with pytest.raises(DataFileError):
        DataManager(blocker / "data", tmp_path).save_budgets([])


def test_unserialisable_data_raises_and_leaves_no_temp_file(data_manager):
    with pytest.raises(DataFileError):
        data_manager.write_json(data_manager.trips_path, {"bad": object()})
    assert not list(data_manager.data_dir.glob("*.tmp"))


def test_report_references_saved(data_manager):
    data_manager.add_report({"report_id": "R1"})
    data_manager.add_report({"report_id": "R2"})
    assert [r["report_id"] for r in data_manager.load_reports()] == ["R1", "R2"]


def test_developer_config_loading(data_manager):
    assert data_manager.load_developer_config() is None
    data_manager.config_dir.mkdir(parents=True)
    data_manager.developer_path.write_text(json.dumps({"developer_name": "A B"}))
    assert data_manager.load_developer_config() == {"developer_name": "A B"}


# ---- destinations --------------------------------------------------------------
def write_destinations(dm, entries, **extra):
    dm.data_dir.mkdir(parents=True, exist_ok=True)
    dm.destinations_path.write_text(json.dumps({"destinations": entries, **extra}))


def test_load_valid_destinations(data_manager):
    write_destinations(data_manager, [GOOD], settings={"emergency_percent": 15})
    destinations, settings = data_manager.load_destinations()
    assert [d.name for d in destinations] == ["Testville"] and settings["emergency_percent"] == 15


@pytest.mark.parametrize("patch", [{"food_cost_per_person_day": -1}, {"room_capacity": 0}, {"category": "Beach"},
                                   {"transport_cost_per_person": {}}, {"food_cost_per_person_day": "lots"},
                                   {"accommodation_cost_per_room_night": {"Gold": 5}}])
def test_invalid_destination_costs_are_skipped(data_manager, patch):
    write_destinations(data_manager, [{**GOOD, **patch}, {**GOOD, "name": "Okville"}])
    destinations, _ = data_manager.load_destinations()
    assert [d.name for d in destinations] == ["Okville"] and data_manager.warnings


def test_missing_destination_field_is_skipped(data_manager):
    broken = {k: v for k, v in GOOD.items() if k != "food_cost_per_person_day"}
    write_destinations(data_manager, [broken])
    assert data_manager.load_destinations()[0] == []
    with pytest.raises(DestinationError):
        Destination.from_dict(broken)


def test_duplicate_destinations_skipped(data_manager):
    write_destinations(data_manager, [GOOD, {**GOOD, "name": "TESTVILLE"}])
    assert len(data_manager.load_destinations()[0]) == 1


@pytest.mark.parametrize("content", [None, "", "{corrupt", "[]", '{"destinations": 5}'])
def test_missing_or_corrupt_destination_file(data_manager, content):
    if content is not None:
        data_manager.data_dir.mkdir(parents=True)
        data_manager.destinations_path.write_text(content)
    assert data_manager.load_destinations() == ([], {})


def test_shipped_destination_file_is_complete():
    destinations, settings = DataManager("data", "config").load_destinations()
    names = {d.name for d in destinations}
    assert {"Murree", "Nathiagali", "Swat", "Kalam", "Hunza", "Skardu", "Naran", "Lahore", "Islamabad"} <= names
    assert settings["emergency_percent"] == 10
