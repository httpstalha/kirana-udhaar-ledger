"""Generate data/sample_ledger.csv from the synthetic shop. Run from repo root."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from udhaarbook.csv_io import export_csv
from udhaarbook.data import synthetic_shop

if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "data" / "sample_ledger.csv"
    out.parent.mkdir(exist_ok=True)
    export_csv(synthetic_shop(n_customers=12, seed=7), out)
    print(f"Wrote {out}")
