from datetime import date, timedelta
import pytest
from udhaarbook.csv_io import (export_balances_text, export_csv_text,
                               import_csv_text)
from udhaarbook.data import synthetic_shop

D = date(2026, 12, 18)
HEADER = ("customer_id,customer_name,phone,credit_limit,joined_date,area,"
          "entry_id,kind,amount,date,due_date,note\n")

def test_csv_import_basic():
    led = import_csv_text(HEADER +
        "C1,Ahmed,0300-1,10000,2025-01-01,Gali,E1,debit,5000,2026-11-01,,atta\n"
        "C1,Ahmed,0300-1,10000,2025-01-01,Gali,E2,credit,2000,2026-11-20,,adaigi\n")
    assert led.balance("C1") == 3000
    assert led.customers["C1"].name == "Ahmed"

def test_csv_roundtrip_preserves_balances(ledger):
    ledger.give_udhaar("E1", "C1", 5000, D - timedelta(days=40), note="ghee, atta")
    ledger.receive_payment("E2", "C1", 1500, D)
    ledger.give_udhaar("E3", "C2", 2200, D)
    again = import_csv_text(export_csv_text(ledger))
    assert again.balance("C1") == 3500 and again.balance("C2") == 2200
    assert again.customers["C1"].credit_limit == 10000
    assert again.entries["E1"].note == "ghee, atta"

def test_csv_missing_columns_rejected():
    with pytest.raises(ValueError, match="missing columns"):
        import_csv_text("a,b\n1,2\n")

def test_csv_bad_amount_reports_line():
    with pytest.raises(ValueError, match="line 2"):
        import_csv_text(HEADER + "C1,Ahmed,,10000,2025-01-01,,E1,debit,abc,2026-11-01,,\n")

def test_csv_bad_date_rejected():
    with pytest.raises(ValueError):
        import_csv_text(HEADER + "C1,Ahmed,,10000,2025-01-01,,E1,debit,100,01/11/2026,,\n")

def test_csv_bad_kind_rejected():
    with pytest.raises(ValueError):
        import_csv_text(HEADER + "C1,Ahmed,,10000,2025-01-01,,E1,loan,100,2026-11-01,,\n")

def test_csv_blank_lines_skipped():
    led = import_csv_text(HEADER + "\nC1,Ahmed,,10000,2025-01-01,,E1,debit,100,2026-11-01,,\n\n")
    assert led.balance("C1") == 100

def test_balances_export_has_risk_columns(ledger):
    ledger.give_udhaar("E1", "C1", 5000, D - timedelta(days=60))
    text = export_balances_text(ledger, D)
    assert "risk_score" in text.splitlines()[0]
    assert "Ahmed Raza" in text and "5000" in text

def test_synthetic_shop_deterministic():
    a, b = synthetic_shop(10, seed=3), synthetic_shop(10, seed=3)
    assert [a.balance(c) for c in a.customers] == [b.balance(c) for c in b.customers]

def test_synthetic_shop_different_seed_differs():
    a, b = synthetic_shop(10, seed=3), synthetic_shop(10, seed=4)
    assert [a.balance(c) for c in a.customers] != [b.balance(c) for c in b.customers]

def test_synthetic_shop_has_history_and_balances():
    led = synthetic_shop(30, seed=42)
    assert len(led.customers) == 30 and len(led.entries) > 100
    assert sum(led.balance(c) for c in led.customers) > 0
    assert any(e.kind == "credit" for e in led.entries.values())

def test_synthetic_customers_have_phones():
    led = synthetic_shop(5, seed=1)
    assert all(c.phone.startswith("03") for c in led.customers.values())
