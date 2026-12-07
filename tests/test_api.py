from datetime import date, timedelta

from backend import create_app

MONTH = "2026-11"


def summary(client, month=MONTH):
    response = client.get(f"/api/summary?month={month}")
    assert response.status_code == 200
    return response.get_json()


def category_total(data, category):
    return next(c["total"] for c in data["by_category"] if c["category"] == category)


# ---------- The ₹5,000 scenario from the assignment ----------

def test_assignment_scenario(client, add):
    client.put(f"/api/budget/{MONTH}", json={"amount": "5000"})
    lunch = add("Lunch", "250", "Food", "2026-11-03")
    add("Bus Pass", "800", "Travel", "2026-11-01")
    movie = add("Movie", "350", "Entertainment", "2026-11-05")
    add("Groceries", "1200", "Food", "2026-11-06")
    add("Internet", "700", "Bills", "2026-11-02")

    s = summary(client)
    assert s["total_spent"] == "3300.00"
    assert s["expense_count"] == 5
    assert s["budget"]["remaining"] == "1700.00"
    assert category_total(s, "Food") == "1450.00"
    assert category_total(s, "Travel") == "800.00"
    assert category_total(s, "Entertainment") == "350.00"
    assert category_total(s, "Bills") == "700.00"
    assert s["highest_categories"] == ["Food"]
    assert s["budget"]["exceeded"] is False

    # Scenario 1: lunch changes from 250 to 300
    response = client.put(
        f"/api/expenses/{lunch['id']}",
        json={"title": "Lunch", "amount": "300", "category": "Food", "expense_date": "2026-11-03"},
    )
    assert response.status_code == 200
    s = summary(client)
    assert s["total_spent"] == "3350.00"
    assert s["expense_count"] == 5  # edited, not duplicated
    assert category_total(s, "Food") == "1500.00"
    assert s["budget"]["remaining"] == "1650.00"

    # Scenario 2: delete the movie
    assert client.delete(f"/api/expenses/{movie['id']}").status_code == 204
    s = summary(client)
    assert s["total_spent"] == "3000.00"
    assert s["expense_count"] == 4
    assert category_total(s, "Entertainment") == "0.00"
    assert s["budget"]["remaining"] == "2000.00"

    # Scenario 3: add ₹3,000, exceeding the budget
    add("New phone", "3000", "Shopping", "2026-11-10")
    s = summary(client)
    assert s["total_spent"] == "6000.00"
    assert s["expense_count"] == 5
    assert s["budget"]["exceeded"] is True
    assert s["budget"]["remaining"] == "-1000.00"
    assert s["budget"]["over_by"] == "1000.00"
    assert s["highest_categories"] == ["Shopping"]
    assert s["highest_amount"] == "3000.00"


# ---------- Business rules ----------

def test_decimal_amounts_are_exact(client, add):
    add("Chai", "0.10", "Food", "2026-11-01")
    add("Biscuit", "0.20", "Food", "2026-11-02")
    for day in ("03", "04", "05"):
        add(f"Snack {day}", "99.99", "Food", f"2026-11-{day}")
    s = summary(client)
    assert s["total_spent"] == "300.27"  # 0.30 + 299.97, no float drift


def test_rejects_zero_negative_and_blank(client):
    base = {"title": "X", "amount": "10", "category": "Food", "expense_date": "2026-11-01"}
    for override in ({"amount": "0"}, {"amount": "-5"}, {"title": "    "}, {"expense_date": "2026-02-30"}):
        response = client.post("/api/expenses", json={**base, **override})
        assert response.status_code == 400
        assert response.get_json()["error"] == "validation_error"
    assert client.get("/api/expenses").get_json() == []


def test_future_date_rejected(client):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    response = client.post(
        "/api/expenses",
        json={"title": "X", "amount": "10", "category": "Food", "expense_date": tomorrow},
    )
    assert response.status_code == 400
    assert "expense_date" in response.get_json()["fields"]


def test_invalid_json_body(client):
    response = client.post("/api/expenses", data="not json", content_type="application/json")
    assert response.status_code == 400


def test_duplicate_needs_confirmation(client, add):
    payload = {"title": "Lunch", "amount": "250", "category": "Food", "expense_date": "2026-11-03"}
    add(**payload)
    response = client.post("/api/expenses", json={**payload, "title": "LUNCH"})
    assert response.status_code == 409
    assert response.get_json()["existing"]["title"] == "Lunch"

    response = client.post("/api/expenses", json={**payload, "allow_duplicate": True})
    assert response.status_code == 201
    assert len(client.get("/api/expenses").get_json()) == 2


def test_editing_keeps_same_id_and_count(client, add):
    exp = add("Lunch", "250", "Food", "2026-11-03")
    client.put(
        f"/api/expenses/{exp['id']}",
        json={"title": "Lunch (canteen)", "amount": "260.50", "category": "Food", "expense_date": "2026-11-03"},
    )
    expenses = client.get("/api/expenses").get_json()
    assert len(expenses) == 1
    assert expenses[0]["id"] == exp["id"]
    assert expenses[0]["amount"] == "260.50"


def test_edit_without_changes_is_not_flagged_as_duplicate(client, add):
    exp = add("Lunch", "250", "Food", "2026-11-03")
    response = client.put(
        f"/api/expenses/{exp['id']}",
        json={"title": "Lunch", "amount": "250", "category": "Food", "expense_date": "2026-11-03"},
    )
    assert response.status_code == 200


def test_edit_and_delete_missing_expense_return_404(client):
    payload = {"title": "X", "amount": "10", "category": "Food", "expense_date": "2026-11-01"}
    assert client.put("/api/expenses/999", json=payload).status_code == 404
    assert client.delete("/api/expenses/999").status_code == 404


