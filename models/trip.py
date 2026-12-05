"""Trip model: the validated *inputs* of a trip plan (costs live in the calculator)."""
from utils.errors import ValidationError
from utils.validators import (ACCOMMODATION_PREFERENCES, DESTINATION_TYPES, TRANSPORT_PREFERENCES,
                              TRAVEL_CATEGORIES, validate_budget, validate_choice, validate_days,
                              validate_name, validate_nights, validate_travellers)

_FIELDS = ("destination", "departure_city", "travellers", "days", "nights", "budget",
           "travel_category", "transport_preference", "accommodation_preference", "destination_type")


class Trip:
    """Validated trip request. Use ``with_changes`` to derive a modified copy."""

    def __init__(self, destination, departure_city, travellers, days, nights, budget,
                 travel_category="Standard", transport_preference="Auto",
                 accommodation_preference="Auto", destination_type="Any"):
        self.destination = validate_name(destination, "Destination")
        self.departure_city = validate_name(departure_city, "Departure city")
        self.travellers = validate_travellers(travellers)
        self.days = validate_days(days)
        self.nights = validate_nights(nights, self.days)
        self.budget = validate_budget(budget)
        self.travel_category = validate_choice(travel_category, TRAVEL_CATEGORIES, "Travel category")
        self.transport_preference = validate_choice(transport_preference, TRANSPORT_PREFERENCES, "Transport preference")
        self.accommodation_preference = validate_choice(accommodation_preference, ACCOMMODATION_PREFERENCES,
                                                        "Accommodation preference")
        self.destination_type = validate_choice(destination_type, DESTINATION_TYPES, "Destination type")

    def to_dict(self):
        return {name: getattr(self, name) for name in _FIELDS}

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValidationError("Trip data must be an object.")
        missing = [f for f in ("destination", "departure_city", "travellers", "days", "nights", "budget") if f not in data]
        if missing:
            raise ValidationError(f"Trip data is missing: {', '.join(missing)}.")
        return cls(**{k: v for k, v in data.items() if k in _FIELDS})

    def with_changes(self, **changes):
        """Return a NEW validated Trip; ``self`` is never modified."""
        unknown = set(changes) - set(_FIELDS)
        if unknown:
            raise ValidationError(f"Unknown trip field(s): {', '.join(sorted(unknown))}.")
        values = self.to_dict()
        values.update(changes)
        return Trip(**values)

    def __eq__(self, other):
        return isinstance(other, Trip) and self.to_dict() == other.to_dict()

    def __repr__(self):
        return (f"Trip({self.destination!r}, from={self.departure_city!r}, travellers={self.travellers}, "
                f"days={self.days}, nights={self.nights}, budget={self.budget})")
