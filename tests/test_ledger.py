from datetime import date, timedelta
import pytest
from udhaarbook.ledger import Ledger, bucket_for
from udhaarbook.models import Customer, Entry

D = date(2026, 12, 18)

@pytest.mark.parametrize("days,bucket", [(-5,"current"),(0,"current"),(1,"0-7"),(7,"0-7"),
    (8,"8-30"),(30,"8-30"),(31,"31-60"),(60,"31-60"),(61,"60+"),(365,"60+")])
def test_bucket_boundaries(days, bucket):
    assert bucket_for(days) == bucket

def test_balance_debit_minus_credit(ledger):
    ledger.give_udhaar("E1", "C1", 5000, D)
    ledger.receive_payment("E2", "C1", 2000, D)
    assert ledger.balance("C1") == 3000

def test_balance_zero_without_entries(ledger):
    assert ledger.balance("C1") == 0

def test_overpayment_negative_balance_and_advance(ledger):
    ledger.give_udhaar("E1", "C1", 1000, D)
    ledger.receive_payment("E2", "C1", 1500, D)
    assert ledger.balance("C1") == -500
    assert ledger.advance("C1") == 500

def test_duplicate_customer_rejected(ledger):
    with pytest.raises(ValueError):
        ledger.add_customer(Customer("C1", "Copy"))

def test_duplicate_entry_rejected(ledger):
    ledger.give_udhaar("E1", "C1", 100, D)
    with pytest.raises(ValueError):
        ledger.give_udhaar("E1", "C1", 100, D)

def test_unknown_customer_entry_rejected(ledger):
    with pytest.raises(ValueError):
        ledger.give_udhaar("E1", "NOPE", 100, D)

def test_unknown_customer_balance_rejected(ledger):
    with pytest.raises(ValueError):
        ledger.balance("NOPE")

@pytest.mark.parametrize("amount", [0, -100])
def test_non_positive_amount_rejected(amount):
    with pytest.raises(ValueError):
        Entry("E1", "C1", "debit", amount, D)

def test_invalid_kind_rejected():
    with pytest.raises(ValueError):
        Entry("E1", "C1", "loan", 100, D)

def test_negative_credit_limit_rejected():
    with pytest.raises(ValueError):
        Customer("C9", "X", credit_limit=-1)

def test_empty_name_rejected():
    with pytest.raises(ValueError):
        Customer("C9", "  ")

def test_debit_default_due_date_30_days():
    e = Entry("E1", "C1", "debit", 100, D)
    assert e.due_date == D + timedelta(days=30)

def test_credit_has_no_due_date():
    e = Entry("E1", "C1", "credit", 100, D, due_date=D)
    assert e.due_date is None

def test_signed_amounts():
    assert Entry("E1", "C1", "debit", 100, D).signed_amount == 100
    assert Entry("E2", "C1", "credit", 100, D).signed_amount == -100

def test_running_balance_order_and_values(ledger):
    ledger.give_udhaar("E2", "C1", 1000, D)                       # later date, lower id order tie-break
    ledger.give_udhaar("E1", "C1", 500, D - timedelta(days=10))
    ledger.receive_payment("E3", "C1", 300, D + timedelta(days=1))
    rows = ledger.running_balance("C1")
    assert [r["running_balance"] for r in rows] == [500, 1500, 1200]
    assert rows[0]["entry_id"] == "E1"

def test_totals(ledger):
    ledger.give_udhaar("E1", "C1", 5000, D)
    ledger.give_udhaar("E2", "C1", 1000, D)
    ledger.receive_payment("E3", "C1", 2500, D)
    t = ledger.totals("C1")
    assert t == {"total_given": 6000, "total_repaid": 2500, "balance": 3500,
                 "debit_count": 2, "credit_count": 1}

def test_fifo_partial_allocation(ledger):
    ledger.give_udhaar("E1", "C1", 1000, D - timedelta(days=60))
    ledger.give_udhaar("E2", "C1", 1000, D - timedelta(days=10))
    ledger.receive_payment("E3", "C1", 1500, D)
    items = ledger.open_items("C1", D)
    assert len(items) == 1 and items[0]["entry_id"] == "E2" and items[0]["remaining"] == 500
    allocs = ledger.allocations("C1")
    assert [(a.debit_id, a.amount) for a in allocs] == [("E1", 1000), ("E2", 500)]

def test_aging_buckets_split(ledger):
    ledger.give_udhaar("E1", "C1", 1000, D - timedelta(days=35))   # due 5d ago -> 0-7
    ledger.give_udhaar("E2", "C1", 2000, D - timedelta(days=50))   # due 20d ago -> 8-30
    ledger.give_udhaar("E3", "C1", 3000, D - timedelta(days=75))   # due 45d ago -> 31-60
    ledger.give_udhaar("E4", "C1", 4000, D - timedelta(days=120))  # due 90d ago -> 60+
    ledger.give_udhaar("E5", "C1", 500, D - timedelta(days=5))     # not due -> current
    aging = ledger.aging("C1", D)
    assert aging["buckets"] == {"current": 500, "0-7": 1000, "8-30": 2000,
                                "31-60": 3000, "60+": 4000}
    assert aging["overdue_total"] == 10000
    assert aging["open_total"] == 10500

def test_aging_after_partial_payment_reduces_oldest(ledger):
    ledger.give_udhaar("E1", "C1", 4000, D - timedelta(days=120))
    ledger.receive_payment("E2", "C1", 1500, D)
    assert ledger.aging("C1", D)["buckets"]["60+"] == 2500

def test_shop_aging_sums_customers(ledger):
    ledger.give_udhaar("E1", "C1", 1000, D - timedelta(days=120))
    ledger.give_udhaar("E2", "C2", 2000, D - timedelta(days=120))
    shop = ledger.shop_aging(D)
    assert shop["buckets"]["60+"] == 3000 and shop["overdue_total"] == 3000

def test_max_days_overdue(ledger):
    ledger.give_udhaar("E1", "C1", 1000, D - timedelta(days=45))
    assert ledger.max_days_overdue("C1", D) == 15

def test_max_days_overdue_none_open(ledger):
    assert ledger.max_days_overdue("C1", D) == 0

def test_over_limit_and_utilization(ledger):
    ledger.give_udhaar("E1", "C2", 6000, D)
    assert ledger.over_limit("C2") is True
    assert ledger.utilization("C2") == pytest.approx(1.2)

def test_utilization_zero_limit_with_balance(ledger):
    ledger.add_customer(Customer("C3", "No Limit", credit_limit=0, joined_date=D))
    ledger.give_udhaar("E1", "C3", 100, D)
    assert ledger.utilization("C3") == 1.5

def test_oldest_open_date(ledger):
    ledger.give_udhaar("E1", "C1", 1000, D - timedelta(days=90))
    ledger.give_udhaar("E2", "C1", 1000, D - timedelta(days=10))
    ledger.receive_payment("E3", "C1", 1000, D)
    assert ledger.oldest_open_date("C1") == D - timedelta(days=10)
