"""90-day cash forecast: committed flows (open AR/AP) + learned recurring flows + uncertainty band.

AR is shifted by each customer's historical average days-late and weighted by collection probability.
Recurring outflows (payroll, rent, utilities...) use the trailing 3-month average per account.
"""
import statistics
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, BankTransaction, Invoice, Organization, Payment
from app.money import ZERO
from app.services.ledger import account_balance


def _customer_delay(db: Session, org_id: int) -> dict[int, float]:
    rows = db.execute(select(Invoice.contact_id, Invoice.due_date, Payment.date).join(Payment, Payment.invoice_id == Invoice.id)
                      .where(Invoice.org_id == org_id, Invoice.kind == "sales")).all()
    per: dict[int, list[int]] = defaultdict(list)
    for cid, due, paid in rows:
        per[cid].append((paid - due).days)
    return {cid: max(0.0, statistics.mean(v)) for cid, v in per.items()}


def cash_now(db: Session, org_id: int) -> Decimal:
    banks = db.scalars(select(Account).where(Account.org_id == org_id, Account.subtype.in_(("bank", "cash"))))
    return sum((account_balance(db, org_id, a) for a in banks), ZERO)


def forecast(db: Session, org_id: int, today: date, days: int = 90, what_if: list[dict] | None = None) -> dict:
    org = db.get(Organization, org_id)
    start_cash = float(cash_now(db, org_id))
    delays = _customer_delay(db, org_id)
    daily = defaultdict(float)
    inflow_ar = outflow_ap = 0.0
    for inv in db.scalars(select(Invoice).where(Invoice.org_id == org_id, Invoice.status.in_(("posted", "partial")))):
        bal = float((Decimal(inv.total) - Decimal(inv.amount_paid)) * Decimal(inv.fx_rate))
        if inv.kind == "sales":
            lag = delays.get(inv.contact_id, 7.0)
            when = max(today + timedelta(days=1), inv.due_date + timedelta(days=round(lag)))
            overdue_days = (today - inv.due_date).days
            prob = 0.95 if overdue_days < 30 else 0.75 if overdue_days < 90 else 0.4
            daily[when] += bal * prob
            inflow_ar += bal * prob
        else:
            when = max(today + timedelta(days=1), inv.due_date)
            daily[when] -= bal
            outflow_ap += bal
    # recurring flows from the last 90 days of bank lines not tied to invoices
    since = today - timedelta(days=90)
    recurring = db.execute(select(BankTransaction.date, BankTransaction.amount).where(
        BankTransaction.org_id == org_id, BankTransaction.date >= since, BankTransaction.date <= today,
        BankTransaction.suggested_invoice_id.is_(None), BankTransaction.status == "matched")).all()
    by_dom = defaultdict(float)
    for on, amt in recurring:
        by_dom[min(on.day, 28)] += float(amt) / 3
    for i in range(1, days + 1):
        dday = today + timedelta(days=i)
        daily[dday] += by_dom.get(min(dday.day, 28), 0.0) if dday.day <= 28 else 0.0
    for w in what_if or []:
        on = date.fromisoformat(w["date"])
        if w.get("kind") == "monthly":
            for k in range(int(w.get("months", 3))):
                m = on.month - 1 + k
                daily[date(on.year + m // 12, m % 12 + 1, min(on.day, 28))] -= float(w["amount"])
        else:
            daily[on] -= float(w["amount"])
    series, bal, low, low_day = [], start_cash, start_cash, today
    vol = statistics.pstdev([float(a) for _, a in recurring]) if len(recurring) > 2 else 500.0
    for i in range(1, days + 1):
        dday = today + timedelta(days=i)
        bal += daily.get(dday, 0.0)
        band = vol * (i ** 0.5) * 0.35
        if bal < low:
            low, low_day = bal, dday
        if i % 7 == 0 or i == days:
            series.append({"date": dday.isoformat(), "balance": round(bal, 3), "low": round(bal - band, 3),
                           "high": round(bal + band, 3)})
    buffer = float(org.min_cash_buffer)
    return {
        "today": today.isoformat(), "start_cash": round(start_cash, 3), "end_cash": round(bal, 3),
        "lowest": {"date": low_day.isoformat(), "balance": round(low, 3)}, "buffer": buffer,
        "breaches_buffer": low < buffer, "expected_ar_inflow": round(inflow_ar, 3),
        "committed_ap_outflow": round(outflow_ap, 3), "series": series,
    }
