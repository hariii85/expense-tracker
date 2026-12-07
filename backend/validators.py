"""Input validation and parsing.

Every value coming from the client passes through here before it reaches
the business logic or the database. Money is converted to integer paise so
that no floating-point arithmetic is ever used for amounts.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

CATEGORIES = ("Food", "Travel", "Shopping", "Bills", "Entertainment", "Others")

MAX_TITLE_LENGTH = 100
MAX_DESCRIPTION_LENGTH = 500
MAX_AMOUNT = Decimal("10000000")  # ₹1 crore, a sanity limit for a student budget app
EARLIEST_DATE = date(2000, 1, 1)

_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_AMOUNT_PATTERN = re.compile(r"^\d+(\.\d+)?$")  # plain digits only: no "1e2", "+5" or "1,200"
_TWO_PLACES = Decimal("0.01")
MIN_YEAR, MAX_YEAR = 2000, 2100


class ValidationError(Exception):
    """Raised when client input is invalid. `errors` maps field name -> message."""

    def __init__(self, errors):
        super().__init__("Validation failed")
        self.errors = errors


def parse_amount(value):
    """Parse a rupee amount (string or number) into integer paise.

    Raises ValueError with a user-friendly message if the value is invalid.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError("Amount is required.")
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("Amount must be a number.")
    text = str(value).strip()
    if isinstance(value, str) and not _AMOUNT_PATTERN.match(text):
        if text.startswith("-"):
            raise ValueError("Amount must be greater than zero.")
        raise ValueError("Amount must be a number, like 250 or 99.50.")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise ValueError("Amount must be a number.") from None
    if not amount.is_finite():
        raise ValueError("Amount must be a number.")
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    if amount != amount.quantize(_TWO_PLACES):
        raise ValueError("Amount can have at most 2 decimal places.")
    if amount > MAX_AMOUNT:
        raise ValueError("Amount is too large.")
    return int(amount * 100)


def parse_date(value, label="Date"):
    """Parse a strict YYYY-MM-DD string into a date. Rejects impossible dates like 2026-02-30."""
    if value is None or not str(value).strip():
        raise ValueError(f"{label} is required.")
    text = str(value).strip()
    if not _DATE_PATTERN.match(text):
        raise ValueError(f"{label} must be a valid date in YYYY-MM-DD format.")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{label} is not a real calendar date.") from None


def validate_expense(data, today=None):
    """Validate an expense payload and return a cleaned dict ready for storage."""
    if not isinstance(data, dict):
        raise ValidationError({"_": "Request body must be a JSON object."})

    today = today or date.today()
    errors, clean = {}, {}

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors["title"] = "Title cannot be empty."
    else:
        title = " ".join(title.split())  # trim and collapse repeated spaces
        if len(title) > MAX_TITLE_LENGTH:
            errors["title"] = f"Title must be at most {MAX_TITLE_LENGTH} characters."
        else:
            clean["title"] = title

    try:
        clean["amount_paise"] = parse_amount(data.get("amount"))
    except ValueError as exc:
        errors["amount"] = str(exc)

    category = data.get("category")
    if category not in CATEGORIES:
        errors["category"] = "Choose one of: " + ", ".join(CATEGORIES) + "."
    else:
        clean["category"] = category

    try:
        expense_date = parse_date(data.get("expense_date"), "Expense date")
        if expense_date > today:
            errors["expense_date"] = "Expense date cannot be in the future."
        elif expense_date < EARLIEST_DATE:
            errors["expense_date"] = "Expense date is too far in the past."
        else:
            clean["expense_date"] = expense_date.isoformat()
    except ValueError as exc:
        errors["expense_date"] = str(exc)

    description = data.get("description")
    if description is None:
        clean["description"] = None
    elif not isinstance(description, str):
        errors["description"] = "Description must be text."
    else:
        description = description.strip()
        if len(description) > MAX_DESCRIPTION_LENGTH:
            errors["description"] = (
                f"Description must be at most {MAX_DESCRIPTION_LENGTH} characters."
            )
        else:
            clean["description"] = description or None

    if errors:
        raise ValidationError(errors)
    return clean


def validate_month(value):
    """Validate a YYYY-MM month string."""
    text = (value or "").strip()
    if not _MONTH_PATTERN.match(text):
        raise ValidationError({"month": "Month must be in YYYY-MM format."})
    if not MIN_YEAR <= int(text[:4]) <= MAX_YEAR:
        raise ValidationError({"month": f"Year must be between {MIN_YEAR} and {MAX_YEAR}."})
    return text


def validate_budget_amount(data):
    """Validate a budget payload {"amount": ...} and return paise."""
    if not isinstance(data, dict):
        raise ValidationError({"_": "Request body must be a JSON object."})
    try:
        return parse_amount(data.get("amount"))
    except ValueError as exc:
        raise ValidationError({"amount": str(exc)}) from None


def validate_filters(args):
    """Validate list filters from the query string. Empty values mean 'no filter'."""
    errors, filters = {}, {}

    category = (args.get("category") or "").strip()
    if category:
        if category not in CATEGORIES:
            errors["category"] = "Unknown category."
        else:
            filters["category"] = category

    search = (args.get("search") or "").strip()
    if search:
        filters["search"] = search[:MAX_TITLE_LENGTH]

    for key, label in (("start_date", "Start date"), ("end_date", "End date")):
        raw = (args.get(key) or "").strip()
        if raw:
            try:
                filters[key] = parse_date(raw, label).isoformat()
            except ValueError as exc:
                errors[key] = str(exc)

    if (
        "start_date" in filters
        and "end_date" in filters
        and filters["start_date"] > filters["end_date"]
    ):
        errors["end_date"] = "End date cannot be before start date."

    if errors:
        raise ValidationError(errors)
    return filters
