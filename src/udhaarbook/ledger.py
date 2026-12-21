from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from .models import Customer, Entry

BUCKETS = ("current", "0-7", "8-30", "31-60", "60+")

def bucket_for(days_overdue: int) -> str:
    if days_overdue <= 0:
        return "current"
    if days_overdue <= 7:
        return "0-7"
    if days_overdue <= 30:
        return "8-30"
    if days_overdue <= 60:
        return "31-60"
    return "60+"

@dataclass
class Allocation:
    debit_id: str
    credit_id: str
    amount: float
    due_date: date
    paid_date: date
    @property
    def days_late(self) -> int:
        return max(0, (self.paid_date - self.due_date).days)
    @property
    def on_time(self) -> bool:
        return self.paid_date <= self.due_date

class Ledger:
    """In-memory udhaar ledger. Balances are always derived, never stored."""
    def __init__(self):
        self.customers: dict[str, Customer] = {}
        self.entries: dict[str, Entry] = {}

    def add_customer(self, customer: Customer) -> Customer:
        if customer.id in self.customers:
            raise ValueError(f"duplicate customer id: {customer.id}")
        self.customers[customer.id] = customer
        return customer

    def add_entry(self, entry: Entry) -> Entry:
        if entry.customer_id not in self.customers:
            raise ValueError(f"unknown customer: {entry.customer_id}")
        if entry.id in self.entries:
            raise ValueError(f"duplicate entry id: {entry.id}")
        self.entries[entry.id] = entry
        return entry

    def give_udhaar(self, entry_id, customer_id, amount, entry_date, **kw) -> Entry:
        return self.add_entry(Entry(entry_id, customer_id, "debit", amount, entry_date, **kw))

    def receive_payment(self, entry_id, customer_id, amount, entry_date, **kw) -> Entry:
        return self.add_entry(Entry(entry_id, customer_id, "credit", amount, entry_date, **kw))

    def entries_for(self, customer_id: str) -> list[Entry]:
        if customer_id not in self.customers:
            raise ValueError(f"unknown customer: {customer_id}")
        return sorted((e for e in self.entries.values() if e.customer_id == customer_id),
                      key=lambda e: (e.entry_date, e.id))

    def balance(self, customer_id: str) -> float:
        return round(sum(e.signed_amount for e in self.entries_for(customer_id)), 2)

    def totals(self, customer_id: str) -> dict:
        es = self.entries_for(customer_id)
        given = sum(e.amount for e in es if e.kind == "debit")
        repaid = sum(e.amount for e in es if e.kind == "credit")
        return {"total_given": round(given, 2), "total_repaid": round(repaid, 2),
                "balance": round(given - repaid, 2),
                "debit_count": sum(e.kind == "debit" for e in es),
                "credit_count": sum(e.kind == "credit" for e in es)}

    def running_balance(self, customer_id: str) -> list[dict]:
        rows, bal = [], 0.0
        for e in self.entries_for(customer_id):
            bal = round(bal + e.signed_amount, 2)
            rows.append({"entry_id": e.id, "date": e.entry_date.isoformat(), "kind": e.kind,
                         "amount": e.amount, "note": e.note,
                         "due_date": e.due_date.isoformat() if e.due_date else None,
                         "running_balance": bal})
        return rows

    def _fifo(self, customer_id: str):
        """Allocate repayments to oldest debits first.
        Returns (allocations, open_items[(debit, remaining)], unallocated_credit)."""
        es = self.entries_for(customer_id)
        debits = [e for e in es if e.kind == "debit"]
        credits = [e for e in es if e.kind == "credit"]
        remaining = {d.id: d.amount for d in debits}
        allocations, unallocated = [], 0.0
        for c in credits:
            left = c.amount
            for d in debits:
                if left <= 1e-9:
                    break
                take = min(remaining[d.id], left)
                if take > 1e-9:
                    allocations.append(Allocation(d.id, c.id, round(take, 2), d.due_date, c.entry_date))
                    remaining[d.id] = round(remaining[d.id] - take, 2)
                    left = round(left - take, 2)
            unallocated = round(unallocated + left, 2)
        open_items = [(d, remaining[d.id]) for d in debits if remaining[d.id] > 1e-9]
        return allocations, open_items, unallocated

    def allocations(self, customer_id: str) -> list[Allocation]:
        return self._fifo(customer_id)[0]

    def open_items(self, customer_id: str, as_of: date | None = None) -> list[dict]:
        as_of = as_of or date.today()
        _, items, unallocated = self._fifo(customer_id)
        rows = []
        for d, rem in items:
            overdue = max(0, (as_of - d.due_date).days)
            rows.append({"entry_id": d.id, "date": d.entry_date.isoformat(),
                         "due_date": d.due_date.isoformat(), "original_amount": d.amount,
                         "remaining": rem, "days_overdue": overdue,
                         "bucket": bucket_for(overdue), "note": d.note})
        return rows

    def advance(self, customer_id: str) -> float:
        """Overpayment held as advance (customer in credit)."""
        return self._fifo(customer_id)[2]

    def aging(self, customer_id: str, as_of: date | None = None) -> dict:
        buckets = {b: 0.0 for b in BUCKETS}
        for item in self.open_items(customer_id, as_of):
            buckets[item["bucket"]] = round(buckets[item["bucket"]] + item["remaining"], 2)
        overdue = round(sum(v for k, v in buckets.items() if k != "current"), 2)
        return {"customer_id": customer_id, "as_of": (as_of or date.today()).isoformat(),
                "buckets": buckets, "overdue_total": overdue,
                "open_total": round(sum(buckets.values()), 2)}

    def shop_aging(self, as_of: date | None = None) -> dict:
        buckets = {b: 0.0 for b in BUCKETS}
        for cid in self.customers:
            for k, v in self.aging(cid, as_of)["buckets"].items():
                buckets[k] = round(buckets[k] + v, 2)
        return {"as_of": (as_of or date.today()).isoformat(), "buckets": buckets,
                "overdue_total": round(sum(v for k, v in buckets.items() if k != "current"), 2),
                "open_total": round(sum(buckets.values()), 2)}

    def oldest_open_date(self, customer_id: str) -> date | None:
        items = self.open_items(customer_id)
        return date.fromisoformat(items[0]["date"]) if items else None

    def max_days_overdue(self, customer_id: str, as_of: date | None = None) -> int:
        items = self.open_items(customer_id, as_of)
        return max((i["days_overdue"] for i in items), default=0)

    def over_limit(self, customer_id: str) -> bool:
        return self.balance(customer_id) > self.customers[customer_id].credit_limit

    def utilization(self, customer_id: str) -> float:
        limit = self.customers[customer_id].credit_limit
        bal = max(0.0, self.balance(customer_id))
        if limit <= 0:
            return 1.5 if bal > 0 else 0.0
        return bal / limit
