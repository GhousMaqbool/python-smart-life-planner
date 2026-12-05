"""Console menu for the Monthly Budget Manager module."""
from models.budget import BUDGET_TYPES
from services.report_generator import ReportGenerator
from utils.calculations import format_pkr
from utils.errors import PDFGenerationError, SmartPlannerError
from utils.validators import (validate_amount, validate_budget, validate_category_name, validate_choice,
                              validate_date, validate_month)


class BudgetMenu:
    def __init__(self, prompter, manager, pdf_generator):
        self.ui, self.manager, self.pdf = prompter, manager, pdf_generator
        self.reporter = ReportGenerator()
        self.current_id = None

    def run(self):
        options = [("1", "Create a monthly budget"), ("2", "Select a saved budget"), ("3", "Manage categories"),
                   ("4", "Manage expenses"), ("5", "View summary report"), ("6", "Confirm & generate PDF"),
                   ("7", "Back to main menu")]
        actions = {"1": self.create, "2": self.select, "3": self.categories, "4": self.expenses,
                   "5": self.report, "6": self.confirm_and_pdf}
        while True:
            title = f"Monthly Budget Manager" + (f" [{self.current_id}]" if self.current_id else "")
            choice = self.ui.menu(title, options)
            if choice == "7":
                return
            try:
                if choice in ("3", "4", "5", "6") and not self._budget():
                    continue
                actions[choice]()
            except SmartPlannerError as exc:
                self.ui.say(f"  ! {exc}")

    def _budget(self):
        if self.current_id is None:
            self.ui.say("Create or select a budget first.")
            return None
        return self.manager.get_budget(self.current_id)

    def create(self):
        month = self.ui.ask_valid("Budget month (YYYY-MM): ", validate_month)
        types = list(BUDGET_TYPES)
        btype = self.ui.ask_valid(f"Budget type ({' / '.join(types)}): ", validate_choice, types, "Budget type")
        total = self.ui.ask_valid("Total monthly available amount (PKR): ", validate_budget)
        budget = self.manager.create_budget(month, btype, total)
        self.current_id = budget.budget_id
        self.ui.say(f"Created {budget.budget_type} budget for {budget.month} with default categories.")
        if self.ui.confirm("Set planned amounts now?"):
            for name in budget.categories:
                planned = self.ui.ask_valid(f"  Planned for {name} [0]: ", validate_amount, "Planned amount",
                                            allow_zero=True, default=0)
                self.manager.set_planned(budget.budget_id, name, planned)
            if budget.over_allocated:
                self.ui.say(f"  ! Warning: planned amounts exceed the available amount by {format_pkr(budget.over_allocated)}.")

    def select(self):
        budgets = self.manager.list_budgets()
        if not budgets:
            self.ui.say("No saved budgets yet.")
            return
        for i, b in enumerate(budgets, 1):
            self.ui.say(f"  {i}. {b.month} - {b.budget_type} - {format_pkr(b.total_amount)}")
        valid = [str(i) for i in range(1, len(budgets) + 1)]
        index = int(self.ui.ask_valid("Select number: ", validate_choice, valid, "Selection"))
        self.current_id = budgets[index - 1].budget_id

    def categories(self):
        budget = self._budget()
        choice = self.ui.menu("Categories", [("1", "Add custom category"), ("2", "Set planned amount"),
                                            ("3", "Rename category"), ("4", "Remove category"), ("5", "List"), ("6", "Back")])
        if choice == "1":
            name = self.ui.ask_valid("Category name: ", validate_category_name)
            planned = self.ui.ask_valid("Planned amount [0]: ", validate_amount, "Planned amount", allow_zero=True, default=0)
            self.manager.add_category(self.current_id, name, planned)
        elif choice == "2":
            name = self.ui.ask("Category: ")
            planned = self.ui.ask_valid("Planned amount: ", validate_amount, "Planned amount", allow_zero=True)
            self.manager.set_planned(self.current_id, name, planned)
            if budget.over_allocated:
                self.ui.say(f"  ! Warning: planned amounts exceed the available amount by {format_pkr(budget.over_allocated)}.")
        elif choice == "3":
            name = self.ui.ask("Category to rename: ")
            self.manager.update_category(self.current_id, name, new_name=self.ui.ask_valid("New name: ", validate_category_name))
        elif choice == "4":
            self.manager.remove_category(self.current_id, self.ui.ask("Category to remove: "))
        elif choice == "5":
            for name, planned in budget.categories.items():
                self.ui.say(f"  {name:<28}{format_pkr(planned):>14}")
        if choice in ("1", "2", "3", "4"):
            self.ui.say("Done.")

    def _show_expenses(self, expenses):
        if not expenses:
            self.ui.say("No expense records.")
        for e in expenses:
            self.ui.say(f"  {e.expense_id:<6}{e.date}  {e.category:<26}{format_pkr(e.amount):>14}  {e.description}")

    def expenses(self):
        budget = self._budget()
        choice = self.ui.menu("Expenses", [("1", "Record expense"), ("2", "Update expense"), ("3", "Delete expense"),
                                          ("4", "View all expenses"), ("5", "View by category"), ("6", "Back")])
        if choice == "1":
            category = self.ui.ask(f"Category ({', '.join(budget.categories)}): ")
            amount = self.ui.ask_valid("Amount (PKR): ", validate_amount, "Expense amount")
            description = self.ui.ask("Description: ")
            date = self.ui.ask(f"Date YYYY-MM-DD [default in {budget.month}]: ").strip() or None
            expense = self.manager.add_expense(self.current_id, category, amount, description, date)
            self.ui.say(f"Recorded expense {expense.expense_id}.")
        elif choice == "2":
            expense_id = self.ui.ask("Expense ID: ")
            fields = {}
            if (v := self.ui.ask("New category (Enter to keep): ").strip()):
                fields["category"] = v
            if (v := self.ui.ask("New amount (Enter to keep): ").strip()):
                fields["amount"] = validate_amount(v, "Expense amount")
            if (v := self.ui.ask("New description (Enter to keep): ").strip()):
                fields["description"] = v
            if (v := self.ui.ask("New date (Enter to keep): ").strip()):
                fields["date"] = validate_date(v)
            self.manager.update_expense(self.current_id, expense_id, **fields)
            self.ui.say("Expense updated.")
        elif choice == "3":
            self.manager.delete_expense(self.current_id, self.ui.ask("Expense ID to delete: "))
            self.ui.say("Expense deleted.")
        elif choice == "4":
            self._show_expenses(budget.expenses)
        elif choice == "5":
            for category, items in budget.expenses_by_category().items():
                self.ui.say(f"\n{category} - total {format_pkr(sum(e.amount for e in items))}")
                self._show_expenses(items)
            if not budget.expenses:
                self.ui.say("No expense records.")

    def report(self):
        self.ui.say("\n" + self.reporter.budget_text(self._budget()))

    def confirm_and_pdf(self):
        budget = self._budget()
        self.report()
        if not self.ui.confirm("\nConfirm this budget report?"):
            self.ui.say("Not confirmed - no PDF was generated.")
            return
        self.manager.save()
        try:
            self.ui.say(f"PDF saved to: {self.pdf.generate_budget_pdf(budget, confirmed=True)}")
        except PDFGenerationError as exc:
            self.ui.say(f"  ! {exc}")
