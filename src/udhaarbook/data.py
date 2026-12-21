from __future__ import annotations
import random
from datetime import date, timedelta
from .ledger import Ledger
from .models import Customer, Entry

NAMES = ["Ahmed Raza", "Bilal Hussain", "Chacha Kareem", "Danish Ali", "Faisal Mehmood",
         "Ghulam Abbas", "Haji Ramzan", "Imran Sheikh", "Javed Iqbal", "Khalid Mehmood",
         "Liaquat Ali", "Muneer Ahmed", "Nasir Khan", "Owais Qureshi", "Parveen Bibi",
         "Qasim Raza", "Rashid Minhas", "Sajid Ali", "Tariq Aziz", "Usman Ghani",
         "Waqas Ahmed", "Yasir Arafat", "Zahid Iqbal", "Aunty Shamim", "Babar Azam",
         "Dilawar Khan", "Ehsan Ullah", "Farhan Saeed", "Gulzar Ahmed", "Hamza Tariq"]
AREAS = ["Mohalla Islam Nagar", "Gali No 4", "Bazaar Road", "Chowk Fawara", "Model Town"]

def synthetic_shop(n_customers: int = 30, seed: int = 42,
                   as_of: date | None = None) -> Ledger:
    """Deterministic synthetic kirana shop. Each customer has a hidden
    reliability trait: reliable customers repay on time, unreliable ones
    pay late/partially — so risk signals in the history are real."""
    as_of = as_of or date(2026, 12, 18)
    rng = random.Random(seed)
    ledger = Ledger()
    eid = 0
    for i in range(n_customers):
        cid = f"C{i+1:03d}"
        reliability = rng.betavariate(2.2, 2.2)  # 0..1
        joined = as_of - timedelta(days=rng.randint(60, 900))
        limit = rng.choice([5000, 10000, 15000, 20000, 30000])
        ledger.add_customer(Customer(
            id=cid, name=NAMES[i % len(NAMES)] + (f" {i//len(NAMES)+1}" if i >= len(NAMES) else ""),
            phone=f"03{rng.randint(0,9)}{rng.randint(0,9)}-{rng.randint(1000000,9999999)}",
            credit_limit=limit, joined_date=joined, area=rng.choice(AREAS)))
        # history: settled cycles reveal reliability
        cursor = joined + timedelta(days=rng.randint(0, 30))
        while cursor < as_of - timedelta(days=75):
            amount = round(rng.uniform(800, limit * 0.7) / 10) * 10
            eid += 1
            ledger.add_entry(Entry(f"E{eid:05d}", cid, "debit", amount, cursor,
                                   note="grocery udhaar"))
            late = 0 if rng.random() < reliability else rng.randint(3, 55)
            pay_date = cursor + timedelta(days=30 + late)
            if pay_date < as_of:
                eid += 1
                ledger.add_entry(Entry(f"E{eid:05d}", cid, "credit", amount, pay_date,
                                       note="adaigi"))
            cursor = pay_date + timedelta(days=rng.randint(5, 40))
        # current open udhaar
        if rng.random() < 0.9:
            amount = round(rng.uniform(1000, limit * 1.1) / 10) * 10
            taken = as_of - timedelta(days=rng.randint(2, 110))
            eid += 1
            ledger.add_entry(Entry(f"E{eid:05d}", cid, "debit", amount, taken,
                                   note="current udhaar"))
            if rng.random() < 0.35:  # partial repayment
                eid += 1
                ledger.add_entry(Entry(f"E{eid:05d}", cid, "credit",
                                       round(amount * rng.uniform(0.2, 0.6) / 10) * 10,
                                       min(as_of, taken + timedelta(days=rng.randint(5, 40))),
                                       note="partial adaigi"))
    return ledger
