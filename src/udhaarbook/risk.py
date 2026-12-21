from __future__ import annotations
import math
from datetime import date
from .ledger import Ledger

def _band(score: float) -> str:
    if score < 30: return "low"
    if score < 55: return "medium"
    if score < 75: return "high"
    return "critical"

def repayment_history(ledger: Ledger, customer_id: str) -> dict:
    allocs = ledger.allocations(customer_id)
    total = sum(a.amount for a in allocs)
    if not allocs or total <= 0:
        return {"allocations": 0, "settled_amount": 0.0, "on_time_ratio": None,
                "avg_days_late": None, "max_days_late": None}
    on_time_amt = sum(a.amount for a in allocs if a.on_time)
    # amount-weighted average lateness: a late Rs 50,000 matters more than late Rs 200
    avg_late = sum(a.amount * a.days_late for a in allocs) / total
    return {"allocations": len(allocs), "settled_amount": round(total, 2),
            "on_time_ratio": round(on_time_amt / total, 4),
            "avg_days_late": round(avg_late, 2),
            "max_days_late": max(a.days_late for a in allocs)}

def risk_score(ledger: Ledger, customer_id: str, as_of: date | None = None) -> dict:
    """0-100 repayment-risk score (higher = riskier).

    Weights: on-time ratio 35, average days late 25, balance vs credit
    limit (utilisation) 25, short tenure 15. No history is treated as
    neutral-uncertain, never as proven good behaviour.
    """
    as_of = as_of or date.today()
    customer = ledger.customers[customer_id]
    hist = repayment_history(ledger, customer_id)
    on_time = hist["on_time_ratio"] if hist["on_time_ratio"] is not None else 0.5
    avg_late = hist["avg_days_late"] if hist["avg_days_late"] is not None else 15.0
    util = ledger.utilization(customer_id)
    tenure_days = max(0, (as_of - customer.joined_date).days)
    tenure_months = tenure_days / 30.44
    components = {
        "on_time": round(35 * (1 - on_time), 2),
        "days_late": round(25 * min(avg_late / 60, 1.0), 2),
        "utilization": round(25 * min(util, 1.5) / 1.5, 2),
        "tenure": round(15 / (1 + tenure_months / 6), 2),
    }
    score = round(min(100.0, sum(components.values())), 2)
    return {"customer_id": customer_id, "risk_score": score, "band": _band(score),
            "components": components, "history": hist,
            "balance": ledger.balance(customer_id), "credit_limit": customer.credit_limit,
            "utilization": round(util, 4), "tenure_months": round(tenure_months, 2),
            "max_days_overdue": ledger.max_days_overdue(customer_id, as_of)}

def _round500(x: float) -> float:
    return float(max(0, round(x / 500) * 500))

def recommend_credit_limit(ledger: Ledger, customer_id: str, as_of: date | None = None) -> dict:
    r = risk_score(ledger, customer_id, as_of)
    customer = ledger.customers[customer_id]
    score, limit, balance = r["risk_score"], customer.credit_limit, r["balance"]
    if score < 30:
        action, suggested = "increase", _round500(limit * 1.25) if limit else 5000.0
        reason = "Consistent on-time repayment; safe to grow the limit gradually."
    elif score < 55:
        action, suggested = "keep", _round500(limit)
        reason = "Mixed repayment record; hold the current limit and review next month."
    elif score < 75:
        action, suggested = "reduce", _round500(limit * 0.7)
        reason = "Frequent delays or high utilisation; reduce exposure until balance falls."
    else:
        action, suggested = "freeze", _round500(min(limit * 0.5, max(balance, 0)))
        reason = "Critical risk; freeze new udhaar until substantial repayment is received."
    return {"customer_id": customer_id, "action": action, "current_limit": limit,
            "recommended_limit": suggested, "balance": balance,
            "risk_score": score, "band": r["band"], "reason": reason,
            "allow_new_udhaar": action != "freeze" and balance < suggested}
