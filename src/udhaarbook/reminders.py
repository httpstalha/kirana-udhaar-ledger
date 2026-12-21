from __future__ import annotations
from datetime import date
from .ledger import Ledger

TONES = ("polite", "firm")

def format_pkr(amount: float) -> str:
    return f"Rs {amount:,.0f}" if float(amount).is_integer() else f"Rs {amount:,.2f}"

def reminder_message(ledger: Ledger, customer_id: str, tone: str = "polite",
                     shop_name: str = "Meri Dukaan", as_of: date | None = None) -> dict:
    """Generate a Roman Urdu WhatsApp-style reminder. Text only — never sends."""
    if tone not in TONES:
        raise ValueError(f"tone must be one of {TONES}")
    customer = ledger.customers[customer_id]
    balance = ledger.balance(customer_id)
    overdue_days = ledger.max_days_overdue(customer_id, as_of)
    aging = ledger.aging(customer_id, as_of)
    amount, shop = format_pkr(max(balance, 0)), shop_name
    if balance <= 0:
        text = (f"Assalam-o-Alaikum {customer.name} bhai, {shop} ki taraf se shukriya — "
                f"aap ka khata bilkul clear hai, koi udhaar baaki nahi. "
                f"Allah aap ko khush rakhe!")
    elif tone == "polite":
        due_line = (f" Ye raqam {overdue_days} din se overdue hai." if overdue_days > 0
                    else " Jab sahulat ho to ada kar dijiye ga.")
        text = (f"Assalam-o-Alaikum {customer.name} bhai, umeed hai aap khairiyat se honge. "
                f"{shop} par aap ke khate mein {amount} udhaar baaki hai.{due_line} "
                f"Meherbani karke is haftay ada kar dein to boht shukriya hoga. "
                f"Agar koi masla hai to bata dein, mil kar hal nikal lein ge.")
    else:
        due_line = (f" Ye raqam {overdue_days} din se overdue hai aur kai dafa yaad dehani "
                    f"karai ja chuki hai." if overdue_days > 0 else "")
        text = (f"Assalam-o-Alaikum {customer.name} bhai, {shop} ki taraf se aakhri yaad dehani hai: "
                f"aap ke khate mein {amount} udhaar baaki hai.{due_line} "
                f"Baraye meherbani 3 din ke andar adaigi kar dein, warna majbooran "
                f"aindah udhaar band karna pare ga. Shukriya.")
    return {"customer_id": customer_id, "customer_name": customer.name,
            "phone": customer.phone, "tone": tone, "balance": balance,
            "days_overdue": overdue_days, "overdue_amount": aging["overdue_total"],
            "message": text, "sent": False}
