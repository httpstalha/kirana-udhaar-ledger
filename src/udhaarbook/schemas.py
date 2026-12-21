from __future__ import annotations
from datetime import date
from pydantic import BaseModel, Field

class CustomerIn(BaseModel):
    id: str
    name: str
    phone: str = ""
    credit_limit: float = Field(default=10000, ge=0)
    joined_date: date | None = None
    area: str = ""

class EntryIn(BaseModel):
    id: str
    customer_id: str
    kind: str
    amount: float = Field(gt=0)
    entry_date: date
    due_date: date | None = None
    note: str = ""

class ReminderIn(BaseModel):
    customer_id: str
    tone: str = "polite"
    shop_name: str = "Meri Dukaan"
    as_of: date | None = None

class CsvImportIn(BaseModel):
    csv_text: str
