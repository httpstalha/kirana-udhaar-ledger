from __future__ import annotations
import math
from datetime import date
from .ledger import Ledger
from .risk import risk_score

def priority_score(balance: float, risk: float, days_overdue: int) -> float:
    """Amount x risk x overdue urgency. Log-scaled so one huge balance
    does not completely bury every other customer."""
    if balance <= 0:
        return 0.0
    return round(math.log1p(balance) * (0.3 + risk / 100) * (1 + days_overdue / 30), 4)

def collection_priority(ledger: Ledger, as_of: date | None = None, limit: int | None = None) -> list[dict]:
    """Who to remind first today, highest priority first."""
    as_of = as_of or date.today()
    rows = []
    for cid, customer in ledger.customers.items():
        balance = ledger.balance(cid)
        if balance <= 0:
            continue
        r = risk_score(ledger, cid, as_of)
        overdue = ledger.max_days_overdue(cid, as_of)
        aging = ledger.aging(cid, as_of)
        reasons = []
        if overdue > 60: reasons.append("60+ din overdue")
        elif overdue > 30: reasons.append("31-60 din overdue")
        elif overdue > 0: reasons.append(f"{overdue} din overdue")
        else: reasons.append("abhi due nahi hua")
        if r["band"] in ("high", "critical"): reasons.append(f"{r['band']} risk")
        if ledger.over_limit(cid): reasons.append("credit limit se zyada")
        rows.append({"customer_id": cid, "customer_name": customer.name,
                     "phone": customer.phone, "balance": balance,
                     "overdue_amount": aging["overdue_total"], "days_overdue": overdue,
                     "risk_score": r["risk_score"], "band": r["band"],
                     "priority_score": priority_score(balance, r["risk_score"], overdue),
                     "suggested_tone": "firm" if (overdue > 30 or r["band"] == "critical") else "polite",
                     "reason": ", ".join(reasons)})
    rows.sort(key=lambda x: (-x["priority_score"], -x["balance"], x["customer_id"]))
    for i, row in enumerate(rows, 1):
        row["rank"] = i
    return rows[:limit] if limit else rows

def oldest_first(ledger: Ledger, as_of: date | None = None) -> list[str]:
    """Baseline ordering: customer whose oldest open debit is earliest."""
    dated = []
    for cid in ledger.customers:
        if ledger.balance(cid) > 0:
            d = ledger.oldest_open_date(cid)
            if d: dated.append((d, cid))
    return [cid for _, cid in sorted(dated)]
