"""Business logic. Sits between the HTTP routes and the repository.

Routes never touch SQL, and the repository never makes business decisions
(duplicate checks, budget maths, highest category, and so on).
"""

import calendar
from datetime import date

from . import repository as repo
from .validators import (
    CATEGORIES,
    validate_budget_amount,
    validate_expense,
    validate_filters,
    validate_month,
)


class NotFoundError(Exception):
    pass


class DuplicateExpenseError(Exception):
    def __init__(self, existing):
        super().__init__("A matching expense already exists.")
        self.existing = existing


def format_paise(paise):
    """Convert integer paise to an exact rupee string, e.g. 30050 -> '300.50'."""
    sign = "-" if paise < 0 else ""
    paise = abs(paise)
    return f"{sign}{paise // 100}.{paise % 100:02d}"


def to_public(row):
    """Shape a database row for the API (amount as an exact string)."""
    return {
        "id": row["id"],
        "title": row["title"],
        "amount": format_paise(row["amount_paise"]),
        "category": row["category"],
        "expense_date": row["expense_date"],
        "description": row["description"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _allow_duplicate(data):
    return isinstance(data, dict) and data.get("allow_duplicate") is True


# ---------- Expenses ----------

def create_expense(db, data):
    clean = validate_expense(data)
    if not _allow_duplicate(data):
        existing = repo.find_duplicate(db, clean)
        if existing:
            raise DuplicateExpenseError(to_public(existing))
    new_id = repo.insert_expense(db, clean)
    db.commit()
    return to_public(repo.get_expense(db, new_id))


def get_expense(db, expense_id):
    row = repo.get_expense(db, expense_id)
    if row is None:
        raise NotFoundError()
    return to_public(row)


def update_expense(db, expense_id, data):
    if repo.get_expense(db, expense_id) is None:
        raise NotFoundError()
    clean = validate_expense(data)
    if not _allow_duplicate(data):
        existing = repo.find_duplicate(db, clean, exclude_id=expense_id)
        if existing:
            raise DuplicateExpenseError(to_public(existing))
    repo.update_expense(db, expense_id, clean)
    db.commit()
    return to_public(repo.get_expense(db, expense_id))


def delete_expense(db, expense_id):
    if repo.delete_expense(db, expense_id) == 0:
        raise NotFoundError()
    db.commit()


def list_expenses(db, args):
    filters = validate_filters(args)
    return [to_public(row) for row in repo.list_expenses(db, **filters)]


# ---------- Summary and budget ----------

def month_bounds(month):
    year, month_number = (int(part) for part in month.split("-"))
    last_day = calendar.monthrange(year, month_number)[1]
    return f"{month}-01", f"{month}-{last_day:02d}"


def get_summary(db, month=None):
    """Totals for one calendar month, plus the budget status for that month."""
    month = validate_month(month) if month else date.today().strftime("%Y-%m")
    start, end = month_bounds(month)

    totals = {category: 0 for category in CATEGORIES}
    expense_count = 0
    for row in repo.category_totals(db, start, end):
        totals[row["category"]] = row["total_paise"]
        expense_count += row["expense_count"]

    total_spent = sum(totals.values())

    # Every category tied for the top spot is returned, not just the first one.
    highest_categories, highest_amount = [], None
    if total_spent > 0:
        top = max(totals.values())
        highest_categories = [c for c in CATEGORIES if totals[c] == top]
        highest_amount = format_paise(top)

    return {
        "month": month,
        "total_spent": format_paise(total_spent),
        "expense_count": expense_count,
        "by_category": [
            {"category": c, "total": format_paise(totals[c])} for c in CATEGORIES
        ],
        "highest_categories": highest_categories,
        "highest_amount": highest_amount,
        "budget": _budget_status(repo.get_budget(db, month), total_spent),
    }


def _budget_status(budget_row, total_spent):
    if budget_row is None:
        return None
    budget = budget_row["amount_paise"]
    remaining = budget - total_spent
    return {
        "amount": format_paise(budget),
        "spent": format_paise(total_spent),
        "remaining": format_paise(remaining),  # negative once the budget is exceeded
        "exceeded": total_spent > budget,
        "over_by": format_paise(max(0, -remaining)),
        "percent_used": round(total_spent * 100 / budget, 1),
    }


def set_budget(db, month, data):
    month = validate_month(month)
    amount = validate_budget_amount(data)
    repo.upsert_budget(db, month, amount)
    db.commit()
    return get_summary(db, month)


def clear_budget(db, month):
    month = validate_month(month)
    repo.delete_budget(db, month)
    db.commit()
    return get_summary(db, month)