def test_empty_state(client):
    assert client.get("/api/expenses").get_json() == []
    s = summary(client)
    assert s["total_spent"] == "0.00"
    assert s["expense_count"] == 0
    assert s["highest_categories"] == []
    assert s["budget"] is None


def test_budget_reduced_below_spent(client, add):
    client.put(f"/api/budget/{MONTH}", json={"amount": "5000"})
    add("Rent share", "4000", "Bills", "2026-11-01")
    response = client.put(f"/api/budget/{MONTH}", json={"amount": "3000"})
    budget = response.get_json()["budget"]
    assert budget["exceeded"] is True
    assert budget["remaining"] == "-1000.00"
    assert budget["over_by"] == "1000.00"


def test_budget_exactly_used_is_not_exceeded(client, add):
    client.put(f"/api/budget/{MONTH}", json={"amount": "1000"})
    add("Books", "1000", "Shopping", "2026-11-01")
    budget = summary(client)["budget"]
    assert budget["remaining"] == "0.00"
    assert budget["exceeded"] is False


def test_budget_validation(client):
    assert client.put(f"/api/budget/{MONTH}", json={"amount": "0"}).status_code == 400
    assert client.put("/api/budget/2026-13", json={"amount": "100"}).status_code == 400


def test_highest_category_tie(client, add):
    add("Bus", "500", "Travel", "2026-11-01")
    add("Dinner", "500", "Food", "2026-11-02")
    assert summary(client)["highest_categories"] == ["Food", "Travel"]


def test_summary_only_counts_selected_month(client, add):
    add("October lunch", "100", "Food", "2026-10-31")
    add("November lunch", "200", "Food", "2026-11-01")
    assert summary(client)["total_spent"] == "200.00"


# ---------- Listing, filtering, searching ----------

def test_list_is_most_recent_first(client, add):
    add("Old", "10", "Food", "2026-11-01")
    add("Newest", "10", "Food", "2026-11-20")
    add("Middle", "10", "Food", "2026-11-10")
    titles = [e["title"] for e in client.get("/api/expenses").get_json()]
    assert titles == ["Newest", "Middle", "Old"]


def test_filters(client, add):
    add("Lunch", "250", "Food", "2026-11-03")
    add("Bus Pass", "800", "Travel", "2026-11-01")
    add("Team lunch", "400", "Food", "2026-11-15")

    by_category = client.get("/api/expenses?category=Travel").get_json()
    assert [e["title"] for e in by_category] == ["Bus Pass"]

    by_search = client.get("/api/expenses?search=LUNCH").get_json()
    assert {e["title"] for e in by_search} == {"Lunch", "Team lunch"}

    by_range = client.get("/api/expenses?start_date=2026-11-02&end_date=2026-11-10").get_json()
    assert [e["title"] for e in by_range] == ["Lunch"]

    combined = client.get("/api/expenses?category=Food&search=team").get_json()
    assert [e["title"] for e in combined] == ["Team lunch"]


def test_search_treats_wildcards_literally(client, add):
    add("Lunch", "250", "Food", "2026-11-03")
    assert client.get("/api/expenses?search=%25").get_json() == []


def test_invalid_filters(client):
    assert client.get("/api/expenses?start_date=2026-11-10&end_date=2026-11-01").status_code == 400
    assert client.get("/api/expenses?category=Gym").status_code == 400


# ---------- Hardening (added after code review) ----------

def test_rejects_scientific_and_signed_amounts(client):
    base = {"title": "X", "category": "Food", "expense_date": "2026-11-01"}
    for amount in ("1e2", "+5", "1,200", " ", "0x10"):
        response = client.post("/api/expenses", json={**base, "amount": amount})
        assert response.status_code == 400, amount
    assert client.get("/api/expenses").get_json() == []


def test_month_year_must_be_realistic(client):
    assert client.get("/api/summary?month=0000-01").status_code == 400
    assert client.put("/api/budget/1999-12", json={"amount": "100"}).status_code == 400
    assert client.get("/api/summary?month=2026-12").status_code == 200


def test_api_errors_are_always_json(client):
    for response in (
        client.get("/api/does-not-exist"),
        client.patch("/api/expenses/1", json={}),
        client.delete("/api/expenses/abc"),
    ):
        assert response.status_code in (404, 405)
        assert response.is_json
        assert "message" in response.get_json()


def test_oversized_body_rejected(client):
    huge = '{"title": "' + "a" * 100_000 + '"}'
    response = client.post("/api/expenses", data=huge, content_type="application/json")
    assert response.status_code == 413
    assert response.is_json


def test_html_in_title_is_stored_as_plain_text(client, add):
    exp = add("<script>alert(1)</script>", "10", "Others", "2026-11-01")
    assert exp["title"] == "<script>alert(1)</script>"  # frontend renders it with textContent


# ---------- Persistence ----------

def test_data_survives_restart(tmp_path):
    db_path = str(tmp_path / "persist.db")
    first = create_app({"TESTING": True, "DATABASE": db_path}).test_client()
    first.post(
        "/api/expenses",
        json={"title": "Lunch", "amount": "250", "category": "Food", "expense_date": "2026-11-03"},
    )
    first.put(f"/api/budget/{MONTH}", json={"amount": "5000"})

    restarted = create_app({"TESTING": True, "DATABASE": db_path}).test_client()
    expenses = restarted.get("/api/expenses").get_json()
    assert [e["title"] for e in expenses] == ["Lunch"]
    assert restarted.get(f"/api/summary?month={MONTH}").get_json()["budget"]["amount"] == "5000.00"
