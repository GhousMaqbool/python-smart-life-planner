"""TripPlanner: owns the current plan, pending changes and the confirmed plan.

Workflow
--------
create_plan()   -> current plan (not yet confirmed)
confirm_plan()  -> builds + saves the confirmed record
propose_change()-> builds a PENDING plan; nothing is overwritten
confirm_change()-> pending becomes current AND is saved as the confirmed record
cancel_change() -> pending is dropped; current and confirmed plans stay untouched
"""
import uuid
from collections import deque
from datetime import datetime

from models.destination import COST_DISCLAIMER
from models.trip import Trip
from services.feasibility_checker import TripFeasibilityChecker
from services.trip_calculator import TripCostCalculator
from services.trip_optimizer import TripOptimizer
from utils.errors import DataFileError, DestinationError, PlanError


def generate_itinerary(trip, destination, breakdown):
    """Day-wise itinerary adapted to the real number of days and nights."""
    mode, tier, rooms = breakdown.transport_mode, breakdown.accommodation_tier, breakdown.rooms
    sights = list(destination.highlights)
    plan = []
    for day in range(1, trip.days + 1):
        items = []
        first, last = day == 1, day == trip.days
        if first:
            items.append(f"Depart from {trip.departure_city} by {mode} and travel to {destination.name}.")
        if trip.days == 1:
            title = f"Day Trip to {destination.name}"
            items.append(f"Sightseeing: {', '.join(sights[:3])}.")
            items.append("Lunch and local activities.")
        elif first:
            title = "Departure & Arrival"
            items.append(f"Arrive in {destination.name}; first sightseeing stop: {sights[0]}.")
        elif last:
            title = "Final Sightseeing & Return"
            items.append(f"Morning at {sights[(day - 1) % len(sights)]}; shopping for souvenirs.")
        else:
            title = "Sightseeing & Activities"
            pick = [sights[(2 * (day - 2) + i) % len(sights)] for i in range(2)]
            items.append(f"Sightseeing: {' and '.join(dict.fromkeys(pick))}.")
            items.append("Local food, photography and optional activities.")
        if day <= trip.nights:
            verb = "Check in and stay" if first or day == 1 else "Overnight stay"
            items.append(f"{verb}: {rooms} room(s), {tier} accommodation.")
        elif not last and trip.nights < trip.days - 1:
            items.append("No overnight stay on this day (local excursion).")
        if last:
            if trip.nights >= trip.days:
                items.append(f"Return journey to {trip.departure_city} by {mode} next morning after the final night.")
            else:
                items.append(f"Return journey to {trip.departure_city} by {mode}.")
        plan.append({"day": day, "title": title, "details": items})
    return plan


class TripPlanner:
    def __init__(self, destinations, settings=None, data_manager=None):
        destinations = list(destinations or [])
        if not destinations:
            raise PlanError("No valid destination data is available.")
        self._destinations = {d.name.lower(): d for d in destinations}
        self.calculator = TripCostCalculator(settings)
        self.checker = TripFeasibilityChecker()
        self.optimizer = TripOptimizer(destinations, self.calculator, self.checker)
        self.data_manager = data_manager
        self.history = deque(maxlen=25)          # recent activity
        self.last_save_error = None
        self._current = None
        self._pending = None
        self._confirmed_record = None
        self._plan_id = None

    # ---- lookup ----------------------------------------------------------
    def destination_names(self):
        return sorted(d.name for d in self._destinations.values())

    def get_destination(self, name):
        found = self._destinations.get(str(name).strip().lower())
        if found is None:
            raise DestinationError(f"Unknown destination '{name}'. Available: {', '.join(self.destination_names())}.")
        return found

    # ---- evaluation ------------------------------------------------------
    def evaluate(self, trip):
        destination = self.get_destination(trip.destination)
        breakdown = self.calculator.calculate(destination, trip)
        return {"trip": trip, "destination": destination, "breakdown": breakdown,
                "feasibility": self.checker.check(breakdown.total, trip.budget)}

    def recommend(self, trip, destination_type=None):
        return self.optimizer.recommend_destinations(trip, destination_type or trip.destination_type)

    def analyse(self, trip=None):
        return self.optimizer.analyse(trip or self._require_current())

    # ---- state -----------------------------------------------------------
    @property
    def current_trip(self):
        return self._current

    @property
    def pending_trip(self):
        return self._pending

    @property
    def has_pending(self):
        return self._pending is not None

    @property
    def confirmed_record(self):
        return dict(self._confirmed_record) if self._confirmed_record else None

    def _require_current(self):
        if self._current is None:
            raise PlanError("There is no trip plan yet. Create one first.")
        return self._current

    def _log(self, text):
        self.history.append(f"{datetime.now():%H:%M:%S} {text}")

    # ---- create / change / confirm ----------------------------------------
    def create_plan(self, **params):
        trip = Trip(**params)
        evaluation = self.evaluate(trip)             # raises on unknown/invalid destination data
        self._current, self._pending = trip, None
        self._plan_id = uuid.uuid4().hex[:8].upper()
        self._log(f"Created plan for {trip.destination} ({evaluation['feasibility'].status})")
        return evaluation

    def propose_change(self, **changes):
        current = self._require_current()
        if not changes:
            raise PlanError("No changes were supplied.")
        candidate = current.with_changes(**changes)
        after = self.evaluate(candidate)             # validates before anything is stored
        before = self.evaluate(current)
        self._pending = candidate
        self._log(f"Proposed change: {', '.join(changes)}")
        return {"before": before, "after": after, "changes": dict(changes)}

    def confirm_change(self):
        if self._pending is None:
            raise PlanError("There is no pending change to confirm.")
        self._current, self._pending = self._pending, None
        self._log("Confirmed pending change")
        return self.confirm_plan()

    def cancel_change(self):
        had_pending = self._pending is not None
        self._pending = None
        if had_pending:
            self._log("Cancelled pending change")
        return had_pending

    def build_record(self, trip=None, confirmed=False):
        trip = trip or self._require_current()
        evaluation = self.evaluate(trip)
        feas = evaluation["feasibility"]
        return {"plan_id": self._plan_id or "UNSAVED", "confirmed": confirmed,
                "confirmed_at": datetime.now().isoformat(timespec="seconds") if confirmed else None,
                "trip": trip.to_dict(), "region": evaluation["destination"].region,
                "costs": evaluation["breakdown"]._asdict(),
                "feasibility": {"status": feas.status, "remaining": feas.remaining, "shortage": feas.shortage},
                "itinerary": generate_itinerary(trip, evaluation["destination"], evaluation["breakdown"]),
                "disclaimer": COST_DISCLAIMER}

    def confirm_plan(self):
        """Finalise the current plan, store it and return the confirmed record."""
        trip = self._require_current()
        record = self.build_record(trip, confirmed=True)
        self._confirmed_record = record
        self.last_save_error = None
        if self.data_manager is not None:
            try:
                self.data_manager.save_trip(record)
            except DataFileError as exc:
                self.last_save_error = str(exc)
        self._log(f"Confirmed plan {record['plan_id']}")
        return record
