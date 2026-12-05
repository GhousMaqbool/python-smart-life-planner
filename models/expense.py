"""Expense model with validated, encapsulated attributes."""
from utils.errors import ValidationError
from utils.validators import validate_amount, validate_date, validate_expense_id


class Expense:
    def __init__(self, expense_id, category, amount, description="", date=None):
        cleaned_id = validate_expense_id(expense_id)
        if cleaned_id is None:
            raise ValidationError("Expense ID is required.")
        self._id = cleaned_id
        self._category = str(category)
        self._amount = validate_amount(amount, "Expense amount")
        self._description = self._clean_description(description)
        self._date = validate_date(date)

    @staticmethod
    def _clean_description(text):
        text = " ".join(str(text or "").split())
        if len(text) > 120:
            raise ValidationError("Description cannot exceed 120 characters.")
        return text

    expense_id = property(lambda self: self._id)
    category = property(lambda self: self._category)
    amount = property(lambda self: self._amount)
    description = property(lambda self: self._description)
    date = property(lambda self: self._date)

    @category.setter
    def category(self, value):
        self._category = str(value)

    @amount.setter
    def amount(self, value):
        self._amount = validate_amount(value, "Expense amount")

    @description.setter
    def description(self, value):
        self._description = self._clean_description(value)

    @date.setter
    def date(self, value):
        self._date = validate_date(value)

    def to_dict(self):
        return {"expense_id": self._id, "category": self._category, "amount": self._amount,
                "description": self._description, "date": self._date}

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValidationError("Expense entry must be an object.")
        missing = [k for k in ("expense_id", "category", "amount", "date") if k not in data]
        if missing:
            raise ValidationError(f"Expense is missing: {', '.join(missing)}.")
        return cls(data["expense_id"], data["category"], data["amount"], data.get("description", ""), data["date"])

    def __repr__(self):
        return f"Expense({self._id}, {self._category}, {self._amount})"
