from datetime import date, timedelta
import pytest
from udhaarbook.cashflow import cashflow_summary, recovery_probability_30d
from udhaarbook.reminders import format_pkr, reminder_message

D = date(2026, 12, 18)

@pytest.mark.parametrize("amount,text", [(0,"Rs 0"),(5000,"Rs 5,000"),
    (1234567,"Rs 1,234,567"),(1500.5,"Rs 1,500.50")])
def test_format_pkr(amount, text):
    assert format_pkr(amount) == text

def test_polite_reminder_content(ledger):
    ledger.give_udhaar("E1", "C1", 7500, D - timedelta(days=45))
    msg = reminder_message(ledger, "C1", "polite", "Talha Kirana", D)
    assert "Ahmed Raza" in msg["message"] and "Rs 7,500" in msg["message"]
    assert "15 din se overdue" in msg["message"] and "Talha Kirana" in msg["message"]
    assert msg["sent"] is False and msg["phone"] == "0300-1234567"

def test_firm_reminder_stronger_wording(ledger):
    ledger.give_udhaar("E1", "C1", 7500, D - timedelta(days=90))
    msg = reminder_message(ledger, "C1", "firm", "Shop", D)
    assert "aakhri yaad dehani" in msg["message"]
    assert "udhaar band" in msg["message"]

def test_polite_and_firm_differ(ledger):
    ledger.give_udhaar("E1", "C1", 7500, D - timedelta(days=90))
    assert (reminder_message(ledger, "C1", "polite", as_of=D)["message"]
            != reminder_message(ledger, "C1", "firm", as_of=D)["message"])

def test_clear_balance_gets_thank_you(ledger):
    msg = reminder_message(ledger, "C1", "firm", as_of=D)
    assert "khata bilkul clear" in msg["message"] and msg["balance"] == 0

def test_current_balance_no_overdue_claim(ledger):
    ledger.give_udhaar("E1", "C1", 2000, D - timedelta(days=5))
    msg = reminder_message(ledger, "C1", "polite", as_of=D)
    assert "overdue" not in msg["message"]

def test_invalid_tone_rejected(ledger):
    with pytest.raises(ValueError):
        reminder_message(ledger, "C1", "angry", as_of=D)

def test_recovery_probability_decreases_with_risk():
    assert recovery_probability_30d(10, 0) > recovery_probability_30d(90, 0)

def test_recovery_probability_decreases_with_overdue():
    assert recovery_probability_30d(50, 0) > recovery_probability_30d(50, 90)

@pytest.mark.parametrize("risk,days", [(0,0),(100,365),(50,30)])
def test_recovery_probability_bounded(risk, days):
    assert 0.05 <= recovery_probability_30d(risk, days) <= 0.97

def test_cashflow_summary_totals(ledger):
    ledger.give_udhaar("E1", "C1", 10000, D - timedelta(days=60))
    ledger.receive_payment("E2", "C1", 4000, D - timedelta(days=10))
    ledger.give_udhaar("E3", "C2", 3000, D - timedelta(days=5))
    s = cashflow_summary(ledger, D)
    assert s["total_given"] == 13000 and s["total_repaid"] == 4000
    assert s["total_outstanding"] == 9000 and s["overdue_amount"] == 6000
    assert s["current_amount"] == 3000 and s["customers_with_balance"] == 2

def test_cashflow_expected_recovery_ordering(ledger):
    ledger.give_udhaar("E1", "C1", 10000, D - timedelta(days=60))
    s = cashflow_summary(ledger, D)
    assert 0 < s["expected_recovery_7d"] <= s["expected_recovery_30d"] <= s["total_outstanding"]
    assert 0 < s["recovery_rate_30d"] <= 1

def test_cashflow_empty_shop(ledger):
    s = cashflow_summary(ledger, D)
    assert s["total_outstanding"] == 0 and s["expected_recovery_30d"] == 0
    assert s["recovery_rate_30d"] == 0

def test_cashflow_over_limit_and_advance(ledger):
    ledger.give_udhaar("E1", "C2", 6000, D)
    ledger.give_udhaar("E2", "C1", 1000, D)
    ledger.receive_payment("E3", "C1", 1300, D)
    s = cashflow_summary(ledger, D)
    assert s["over_limit_customers"] == 1 and s["advances_held"] == 300
