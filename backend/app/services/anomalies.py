"""Anomaly detection over the books. Each finding has a severity, an explanation and a suggested fix."""
import statistics
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, BankTransaction, Invoice, JournalEntry, JournalLine


def scan(db: Session, org_id: int, today: date) -> list[dict]:
    out: list[dict] = []
    # 1. duplicate vendor bills: same vendor + amount within 7 days
    bills = list(db.scalars(select(Invoice).where(Invoice.org_id == org_id, Invoice.kind == "purchase",
                                                  Invoice.status != "void").order_by(Invoice.issue_date)))
    seen: dict[tuple, Invoice] = {}
    for b in bills:
        key = (b.contact_id, Decimal(b.total))
        prev = seen.get(key)
        if prev and (b.issue_date - prev.issue_date).days <= 7:
            out.append({"kind": "duplicate_bill", "severity": "high", "ref": b.number, "invoice_id": b.id,
                        "amount": float(b.total),
                        "title": f"Possible duplicate bill {b.number}",
                        "detail": f"Same vendor and amount as {prev.number} ({prev.issue_date:%d %b}).",
                        "fix": f"Void {b.number} if it is a duplicate."})
        seen[key] = b
    # 2. unusual expense postings: z-score > 3 per expense account (last 12 months)
    since = today - timedelta(days=365)
    rows = db.execute(select(JournalLine.account_id, Account.name, JournalLine.debit, JournalEntry.number,
                             JournalEntry.date)
                      .join(JournalEntry).join(Account)
                      .where(JournalEntry.org_id == org_id, Account.type == "expense", JournalLine.debit > 0,
                             JournalEntry.date >= since, JournalEntry.source.in_(("bill", "bank", "manual")))).all()
    per = defaultdict(list)
    for aid, name, amt, num, on in rows:
        per[(aid, name)].append((float(amt), num, on))
    for (_aid, name), items in per.items():
        if len(items) < 8:
            continue
        vals = [v for v, _, _ in items]
        mu, sd = statistics.mean(vals), statistics.pstdev(vals)
        for v, num, on in items:
            if sd and (v - mu) / sd > 3 and on >= today - timedelta(days=60):
                out.append({"kind": "unusual_amount", "severity": "medium", "ref": num, "amount": v,
                            "title": f"Unusual {name} posting {num}",
                            "detail": f"OMR {v:,.3f} is {(v - mu) / sd:.1f}σ above the 12-month mean of {mu:,.3f}.",
                            "fix": "Check the source document; reclassify if it is capital expenditure."})
    # 3. stale unreconciled bank lines
    stale = db.scalars(select(BankTransaction).where(BankTransaction.org_id == org_id,
                                                     BankTransaction.status.in_(("unmatched", "suggested")),
                                                     BankTransaction.date < today - timedelta(days=30))).all()
    if stale:
        out.append({"kind": "stale_bank", "severity": "medium", "ref": f"{len(stale)} lines",
                    "amount": float(sum(abs(Decimal(t.amount)) for t in stale)),
                    "title": f"{len(stale)} bank lines older than 30 days are unreconciled",
                    "detail": "Unreconciled items distort cash and VAT.", "fix": "Run bank categorisation."})
    # 4. weekend manual journals with round amounts (classic fraud signal)
    for je in db.scalars(select(JournalEntry).where(JournalEntry.org_id == org_id, JournalEntry.source == "manual",
                                                    JournalEntry.date >= today - timedelta(days=90))):
        total = sum(Decimal(ln.debit) for ln in je.lines)
        if je.date.weekday() in (4, 5) and total >= 1000 and total % 500 == 0:
            out.append({"kind": "weekend_round_journal", "severity": "low", "ref": je.number, "amount": float(total),
                        "title": f"Round-amount journal {je.number} posted on a weekend",
                        "detail": f"{je.memo} — OMR {total:,.3f} on {je.date:%a %d %b}.",
                        "fix": "Confirm supporting documents and approver."})
    # 5. overdue receivables concentration
    overdue = [i for i in db.scalars(select(Invoice).where(Invoice.org_id == org_id, Invoice.kind == "sales",
                                                           Invoice.status.in_(("posted", "partial"))))
               if (today - i.due_date).days > 60]
    if overdue:
        amt = sum(float(i.total) - float(i.amount_paid) for i in overdue)
        out.append({"kind": "ar_risk", "severity": "medium", "ref": f"{len(overdue)} invoices", "amount": amt,
                    "title": f"OMR {amt:,.3f} receivable is more than 60 days overdue",
                    "detail": "Consider an expected-credit-loss provision under IFRS 9.",
                    "fix": "Send final reminders and review the ECL provision."})
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(out, key=lambda f: order[f["severity"]])
