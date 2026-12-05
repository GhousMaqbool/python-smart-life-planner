import pytest

from models.budget import Budget
from services.budget_manager import MonthlyBudgetManager
from utils.errors import BudgetError, ValidationError


@pytest.mark.parametrize("amount", [0, -1, "abc", "", None])
def test_invalid_total_amount_rejected(amount):
    with pytest.raises(ValidationError):
        Budget("2025-03", "Home & Kitchen", amount)


def test_invalid_type_and_month_rejected():
    with pytest.raises(ValidationError):
        Budget("2025-03", "Business", 1000)
    with pytest.raises(ValidationError):
        Budget("March", "Personal Finance", 1000)


@pytest.mark.parametrize("btype,expected", [("Home & Kitchen", 11), ("Personal Finance", 11)])
def test_default_categories_created(btype, expected):
    assert len(Budget("2025-03", btype, 1000).categories) == expected


def test_totals_remaining_savings_unallocated(budget):
    assert budget.total_planned == 80000
    assert budget.total_actual == 47000
    assert budget.remaining_balance == 53000
    assert budget.savings == 53000 and budget.savings_percentage == 53.0
    assert budget.unallocated == 20000 and budget.over_allocated == 0


def test_category_overspending_detected(budget):
    assert budget.overspent_categories() == {"Electricity": 2000}
    assert not budget.is_overspent
    rows = {r["category"]: r for r in budget.summary()["rows"]}
    assert rows["Electricity"]["difference"] == -2000 and rows["Electricity"]["status"] == "Overspent"
    assert rows["Grocery"]["difference"] == 0 and rows["Grocery"]["status"] == "Within plan"


def test_overall_overspending_and_zero_savings():
    b = Budget("2025-03", "Personal Finance", 1000)
    b.add_expense("Shopping", 1000)
    assert b.savings == 0 and b.savings_percentage == 0 and not b.is_overspent
    b.add_expense("Shopping", 500)
    assert b.is_overspent and b.remaining_balance == -500 and b.savings == 0


def test_planned_amounts_exceeding_budget_are_flagged(budget):
    budget.set_planned("Rent", 90000)
    assert budget.total_planned == 135000 and budget.over_allocated == 35000 and budget.unallocated == 0


def test_all_money_allocated():
    b = Budget("2025-03", "Home & Kitchen", 1000)
    b.set_planned("Rent", 1000)
    assert b.unallocated == 0 and b.over_allocated == 0


def test_no_expenses_summary():
    s = Budget("2025-03", "Home & Kitchen", 5000).summary()
    assert s["total_actual"] == 0 and s["savings"] == 5000 and s["savings_percentage"] == 100.0
    assert s["overspent_categories"] == {} and s["expense_count"] == 0


def test_custom_categories_and_duplicates(budget):
    assert budget.add_category("Pet Care", 3000) == "Pet Care"
    assert budget.categories["Pet Care"] == 3000
    for duplicate in ("Pet Care", "pet care", "GROCERY"):
        with pytest.raises(BudgetError):
            budget.add_category(duplicate)
    for invalid in ("", "9lives", "x"):
        with pytest.raises(ValidationError):
            budget.add_category(invalid)
    with pytest.raises(ValidationError):
        budget.add_category("Fine Name", -5)


def test_update_and_rename_category_moves_expenses(budget):
    budget.update_category("grocery", new_name="Food Shopping", planned=36000)
    assert budget.categories["Food Shopping"] == 36000 and "Grocery" not in budget.categories
    assert {e.category for e in budget.get_expenses("Food Shopping")} == {"Food Shopping"}
    with pytest.raises(BudgetError):
        budget.update_category("Rent", new_name="Electricity")


def test_remove_category_rules(budget):
    budget.remove_category("Water")
    assert "Water" not in budget.categories
    with pytest.raises(BudgetError):
        budget.remove_category("Grocery")            # has expenses
    with pytest.raises(BudgetError):
        budget.remove_category("Nonexistent")


def test_record_update_delete_expense(budget):
    e = budget.add_expense("Gas", 1500, "Cylinder", "2025-03-20")
    assert e.expense_id == "E004" and budget.total_actual == 48500
    budget.update_expense("e004", amount=1800, description="New cylinder")
    assert budget.get_expense("E004").amount == 1800 and budget.total_actual == 48800
    budget.delete_expense("E004")
    assert budget.total_actual == 47000


