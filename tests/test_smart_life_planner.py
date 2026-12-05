"""End-to-end menu tests driven by scripted input. All data lives in tmp_path."""
import shutil
from pathlib import Path

import pytest

from main import SmartLifePlanner
from ui.prompts import Prompter

ROOT = Path(__file__).resolve().parents[1]


def run_app(tmp_path, answers):
    base = tmp_path / "app"
    if not base.exists():
        shutil.copytree(ROOT / "data", base / "data")
        shutil.copytree(ROOT / "config", base / "config")
    (base / "config" / "developer.json").write_text(
        '{"developer_name": "Test Dev", "github_username": "testdev", "email": "t@example.com"}')
    feed, out = iter(answers), []

    def fake_input(prompt=""):
        out.append(prompt)
        try:
            return next(feed)
        except StopIteration:
            raise EOFError

    app = SmartLifePlanner(base, Prompter(fake_input, out.append))
    app.run()
    return app, "\n".join(out), base


def test_invalid_menu_options_are_rejected_then_exit(tmp_path):
    _, text, _ = run_app(tmp_path, ["9", "abc", "", "5"])
    assert text.count("Invalid option") == 3 and "Goodbye" in text


def test_trip_flow_creates_confirms_and_writes_pdf(tmp_path):
    answers = ["1", "1", "0", "-5", "200000", "2", "Lahore", "3", "9", "2", "Standard", "", "", "Mountains", "Murree",
               "6", "y", "7", "5"]
    app, text, base = run_app(tmp_path, answers)
    assert "Budget must be greater than zero" in text and "Nights (9) cannot be greater than days" in text
    assert "TOTAL ESTIMATED COST" in text and "PDF saved to" in text
    assert len(list((base / "reports").glob("TRIP-*.pdf"))) == 1
    assert len(app.data.load_trips()) == 1 and len(app.data.load_reports()) == 1


def test_declining_confirmation_creates_no_pdf(tmp_path):
    answers = ["1", "1", "200000", "2", "Lahore", "3", "2", "Standard", "", "", "Any", "Murree", "6", "n", "7", "5"]
    _, text, base = run_app(tmp_path, answers)
    assert "no PDF was generated" in text and not list((base / "reports").glob("*.pdf"))


def test_modify_cancel_then_exit_leaves_plan_unchanged(tmp_path):
    answers = ["1", "1", "200000", "2", "Lahore", "3", "2", "Standard", "", "", "Any", "Murree",
               "3", "2", "9", "n", "7", "5"]
    app, text, _ = run_app(tmp_path, answers)
    assert "Change cancelled" in text and app.planner.current_trip.travellers == 2 and not app.data.load_trips()


def test_over_budget_alternatives_are_shown(tmp_path):
    answers = ["1", "1", "30000", "4", "Lahore", "3", "2", "Standard", "", "", "Any", "Hunza", "4", "7", "5"]
    _, text, _ = run_app(tmp_path, answers)
    assert "Over Budget" in text and "Increase budget" in text and "Ranked affordable alternatives" in text


def test_no_affordable_recommendation(tmp_path):
    answers = ["1", "1", "100", "4", "Lahore", "3", "2", "Standard", "", "", "Any", "", "7", "5"]
    _, text, _ = run_app(tmp_path, answers)
    assert "No destination of this type is affordable" in text


def test_budget_flow_with_overspending_and_pdf(tmp_path):
    answers = ["2", "1", "2025-03", "Home & Kitchen", "50000", "y", "20000", "5000"] + [""] * 9 + \
              ["4", "1", "Grocery", "30000", "Weekly shop", "2025-03-05",
               "4", "1", "Grocery", "-5", "abc", "100", "x", "",
               "5", "6", "y", "7", "5"]
    app, text, base = run_app(tmp_path, answers)
    assert "Overspent" in text and "PDF saved to" in text
    assert list((base / "reports").glob("BUDGET-*.pdf"))
    saved = app.budgets.list_budgets()[0]
    assert saved.total_actual == 30100 and saved.summary()["overspent_categories"] == {"Grocery": 10100}


def test_budget_requires_selection_first(tmp_path):
    _, text, _ = run_app(tmp_path, ["2", "4", "7", "5"])
    assert "Create or select a budget first" in text


def test_previous_reports_and_developer_info(tmp_path):
    _, text, _ = run_app(tmp_path, ["3", "4", "5"])
    assert "(none yet)" in text and "GitHub: testdev" in text.replace("  GitHub: ", "GitHub: ")


def test_app_survives_missing_destination_file(tmp_path):
    base = tmp_path / "app"
    (base / "data").mkdir(parents=True)
    (base / "config").mkdir()
    out, feed = [], iter(["1", "2", "7", "5"])
    app = SmartLifePlanner(base, Prompter(lambda p="": next(feed), out.append))
    app.run()
    assert "Trip planner unavailable" in "\n".join(out)
