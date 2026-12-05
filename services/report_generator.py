"""ReportGenerator: report IDs, validation and plain-text summaries.

PDFReportGenerator (pdf/pdf_generator.py) inherits from this class.
"""
import uuid
from datetime import datetime

from utils.calculations import format_pkr
from utils.errors import ReportError

_TRIP_KEYS = ("destination", "departure_city", "travellers", "days", "nights", "budget",
              "travel_category", "transport_preference", "accommodation_preference")
_COST_KEYS = ("transportation", "accommodation", "food", "activities", "miscellaneous", "subtotal",
              "emergency_allowance", "emergency_percent", "total", "cost_per_person", "rooms",
              "transport_mode", "accommodation_tier")


class ReportGenerator:
    @staticmethod
    def new_report_id(prefix):
        return f"{prefix}-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6].upper()}"

    @staticmethod
    def validate_trip_record(record):
        """Raise ReportError when a trip record is incomplete or its maths is inconsistent."""
        if not isinstance(record, dict):
            raise ReportError("Trip report data must be a dictionary.")
        for section in ("trip", "costs", "feasibility"):
            if not isinstance(record.get(section), dict):
                raise ReportError(f"Trip report data is missing the '{section}' section.")
        missing = [k for k in _TRIP_KEYS if k not in record["trip"]] + \
                  [k for k in _COST_KEYS if k not in record["costs"]]
        if missing or "status" not in record["feasibility"]:
            raise ReportError(f"Trip report data is missing fields: {', '.join(missing) or 'status'}.")
        if not isinstance(record.get("itinerary"), list) or not record["itinerary"]:
            raise ReportError("Trip report data has no itinerary.")
        c = record["costs"]
        try:
            parts = c["transportation"] + c["accommodation"] + c["food"] + c["activities"] + c["miscellaneous"]
            if min(parts, c["emergency_allowance"], c["total"]) < 0:
                raise ReportError("Trip report contains negative costs.")
            if parts != c["subtotal"] or c["subtotal"] + c["emergency_allowance"] != c["total"]:
                raise ReportError("Trip report totals are inconsistent.")
        except TypeError:
            raise ReportError("Trip report costs must be numbers.")
        return record

    # ---- summaries -----------------------------------------------------------
    def trip_summary(self, record):
        self.validate_trip_record(record)
        t, c, f = record["trip"], record["costs"], record["feasibility"]
        return {"destination": t["destination"], "travellers": t["travellers"], "days": t["days"],
                "nights": t["nights"], "total_cost": c["total"], "cost_per_person": c["cost_per_person"],
                "budget": t["budget"], "status": f["status"], "remaining": f.get("remaining", 0),
                "shortage": f.get("shortage", 0)}

    def budget_summary(self, budget):
        return budget.summary()

    def trip_text(self, record):
        self.validate_trip_record(record)
        t, c, f = record["trip"], record["costs"], record["feasibility"]
        rows = [("Transportation", c["transportation"], f"{c['transport_mode']}, {t['travellers']} traveller(s)"),
                ("Accommodation", c["accommodation"], f"{c['rooms']} room(s) x {t['nights']} night(s), {c['accommodation_tier']}"),
                ("Food", c["food"], f"{t['travellers']} x {t['days']} day(s)"),
                ("Activities", c["activities"], ""), ("Miscellaneous", c["miscellaneous"], ""),
                ("Subtotal", c["subtotal"], ""),
                (f"Emergency allowance ({c['emergency_percent']}%)", c["emergency_allowance"], "")]
        lines = [f"Trip: {t['departure_city']} -> {t['destination']} | {t['travellers']} traveller(s) | "
                 f"{t['days']} day(s), {t['nights']} night(s) | {t['travel_category']}", "-" * 72]
        lines += [f"{n:<34}{format_pkr(v):>16}  {note}" for n, v, note in rows]
        lines += ["-" * 72, f"{'TOTAL ESTIMATED COST':<34}{format_pkr(c['total']):>16}",
                  f"{'Cost per person':<34}{format_pkr(c['cost_per_person']):>16}",
                  f"{'Available budget':<34}{format_pkr(t['budget']):>16}"]
        if f.get("shortage"):
            lines.append(f"{'Shortage':<34}{format_pkr(f['shortage']):>16}")
        else:
            lines.append(f"{'Remaining budget':<34}{format_pkr(f.get('remaining', 0)):>16}")
        lines.append(f"Status: {f['status']}")
        return "\n".join(lines)

    def budget_text(self, budget):
        s = self.budget_summary(budget)
        lines = [f"{s['budget_type']} budget for {s['month']} | Available: {format_pkr(s['total_amount'])}",
                 f"{'Category':<28}{'Planned':>14}{'Actual':>14}{'Difference':>14}  Status", "-" * 82]
        lines += [f"{r['category']:<28}{format_pkr(r['planned']):>14}{format_pkr(r['actual']):>14}"
                  f"{format_pkr(r['difference']):>14}  {r['status']}" for r in s["rows"]]
        lines += ["-" * 82, f"Total planned:   {format_pkr(s['total_planned'])}",
                  f"Total actual:    {format_pkr(s['total_actual'])}",
                  f"Remaining:       {format_pkr(s['remaining_balance'])}",
                  f"Savings:         {format_pkr(s['savings'])} ({s['savings_percentage']}%)",
                  f"Unallocated:     {format_pkr(s['unallocated'])}"]
        if s["over_allocated"]:
            lines.append(f"WARNING: planned amounts exceed the available amount by {format_pkr(s['over_allocated'])}.")
        if s["is_overspent"]:
            lines.append("WARNING: overall spending exceeds the available amount.")
        if s["overspent_categories"]:
            lines.append("Overspent categories: " + ", ".join(f"{c} (+{format_pkr(a)})" for c, a in s["overspent_categories"].items()))
        return "\n".join(lines)
