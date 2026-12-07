from datetime import date

import pytest

from backend.validators import ValidationError, parse_amount, validate_expense

TODAY = date(2026, 12, 5)


def valid_payload(**overrides):
    payload = {
        "title": "Lunch",
        "amount": "250",
        "category": "Food",
        "expense_date": "2026-12-01",
    }
    payload.update(overrides)
    return payload


@pytest.mark.parametrize(
    "value, expected_paise",
    [("250", 25000), ("0.01", 1), ("99.99", 9999), (12.5, 1250), ("12.500", 1250)],
)
def test_parse_amount_valid(value, expected_paise):
    assert parse_amount(value) == expected_paise


@pytest.mark.parametrize(
    "value, message",
    [
        ("0", "greater than zero"),
        ("-10", "greater than zero"),
        ("abc", "must be a number"),
        ("", "required"),
        (None, "required"),
        ("10.555", "at most 2 decimal"),
        ("NaN", "must be a number"),
        (True, "must be a number"),
    ],
)
def test_parse_amount_invalid(value, message):
    with pytest.raises(ValueError, match=message):
        parse_amount(value)


@pytest.mark.parametrize("title", ["", "   ", "\t\n", None])
def test_blank_title_rejected(title):
    with pytest.raises(ValidationError) as exc:
        validate_expense(valid_payload(title=title), today=TODAY)
    assert "title" in exc.value.errors


def test_title_is_trimmed_and_spaces_collapsed():
    clean = validate_expense(valid_payload(title="  Bus    pass  "), today=TODAY)
    assert clean["title"] == "Bus pass"


@pytest.mark.parametrize("bad_date", ["2026-02-30", "2026-13-01", "05-12-2026", "yesterday", ""])
def test_invalid_dates_rejected(bad_date):
    with pytest.raises(ValidationError) as exc:
        validate_expense(valid_payload(expense_date=bad_date), today=TODAY)
    assert "expense_date" in exc.value.errors


def test_future_date_rejected():
    with pytest.raises(ValidationError) as exc:
        validate_expense(valid_payload(expense_date="2026-12-06"), today=TODAY)
    assert "future" in exc.value.errors["expense_date"]


def test_unknown_category_rejected():
    with pytest.raises(ValidationError) as exc:
        validate_expense(valid_payload(category="Gym"), today=TODAY)
    assert "category" in exc.value.errors


def test_empty_description_becomes_none():
    clean = validate_expense(valid_payload(description="   "), today=TODAY)
    assert clean["description"] is None


def test_all_errors_reported_together():
    with pytest.raises(ValidationError) as exc:
        validate_expense({"title": " ", "amount": "0", "category": "x", "expense_date": "bad"}, today=TODAY)
    assert set(exc.value.errors) == {"title", "amount", "category", "expense_date"}
