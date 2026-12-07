"""Data-access layer. This is the only module that contains SQL.

All queries use parameter placeholders (?) so user input is never
concatenated into SQL.
"""

_COLUMNS = (
    "id, title, amount_paise, category, expense_date, description, created_at, updated_at"
)


def insert_expense(db, expense):
    cursor = db.execute(
        "INSERT INTO expenses (title, amount_paise, category, expense_date, description) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            expense["title"],
            expense["amount_paise"],
            expense["category"],
            expense["expense_date"],
            expense["description"],
        ),
    )
    return cursor.lastrowid


def get_expense(db, expense_id):
    row = db.execute(
        f"SELECT {_COLUMNS} FROM expenses WHERE id = ?", (expense_id,)
    ).fetchone()
    return dict(row) if row else None


def update_expense(db, expense_id, expense):
    """Update in place (same id), so editing can never create a second record."""
    cursor = db.execute(
        "UPDATE expenses SET title = ?, amount_paise = ?, category = ?, expense_date = ?, "
        "description = ?, updated_at = datetime('now') WHERE id = ?",
        (
            expense["title"],
            expense["amount_paise"],
            expense["category"],
            expense["expense_date"],
            expense["description"],
            expense_id,
        ),
    )
    return cursor.rowcount


def delete_expense(db, expense_id):
    return db.execute("DELETE FROM expenses WHERE id = ?", (expense_id,)).rowcount


def _escape_like(text):
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_expenses(db, category=None, search=None, start_date=None, end_date=None):
    """Return expenses matching the filters, most recent date first."""
    clauses, params = [], []
    if category:
        clauses.append("category = ?")
        params.append(category)
    if search:
        # LIKE is case-insensitive for English letters in SQLite.
        clauses.append("title LIKE ? ESCAPE '\\'")
        params.append(f"%{_escape_like(search)}%")
    if start_date:
        clauses.append("expense_date >= ?")
        params.append(start_date)
    if end_date:
        clauses.append("expense_date <= ?")
        params.append(end_date)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = db.execute(
        f"SELECT {_COLUMNS} FROM expenses {where} ORDER BY expense_date DESC, id DESC",
        params,
    ).fetchall()
    return [dict(row) for row in rows]


def find_duplicate(db, expense, exclude_id=None):
    """Find an expense with the same title (any case), amount, category and date."""
    row = db.execute(
        f"SELECT {_COLUMNS} FROM expenses "
        "WHERE lower(title) = lower(?) AND amount_paise = ? AND category = ? "
        "AND expense_date = ? AND (? IS NULL OR id != ?) LIMIT 1",
        (
            expense["title"],
            expense["amount_paise"],
            expense["category"],
            expense["expense_date"],
            exclude_id,
            exclude_id,
        ),
    ).fetchone()
    return dict(row) if row else None


def category_totals(db, start_date, end_date):
    """Sum and count expenses per category between two dates (inclusive)."""
    rows = db.execute(
        "SELECT category, SUM(amount_paise) AS total_paise, COUNT(*) AS expense_count "
        "FROM expenses WHERE expense_date BETWEEN ? AND ? GROUP BY category",
        (start_date, end_date),
    ).fetchall()
    return [dict(row) for row in rows]


def get_budget(db, month):
    row = db.execute(
        "SELECT month, amount_paise FROM budgets WHERE month = ?", (month,)
    ).fetchone()
    return dict(row) if row else None


def upsert_budget(db, month, amount_paise):
    db.execute(
        "INSERT INTO budgets (month, amount_paise) VALUES (?, ?) "
        "ON CONFLICT(month) DO UPDATE SET amount_paise = excluded.amount_paise",
        (month, amount_paise),
    )


def delete_budget(db, month):
    return db.execute("DELETE FROM budgets WHERE month = ?", (month,)).rowcount
