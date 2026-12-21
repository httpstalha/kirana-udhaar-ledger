from datetime import date, timedelta
import pytest
from udhaarbook.ledger import Ledger
from udhaarbook.models import Customer
from udhaarbook.priority import collection_priority, oldest_first, priority_score
from udhaarbook.risk import recommend_credit_limit, repayment_history, risk_score

D = date(2026, 12, 18)

def make(reliable=True, balance=2000, limit=10000, joined=date(2024, 1, 1)):
    led = Ledger()
    led.add_customer(Customer("C1", "Test", credit_limit=limit, joined_date=joined))
    start = date(2025, 6, 1)
    for i in range(4):
        taken = start + timedelta(days=i * 70)
        led.give_udhaar(f"D{i}", "C1", 3000, taken)
        led.receive_payment(f"P{i}", "C1", 3000,
                            taken + timedelta(days=20 if reliable else 75))
    if balance:
        led.give_udhaar("OPEN", "C1", balance, D - timedelta(days=10))
    return led

def test_reliable_history_on_time_ratio_one():
    h = repayment_history(make(True), "C1")
    assert h["on_time_ratio"] == 1.0 and h["avg_days_late"] == 0

def test_late_history_metrics():
    h = repayment_history(make(False), "C1")
    assert h["on_time_ratio"] == 0.0 and h["avg_days_late"] == 45

def test_no_history_is_none_not_perfect():
    led = Ledger(); led.add_customer(Customer("C1", "New", joined_date=D))
    h = repayment_history(led, "C1")
    assert h["on_time_ratio"] is None and h["allocations"] == 0

def test_reliable_scores_lower_risk_than_late():
    assert risk_score(make(True), "C1", D)["risk_score"] < risk_score(make(False), "C1", D)["risk_score"]

def test_reliable_band_low_and_limit_increase():
    led = make(True)
    assert risk_score(led, "C1", D)["band"] == "low"
    rec = recommend_credit_limit(led, "C1", D)
    assert rec["action"] == "increase" and rec["recommended_limit"] == 12500

def test_late_payer_limit_not_increased():
    rec = recommend_credit_limit(make(False, balance=9000), "C1", D)
    assert rec["action"] in ("reduce", "freeze")
    assert rec["recommended_limit"] < rec["current_limit"]

def test_risk_components_sum_to_score():
    r = risk_score(make(False), "C1", D)
    assert sum(r["components"].values()) == pytest.approx(r["risk_score"], abs=0.05)

def test_risk_score_bounded_0_100():
    led = make(False, balance=50000, limit=1000, joined=D)
    assert 0 <= risk_score(led, "C1", D)["risk_score"] <= 100

def test_new_customer_higher_tenure_component():
    old = risk_score(make(True, joined=date(2020, 1, 1)), "C1", D)
    new = risk_score(make(True, joined=D), "C1", D)
    assert new["components"]["tenure"] > old["components"]["tenure"]

def test_high_utilization_raises_risk():
    low = risk_score(make(True, balance=500), "C1", D)["risk_score"]
    high = risk_score(make(True, balance=9900), "C1", D)["risk_score"]
    assert high > low

def test_priority_score_zero_for_no_balance():
    assert priority_score(0, 90, 90) == 0

@pytest.mark.parametrize("kwargs", [
    dict(balance=20000, risk=50, days_overdue=10),
    dict(balance=5000, risk=90, days_overdue=10),
    dict(balance=5000, risk=50, days_overdue=60),
])
def test_priority_score_monotonic(kwargs):
    base = priority_score(5000, 50, 10)
    assert priority_score(**kwargs) > base

def test_collection_priority_order_and_fields(ledger):
    ledger.give_udhaar("E1", "C1", 1000, D - timedelta(days=5))     # small, current
    ledger.give_udhaar("E2", "C2", 4900, D - timedelta(days=100))   # big, very overdue
    rows = collection_priority(ledger, D)
    assert [r["customer_id"] for r in rows] == ["C2", "C1"]
    assert rows[0]["rank"] == 1 and rows[0]["suggested_tone"] == "firm"
    assert rows[1]["suggested_tone"] == "polite"

def test_collection_priority_excludes_clear_customers(ledger):
    ledger.give_udhaar("E1", "C1", 1000, D)
    ledger.receive_payment("E2", "C1", 1000, D)
    assert collection_priority(ledger, D) == []

def test_collection_priority_limit(ledger):
    ledger.give_udhaar("E1", "C1", 1000, D)
    ledger.give_udhaar("E2", "C2", 1000, D)
    assert len(collection_priority(ledger, D, limit=1)) == 1

def test_oldest_first_baseline(ledger):
    ledger.give_udhaar("E1", "C1", 100, D - timedelta(days=70))
    ledger.give_udhaar("E2", "C2", 9000, D - timedelta(days=10))
    assert oldest_first(ledger, D) == ["C1", "C2"]
    # priority disagrees: big recent balance outranks tiny ancient one
    assert collection_priority(ledger, D)[0]["customer_id"] == "C2"
