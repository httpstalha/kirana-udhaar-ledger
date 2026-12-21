"""FastAPI application. Run: uvicorn udhaarbook.api:app --reload"""
from __future__ import annotations
from datetime import date
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse
from . import __version__
from .cashflow import cashflow_summary
from .csv_io import export_balances_text, export_csv_text, import_csv_text
from .data import synthetic_shop
from .ledger import Ledger
from .models import Customer, Entry
from .priority import collection_priority
from .reminders import reminder_message
from .risk import recommend_credit_limit, risk_score
from .schemas import CsvImportIn, CustomerIn, EntryIn, ReminderIn
from .service import customer_detail, dashboard

app = FastAPI(title="kirana-udhaar-ledger Ledger Tracker", version=__version__,
              description="Informal udhaar (credit) ledger for Pakistani kirana stores: "
                          "balances, aging buckets, repayment-risk scores, credit-limit "
                          "advice, Roman Urdu reminder text and collection priorities.")
ledger = Ledger()

def _guard(fn):
    try:
        return fn()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"not found: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "customers": len(ledger.customers)}

@app.post("/demo/load")
def load_demo(seed: int = 42, customers: int = Query(default=30, ge=1, le=500)) -> dict:
    global ledger
    ledger = synthetic_shop(n_customers=customers, seed=seed)
    return {"loaded": True, "customers": len(ledger.customers),
            "entries": len(ledger.entries), "summary": cashflow_summary(ledger)}

@app.post("/customers", status_code=201)
def create_customer(body: CustomerIn) -> dict:
    def go():
        c = ledger.add_customer(Customer(body.id, body.name, body.phone, body.credit_limit,
                                         body.joined_date or date.today(), body.area))
        return {"id": c.id, "name": c.name, "credit_limit": c.credit_limit}
    return _guard(go)

@app.get("/customers")
def list_customers() -> dict:
    return {"customers": [{"id": c.id, "name": c.name, "phone": c.phone,
                           "balance": ledger.balance(c.id), "credit_limit": c.credit_limit}
                          for c in ledger.customers.values()]}

@app.get("/customers/{customer_id}")
def get_customer(customer_id: str, as_of: date | None = None) -> dict:
    return _guard(lambda: customer_detail(ledger, customer_id, as_of))

@app.post("/entries", status_code=201)
def create_entry(body: EntryIn) -> dict:
    def go():
        e = ledger.add_entry(Entry(body.id, body.customer_id, body.kind, body.amount,
                                   body.entry_date, body.due_date, body.note))
        return {"id": e.id, "customer_id": e.customer_id, "kind": e.kind,
                "amount": e.amount, "balance": ledger.balance(e.customer_id)}
    return _guard(go)

@app.get("/customers/{customer_id}/aging")
def get_aging(customer_id: str, as_of: date | None = None) -> dict:
    return _guard(lambda: ledger.aging(customer_id, as_of))

@app.get("/customers/{customer_id}/risk")
def get_risk(customer_id: str, as_of: date | None = None) -> dict:
    return _guard(lambda: risk_score(ledger, customer_id, as_of))

@app.get("/customers/{customer_id}/credit-limit")
def get_credit_limit(customer_id: str, as_of: date | None = None) -> dict:
    return _guard(lambda: recommend_credit_limit(ledger, customer_id, as_of))

@app.post("/reminders")
def create_reminder(body: ReminderIn) -> dict:
    return _guard(lambda: reminder_message(ledger, body.customer_id, body.tone,
                                           body.shop_name, body.as_of))

@app.get("/collection-priority")
def get_priority(as_of: date | None = None, limit: int | None = None) -> dict:
    return {"priority": collection_priority(ledger, as_of, limit)}

@app.get("/summary")
def get_summary(as_of: date | None = None) -> dict:
    return cashflow_summary(ledger, as_of)

@app.get("/dashboard")
def get_dashboard(as_of: date | None = None, top_n: int = 10) -> dict:
    return dashboard(ledger, as_of, top_n)

@app.post("/import/csv")
def import_csv(body: CsvImportIn) -> dict:
    global ledger
    def go():
        global ledger
        ledger = import_csv_text(body.csv_text)
        return {"imported": True, "customers": len(ledger.customers),
                "entries": len(ledger.entries)}
    return _guard(go)

@app.get("/export/csv", response_class=PlainTextResponse)
def export_csv() -> str:
    return export_csv_text(ledger)

@app.get("/export/balances.csv", response_class=PlainTextResponse)
def export_balances(as_of: date | None = None) -> str:
    return export_balances_text(ledger, as_of)
