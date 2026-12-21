from __future__ import annotations
import csv, io
from datetime import date
from pathlib import Path
from .ledger import Ledger
from .models import Customer, Entry
from .risk import risk_score

LEDGER_COLUMNS = ["customer_id", "customer_name", "phone", "credit_limit", "joined_date",
                  "area", "entry_id", "kind", "amount", "date", "due_date", "note"]

def _parse_date(value: str, field: str) -> date:
    try:
        return date.fromisoformat(value.strip())
    except (ValueError, AttributeError) as exc:
        raise ValueError(f"invalid {field}: {value!r} (expected YYYY-MM-DD)") from exc

def import_csv_text(text: str) -> Ledger:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ValueError("CSV has no header row")
    missing = [c for c in ("customer_id", "customer_name", "entry_id", "kind", "amount", "date")
               if c not in reader.fieldnames]
    if missing:
        raise ValueError(f"CSV missing columns: {', '.join(missing)}")
    ledger = Ledger()
    for lineno, row in enumerate(reader, start=2):
        if not any((v or "").strip() for v in row.values()):
            continue
        try:
            cid = row["customer_id"].strip()
            if cid not in ledger.customers:
                ledger.add_customer(Customer(
                    id=cid, name=row["customer_name"].strip(),
                    phone=(row.get("phone") or "").strip(),
                    credit_limit=float(row.get("credit_limit") or 10000),
                    joined_date=_parse_date(row["joined_date"], "joined_date")
                    if (row.get("joined_date") or "").strip() else date.today(),
                    area=(row.get("area") or "").strip()))
            due = (row.get("due_date") or "").strip()
            ledger.add_entry(Entry(
                id=row["entry_id"].strip(), customer_id=cid,
                kind=row["kind"].strip().lower(), amount=float(row["amount"]),
                entry_date=_parse_date(row["date"], "date"),
                due_date=_parse_date(due, "due_date") if due else None,
                note=(row.get("note") or "").strip()))
        except (ValueError, KeyError, AttributeError) as exc:
            raise ValueError(f"line {lineno}: {exc}") from exc
    return ledger

def import_csv(path: str | Path) -> Ledger:
    return import_csv_text(Path(path).read_text(encoding="utf-8"))

def export_csv_text(ledger: Ledger) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=LEDGER_COLUMNS)
    writer.writeheader()
    for cid in sorted(ledger.customers):
        c = ledger.customers[cid]
        for e in ledger.entries_for(cid):
            writer.writerow({"customer_id": cid, "customer_name": c.name, "phone": c.phone,
                             "credit_limit": c.credit_limit, "joined_date": c.joined_date.isoformat(),
                             "area": c.area, "entry_id": e.id, "kind": e.kind, "amount": e.amount,
                             "date": e.entry_date.isoformat(),
                             "due_date": e.due_date.isoformat() if e.due_date else "",
                             "note": e.note})
    return out.getvalue()

def export_balances_text(ledger: Ledger, as_of: date | None = None) -> str:
    out = io.StringIO()
    cols = ["customer_id", "customer_name", "phone", "balance", "overdue_amount",
            "days_overdue", "risk_score", "band", "credit_limit"]
    writer = csv.DictWriter(out, fieldnames=cols)
    writer.writeheader()
    for cid in sorted(ledger.customers):
        c, r = ledger.customers[cid], risk_score(ledger, cid, as_of)
        writer.writerow({"customer_id": cid, "customer_name": c.name, "phone": c.phone,
                         "balance": ledger.balance(cid),
                         "overdue_amount": ledger.aging(cid, as_of)["overdue_total"],
                         "days_overdue": r["max_days_overdue"], "risk_score": r["risk_score"],
                         "band": r["band"], "credit_limit": c.credit_limit})
    return out.getvalue()

def export_csv(ledger: Ledger, path: str | Path) -> Path:
    p = Path(path); p.write_text(export_csv_text(ledger), encoding="utf-8"); return p
