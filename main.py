"""Smart Life Planner - Pakistan Trip Planner & Monthly Budget Manager."""
import sys
from collections import deque
from pathlib import Path

from pdf.pdf_generator import PDFReportGenerator
from services.budget_manager import MonthlyBudgetManager
from services.trip_planner import TripPlanner
from ui.budget_menu import BudgetMenu
from ui.prompts import Prompter
from ui.trip_menu import TripMenu
from utils.data_manager import DataManager
from utils.errors import SmartPlannerError
from utils.validators import validate_developer_config


class SmartLifePlanner:
    """Application controller: wires the services together and runs the main menu."""

    MAIN_MENU = [("1", "Pakistan Trip Planner"), ("2", "Monthly Budget Manager"),
                 ("3", "View Previous Reports"), ("4", "Developer Information"), ("5", "Exit")]

    def __init__(self, base_dir=None, prompter=None):
        self.base_dir = Path(base_dir) if base_dir else Path(__file__).resolve().parent
        self.ui = prompter or Prompter()
        self.activity = deque(maxlen=50)
        self.data = DataManager(self.base_dir / "data", self.base_dir / "config")
        destinations, settings = self.data.load_destinations()
        self.planner = None
        try:
            self.planner = TripPlanner(destinations, settings, self.data)
        except SmartPlannerError as exc:
            self.data.warnings.append(f"Trip planner disabled: {exc}")
        self.budgets = MonthlyBudgetManager(self.data)
        self.budgets.load()
        self.developer, self.developer_problems = validate_developer_config(self.data.load_developer_config())
        self.pdf = PDFReportGenerator(self.base_dir / "reports", self.developer, self.data)
        self.trip_menu = TripMenu(self.ui, self.planner, self.pdf) if self.planner else None
        self.budget_menu = BudgetMenu(self.ui, self.budgets, self.pdf)

    def run(self):
        self.ui.say("\nWelcome to SMART LIFE PLANNER")
        for warning in self.data.warnings + self.budgets.warnings:
            self.ui.say(f"  ! {warning}")
        try:
            while True:
                choice = self.ui.menu("Main Menu", self.MAIN_MENU)
                self.activity.append(f"menu {choice}")
                if choice == "5":
                    break
                if choice == "1":
                    self.trip_menu.run() if self.trip_menu else self.ui.say("  ! Trip planner unavailable: destination data missing.")
                elif choice == "2":
                    self.budget_menu.run()
                elif choice == "3":
                    self.view_reports()
                elif choice == "4":
                    self.show_developer()
        except (EOFError, KeyboardInterrupt):
            self.ui.say("\nInput closed.")
        self.ui.say("Goodbye! Your data has been saved.")

    def view_reports(self):
        reports = self.data.load_reports()
        trips, budgets = self.data.load_trips(), self.budgets.list_budgets()
        self.ui.say("\n-- Generated PDF reports --")
        if not reports:
            self.ui.say("  (none yet)")
        for r in reports:
            exists = "found" if Path(r.get("path", "")).exists() else "file missing"
            self.ui.say(f"  {r.get('report_id', '?')} | {r.get('title', '')} | {r.get('created', '')} | {exists}")
            self.ui.say(f"     {r.get('path', '')}")
        self.ui.say(f"\n-- Saved confirmed trips: {len(trips)} --")
        for t in trips:
            trip, costs = t.get("trip", {}), t.get("costs", {})
            self.ui.say(f"  {t.get('plan_id')} | {trip.get('destination')} | {trip.get('travellers')} traveller(s) | total {costs.get('total')}")
        self.ui.say(f"\n-- Saved monthly budgets: {len(budgets)} --")
        for b in budgets:
            self.ui.say(f"  {b.month} | {b.budget_type} | available {b.total_amount} | spent {b.total_actual}")

    def show_developer(self):
        self.ui.say("\n-- Developer Information --")
        for label, key in (("Name", "developer_name"), ("GitHub", "github_username"), ("Email", "email")):
            self.ui.say(f"  {label}: {self.developer[key]}")
        for problem in self.developer_problems:
            self.ui.say(f"  ! {problem}")
        if self.developer_problems:
            self.ui.say("  Edit config/developer.json with your own details.")


def main():
    SmartLifePlanner().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
