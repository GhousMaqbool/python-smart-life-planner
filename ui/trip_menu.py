"""Console menu for the Pakistan Trip Planner module."""
from models.destination import COST_DISCLAIMER
from services.feasibility_checker import OVER_BUDGET
from services.report_generator import ReportGenerator
from utils.calculations import format_pkr
from utils.errors import PDFGenerationError, SmartPlannerError
from utils.validators import (ACCOMMODATION_PREFERENCES, DESTINATION_TYPES, TRANSPORT_PREFERENCES,
                              TRAVEL_CATEGORIES, validate_budget, validate_choice, validate_days,
                              validate_name, validate_nights, validate_travellers)

CHANGEABLE = [("1", "Budget", "budget"), ("2", "Travellers", "travellers"), ("3", "Destination", "destination"),
              ("4", "Days", "days"), ("5", "Nights", "nights"), ("6", "Accommodation preference", "accommodation_preference"),
              ("7", "Transportation preference", "transport_preference"), ("8", "Travel category", "travel_category")]


class TripMenu:
    def __init__(self, prompter, planner, pdf_generator):
        self.ui, self.planner, self.pdf = prompter, planner, pdf_generator
        self.reporter = ReportGenerator()

    def run(self):
        options = [("1", "Create a new trip plan"), ("2", "View current plan & costs"), ("3", "Modify the plan"),
                   ("4", "Explain shortage & show alternatives"), ("5", "View day-wise itinerary"),
                   ("6", "Confirm plan & generate PDF"), ("7", "Back to main menu")]
        actions = {"1": self.create, "2": self.view, "3": self.modify, "4": self.alternatives,
                   "5": self.itinerary, "6": self.confirm_and_pdf}
        while True:
            choice = self.ui.menu("Pakistan Trip Planner", options)
            if choice == "7":
                if self.planner.has_pending and not self.ui.confirm("You have an unconfirmed change. Leave and discard it?"):
                    continue
                self.planner.cancel_change()
                return
            try:
                actions[choice]()
            except SmartPlannerError as exc:
                self.ui.say(f"  ! {exc}")

    # ---- actions ---------------------------------------------------------------
    def _show(self, trip):
        self.ui.say("\n" + self.reporter.trip_text(self.planner.build_record(trip)))
        self.ui.say(f"\nNote: {COST_DISCLAIMER}")

    def create(self):
        ui = self.ui
        ui.say("\n-- New trip plan -- (" + COST_DISCLAIMER + ")")
        params = {"budget": ui.ask_valid("Available budget (PKR): ", validate_budget)}
        params["travellers"] = ui.ask_valid("Number of travellers: ", validate_travellers)
        params["departure_city"] = ui.ask_valid("Departure city: ", validate_name, "Departure city")
        params["days"] = ui.ask_valid("Number of days: ", validate_days)
        params["nights"] = ui.ask_valid("Number of nights (0 for a day trip): ", validate_nights, params["days"])
        params["travel_category"] = ui.ask_valid(f"Travel category ({'/'.join(TRAVEL_CATEGORIES)}): ", validate_choice,
                                                 TRAVEL_CATEGORIES, "Travel category")
        params["transport_preference"] = ui.ask_valid(f"Transport ({'/'.join(TRANSPORT_PREFERENCES)}) [Auto]: ", validate_choice,
                                                      TRANSPORT_PREFERENCES, "Transport preference", default="Auto")
        params["accommodation_preference"] = ui.ask_valid(f"Accommodation ({'/'.join(ACCOMMODATION_PREFERENCES)}) [Auto]: ",
                                                          validate_choice, ACCOMMODATION_PREFERENCES,
                                                          "Accommodation preference", default="Auto")
        params["destination_type"] = ui.ask_valid(f"Destination type ({' / '.join(DESTINATION_TYPES)}) [Any]: ", validate_choice,
                                                  DESTINATION_TYPES, "Destination type", default="Any")
        ui.say("Available: " + ", ".join(self.planner.destination_names()))
        name = ui.ask("Destination name (press Enter for affordable recommendations): ").strip()
        if not name:
            name = self._pick_recommendation(params)
            if name is None:
                return
        params["destination"] = name
        evaluation = self.planner.create_plan(**params)
        self._show(evaluation["trip"])
        if evaluation["feasibility"].status == OVER_BUDGET:
            ui.say("\nThis plan is over budget - see option 4 for calculated alternatives.")

    def _pick_recommendation(self, params):
        probe = self.planner.destination_names()[0]
        from models.trip import Trip
        trip = Trip(destination=probe, **params)
        found = self.planner.recommend(trip, params["destination_type"])
        if not found:
            self.ui.say("\nNo destination of this type is affordable with these settings.")
            cheapest = self.planner.optimizer.cheapest_destination(trip, params["destination_type"])
            if cheapest:
                self.ui.say(f"The cheapest matching option is {cheapest[0].name} at {format_pkr(cheapest[1].total)}. "
                            "Enter a destination name next time to analyse alternatives.")
            return None
        self.ui.say("\nAffordable destinations (cheapest first):")
        for i, rec in enumerate(found, 1):
            self.ui.say(f"  {i}. {rec.destination.name:<12} {format_pkr(rec.breakdown.total):>14}  "
                        f"(remaining {format_pkr(rec.remaining)})")
        index = self.ui.ask_valid("Pick a number: ", lambda v: int(validate_choice(v, [str(i) for i in range(1, len(found) + 1)], "Choice")))
        return found[index - 1].destination.name

    def view(self):
        self._show(self.planner.current_trip) if self.planner.current_trip else self.ui.say("No plan yet - create one first.")

    def modify(self):
        current = self.planner.current_trip
        if current is None:
            self.ui.say("No plan yet - create one first.")
            return
        self.ui.say("\nWhich parameters do you want to change? (e.g. 1,3,4)")
        for number, label, _ in CHANGEABLE:
            self.ui.say(f"  {number}. {label}")
        picks = [p.strip() for p in self.ui.ask("Numbers: ").split(",") if p.strip()]
        fields = {n: f for n, _, f in CHANGEABLE}
        chosen = [fields[p] for p in dict.fromkeys(picks) if p in fields]
        if not chosen or len(chosen) != len(set(picks)):
            self.ui.say("  ! Please enter valid numbers from the list.")
            return
        changes = {}
        for field in chosen:
            changes[field] = self._ask_field(field, changes, current)
        result = self.planner.propose_change(**changes)
        b, a = result["before"], result["after"]
        self.ui.say(f"\nBefore: {format_pkr(b['breakdown'].total)} ({b['feasibility'].status})")
        self.ui.say(f"After : {format_pkr(a['breakdown'].total)} ({a['feasibility'].status})")
        self._show(a["trip"])
        if self.ui.confirm("\nConfirm this change?"):
            record = self.planner.confirm_change()
            self.ui.say(f"Change confirmed and saved (plan {record['plan_id']}).")
            if self.planner.last_save_error:
                self.ui.say(f"  ! {self.planner.last_save_error}")
        else:
            self.planner.cancel_change()
            self.ui.say("Change cancelled - the previous plan is unchanged.")

    def _ask_field(self, field, changes, current):
        ui = self.ui
        if field == "budget":
            return ui.ask_valid("New budget (PKR): ", validate_budget)
        if field == "travellers":
            return ui.ask_valid("New number of travellers: ", validate_travellers)
        if field == "destination":
            ui.say("Available: " + ", ".join(self.planner.destination_names()))
            return ui.ask_valid("New destination: ", validate_name, "Destination")
        if field == "days":
            return ui.ask_valid("New number of days: ", validate_days)
        if field == "nights":
            days = changes.get("days", current.days)
            return ui.ask_valid(f"New number of nights (0-{days}): ", validate_nights, days)
        options = {"accommodation_preference": ACCOMMODATION_PREFERENCES, "transport_preference": TRANSPORT_PREFERENCES,
                   "travel_category": TRAVEL_CATEGORIES}[field]
        return ui.ask_valid(f"New {field.replace('_', ' ')} ({'/'.join(options)}): ", validate_choice, options, field.replace("_", " ").title())

    def alternatives(self):
        trip = self.planner.current_trip
        if trip is None:
            self.ui.say("No plan yet - create one first.")
            return
        report = self.planner.analyse(trip)
        feas = report["feasibility"]
        self.ui.say(f"\nStatus: {feas.status} | Estimated {format_pkr(feas.total_cost)} vs budget {format_pkr(feas.budget)}")
        if feas.status != OVER_BUDGET:
            self.ui.say(f"No changes needed. Remaining budget: {format_pkr(feas.remaining)}.")
            return
        self.ui.say(f"1. Increase budget: need at least {format_pkr(report['required_budget'])} "
                    f"(additional {format_pkr(report['additional_budget'])}).")
        mt, rd = report["max_travellers"], report["reduced_duration"]
        self.ui.say("2. Reduce travellers: " + (f"up to {mt['travellers']} can travel (cost {format_pkr(mt['total'])})." if mt else "not possible."))
        self.ui.say("3. Reduce duration: " + (f"{rd['days']} day(s)/{rd['nights']} night(s) fits (cost {format_pkr(rd['total'])})." if rd else "not possible."))
        for message in report["messages"]:
            self.ui.say(f"   - {message}")
        if report["alternatives"]:
            self.ui.say("\nRanked affordable alternatives (score out of 100):")
            for i, alt in enumerate(report["alternatives"], 1):
                self.ui.say(f"  {i}. [{alt.kind}] {alt.description} -> {format_pkr(alt.breakdown.total)}, "
                            f"remaining {format_pkr(alt.remaining)}, score {alt.score}")

    def itinerary(self):
        if self.planner.current_trip is None:
            self.ui.say("No plan yet - create one first.")
            return
        for day in self.planner.build_record()["itinerary"]:
            self.ui.say(f"\nDay {day['day']}: {day['title']}")
            for line in day["details"]:
                self.ui.say(f"   - {line}")

    def confirm_and_pdf(self):
        if self.planner.current_trip is None:
            self.ui.say("No plan yet - create one first.")
            return
        self._show(self.planner.current_trip)
        if not self.ui.confirm("\nConfirm this final plan?"):
            self.ui.say("Not confirmed - no PDF was generated.")
            return
        record = self.planner.confirm_plan()
        self.ui.say("Plan confirmed" + (f" (warning: {self.planner.last_save_error})" if self.planner.last_save_error else " and saved."))
        try:
            self.ui.say(f"PDF saved to: {self.pdf.generate_trip_pdf(record)}")
        except PDFGenerationError as exc:
            self.ui.say(f"  ! {exc}")
