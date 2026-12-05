"""Destination model: validated, read-only cost data for one place."""
from utils.errors import DestinationError, ValidationError
from utils.validators import (ACCOMMODATION_PREFERENCES, DESTINATION_TYPES, TRAVEL_CATEGORIES,
                              parse_number, validate_name)

TRANSPORT_MODES = ("Bus", "Private Car", "Flight")
ACCOMMODATION_TIERS = ("Budget", "Standard", "Premium")
COST_DISCLAIMER = ("All costs are rough ESTIMATES for planning only. They are not guaranteed "
                   "market prices and real prices vary by season, availability and provider.")

_REQUIRED_KEYS = ("name", "region", "category", "transport_cost_per_person",
                  "accommodation_cost_per_room_night", "food_cost_per_person_day",
                  "activities_cost_per_person_day", "miscellaneous_cost_per_person_day", "room_capacity")


def _cost(value, field):
    try:
        number = parse_number(value, field)
    except ValidationError as exc:
        raise DestinationError(str(exc)) from exc
    if number < 0 or int(number) != number:
        raise DestinationError(f"{field} must be a non-negative whole number of PKR.")
    return int(number)


def _cost_table(table, allowed, field):
    if not isinstance(table, dict) or not table:
        raise DestinationError(f"{field} must be a non-empty mapping.")
    cleaned = {}
    for key, value in table.items():
        if key not in allowed:
            raise DestinationError(f"{field} has unknown option '{key}'. Allowed: {', '.join(allowed)}.")
        cleaned[key] = _cost(value, f"{field} ({key})")
    return cleaned


class Destination:
    """One destination with its estimated costs (encapsulated, read-only)."""

    def __init__(self, name, region, category, transport_costs, accommodation_costs,
                 food_cost_per_person_day, activities_cost_per_person_day,
                 miscellaneous_cost_per_person_day, room_capacity,
                 travel_categories=None, highlights=None):
        try:
            self._name = validate_name(name, "Destination name")
            self._region = validate_name(region, "Region")
        except ValidationError as exc:
            raise DestinationError(str(exc)) from exc
        if category not in DESTINATION_TYPES or category == "Any":
            raise DestinationError(f"Invalid destination category '{category}'.")
        self._category = category
        self._transport = _cost_table(transport_costs, TRANSPORT_MODES, "Transport cost")
        self._accommodation = _cost_table(accommodation_costs, ACCOMMODATION_TIERS, "Accommodation cost")
        self._food = _cost(food_cost_per_person_day, "Food cost")
        self._activities = _cost(activities_cost_per_person_day, "Activities cost")
        self._misc = _cost(miscellaneous_cost_per_person_day, "Miscellaneous cost")
        capacity = _cost(room_capacity, "Room capacity")
        if capacity < 1:
            raise DestinationError("Room capacity must be at least 1.")
        self._capacity = capacity
        categories = list(travel_categories) if travel_categories else list(TRAVEL_CATEGORIES)
        if not set(categories) <= set(TRAVEL_CATEGORIES):
            raise DestinationError(f"Invalid travel categories {categories}.")
        self._travel_categories = tuple(categories)
        self._highlights = tuple(str(h) for h in (highlights or [])) or ("Local sightseeing",)

    # read-only properties --------------------------------------------------
    name = property(lambda self: self._name)
    region = property(lambda self: self._region)
    category = property(lambda self: self._category)
    transport_costs = property(lambda self: dict(self._transport))
    accommodation_costs = property(lambda self: dict(self._accommodation))
    food_cost_per_person_day = property(lambda self: self._food)
    activities_cost_per_person_day = property(lambda self: self._activities)
    miscellaneous_cost_per_person_day = property(lambda self: self._misc)
    room_capacity = property(lambda self: self._capacity)
    travel_categories = property(lambda self: self._travel_categories)
    highlights = property(lambda self: self._highlights)

    def supports_category(self, travel_category):
        return travel_category in self._travel_categories

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise DestinationError("Destination entry must be an object.")
        missing = [k for k in _REQUIRED_KEYS if k not in data]
        if missing:
            raise DestinationError(f"Missing destination fields: {', '.join(missing)}.")
        return cls(data["name"], data["region"], data["category"], data["transport_cost_per_person"],
                   data["accommodation_cost_per_room_night"], data["food_cost_per_person_day"],
                   data["activities_cost_per_person_day"], data["miscellaneous_cost_per_person_day"],
                   data["room_capacity"], data.get("travel_categories"), data.get("highlights"))

    def to_dict(self):
        return {"name": self._name, "region": self._region, "category": self._category,
                "transport_cost_per_person": dict(self._transport),
                "accommodation_cost_per_room_night": dict(self._accommodation),
                "food_cost_per_person_day": self._food,
                "activities_cost_per_person_day": self._activities,
                "miscellaneous_cost_per_person_day": self._misc, "room_capacity": self._capacity,
                "travel_categories": list(self._travel_categories), "highlights": list(self._highlights)}

    def __repr__(self):
        return f"Destination({self._name!r}, {self._category!r})"
