"""Monthly budget: categories, planned amounts, expenses and all the maths."""
from collections import Counter, defaultdict
from datetime import date as _date

from models.expense import Expense
from utils.calculations import normalize_amount, percentage, sum_amounts
from utils.errors import BudgetError, ValidationError
from utils.validators import (validate_amount, validate_category_name, validate_choice, validate_date,
                              validate_budget, validate_expense_id, validate_month)

HOME_KITCHEN = ["Grocery", "Electricity", "Gas", "Water", "Internet", "Rent", "Kitchen Supplies",
                "Medical Expenses", "Transportation", "Emergency Savings", "Other Expenses"]
PERSONAL_FINANCE = ["Cosmetics & Personal Care", "Fitness & Gym", "Health & Medical", "Shopping", "Clothing",
                    "Food & Restaurants", "Transportation", "Education", "Entertainment",
                    "Investments & Savings", "Other Expenses"]
BUDGET_TYPES = {"Home & Kitchen": HOME_KITCHEN, "Personal Finance": PERSONAL_FINANCE}


class Budget:
    """One month's budget of one type. Amounts are PKR."""

    def __init__(self, month, budget_type, total_amount, budget_id=None, use_default_categories=True):
        self._month = validate_month(month)
        self._type = validate_choice(budget_type, list(BUDGET_TYPES), "Budget type")
        self._total = validate_budget(total_amount, "Total monthly amount")
        self._id = budget_id or f"{self._month}_{self._type.lower().replace(' & ', '-').replace(' ', '-')}"
        self._planned = {}
        self._expenses = {}
        if use_default_categories:
            for name in BUDGET_TYPES[self._type]:
                self._planned[name] = 0

    month = property(lambda self: self._month)
    budget_type = property(lambda self: self._type)
    total_amount = property(lambda self: self._total)
    budget_id = property(lambda self: self._id)
    categories = property(lambda self: dict(self._planned))
    expenses = property(lambda self: list(self._expenses.values()))

    # ---- categories ----------------------------------------------------
    def _find_category(self, name):
        wanted = " ".join(str(name).split()).lower()
        return next((c for c in self._planned if c.lower() == wanted), None)

    def _require_category(self, name):
        found = self._find_category(name)
        if found is None:
            raise BudgetError(f"Category '{name}' does not exist.")
        return found

    def add_category(self, name, planned=0):
        name = validate_category_name(name)
        if self._find_category(name):
            raise BudgetError(f"Category '{name}' already exists.")
        amount = validate_amount(planned, "Planned amount", allow_zero=True)
        self._planned[name] = amount
        return name

    def set_planned(self, name, planned):
        name = self._require_category(name)
        self._planned[name] = validate_amount(planned, "Planned amount", allow_zero=True)

    def update_category(self, name, new_name=None, planned=None):
        old = self._require_category(name)
        if planned is not None:
            planned = validate_amount(planned, "Planned amount", allow_zero=True)
        if new_name is not None:
            new_name = validate_category_name(new_name)
            clash = self._find_category(new_name)
            if clash and clash != old:
                raise BudgetError(f"Category '{new_name}' already exists.")
            if new_name != old:
                self._planned = {(new_name if c == old else c): v for c, v in self._planned.items()}
                for expense in self._expenses.values():
                    if expense.category == old:
                        expense.category = new_name
                old = new_name
        if planned is not None:
            self._planned[old] = planned

    def remove_category(self, name):
        name = self._require_category(name)
        if any(e.category == name for e in self._expenses.values()):
            raise BudgetError(f"Category '{name}' has recorded expenses; delete or move them first.")
        del self._planned[name]

    # ---- expenses ----------------------------------------------------
    def _next_id(self):
        number = len(self._expenses) + 1
        while f"E{number:03d}" in self._expenses:
            number += 1
        return f"E{number:03d}"

    def _check_in_month(self, date_text):
        if date_text[:7] != self._month:
            raise BudgetError(f"Expense date {date_text} is outside the budget month {self._month}.")

    def _default_date(self):
        today = _date.today().isoformat()
        return today if today[:7] == self._month else f"{self._month}-01"

    def add_expense(self, category, amount, description="", date=None, expense_id=None):
        category = self._require_category(category)
        expense_id = validate_expense_id(expense_id) or self._next_id()
        if expense_id in self._expenses:
            raise BudgetError(f"Expense ID '{expense_id}' already exists.")
        date = validate_date(date) if date else self._default_date()
        self._check_in_month(date)
        expense = Expense(expense_id, category, amount, description, date)
        self._expenses[expense_id] = expense
        return expense

    def get_expense(self, expense_id):
        key = validate_expense_id(expense_id)
        if key is None or key not in self._expenses:
            raise BudgetError(f"Expense '{expense_id}' was not found.")
        return self._expenses[key]

    def update_expense(self, expense_id, category=None, amount=None, description=None, date=None):
        expense = self.get_expense(expense_id)
        new_category = self._require_category(category) if category is not None else None
        new_amount = validate_amount(amount, "Expense amount") if amount is not None else None
        new_date = validate_date(date) if date is not None else None
        if new_date:
            self._check_in_month(new_date)
        if description is not None:
            expense.description = description          # validates before anything else is applied
        if new_category is not None:
            expense.category = new_category
        if new_amount is not None:
            expense.amount = new_amount
        if new_date is not None:
            expense.date = new_date
        return expense

    def delete_expense(self, expense_id):
        expense = self.get_expense(expense_id)
        del self._expenses[expense.expense_id]
        return expense

    def get_expenses(self, category=None):
        if category is None:
            return self.expenses
        category = self._require_category(category)
        return [e for e in self._expenses.values() if e.category == category]

    # ---- calculations --------------------------------------------------
    def actual_by_category(self):
        """Counter of actual spending per category."""
        totals = Counter()
        for expense in self._expenses.values():
            totals[expense.category] += expense.amount
        return totals

    def expenses_by_category(self):
        """defaultdict(list) grouping the Expense objects by category."""
        grouped = defaultdict(list)
        for expense in self._expenses.values():
            grouped[expense.category].append(expense)
        return grouped

    @property
    def total_planned(self):
        return sum_amounts(self._planned.values())

    @property
    def total_actual(self):
        return sum_amounts(e.amount for e in self._expenses.values())

    @property
    def remaining_balance(self):
        """Available amount minus actual spending (negative when overspent)."""
        return normalize_amount(self._total - self.total_actual)

    @property
    def unallocated(self):
        """Money not yet assigned to any category (never negative)."""
        return max(normalize_amount(self._total - self.total_planned), 0)

    @property
    def over_allocated(self):
        """How much the planned amounts exceed the available amount."""
        return max(normalize_amount(self.total_planned - self._total), 0)

    @property
    def savings(self):
        """Unspent money: remaining balance, floored at zero."""
        return max(self.remaining_balance, 0)

    @property
    def savings_percentage(self):
        return percentage(self.savings, self._total)

    @property
    def is_overspent(self):
        """Overall overspending: actual spending exceeds the available amount."""
        return self.total_actual > self._total

    def overspent_categories(self):
        """{category: amount over its planned figure} for categories over plan."""
        actual = self.actual_by_category()
        return {c: normalize_amount(actual[c] - p) for c, p in self._planned.items() if actual[c] > p}

    def summary(self):
        actual = self.actual_by_category()
        over = self.overspent_categories()
        rows = [{"category": c, "planned": p, "actual": normalize_amount(actual[c]),
                 "difference": normalize_amount(p - actual[c]),
                 "status": "Overspent" if c in over else "Within plan"} for c, p in self._planned.items()]
        return {"budget_id": self._id, "month": self._month, "budget_type": self._type,
                "total_amount": self._total, "total_planned": self.total_planned,
                "total_actual": self.total_actual, "remaining_balance": self.remaining_balance,
                "unallocated": self.unallocated, "over_allocated": self.over_allocated,
                "savings": self.savings, "savings_percentage": self.savings_percentage,
                "overspent_categories": over, "is_overspent": self.is_overspent,
                "expense_count": len(self._expenses), "rows": rows}

    # ---- persistence ---------------------------------------------------
    def to_dict(self):
        return {"budget_id": self._id, "month": self._month, "budget_type": self._type,
                "total_amount": self._total, "categories": dict(self._planned),
                "expenses": [e.to_dict() for e in self._expenses.values()]}

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValidationError("Budget entry must be an object.")
        for key in ("month", "budget_type", "total_amount", "categories"):
            if key not in data:
                raise ValidationError(f"Budget is missing '{key}'.")
        if not isinstance(data["categories"], dict):
            raise ValidationError("Budget categories must be an object.")
        budget = cls(data["month"], data["budget_type"], data["total_amount"],
                     data.get("budget_id"), use_default_categories=False)
        for name, planned in data["categories"].items():
            budget.add_category(name, planned)
        for raw in data.get("expenses", []) or []:
            expense = Expense.from_dict(raw)
            if expense.expense_id in budget._expenses:
                raise BudgetError(f"Duplicate expense ID '{expense.expense_id}' in saved data.")
            category = budget._find_category(expense.category)
            if category is None:
                raise BudgetError(f"Expense '{expense.expense_id}' uses unknown category '{expense.category}'.")
            expense.category = category
            budget._expenses[expense.expense_id] = expense
        return budget
