from __future__ import annotations
from datetime import date
from .cashflow import cashflow_summary
from .ledger import Ledger
from .priority import collection_priority
from .reminders import reminder_message
from .risk import recommend_credit_limit, risk_score

def customer_detail(ledger: Ledger, customer_id: str, as_of: date | None = None) -> dict:
    c = ledger.customers[customer_id]
    return {"customer": {"id": c.id, "name": c.name, "phone": c.phone,
                         "credit_limit": c.credit_limit,
                         "joined_date": c.joined_date.isoformat(), "area": c.area},
            "totals": ledger.totals(customer_id),
            "aging": ledger.aging(customer_id, as_of),
            "open_items": ledger.open_items(customer_id, as_of),
            "risk": risk_score(ledger, customer_id, as_of),
            "credit_limit_recommendation": recommend_credit_limit(ledger, customer_id, as_of),
            "running_balance": ledger.running_balance(customer_id)}

def dashboard(ledger: Ledger, as_of: date | None = None, top_n: int = 10,
              shop_name: str = "Meri Dukaan") -> dict:
    priority = collection_priority(ledger, as_of, limit=top_n)
    return {"summary": cashflow_summary(ledger, as_of),
            "collection_priority": priority,
            "reminders": [reminder_message(ledger, p["customer_id"], p["suggested_tone"],
                                           shop_name, as_of) for p in priority]}
