import pytest

from models.trip import Trip
from services.trip_calculator import TripCostCalculator, merge_settings
from utils.calculations import ceil_div, percent_of, rooms_required
from utils.errors import DestinationError, ValidationError


@pytest.fixture
def calc():
    return TripCostCalculator()


def test_full_breakdown_matches_hand_calculation(calc, destinations, trip):
    # Alpha: car 2000x3=6000; rooms=ceil(3/2)=2; stay 2000x2x2=8000; food 500x3x3=4500;
    # activities 200x3x3=1800; misc 100x3x3=900; subtotal 21200; emergency 10% = 2120.
    b = calc.calculate(destinations[0], trip)
    assert (b.transportation, b.rooms, b.accommodation, b.food, b.activities, b.miscellaneous) == (6000, 2, 8000, 4500, 1800, 900)
    assert (b.subtotal, b.emergency_allowance, b.total) == (21200, 2120, 23320)
    assert b.cost_per_person == pytest.approx(7773.33)


def test_zero_night_trip_has_zero_accommodation(calc, destinations, trip):
    b = calc.calculate(destinations[0], trip.with_changes(travellers=2, days=1, nights=0))
    assert b.accommodation == 0
    assert b.total == 6160      # 4000+0+1000+400+200 = 5600, +560 emergency


@pytest.mark.parametrize("travellers,rooms", [(1, 1), (2, 1), (3, 2), (4, 2), (5, 3), (50, 25)])
def test_rooms_are_ceiling_of_travellers_over_capacity(calc, destinations, trip, travellers, rooms):
    assert calc.calculate(destinations[0], trip.with_changes(travellers=travellers)).rooms == rooms


def test_room_capacity_three_uses_fewer_rooms(calc, destinations, trip):
    beta = calc.calculate(destinations[1], trip.with_changes(destination="Beta"))
    assert beta.rooms == 1 and beta.total == 12045    # subtotal 10950 + ceil(1095)


def test_category_changes_costs(calc, destinations, trip):
    budget = calc.calculate(destinations[0], trip.with_changes(travel_category="Budget"))
    premium = calc.calculate(destinations[0], trip.with_changes(travel_category="Premium"))
    assert budget.transport_mode == "Bus" and budget.accommodation_tier == "Budget"
    assert budget.total < calc.calculate(destinations[0], trip).total < premium.total


def test_explicit_preferences_override_category(calc, destinations, trip):
    b = calc.calculate(destinations[0], trip.with_changes(transport_preference="Bus", accommodation_preference="Premium"))
    assert (b.transport_mode, b.accommodation_tier, b.transportation) == ("Bus", "Premium", 3000)


def test_unavailable_transport_is_rejected(calc, destinations, trip):
    with pytest.raises(DestinationError):
        calc.calculate(destinations[0], trip.with_changes(transport_preference="Flight"))


def test_flight_available_where_offered(calc, destinations, trip):
    b = calc.calculate(destinations[2], trip.with_changes(destination="Gamma", transport_preference="Flight"))
    assert b.transportation == 27000


def test_departure_city_factor_and_same_city_discount(calc, destinations, trip):
    islamabad = calc.calculate(destinations[0], trip.with_changes(departure_city="Islamabad"))
    assert islamabad.transport_per_person == 1400                         # 2000 x 70%
    same_city = calc.calculate(destinations[0], trip.with_changes(departure_city="Alpha"))
    assert same_city.transport_per_person == 200                          # 10%
    unknown = calc.calculate(destinations[0], trip.with_changes(departure_city="Gwadar"))
    assert unknown.transport_per_person == 2000                           # default 100%


@pytest.mark.parametrize("subtotal,pct,expected", [(1000, 10, 100), (1001, 10, 101), (0, 10, 0), (999, 0, 0), (123450, 10, 12345)])
def test_emergency_allowance_rounds_up(subtotal, pct, expected):
    assert percent_of(subtotal, pct) == expected


def test_custom_emergency_percent(destinations, trip):
    b = TripCostCalculator({"emergency_percent": 20}).calculate(destinations[0], trip)
    assert b.emergency_allowance == 4240 and b.total == 25440


@pytest.mark.parametrize("bad", [{"emergency_percent": -1}, {"emergency_percent": 101}, {"emergency_percent": "ten"}])
def test_invalid_settings_rejected(bad):
    with pytest.raises(ValidationError):
        merge_settings(bad)


def test_ceil_div_and_rooms_helpers():
    assert ceil_div(7, 2) == 4 and rooms_required(7, 3) == 3
    with pytest.raises(ValueError):
        ceil_div(1, 0)


def test_trip_with_changes_does_not_mutate_original(trip):
    changed = trip.with_changes(travellers=5)
    assert trip.travellers == 3 and changed.travellers == 5


@pytest.mark.parametrize("changes", [{"travellers": 0}, {"travellers": 51}, {"days": 0}, {"nights": 9}, {"budget": -1},
                                     {"travel_category": "Luxury"}, {"unknown_field": 1}])
def test_trip_rejects_invalid_changes(trip, changes):
    with pytest.raises(ValidationError):
        trip.with_changes(**changes)
