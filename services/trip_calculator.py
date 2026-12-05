"""Trip cost calculation.

Assumptions (documented in README):
* All costs are whole-PKR ESTIMATES; every rounding step rounds UP (ceiling).
* Transport = per-person round-trip cost (from the destination file, quoted for a
  Lahore departure) x departure-city factor x travellers.
* Rooms = ceiling(travellers / room capacity); accommodation = room cost x rooms x nights.
* Food, activities and miscellaneous are per person per DAY (scaled by travel category).
* Emergency allowance = a percentage (default 10%) of the subtotal, rounded up.
"""
from collections import namedtuple

from models.destination import ACCOMMODATION_TIERS, TRANSPORT_MODES
from utils.calculations import ceil_div, percent_of, rooms_required
from utils.errors import DestinationError, ValidationError

DEFAULT_SETTINGS = {
    "emergency_percent": 10,
    "category_percent": {
        "food": {"Budget": 80, "Standard": 100, "Premium": 150},
        "activities": {"Budget": 80, "Standard": 100, "Premium": 160},
        "miscellaneous": {"Budget": 80, "Standard": 100, "Premium": 160},
    },
    "default_transport": {"Budget": "Bus", "Standard": "Private Car", "Premium": "Private Car"},
    "same_city_percent": 10,
    "departure_city_percent": {"Lahore": 100, "Islamabad": 70, "Rawalpindi": 70, "Peshawar": 80,
                               "Faisalabad": 110, "Sahiwal": 110, "Multan": 140, "Karachi": 180,
                               "Quetta": 180},
}

CostBreakdown = namedtuple("CostBreakdown", [
    "transport_mode", "accommodation_tier", "transport_per_person", "room_cost_per_night", "rooms",
    "food_per_person_day", "transportation", "accommodation", "food", "activities", "miscellaneous",
    "subtotal", "emergency_percent", "emergency_allowance", "total", "cost_per_person"])


def merge_settings(user_settings=None):
    """Overlay user settings on the defaults, validating the important values."""
    merged = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULT_SETTINGS.items()}
    merged["category_percent"] = {k: dict(v) for k, v in DEFAULT_SETTINGS["category_percent"].items()}
    if not user_settings:
        return merged
    if not isinstance(user_settings, dict):
        raise ValidationError("Settings must be an object.")
    for key, value in user_settings.items():
        if key == "category_percent" and isinstance(value, dict):
            for part, table in value.items():
                if part in merged["category_percent"] and isinstance(table, dict):
                    merged["category_percent"][part].update(table)
        elif key in ("default_transport", "departure_city_percent") and isinstance(value, dict):
            merged[key].update(value)
        elif key in ("emergency_percent", "same_city_percent"):
            merged[key] = value
    for key in ("emergency_percent", "same_city_percent"):
        value = merged[key]
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100:
            raise ValidationError(f"Setting '{key}' must be a whole number from 0 to 100.")
    for part in merged["category_percent"].values():
        for percent in part.values():
            if isinstance(percent, bool) or not isinstance(percent, int) or percent <= 0:
                raise ValidationError("Category percentages must be positive whole numbers.")
    for percent in merged["departure_city_percent"].values():
        if isinstance(percent, bool) or not isinstance(percent, int) or percent <= 0:
            raise ValidationError("Departure city percentages must be positive whole numbers.")
    return merged


class TripCostCalculator:
    """Turns a Trip + Destination into a full CostBreakdown."""

    def __init__(self, settings=None):
        self.settings = merge_settings(settings)

    @property
    def emergency_percent(self):
        return self.settings["emergency_percent"]

    def _city_percent(self, trip, destination):
        if trip.departure_city.lower() == destination.name.lower():
            return self.settings["same_city_percent"]
        table = {k.lower(): v for k, v in self.settings["departure_city_percent"].items()}
        return table.get(trip.departure_city.lower(), 100)

    def resolve_transport(self, destination, trip):
        """Return ``(mode, cost_per_person)`` honouring the preference when possible."""
        options = destination.transport_costs
        if trip.transport_preference == "Auto":
            mode = self.settings["default_transport"].get(trip.travel_category)
            if mode not in options:
                mode = min(options, key=options.get)
        else:
            mode = trip.transport_preference
            if mode not in options:
                raise DestinationError(f"{mode} is not available for {destination.name}. "
                                       f"Options: {', '.join(m for m in TRANSPORT_MODES if m in options)}.")
        return mode, ceil_div(options[mode] * self._city_percent(trip, destination), 100)

    def resolve_accommodation(self, destination, trip):
        tier = trip.travel_category if trip.accommodation_preference == "Auto" else trip.accommodation_preference
        options = destination.accommodation_costs
        if tier not in options:
            raise DestinationError(f"{tier} accommodation is not available in {destination.name}. "
                                   f"Options: {', '.join(t for t in ACCOMMODATION_TIERS if t in options)}.")
        return tier, options[tier]

    def _scaled(self, base, part, category):
        return ceil_div(base * self.settings["category_percent"][part][category], 100)

    def calculate(self, destination, trip):
        if not destination.supports_category(trip.travel_category):
            raise DestinationError(f"{destination.name} does not offer the {trip.travel_category} travel category.")
        mode, transport_pp = self.resolve_transport(destination, trip)
        tier, room_cost = self.resolve_accommodation(destination, trip)
        rooms = rooms_required(trip.travellers, destination.room_capacity)
        food_pp = self._scaled(destination.food_cost_per_person_day, "food", trip.travel_category)
        activities_pp = self._scaled(destination.activities_cost_per_person_day, "activities", trip.travel_category)
        misc_pp = self._scaled(destination.miscellaneous_cost_per_person_day, "miscellaneous", trip.travel_category)

        transportation = transport_pp * trip.travellers
        accommodation = room_cost * rooms * trip.nights          # zero nights -> zero
        food = food_pp * trip.travellers * trip.days
        activities = activities_pp * trip.travellers * trip.days
        miscellaneous = misc_pp * trip.travellers * trip.days
        subtotal = transportation + accommodation + food + activities + miscellaneous
        emergency = percent_of(subtotal, self.emergency_percent)
        total = subtotal + emergency
        return CostBreakdown(mode, tier, transport_pp, room_cost, rooms, food_pp, transportation,
                             accommodation, food, activities, miscellaneous, subtotal,
                             self.emergency_percent, emergency, total, round(total / trip.travellers, 2))