def test_update_and_delete_nonexistent_expense(budget):
    with pytest.raises(BudgetError):
        budget.update_expense("E999", amount=5)
    with pytest.raises(BudgetError):
        budget.delete_expense("E999")
    with pytest.raises(BudgetError):
        budget.delete_expense("")


def test_duplicate_and_missing_expense_ids(budget):
    budget.add_expense("Gas", 100, expense_id="x1", date="2025-03-01")
    with pytest.raises(BudgetError):
        budget.add_expense("Gas", 100, expense_id="X1", date="2025-03-01")
    first = budget.add_expense("Gas", 100, date="2025-03-01")       # missing ID -> generated
    second = budget.add_expense("Gas", 100, date="2025-03-01")
    assert first.expense_id != second.expense_id


@pytest.mark.parametrize("amount", [-5, 0, "abc", ""])
def test_invalid_expense_amounts(budget, amount):
    with pytest.raises(ValidationError):
        budget.add_expense("Gas", amount)


def test_expense_category_and_date_rules(budget):
    with pytest.raises(BudgetError):
        budget.add_expense("Unknown", 10)
    with pytest.raises(BudgetError):
        budget.add_expense("Gas", 10, date="2025-04-01")        # outside the budget month
    with pytest.raises(ValidationError):
        budget.add_expense("Gas", 10, date="2025-03-32")


def test_failed_update_changes_nothing(budget):
    with pytest.raises(BudgetError):
        budget.update_expense("E001", amount=999, category="Unknown")
    assert budget.get_expense("E001").amount == 20000


def test_collections_are_used(budget):
    from collections import Counter, defaultdict
    assert isinstance(budget.actual_by_category(), Counter) and budget.actual_by_category()["Grocery"] == 35000
    grouped = budget.expenses_by_category()
    assert isinstance(grouped, defaultdict) and len(grouped["Grocery"]) == 2


def test_budget_round_trip_through_dict(budget):
    clone = Budget.from_dict(budget.to_dict())
    assert clone.summary() == budget.summary()


def test_from_dict_rejects_duplicate_ids_and_unknown_categories(budget):
    data = budget.to_dict()
    data["expenses"].append(dict(data["expenses"][0]))
    with pytest.raises(BudgetError):
        Budget.from_dict(data)
    data = budget.to_dict()
    data["expenses"][0]["category"] = "Ghost"
    with pytest.raises(BudgetError):
        Budget.from_dict(data)


# ---- manager -----------------------------------------------------------------
@pytest.fixture
def manager(data_manager):
    return MonthlyBudgetManager(data_manager)


def test_manager_create_duplicate_and_lookup(manager):
    b = manager.create_budget("2025-03", "Home & Kitchen", 50000)
    with pytest.raises(BudgetError):
        manager.create_budget("2025-03", "Home & Kitchen", 1)
    manager.create_budget("2025-03", "Personal Finance", 20000)
    assert manager.get_budget(b.budget_id) is b and len(manager.list_budgets()) == 2
    with pytest.raises(BudgetError):
        manager.get_budget("nope")


def test_manager_autosaves_and_reloads(manager, data_manager):
    b = manager.create_budget("2025-03", "Home & Kitchen", 50000)
    manager.add_category(b.budget_id, "Pets", 1000)
    manager.add_expense(b.budget_id, "Pets", 400, "Food", "2025-03-04")
    reloaded = MonthlyBudgetManager(data_manager)
    assert reloaded.load() == 1
    again = reloaded.get_budget(b.budget_id)
    assert again.total_actual == 400 and again.categories["Pets"] == 1000
    assert len(manager.activity) == 3


def test_manager_skips_invalid_saved_budgets(manager, data_manager):
    good = manager.create_budget("2025-03", "Home & Kitchen", 50000).to_dict()
    data_manager.save_budgets([good, {"month": "bad"}, dict(good)])
    fresh = MonthlyBudgetManager(data_manager)
    assert fresh.load() == 1 and len(fresh.warnings) == 2


def test_manager_delete_budget(manager):
    b = manager.create_budget("2025-03", "Home & Kitchen", 50000)
    manager.delete_budget(b.budget_id)
    assert manager.list_budgets() == []
    with pytest.raises(BudgetError):
        manager.delete_budget(b.budget_id)
