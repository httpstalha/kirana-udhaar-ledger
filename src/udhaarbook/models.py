from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, timedelta

KINDS = ("debit", "credit")  # debit = udhaar given, credit = repayment received

@dataclass
class Customer:
    id: str
    name: str
    phone: str = ""
    credit_limit: float = 10000.0
    joined_date: date = field(default_factory=date.today)
    area: str = ""

    def __post_init__(self):
        if not self.id.strip():
            raise ValueError("customer id must not be empty")
        if not self.name.strip():
            raise ValueError("customer name must not be empty")
        if self.credit_limit < 0:
            raise ValueError("credit_limit must be >= 0")
        self.credit_limit = float(self.credit_limit)

@dataclass
class Entry:
    id: str
    customer_id: str
    kind: str
    amount: float
    entry_date: date
    due_date: date | None = None
    note: str = ""
    credit_days: int = 30

    def __post_init__(self):
        if not self.id.strip() or not self.customer_id.strip():
            raise ValueError("entry id and customer_id must not be empty")
        if self.kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}")
        if self.amount <= 0:
            raise ValueError("amount must be > 0")
        if self.credit_days < 0:
            raise ValueError("credit_days must be >= 0")
        self.amount = round(float(self.amount), 2)
        if self.kind == "debit" and self.due_date is None:
            self.due_date = self.entry_date + timedelta(days=self.credit_days)
        if self.kind == "credit":
            self.due_date = None

    @property
    def signed_amount(self) -> float:
        """Positive increases what the customer owes."""
        return self.amount if self.kind == "debit" else -self.amount
