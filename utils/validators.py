"""Input validation helpers.

Every function either returns a cleaned value or raises ``ValidationError``
with a human-readable message, so menus can simply print the message and
ask again.
"""
import math
import re
from datetime import datetime

from utils.errors import ValidationError

MAX_TRAVELLERS = 50
MAX_DAYS = 30
MAX_BUDGET = 1_000_000_000
MAX_EXPENSE = 1_000_000_000

TRAVEL_CATEGORIES = ("Budget", "Standard", "Premium")
DESTINATION_TYPES = ("Mountains", "Historical Places", "Lakes & Nature", "Any")
TRANSPORT_PREFERENCES = ("Auto", "Bus", "Private Car", "Flight")
ACCOMMODATION_PREFERENCES = ("Auto", "Budget", "Standard", "Premium")

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")
GITHUB_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9 .&'/\-]*$")
EXPENSE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,20}$")

DEVELOPER_PLACEHOLDERS = {"Your Name", "your-github-username", "your-email@example.com"}


def parse_number(value, field="Value"):
    """Convert text/number to int (if whole) or float rounded to 2 decimals."""
    if isinstance(value, bool) or value is None:
        raise ValidationError(f"{field} cannot be empty.")
    if isinstance(value, (int, float)):
        number = value
    elif isinstance(value, str):
        text = value.strip().replace(",", "")
        if not text:
            raise ValidationError(f"{field} cannot be empty.")
        try:
            number = float(text)
        except ValueError:
            raise ValidationError(f"{field} must be a number (got '{value.strip()}').")
    else:
        raise ValidationError(f"{field} must be a number.")
    if math.isnan(number) or math.isinf(number):
        raise ValidationError(f"{field} must be a finite number.")
    return int(number) if float(number).is_integer() else round(float(number), 2)


def validate_amount(value, field="Amount", allow_zero=False, maximum=MAX_EXPENSE):
    """Validate a PKR amount (> 0, or >= 0 when allow_zero)."""
    number = parse_number(value, field)
    if number < 0:
        raise ValidationError(f"{field} cannot be negative.")
    if number == 0 and not allow_zero:
        raise ValidationError(f"{field} must be greater than zero.")
    if number > maximum:
        raise ValidationError(f"{field} cannot exceed PKR {maximum:,}.")
    return number


def validate_budget(value, field="Budget"):
    return validate_amount(value, field, allow_zero=False, maximum=MAX_BUDGET)


def validate_whole_number(value, field, minimum, maximum):
    number = parse_number(value, field)
    if int(number) != number:
        raise ValidationError(f"{field} must be a whole number.")
    number = int(number)
    if number < minimum or number > maximum:
        raise ValidationError(f"{field} must be between {minimum} and {maximum}.")
    return number


def validate_travellers(value):
    return validate_whole_number(value, "Number of travellers", 1, MAX_TRAVELLERS)


def validate_days(value):
    return validate_whole_number(value, "Number of days", 1, MAX_DAYS)


def validate_nights(nights, days):
    """Nights must be 0..days (a zero-night day trip is allowed)."""
    nights = validate_whole_number(nights, "Number of nights", 0, MAX_DAYS)
    if nights > int(days):
        raise ValidationError(f"Nights ({nights}) cannot be greater than days ({days}).")
    return nights


def validate_choice(value, options, field="Option"):
    """Case-insensitive match against ``options``; returns the canonical spelling."""
    if value is None or not str(value).strip():
        raise ValidationError(f"{field} cannot be empty.")
    wanted = str(value).strip().lower()
    for option in options:
        if option.lower() == wanted:
            return option
    raise ValidationError(f"Invalid {field.lower()} '{str(value).strip()}'. Choose from: {', '.join(options)}.")


def validate_menu_choice(choice, valid_options):
    text = str(choice).strip() if choice is not None else ""
    if text not in {str(o) for o in valid_options}:
        raise ValidationError(f"Invalid option '{text}'. Please choose one of: {', '.join(map(str, valid_options))}.")
    return text


def validate_name(value, field="Name", min_len=2, max_len=40):
    """Names for cities, destinations and custom categories."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} cannot be empty.")
    cleaned = " ".join(value.split())
    if len(cleaned) < min_len or len(cleaned) > max_len:
        raise ValidationError(f"{field} must be {min_len}-{max_len} characters long.")
    if not NAME_RE.match(cleaned):
        raise ValidationError(f"{field} must start with a letter and use only letters, numbers, spaces and . & ' / -")
    return cleaned


def validate_category_name(value):
    return validate_name(value, "Category name")


def validate_month(value):
    """Budget month in YYYY-MM format."""
    try:
        parsed = datetime.strptime(str(value).strip(), "%Y-%m")
    except ValueError:
        raise ValidationError("Month must be in YYYY-MM format (e.g. 2025-03).")
    if not 2000 <= parsed.year <= 2100:
        raise ValidationError("Year must be between 2000 and 2100.")
    return parsed.strftime("%Y-%m")


def validate_date(value):
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ValidationError("Date must be a real date in YYYY-MM-DD format.")


def validate_expense_id(value):
    """Return an upper-cased ID, or None when no ID was supplied."""
    if value is None or not str(value).strip():
        return None
    text = str(value).strip()
    if not EXPENSE_ID_RE.match(text):
        raise ValidationError("Expense ID may contain only letters, digits, '-' and '_' (max 20 chars).")
    return text.upper()


def validate_email(value):
    if not isinstance(value, str) or not EMAIL_RE.match(value.strip()):
        raise ValidationError(f"'{value}' is not a valid email address.")
    return value.strip()


def validate_github_username(value):
    if not isinstance(value, str) or not GITHUB_RE.match(value.strip()):
        raise ValidationError(f"'{value}' is not a valid GitHub username.")
    return value.strip()


def validate_developer_config(config):
    """Return ``(cleaned_config, problems)``; never raises.

    Invalid or missing fields are replaced by 'Not configured' so a PDF can
    still be produced, and every issue is listed in ``problems``.
    """
    cleaned = {"developer_name": "Not configured", "github_username": "Not configured", "email": "Not configured"}
    problems = []
    if not isinstance(config, dict):
        return cleaned, ["Developer configuration is missing or not a JSON object."]
    checks = {"developer_name": lambda v: validate_name(v, "Developer name", 2, 60),
              "github_username": validate_github_username, "email": validate_email}
    for key, check in checks.items():
        raw = config.get(key)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            problems.append(f"'{key}' is missing in developer.json.")
            continue
        try:
            cleaned[key] = check(raw)
        except ValidationError as exc:
            problems.append(f"'{key}': {exc}")
            continue
        if cleaned[key] in DEVELOPER_PLACEHOLDERS:
            problems.append(f"'{key}' still contains the template placeholder '{cleaned[key]}'.")
    return cleaned, problems
