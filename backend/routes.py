"""HTTP layer: turns requests into service calls and results into JSON."""

from flask import Blueprint, jsonify, request

from . import services
from .db import get_db
from .validators import CATEGORIES, ValidationError

api = Blueprint("api", __name__, url_prefix="/api")


def _json_body():
    data = request.get_json(silent=True)
    if data is None:
        raise ValidationError({"_": "Request body must be valid JSON."})
    return data


# ---------- Error handling ----------

@api.errorhandler(ValidationError)
def handle_validation_error(err):
    return jsonify(
        error="validation_error",
        message="Please fix the highlighted fields.",
        fields=err.errors,
    ), 400


@api.errorhandler(services.NotFoundError)
def handle_not_found(_err):
    return jsonify(error="not_found", message="Expense not found."), 404


@api.errorhandler(services.DuplicateExpenseError)
def handle_duplicate(err):
    return jsonify(
        error="duplicate",
        message="An expense with the same title, amount, category and date already exists.",
        existing=err.existing,
    ), 409


# ---------- Routes ----------

@api.get("/categories")
def list_categories():
    return jsonify(list(CATEGORIES))


@api.get("/expenses")
def list_expenses():
    return jsonify(services.list_expenses(get_db(), request.args))


@api.post("/expenses")
def create_expense():
    return jsonify(services.create_expense(get_db(), _json_body())), 201


@api.get("/expenses/<int:expense_id>")
def get_expense(expense_id):
    return jsonify(services.get_expense(get_db(), expense_id))


@api.put("/expenses/<int:expense_id>")
def update_expense(expense_id):
    return jsonify(services.update_expense(get_db(), expense_id, _json_body()))


@api.delete("/expenses/<int:expense_id>")
def delete_expense(expense_id):
    services.delete_expense(get_db(), expense_id)
    return "", 204


@api.get("/summary")
def get_summary():
    return jsonify(services.get_summary(get_db(), request.args.get("month")))


@api.put("/budget/<month>")
def set_budget(month):
    return jsonify(services.set_budget(get_db(), month, _json_body()))


@api.delete("/budget/<month>")
def clear_budget(month):
    return jsonify(services.clear_budget(get_db(), month))
