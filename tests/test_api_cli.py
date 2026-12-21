import json
import pytest
from fastapi.testclient import TestClient
from udhaarbook import api
from udhaarbook.cli import main
from udhaarbook.ledger import Ledger

@pytest.fixture
def client():
    api.ledger = Ledger()
    return TestClient(api.app)

def seed(client):
    assert client.post("/customers", json={"id": "C1", "name": "Ahmed Raza",
        "phone": "0300-1234567", "credit_limit": 10000,
        "joined_date": "2025-01-01"}).status_code == 201
    assert client.post("/entries", json={"id": "E1", "customer_id": "C1",
        "kind": "debit", "amount": 8000, "entry_date": "2026-10-01"}).status_code == 201

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"

def test_create_customer_and_entry_balance(client):
    seed(client)
    r = client.post("/entries", json={"id": "E2", "customer_id": "C1", "kind": "credit",
                                      "amount": 3000, "entry_date": "2026-11-01"})
    assert r.json()["balance"] == 5000

def test_duplicate_customer_422(client):
    seed(client)
    assert client.post("/customers", json={"id": "C1", "name": "Copy"}).status_code == 422

def test_entry_unknown_customer_422(client):
    r = client.post("/entries", json={"id": "E9", "customer_id": "NOPE", "kind": "debit",
                                      "amount": 100, "entry_date": "2026-11-01"})
    assert r.status_code == 422

def test_negative_amount_422(client):
    seed(client)
    r = client.post("/entries", json={"id": "E9", "customer_id": "C1", "kind": "debit",
                                      "amount": -5, "entry_date": "2026-11-01"})
    assert r.status_code == 422

def test_customer_detail_aging_risk_limit(client):
    seed(client)
    detail = client.get("/customers/C1", params={"as_of": "2026-12-18"}).json()
    assert detail["totals"]["balance"] == 8000
    assert detail["aging"]["buckets"]["31-60"] == 8000  # due 2026-10-31, 48d overdue
    assert 0 <= detail["risk"]["risk_score"] <= 100
    assert detail["credit_limit_recommendation"]["action"] in (
        "increase", "keep", "reduce", "freeze")

def test_unknown_customer_404_or_422(client):
    assert client.get("/customers/NOPE").status_code in (404, 422)

def test_reminder_endpoint_text_only(client):
    seed(client)
    r = client.post("/reminders", json={"customer_id": "C1", "tone": "polite",
                                        "as_of": "2026-12-18"})
    body = r.json()
    assert "Rs 8,000" in body["message"] and body["sent"] is False

def test_summary_and_priority_endpoints(client):
    seed(client)
    s = client.get("/summary", params={"as_of": "2026-12-18"}).json()
    assert s["total_outstanding"] == 8000
    p = client.get("/collection-priority", params={"as_of": "2026-12-18"}).json()
    assert p["priority"][0]["customer_id"] == "C1"

def test_demo_load_and_dashboard(client):
    r = client.post("/demo/load", params={"seed": 42, "customers": 10})
    assert r.json()["customers"] == 10
    d = client.get("/dashboard").json()
    assert d["summary"]["customers"] == 10 and len(d["reminders"]) == len(d["collection_priority"])

def test_csv_import_export_endpoints(client):
    csv_text = ("customer_id,customer_name,phone,credit_limit,joined_date,area,"
                "entry_id,kind,amount,date,due_date,note\n"
                "C1,Ahmed,,10000,2025-01-01,,E1,debit,4000,2026-11-01,,\n")
    assert client.post("/import/csv", json={"csv_text": csv_text}).json()["customers"] == 1
    assert "Ahmed" in client.get("/export/csv").text
    assert "risk_score" in client.get("/export/balances.csv").text

def test_cli_demo(capsys):
    assert main(["demo", "--seed", "42"]) == 0
    assert "Total outstanding" in capsys.readouterr().out

def test_cli_summary_json(capsys):
    assert main(["summary", "--seed", "42", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["customers"] == 30 and data["total_outstanding"] > 0

def test_cli_priority_json(capsys):
    assert main(["priority", "--seed", "42", "--limit", "3", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert len(rows) == 3 and rows[0]["rank"] == 1

def test_cli_reminder(capsys):
    assert main(["reminder", "C001", "--tone", "firm", "--seed", "42"]) == 0
    assert "Assalam-o-Alaikum" in capsys.readouterr().out

def test_cli_customer_unknown_returns_2(capsys):
    assert main(["customer", "NOPE", "--seed", "42"]) == 2

def test_cli_export_balances(capsys):
    assert main(["export", "--balances", "--seed", "42"]) == 0
    assert "risk_score" in capsys.readouterr().out
