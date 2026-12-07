import pytest

from backend import create_app


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def add(client):
    """Helper: create an expense and return the JSON response."""

    def _add(title, amount, category, expense_date, **extra):
        payload = {
            "title": title,
            "amount": amount,
            "category": category,
            "expense_date": expense_date,
            **extra,
        }
        response = client.post("/api/expenses", json=payload)
        assert response.status_code == 201, response.get_json()
        return response.get_json()

    return _add
