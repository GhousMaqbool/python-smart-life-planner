"""MonthlyBudgetManager: keeps all budgets, logs activity and persists changes."""
from collections import deque
from datetime import datetime

from models.budget import Budget
from utils.errors import BudgetError, DataFileError, ReportError, SmartPlannerError


class MonthlyBudgetManager:
    def __init__(self, data_manager=None, autosave=True):
        self.data_manager = data_manager
        self.autosave = autosave
        self._budgets = {}
        self.activity = deque(maxlen=30)
        self.warnings = []
        self.last_save_error = None

    # ---- persistence -------------------------------------------------------
    def load(self):
        """Load saved budgets; invalid entries are skipped with a warning."""
        self._budgets.clear()
        if self.data_manager is None:
            return 0
        for raw in self.data_manager.load_budgets():
            try:
                budget = Budget.from_dict(raw)
            except SmartPlannerError as exc:
                self.warnings.append(f"Skipped invalid saved budget '{raw.get('budget_id', '?')}': {exc}")
                continue
            if budget.budget_id in self._budgets:
                self.warnings.append(f"Skipped duplicate saved budget '{budget.budget_id}'.")
                continue
            self._budgets[budget.budget_id] = budget
        return len(self._budgets)

    def save(self):
        if self.data_manager is None:
            return False
        try:
            self.data_manager.save_budgets([b.to_dict() for b in self._budgets.values()])
            self.last_save_error = None
            return True
        except DataFileError as exc:
            self.last_save_error = str(exc)
            return False

    def _changed(self, text):
        self.activity.append(f"{datetime.now():%H:%M:%S} {text}")
        if self.autosave:
            self.save()

    # ---- budgets -----------------------------------------------------------
    def create_budget(self, month, budget_type, total_amount):
        budget = Budget(month, budget_type, total_amount)
        if budget.budget_id in self._budgets:
            raise BudgetError(f"A {budget.budget_type} budget for {budget.month} already exists.")
        self._budgets[budget.budget_id] = budget
        self._changed(f"Created budget {budget.budget_id}")
        return budget

    def get_budget(self, budget_id):
        if budget_id not in self._budgets:
            raise BudgetError(f"Budget '{budget_id}' was not found.")
        return self._budgets[budget_id]

    def list_budgets(self):
        return sorted(self._budgets.values(), key=lambda b: (b.month, b.budget_type))

    def delete_budget(self, budget_id):
        self.get_budget(budget_id)
        del self._budgets[budget_id]
        self._changed(f"Deleted budget {budget_id}")

    # ---- category / expense operations (log + autosave) ---------------------
    def add_category(self, budget_id, name, planned=0):
        result = self.get_budget(budget_id).add_category(name, planned)
        self._changed(f"{budget_id}: added category {result}")
        return result

    def update_category(self, budget_id, name, new_name=None, planned=None):
        self.get_budget(budget_id).update_category(name, new_name, planned)
        self._changed(f"{budget_id}: updated category {name}")

    def set_planned(self, budget_id, name, planned):
        self.get_budget(budget_id).set_planned(name, planned)
        self._changed(f"{budget_id}: planned amount set for {name}")

    def remove_category(self, budget_id, name):
        self.get_budget(budget_id).remove_category(name)
        self._changed(f"{budget_id}: removed category {name}")

    def add_expense(self, budget_id, category, amount, description="", date=None, expense_id=None):
        expense = self.get_budget(budget_id).add_expense(category, amount, description, date, expense_id)
        self._changed(f"{budget_id}: recorded expense {expense.expense_id}")
        return expense

    def update_expense(self, budget_id, expense_id, **fields):
        expense = self.get_budget(budget_id).update_expense(expense_id, **fields)
        self._changed(f"{budget_id}: updated expense {expense.expense_id}")
        return expense

    def delete_expense(self, budget_id, expense_id):
        expense = self.get_budget(budget_id).delete_expense(expense_id)
        self._changed(f"{budget_id}: deleted expense {expense.expense_id}")
        return expense
