import pytest

from utils.errors import ValidationError
from utils.validators import (MAX_DAYS, MAX_TRAVELLERS, validate_amount, validate_budget, validate_category_name,
                              validate_choice, validate_date, validate_days, validate_developer_config,
                              validate_email, validate_expense_id, validate_menu_choice, validate_month,
                              validate_nights, validate_travellers)


@pytest.mark.parametrize("value", ["", "   ", "abc", "-5", "0", "-0.5", None, "nan", "inf", True])
def test_budget_rejects_empty_alphabetic_zero_and_negative(value):
    with pytest.raises(ValidationError):
        validate_budget(value)


@pytest.mark.parametrize("value,expected", [("50000", 50000), ("1,50,000", 150000), (2500.5, 2500.5), ("1e3", 1000)])
def test_budget_accepts_valid_numbers(value, expected):
    assert validate_budget(value) == expected


@pytest.mark.parametrize("value", ["", "x", "0", "-2", "2.5", str(MAX_TRAVELLERS + 1)])
def test_travellers_rejects_invalid(value):
    with pytest.raises(ValidationError):
        validate_travellers(value)


@pytest.mark.parametrize("value", ["1", str(MAX_TRAVELLERS)])
def test_travellers_accepts_limits(value):
    assert validate_travellers(value) == int(value)


@pytest.mark.parametrize("value", ["", "abc", "0", "-1", str(MAX_DAYS + 1)])
def test_days_rejects_invalid(value):
    with pytest.raises(ValidationError):
        validate_days(value)


@pytest.mark.parametrize("nights,days,ok", [(0, 1, True), (2, 3, True), (3, 3, True), (4, 3, False), (-1, 3, False), ("x", 3, False)])
def test_nights_must_be_between_zero_and_days(nights, days, ok):
    if ok:
        assert validate_nights(nights, days) == int(nights)
    else:
        with pytest.raises(ValidationError):
            validate_nights(nights, days)


def test_expense_amount_rules():
    assert validate_amount("250") == 250
    for bad in ("-1", "0", "abc", ""):
        with pytest.raises(ValidationError):
            validate_amount(bad)
    assert validate_amount("0", allow_zero=True) == 0


@pytest.mark.parametrize("choice,ok", [("1", True), (" 5 ", True), ("6", False), ("", False), ("abc", False)])
def test_menu_choice(choice, ok):
    if ok:
        assert validate_menu_choice(choice, ["1", "2", "3", "4", "5"]) == choice.strip()
    else:
        with pytest.raises(ValidationError):
            validate_menu_choice(choice, ["1", "2", "3", "4", "5"])


def test_choice_is_case_insensitive_and_rejects_unknown():
    assert validate_choice("premium", ("Budget", "Standard", "Premium")) == "Premium"
    with pytest.raises(ValidationError):
        validate_choice("Luxury", ("Budget", "Standard", "Premium"), "Travel category")


@pytest.mark.parametrize("name", ["", " ", "1abc", "A", "x" * 41, "Bad<script>"])
def test_invalid_category_names(name):
    with pytest.raises(ValidationError):
        validate_category_name(name)


def test_category_name_is_cleaned():
    assert validate_category_name("  Pet   Care ") == "Pet Care"


@pytest.mark.parametrize("value,ok", [("2025-03", True), ("2025-13", False), ("March", False), ("1990-01", False)])
def test_month(value, ok):
    if ok:
        assert validate_month(value) == value
    else:
        with pytest.raises(ValidationError):
            validate_month(value)


@pytest.mark.parametrize("value,ok", [("2025-02-28", True), ("2025-02-30", False), ("28/02/2025", False)])
def test_date(value, ok):
    if ok:
        assert validate_date(value) == value
    else:
        with pytest.raises(ValidationError):
            validate_date(value)


def test_expense_id_normalised_and_optional():
    assert validate_expense_id(" e001 ") == "E001"
    assert validate_expense_id("") is None
    with pytest.raises(ValidationError):
        validate_expense_id("bad id!")


@pytest.mark.parametrize("email,ok", [("a@b.com", True), ("a.b+c@mail.example.pk", True), ("plain", False), ("a@b", False), ("", False)])
def test_email(email, ok):
    if ok:
        assert validate_email(email) == email
    else:
        with pytest.raises(ValidationError):
            validate_email(email)


def test_developer_config_valid(developer):
    cleaned, problems = validate_developer_config(developer)
    assert cleaned == developer and problems == []


@pytest.mark.parametrize("config", [None, [], {}, {"developer_name": "Ali Khan"},
                                    {"developer_name": "Ali Khan", "github_username": "ali", "email": "not-an-email"}])
def test_developer_config_invalid_never_raises(config):
    cleaned, problems = validate_developer_config(config)
    assert problems
    assert set(cleaned) == {"developer_name", "github_username", "email"}


def test_developer_config_flags_template_placeholders():
    _, problems = validate_developer_config({"developer_name": "Your Name", "github_username": "your-github-username",
                                             "email": "your-email@example.com"})
    assert len(problems) == 3
