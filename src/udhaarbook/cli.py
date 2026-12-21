"""CLI. Run: PYTHONPATH=src python -m udhaarbook.cli demo"""
from __future__ import annotations
import argparse, json, sys
from datetime import date
from .cashflow import cashflow_summary
from .csv_io import export_balances_text, export_csv_text, import_csv
from .data import synthetic_shop
from .priority import collection_priority
from .reminders import format_pkr, reminder_message
from .service import customer_detail

def _load(args):
    return import_csv(args.csv) if getattr(args, "csv", None) else synthetic_shop(seed=args.seed)

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="udhaarbook", description="Udhaar ledger tracker for kirana stores")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("demo", "summary", "priority"):
        s = sub.add_parser(name)
        s.add_argument("--csv"); s.add_argument("--seed", type=int, default=42)
        s.add_argument("--as-of"); s.add_argument("--json", action="store_true")
        if name == "priority":
            s.add_argument("--limit", type=int, default=10)
    s = sub.add_parser("customer"); s.add_argument("customer_id")
    s.add_argument("--csv"); s.add_argument("--seed", type=int, default=42); s.add_argument("--json", action="store_true")
    s = sub.add_parser("reminder"); s.add_argument("customer_id")
    s.add_argument("--tone", choices=["polite", "firm"], default="polite")
    s.add_argument("--shop-name", default="Meri Dukaan")
    s.add_argument("--csv"); s.add_argument("--seed", type=int, default=42)
    s = sub.add_parser("export"); s.add_argument("--csv"); s.add_argument("--seed", type=int, default=42)
    s.add_argument("--balances", action="store_true"); s.add_argument("--out")
    args = p.parse_args(argv)
    as_of = date.fromisoformat(args.as_of) if getattr(args, "as_of", None) else None
    try:
        ledger = _load(args)
        if args.cmd in ("demo", "summary"):
            summary = cashflow_summary(ledger, as_of)
            if args.json or args.cmd == "summary" and args.json:
                print(json.dumps(summary, indent=2))
            else:
                print(f"Customers: {summary['customers']}  "
                      f"({summary['customers_with_balance']} with balance)")
                print(f"Total outstanding: {format_pkr(summary['total_outstanding'])}")
                print(f"Overdue: {format_pkr(summary['overdue_amount'])}")
                print(f"Expected recovery 7d: {format_pkr(summary['expected_recovery_7d'])} | "
                      f"30d: {format_pkr(summary['expected_recovery_30d'])}")
                print("Aging:", summary["aging"])
                if args.cmd == "demo":
                    print("\nAaj pehle in ko yaad dilayein:")
                    for r in collection_priority(ledger, as_of, 5):
                        print(f"  {r['rank']}. {r['customer_name']} — {format_pkr(r['balance'])} "
                              f"({r['reason']}, risk {r['risk_score']})")
        elif args.cmd == "priority":
            rows = collection_priority(ledger, as_of, args.limit)
            if args.json:
                print(json.dumps(rows, indent=2))
            else:
                for r in rows:
                    print(f"{r['rank']}. {r['customer_name']} — {format_pkr(r['balance'])} "
                          f"risk={r['risk_score']} overdue={r['days_overdue']}d tone={r['suggested_tone']}")
        elif args.cmd == "customer":
            detail = customer_detail(ledger, args.customer_id, as_of)
            print(json.dumps(detail, indent=2) if args.json else
                  f"{detail['customer']['name']}: balance {format_pkr(detail['totals']['balance'])}, "
                  f"risk {detail['risk']['risk_score']} ({detail['risk']['band']}), "
                  f"limit advice: {detail['credit_limit_recommendation']['action']} -> "
                  f"{format_pkr(detail['credit_limit_recommendation']['recommended_limit'])}")
        elif args.cmd == "reminder":
            print(reminder_message(ledger, args.customer_id, args.tone, args.shop_name)["message"])
        elif args.cmd == "export":
            text = export_balances_text(ledger) if args.balances else export_csv_text(ledger)
            if args.out:
                open(args.out, "w", encoding="utf-8").write(text); print(f"Wrote {args.out}")
            else:
                print(text, end="")
    except (ValueError, KeyError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr); return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
