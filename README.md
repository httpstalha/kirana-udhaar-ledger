# 📒 kirana-udhaar-ledger — Ledger Tracker

[![CI](https://github.com/httpstalha/kirana-udhaar-ledger/actions/workflows/ci.yml/badge.svg)](https://github.com/httpstalha/kirana-udhaar-ledger/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**Khata notebook mein hai, paisa hawa mein — kis ka kitna udhaar baaki hai?**
kirana-udhaar-ledger digitises the informal credit (*udhaar*) ledger that Pakistani
kirana and general stores run in paper notebooks. It tracks every customer,
every credit entry and repayment, ages the money that is overdue, scores how
risky each customer is from their actual repayment history, tells the
shopkeeper who to remind first today, and writes the Roman Urdu WhatsApp
reminder for them (text only — it never sends anything itself).

## The problem

Most neighbourhood stores in Pakistan sell on udhaar: regulars take groceries
all month and settle later. The record is a paper khata, so balances get
lost or disputed, nobody knows which balances are 60+ days overdue, the same
reliable customers get chased while risky ones keep borrowing, and at month
end the shopkeeper cannot answer the simplest cash-flow question — *kitna
paisa bahar phansa hua hai, aur kitna wapas aayega?* kirana-udhaar-ledger turns the
khata into derived, always-consistent numbers: balances are never stored,
only computed from entries, so they can never drift from the record.

## What it does

- **Ledger core** — customers with credit limits, debit (udhaar given) and
  credit (repayment) entries, running balance per customer, overpayment
  tracked as advance. Repayments are allocated FIFO to the oldest open
  debits, exactly like a shopkeeper settles a khata.
- **Aging buckets** — every open rupee classified by days overdue:
  `current`, `0-7`, `8-30`, `31-60`, `60+`, per customer and shop-wide.
- **Repayment-risk score (0–100)** — from real history, not gut feeling:
  amount-weighted on-time ratio (35), average days late (25), balance vs
  credit-limit utilisation (25) and customer tenure (15). No history is
  treated as uncertain, never as proven good behaviour. Bands:
  low / medium / high / critical.
- **Credit-limit recommendations** — increase / keep / reduce / freeze with
  a suggested limit (rounded to Rs 500) and a plain-language reason.
- **Roman Urdu reminders** — polite and firm WhatsApp-style message text
  with the customer's name, exact balance and days overdue. Generated only;
  sending is always the shopkeeper's own action.
- **Daily collection priority** — who to remind first, ranked by
  amount × risk × days overdue (log-scaled so one huge balance doesn't bury
  everyone else), with a suggested tone per customer.
- **Shop cash-flow summary** — total outstanding, overdue vs current,
  advances held, over-limit customers, and expected recovery in the next
  7 and 30 days.
- **CSV import/export** — bring an existing khata in from a spreadsheet,
  export the full ledger or a balances-with-risk sheet back out.
- **Three interfaces** — FastAPI service, Streamlit dashboard and a CLI,
  all sharing one tested core.

## Quick start

```bash
pip install -r requirements.txt

# CLI — synthetic demo shop (30 customers, seeded)
PYTHONPATH=src python -m udhaarbook.cli demo --seed 42

# CLI — today's collection priority and a reminder message
PYTHONPATH=src python -m udhaarbook.cli priority --limit 10
PYTHONPATH=src python -m udhaarbook.cli reminder C001 --tone polite
PYTHONPATH=src python -m udhaarbook.cli customer C001 --json

# CLI — your own khata CSV (see data/sample_ledger.csv for the format)
PYTHONPATH=src python -m udhaarbook.cli summary --csv data/sample_ledger.csv
PYTHONPATH=src python -m udhaarbook.cli export --balances --csv data/sample_ledger.csv

# API
PYTHONPATH=src uvicorn udhaarbook.api:app --reload   # http://127.0.0.1:8000/docs

# Dashboard
PYTHONPATH=src streamlit run app.py
```

Or with Docker:

```bash
docker compose up --build   # API on :8000, dashboard on :8501
```

## API

| Endpoint | Description |
|---|---|
| `GET /health` | Service status, version, customer count |
| `POST /demo/load` | Load the seeded synthetic shop |
| `POST /customers` · `GET /customers` | Add / list customers with balances |
| `GET /customers/{id}` | Full detail: totals, aging, risk, limit advice, running balance |
| `POST /entries` | Add a debit (udhaar) or credit (repayment) entry |
| `GET /customers/{id}/aging` | Aging buckets for one customer |
| `GET /customers/{id}/risk` | Risk score with component breakdown |
| `GET /customers/{id}/credit-limit` | Credit-limit recommendation |
| `POST /reminders` | Generate Roman Urdu reminder text (never sends) |
| `GET /collection-priority` | Who to remind first today |
| `GET /summary` | Shop cash-flow summary with expected recovery |
| `GET /dashboard` | Summary + priority list + ready reminder texts |
| `POST /import/csv` · `GET /export/csv` | CSV import / full ledger export |
| `GET /export/balances.csv` | Balances with overdue and risk columns |

Example:

```json
POST /entries
{"id": "E101", "customer_id": "C001", "kind": "debit",
 "amount": 4500, "entry_date": "2026-12-18", "note": "atta, ghee, cheeni"}
```

## How it works

1. **FIFO allocation** — each repayment settles the oldest open debit first.
   The leftover open items drive aging; the settled allocations drive the
   repayment history (on-time ratio and days late are amount-weighted, so a
   late Rs 50,000 counts more than a late Rs 200).
2. **Risk score** — `35×(1 − on-time ratio) + 25×min(avg days late/60, 1) +
   25×min(utilisation, 1.5)/1.5 + 15/(1 + tenure months/6)`, capped at 100.
3. **Collection priority** — `log1p(balance) × (0.3 + risk/100) ×
   (1 + days overdue/30)`. Big, risky, long-overdue balances surface first;
   the log keeps the list useful instead of one-name-only.
4. **Expected recovery** — per customer, a 30-day recovery probability from
   risk and days overdue, with overdue money assumed to arrive sooner after
   a reminder; summed across the shop for the 7/30-day cash-flow view.

## Evaluation (synthetic simulation)

`python eval/run_eval.py` simulates 60 synthetic shops (40 customers each,
average outstanding **Rs 288,369**) where the shopkeeper can send only
5 reminders a day for 7 days. Reminded customers repay with a probability
that rises with their risk score (forgetful customers respond most to a
nudge; reliable ones mostly pay anyway), unreminded customers rarely pay
spontaneously. Assumptions are documented in the script — this is a
simulation, not real shop data.

| Strategy | Recovery of outstanding in 7 days |
|---|---|
| **Risk-based priority (kirana-udhaar-ledger)** | **60.27%** |
| Oldest-first baseline | 51.06% |

That is **+9.21 percentage points**, about **Rs 26,559 extra recovered per
shop** in the simulation, from reminding the right people first instead of
the oldest entries first.

## Project structure

```
src/udhaarbook/
  models.py     Customer / Entry with validation
  ledger.py     Balances, FIFO allocation, aging buckets
  risk.py       Repayment history, risk score, credit-limit advice
  reminders.py  Roman Urdu polite/firm reminder text
  priority.py   Daily collection priority (+ oldest-first baseline)
  cashflow.py   Shop summary, expected 7/30-day recovery
  csv_io.py     Ledger CSV import/export, balances export
  data.py       Deterministic synthetic kirana shop
  service.py    Dashboard/detail orchestration
  schemas.py    Pydantic request models
  api.py        FastAPI app        cli.py   Command-line interface
app.py          Streamlit dashboard
data/sample_ledger.csv   Sample khata (12 synthetic customers)
eval/run_eval.py         Priority vs oldest-first simulation
tests/                   102 tests
```

## Tests

```bash
python -m pytest -q   # 102 passed
```

## Roadmap

- SQLite persistence so a real shop's khata survives restarts
- Partial-payment plans (qist schedule) for critical-risk customers
- Monthly customer statement export (PDF) for dispute-free settlement
- Multi-shop support with per-shop credit-day policies

## License

MIT — Muhammad Talha Mazhar
