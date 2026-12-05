"""Shared fixtures. Fixture destinations use simple round numbers so expected
costs can be verified by hand (see comments in the tests)."""
import pytest

from models.budget import Budget
from models.destination import Destination
from models.trip import Trip
from services.trip_planner import TripPlanner
from utils.data_manager import DataManager

DEVELOPER = {"developer_name": "Test Developer", "github_username": "test-dev-42", "email": "test.dev@example.com"}


def make_destination(name, category, transport, accommodation, food, activities, misc, capacity):
    return Destination(name, "Test Region", category, transport,
                       dict(zip(("Budget", "Standard", "Premium"), accommodation)),
                       food, activities, misc, capacity, highlights=["Sight One", "Sight Two", "Sight Three"])


@pytest.fixture
def destinations():
    return [
        make_destination("Alpha", "Mountains", {"Bus": 1000, "Private Car": 2000}, (1000, 2000, 4000), 500, 200, 100, 2),
        make_destination("Beta", "Lakes & Nature", {"Bus": 500, "Private Car": 1000}, (800, 1500, 3000), 400, 100, 50, 3),
        make_destination("Gamma", "Historical Places", {"Bus": 3000, "Private Car": 5000, "Flight": 9000},
                         (3000, 6000, 12000), 1000, 500, 200, 2),
    ]


@pytest.fixture
def data_manager(tmp_path):
    return DataManager(tmp_path / "data", tmp_path / "config")


@pytest.fixture
def planner(destinations, data_manager):
    return TripPlanner(destinations, None, data_manager)


@pytest.fixture
def trip_params():
    """Alpha, 3 travellers, 3 days / 2 nights, Standard: total PKR 23,320 (verified by hand)."""
    return dict(destination="Alpha", departure_city="Lahore", travellers=3, days=3, nights=2, budget=30000)


@pytest.fixture
def trip(trip_params):
    return Trip(**trip_params)


@pytest.fixture
def budget():
    """Home & Kitchen, PKR 100,000; planned 80,000 (35k+10k+35k); actual 47,000 (Electricity overspent by 2,000)."""
    b = Budget("2025-03", "Home & Kitchen", 100000)
    b.set_planned("Grocery", 35000)
    b.set_planned("Electricity", 10000)
    b.set_planned("Rent", 35000)
    b.add_expense("Grocery", 20000, "Monthly groceries", "2025-03-02")
    b.add_expense("Grocery", 15000, "Extra groceries", "2025-03-15")
    b.add_expense("Electricity", 12000, "Bill", "2025-03-10")
    return b


@pytest.fixture
def developer():
    return dict(DEVELOPER)
