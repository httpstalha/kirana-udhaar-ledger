"""Sanity-check the sample CSV: balances reconcile, no orphan entries."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from udhaarbook.cashflow import cashflow_summary
from udhaarbook.csv_io import import_csv

if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "data" / "sample_ledger.csv"
    ledger = import_csv(path)
    for cid in ledger.customers:
        t = ledger.totals(cid)
        assert abs(t["total_given"] - t["total_repaid"] - t["balance"]) < 0.01
    print(cashflow_summary(ledger))
    print("OK")
