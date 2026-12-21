"""Synthetic evaluation: risk-based collection priority vs oldest-first.

Simulation assumptions (documented, synthetic — not real shop data):
- Each shop has 40 customers with open udhaar; the shopkeeper can send
  only 5 reminders per day for 7 days.
- A reminded customer repays in full that day with probability that
  rises with the reminder "nudge": forgetful/risky customers respond
  most to being reminded, while reliable customers mostly pay anyway.
  p_pay_if_reminded = 0.25 + 0.55 * (risk/100), capped at 0.9.
- Unreminded customers repay spontaneously with p = 0.02/day if low
  risk, 0.005/day if high risk (reliable people need no chasing).
- Oldest-first wastes early reminder slots on small, ancient balances;
  amount x risk x overdue targets the money most at risk of being lost.
Metric: share of total outstanding recovered over 7 days, averaged
over 60 seeded shops. Writes eval/results.json.
Run: python eval/run_eval.py
"""
from __future__ import annotations
import json, random, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from udhaarbook.data import synthetic_shop          # noqa: E402
from udhaarbook.priority import collection_priority, oldest_first  # noqa: E402
from udhaarbook.risk import risk_score              # noqa: E402

AS_OF = date(2026, 12, 18)
DAYS, PER_DAY, SHOPS, CUSTOMERS = 7, 5, 60, 40

def simulate(ledger, order: list[str], rng: random.Random) -> float:
    balances = {cid: ledger.balance(cid) for cid in order}
    risks = {cid: risk_score(ledger, cid, AS_OF)["risk_score"] for cid in order}
    total = sum(balances.values())
    if total <= 0:
        return 0.0
    remaining = dict(balances)
    queue = list(order)
    recovered = 0.0
    for _ in range(DAYS):
        reminded = [c for c in queue if remaining[c] > 0][:PER_DAY]
        for cid in list(remaining):
            if remaining[cid] <= 0:
                continue
            if cid in reminded:
                p = min(0.9, 0.25 + 0.55 * risks[cid] / 100)
            else:
                p = 0.02 if risks[cid] < 40 else 0.005
            if rng.random() < p:
                recovered += remaining[cid]
                remaining[cid] = 0.0
    return recovered / total

def main() -> int:
    results = {"priority": [], "oldest_first": []}
    outstanding = []
    for seed in range(SHOPS):
        ledger = synthetic_shop(n_customers=CUSTOMERS, seed=1000 + seed, as_of=AS_OF)
        outstanding.append(sum(max(0, ledger.balance(c)) for c in ledger.customers))
        priority_order = [r["customer_id"] for r in collection_priority(ledger, AS_OF)]
        oldest_order = oldest_first(ledger, AS_OF)
        # same random stream conditions for both strategies per shop
        results["priority"].append(simulate(ledger, priority_order, random.Random(seed)))
        results["oldest_first"].append(simulate(ledger, oldest_order, random.Random(seed)))
    summary = {
        "shops": SHOPS, "customers_per_shop": CUSTOMERS, "days": DAYS,
        "reminders_per_day": PER_DAY,
        "avg_outstanding_pkr": round(sum(outstanding) / len(outstanding), 2),
        "recovery_rate_priority": round(sum(results["priority"]) / SHOPS, 4),
        "recovery_rate_oldest_first": round(sum(results["oldest_first"]) / SHOPS, 4),
    }
    summary["improvement_pp"] = round(
        (summary["recovery_rate_priority"] - summary["recovery_rate_oldest_first"]) * 100, 2)
    summary["extra_recovered_pkr_per_shop"] = round(
        summary["avg_outstanding_pkr"] *
        (summary["recovery_rate_priority"] - summary["recovery_rate_oldest_first"]), 2)
    out = Path(__file__).with_name("results.json")
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Wrote {out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
