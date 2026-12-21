"""Streamlit dashboard. Run: PYTHONPATH=src streamlit run app.py"""
from __future__ import annotations
from datetime import date
import streamlit as st
from udhaarbook.cashflow import cashflow_summary
from udhaarbook.csv_io import export_balances_text, import_csv_text
from udhaarbook.data import synthetic_shop
from udhaarbook.priority import collection_priority
from udhaarbook.reminders import reminder_message

st.set_page_config(page_title="kirana-udhaar-ledger — Ledger Tracker", page_icon="📒", layout="wide")
st.title("📒 kirana-udhaar-ledger — Ledger Tracker")
st.caption("Kirana store udhaar: balances, aging, repayment risk, Roman Urdu "
           "reminders (text only) and who to remind first.")

with st.sidebar:
    shop_name = st.text_input("Shop name", "Meri Dukaan")
    seed = st.number_input("Demo seed", value=42, step=1)
    uploaded = st.file_uploader("Import ledger CSV", type="csv")
    as_of = st.date_input("As of", value=date(2026, 12, 18))

ledger = import_csv_text(uploaded.read().decode("utf-8")) if uploaded else synthetic_shop(seed=int(seed), as_of=as_of)
summary = cashflow_summary(ledger, as_of)
cols = st.columns(4)
cols[0].metric("Total outstanding", f"Rs {summary['total_outstanding']:,.0f}")
cols[1].metric("Overdue", f"Rs {summary['overdue_amount']:,.0f}")
cols[2].metric("Expected recovery (7d)", f"Rs {summary['expected_recovery_7d']:,.0f}")
cols[3].metric("Expected recovery (30d)", f"Rs {summary['expected_recovery_30d']:,.0f}")
st.subheader("Aging buckets (PKR)")
st.bar_chart(summary["aging"])
st.subheader("Aaj pehle in ko yaad dilayein — collection priority")
priority = collection_priority(ledger, as_of, limit=15)
st.dataframe(priority, use_container_width=True)
if priority:
    chosen = st.selectbox("Reminder text for", [p["customer_id"] for p in priority],
                          format_func=lambda cid: next(p["customer_name"] for p in priority
                                                       if p["customer_id"] == cid))
    tone = st.radio("Tone", ["polite", "firm"], horizontal=True)
    st.text_area("Copy karke WhatsApp par bhejein (ye app khud nahi bhejti)",
                 reminder_message(ledger, chosen, tone, shop_name, as_of)["message"], height=120)
st.download_button("Download balances CSV", export_balances_text(ledger, as_of),
                   file_name="balances.csv", mime="text/csv")
