from __future__ import annotations
from datetime import date
from .ledger import Ledger
from .risk import risk_score

def recovery_probability_30d(risk: float, days_overdue: int) -> float:
    """Chance a balance is recovered within 30 days, given a reminder."""
    p = 0.95 - 0.65 * (risk / 100) - min(days_overdue, 120) / 120 * 0.25
    return round(max(0.05, min(0.97, p)), 4)

def cashflow_summary(ledger: Ledger, as_of: date | None = None) -> dict:
    as_of = as_of or date.today()
    outstanding = overdue = expected_7 = expected_30 = 0.0
    given = repaid = advances = 0.0
    with_balance = over_limit_count = 0
    for cid in ledger.customers:
        t = ledger.totals(cid)
        given += t["total_given"]; repaid += t["total_repaid"]
        advances += ledger.advance(cid)
        balance = ledger.balance(cid)
        if balance <= 0:
            continue
        with_balance += 1
        over_limit_count += int(ledger.over_limit(cid))
        outstanding += balance
        overdue += ledger.aging(cid, as_of)["overdue_total"]
        r = risk_score(ledger, cid, as_of)
        overdue_days = ledger.max_days_overdue(cid, as_of)
        p30 = recovery_probability_30d(r["risk_score"], overdue_days)
        # Overdue money that will come, tends to come soon after a reminder.
        share_7 = 0.55 if overdue_days > 0 else 0.25
        expected_30 += balance * p30
        expected_7 += balance * p30 * share_7
    return {"as_of": as_of.isoformat(), "customers": len(ledger.customers),
            "customers_with_balance": with_balance,
            "total_given": round(given, 2), "total_repaid": round(repaid, 2),
            "total_outstanding": round(outstanding, 2),
            "overdue_amount": round(overdue, 2),
            "current_amount": round(outstanding - overdue, 2),
            "advances_held": round(advances, 2),
            "over_limit_customers": over_limit_count,
            "expected_recovery_7d": round(expected_7, 2),
            "expected_recovery_30d": round(expected_30, 2),
            "recovery_rate_30d": round(expected_30 / outstanding, 4) if outstanding else 0.0,
            "aging": ledger.shop_aging(as_of)["buckets"]}
