"""Calculates (never hard-codes) alternatives for an unaffordable trip.

Every alternative is re-priced through TripCostCalculator and is only kept
when its COMPLETE cost (including emergency allowance) fits the budget.
"""
from collections import namedtuple

from models.destination import ACCOMMODATION_TIERS, TRANSPORT_MODES
from utils.errors import DestinationError
from services.feasibility_checker import OVER_BUDGET

Alternative = namedtuple("Alternative", ["kind", "description", "trip", "breakdown", "remaining", "score"])
Recommendation = namedtuple("Recommendation", ["destination", "breakdown", "remaining"])


class TripOptimizer:
    def __init__(self, destinations, calculator, checker):
        self.destinations = {d.name.lower(): d for d in destinations}
        self.calculator = calculator
        self.checker = checker

    # ---- pricing helpers -------------------------------------------------
    def _cost(self, trip):
        """Breakdown, or None when this combination cannot be priced."""
        destination = self.destinations.get(trip.destination.lower())
        if destination is None:
            return None
        try:
            return self.calculator.calculate(destination, trip)
        except DestinationError:
            return None

    def _fits(self, trip):
        breakdown = self._cost(trip)
        return breakdown if breakdown is not None and breakdown.total <= trip.budget else None

    def _require_cost(self, trip):
        destination = self.destinations.get(trip.destination.lower())
        if destination is None:
            raise DestinationError(f"Unknown destination '{trip.destination}'.")
        return self.calculator.calculate(destination, trip)

    # ---- individual strategies ------------------------------------------
    def required_budget(self, trip):
        """Strategy 1: minimum total and the extra amount needed."""
        total = self._require_cost(trip).total
        return {"required": total, "additional": max(total - trip.budget, 0)}

    def max_travellers(self, trip):
        """Strategy 2: largest group (< current) that fits; ``None`` if not even one fits."""
        for count in range(trip.travellers - 1, 0, -1):
            candidate = trip.with_changes(travellers=count)
            breakdown = self._fits(candidate)
            if breakdown:
                return candidate, breakdown
        return None

    def reduced_duration(self, trip):
        """Strategy 3: longest shorter trip that fits, keeping the days-minus-nights gap."""
        gap = trip.days - trip.nights
        for days in range(trip.days - 1, 0, -1):
            candidate = trip.with_changes(days=days, nights=max(0, days - gap))
            breakdown = self._fits(candidate)
            if breakdown:
                return candidate, breakdown
        return None

    def minimum_duration_trip(self, trip):
        """Cheapest practical trip: 1 day (same days-nights gap) - used for messages."""
        gap = trip.days - trip.nights
        candidate = trip.with_changes(days=1, nights=max(0, 1 - gap))
        return candidate, self._cost(candidate)

    def alternative_destinations(self, trip):
        """Strategy 4: every other destination that fits with all other settings unchanged."""
        found = []
        for destination in self.destinations.values():
            if destination.name.lower() == trip.destination.lower():
                continue
            candidate = trip.with_changes(destination=destination.name)
            breakdown = self._fits(candidate)
            if breakdown:
                found.append((candidate, breakdown))
        return found

    def adjusted_preferences(self, trip):
        """Strategy 5: other transport/accommodation combinations at the same destination."""
        original = self._require_cost(trip)
        found, seen = [], {(original.transport_mode, original.accommodation_tier)}
        for mode in TRANSPORT_MODES:
            for tier in ACCOMMODATION_TIERS:
                candidate = trip.with_changes(transport_preference=mode, accommodation_preference=tier)
                breakdown = self._fits(candidate)
                key = (breakdown.transport_mode, breakdown.accommodation_tier) if breakdown else None
                if breakdown and key not in seen:
                    seen.add(key)
                    found.append((candidate, breakdown))
        return found

    def cheapest_destination(self, trip, destination_type="Any"):
        """Cheapest priced destination of the type, ignoring the budget."""
        priced = []
        for destination in self.destinations.values():
            if destination_type not in ("Any", destination.category):
                continue
            breakdown = self._cost(trip.with_changes(destination=destination.name))
            if breakdown:
                priced.append((breakdown.total, destination, breakdown))
        return min(priced, key=lambda item: item[0])[1:] if priced else None

    def recommend_destinations(self, trip, destination_type="Any"):
        """Affordable destinations of the requested type, cheapest first."""
        found = []
        for destination in self.destinations.values():
            if destination_type not in ("Any", destination.category):
                continue
            breakdown = self._fits(trip.with_changes(destination=destination.name))
            if breakdown:
                found.append(Recommendation(destination, breakdown, trip.budget - breakdown.total))
        return sorted(found, key=lambda r: (r.breakdown.total, r.destination.name))

    # ---- comparison & ranking ---------------------------------------------
    def score(self, original, original_breakdown, candidate, breakdown):
        """0-100 score: destination 30, travellers 25, days 25, preferences 10, remaining budget 10."""
        old_dest = self.destinations[original.destination.lower()]
        new_dest = self.destinations[candidate.destination.lower()]
        if new_dest.name == old_dest.name:
            destination_pref = 1.0
        elif new_dest.category == old_dest.category:
            destination_pref = 0.6
        else:
            destination_pref = 0.3
        same_prefs = ((breakdown.transport_mode, breakdown.accommodation_tier) ==
                      (original_breakdown.transport_mode, original_breakdown.accommodation_tier))
        remaining_ratio = (candidate.budget - breakdown.total) / candidate.budget
        value = (30 * destination_pref + 25 * candidate.travellers / original.travellers
                 + 25 * candidate.days / original.days + 10 * (1.0 if same_prefs else 0.5)
                 + 10 * remaining_ratio)
        return round(value, 2)

    def _combined_search(self, trip):
        """Last resort: vary destination, duration and travellers together."""
        gap = trip.days - trip.nights
        found = []
        for destination in self.destinations.values():
            for days in range(trip.days, 0, -1):
                hit = None
                for count in range(trip.travellers, 0, -1):
                    candidate = trip.with_changes(destination=destination.name, days=days,
                                                  nights=max(0, days - gap), travellers=count)
                    breakdown = self._fits(candidate)
                    if breakdown:
                        hit = (candidate, breakdown)
                        break
                if hit:
                    found.append(hit)
                    break
        return found

    def find_alternatives(self, trip, limit=5):
        """Ranked list of fully re-priced alternatives that fit the budget."""
        original = self._require_cost(trip)
        raw = []
        travellers = self.max_travellers(trip)
        if travellers:
            raw.append(("Reduce travellers", f"Travel with {travellers[0].travellers} instead of {trip.travellers} people", *travellers))
        duration = self.reduced_duration(trip)
        if duration:
            c = duration[0]
            raw.append(("Reduce duration", f"Shorten to {c.days} day(s) / {c.nights} night(s)", *duration))
        for c, b in self.alternative_destinations(trip):
            raw.append(("Change destination", f"Go to {c.destination} instead of {trip.destination}", c, b))
        for c, b in self.adjusted_preferences(trip):
            raw.append(("Adjust preferences", f"Use {b.transport_mode} transport and {b.accommodation_tier} accommodation", c, b))
        if not raw:
            for c, b in self._combined_search(trip):
                raw.append(("Combined changes", f"{c.destination}: {c.travellers} traveller(s), {c.days} day(s)/{c.nights} night(s)", c, b))
        alternatives = [Alternative(kind, text, c, b, c.budget - b.total, self.score(trip, original, c, b))
                        for kind, text, c, b in raw]
        alternatives.sort(key=lambda a: (-a.score, a.breakdown.total, a.description))
        return alternatives[:limit]

    def analyse(self, trip, limit=5):
        """Full explanation for a trip; alternatives are only computed when over budget."""
        original = self._require_cost(trip)
        feasibility = self.checker.check(original.total, trip.budget)
        report = {"feasibility": feasibility, "breakdown": original, "required_budget": original.total,
                  "additional_budget": feasibility.shortage, "max_travellers": None,
                  "reduced_duration": None, "alternatives": [], "messages": []}
        if feasibility.status != OVER_BUDGET:
            return report
        messages = report["messages"]
        messages.append(f"The trip is short by PKR {feasibility.shortage:,}.")
        if original.subtotal <= trip.budget < original.total:
            messages.append(f"The {original.emergency_percent}% emergency allowance (PKR {original.emergency_allowance:,}) "
                            "is what makes this otherwise affordable trip exceed the budget.")
        travellers = self.max_travellers(trip)
        if travellers:
            report["max_travellers"] = {"travellers": travellers[0].travellers, "total": travellers[1].total}
        else:
            single = self._require_cost(trip.with_changes(travellers=1)).total
            messages.append(f"The budget cannot cover even one traveller (needs at least PKR {single:,}).")
        duration = self.reduced_duration(trip)
        if duration:
            report["reduced_duration"] = {"days": duration[0].days, "nights": duration[0].nights, "total": duration[1].total}
        else:
            minimum, breakdown = self.minimum_duration_trip(trip)
            if breakdown:
                messages.append(f"Even the shortest practical trip ({minimum.days} day, {minimum.nights} night) "
                                f"costs PKR {breakdown.total:,}, which is above the budget.")
        if not self.alternative_destinations(trip):
            cheapest = self.cheapest_destination(trip)
            if cheapest:
                messages.append(f"No other destination is affordable with these settings; the cheapest "
                                f"({cheapest[0].name}) would cost PKR {cheapest[1].total:,}.")
        report["alternatives"] = self.find_alternatives(trip, limit)
        if not report["alternatives"]:
            messages.append("No alternative plan fits this budget. Increase the budget or relax several constraints.")
        return report
