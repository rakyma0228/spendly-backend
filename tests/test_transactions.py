from datetime import date
from decimal import Decimal


def transaction_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "title": "  Paycheck  ",
        "amount": "1250.50",
        "type": "income",
        "category": "  Salary  ",
        "date": "2026-11-28",
    }
    payload.update(overrides)
    return payload


def test_health_checks_database(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_root_describes_api(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "message": "Spendly API is running",
        "docs": "/docs",
        "health": "/api/health",
    }


def test_create_read_update_and_delete_transaction(client):
    created = client.post("/api/transactions", json=transaction_payload())

    assert created.status_code == 201
    record = created.json()
    assert record["title"] == "Paycheck"
    assert record["category"] == "Salary"
    assert isinstance(record["amount"], str)
    assert Decimal(record["amount"]) == Decimal("1250.50")
    assert record["date"] == date(2026, 11, 28).isoformat()
    assert "createdAt" in record
    assert "updatedAt" in record

    transaction_id = record["id"]
    fetched = client.get(f"/api/transactions/{transaction_id}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == transaction_id

    updated = client.put(
        f"/api/transactions/{transaction_id}",
        json=transaction_payload(title="Updated paycheck", amount="1400.00"),
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated paycheck"
    assert Decimal(updated.json()["amount"]) == Decimal("1400.00")

    deleted = client.delete(f"/api/transactions/{transaction_id}")
    assert deleted.status_code == 204
    assert deleted.content == b""

    missing = client.get(f"/api/transactions/{transaction_id}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_list_and_summary(client):
    client.post("/api/transactions", json=transaction_payload())
    client.post(
        "/api/transactions",
        json=transaction_payload(title="Groceries", amount="75.25", type="expense", category="Food"),
    )

    listed = client.get("/api/transactions?limit=1")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    summary = client.get("/api/transactions/summary")
    assert summary.status_code == 200
    assert Decimal(summary.json()["income"]) == Decimal("1250.50")
    assert Decimal(summary.json()["expenses"]) == Decimal("75.25")
    assert Decimal(summary.json()["balance"]) == Decimal("1175.25")
    assert summary.json()["transactionCount"] == 2


def test_list_filters_and_daily_summary(client):
    client.post("/api/transactions", json=transaction_payload())
    client.post(
        "/api/transactions",
        json=transaction_payload(
            title="Lunch", amount="18.25", type="expense", category="Dining"
        ),
    )
    client.post(
        "/api/transactions",
        json=transaction_payload(
            title="Yesterday groceries",
            amount="42.00",
            type="expense",
            category="Groceries",
            date="2026-11-27",
        ),
    )

    filtered = client.get(
        "/api/transactions",
        params={"date": "2026-11-28", "type": "expense", "category": "Dining"},
    )
    assert filtered.status_code == 200
    assert [record["title"] for record in filtered.json()] == ["Lunch"]

    summary = client.get("/api/transactions/summary", params={"date": "2026-11-28"})
    assert summary.status_code == 200
    assert Decimal(summary.json()["income"]) == Decimal("1250.50")
    assert Decimal(summary.json()["expenses"]) == Decimal("18.25")
    assert Decimal(summary.json()["balance"]) == Decimal("1232.25")
    assert summary.json()["transactionCount"] == 2


def test_invalid_amount_returns_consistent_validation_error(client):
    response = client.post("/api/transactions", json=transaction_payload(amount="0"))

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"]


def test_missing_transaction_returns_404(client):
    response = client.get("/api/transactions/00000000-0000-0000-0000-000000000001")

    assert response.status_code == 404
    assert response.json()["error"]["message"] == "Transaction not found"
