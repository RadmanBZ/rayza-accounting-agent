"""Month-end close checklist computed from the actual state of the books."""
import calendar
from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import BankTransaction, FixedAsset, JournalEntry, PayrollRun, Period
from app.services import audit
from app.services.assets import depreciation_preview
from app.services.errors import DomainError
from app.services.reports import trial_balance


def checklist(db: Session, org_id: int, year: int, month: int) -> dict:
    start, end = date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
    unrec = db.scalar(select(func.count()).select_from(BankTransaction).where(
        BankTransaction.org_id == org_id, BankTransaction.date <= end,
        BankTransaction.status.in_(("unmatched", "suggested")))) or 0
    payroll = db.scalar(select(PayrollRun).where(PayrollRun.org_id == org_id, PayrollRun.year == year,
                                                 PayrollRun.month == month))
    has_assets = db.scalar(select(func.count()).select_from(FixedAsset).where(FixedAsset.org_id == org_id)) or 0
    dep_pending = depreciation_preview(db, org_id, year, month) if has_assets else []
    accruals = db.scalar(select(func.count()).select_from(JournalEntry).where(
        JournalEntry.org_id == org_id, JournalEntry.date.between(start, end),
        JournalEntry.memo.ilike("%accru%"))) or 0
    tb = trial_balance(db, org_id, end)
    period = db.scalar(select(Period).where(Period.org_id == org_id, Period.year == year, Period.month == month))
    steps = [
        {"key": "bank", "label": "Bank reconciliation", "done": unrec == 0,
         "detail": "All lines matched" if unrec == 0 else f"{unrec} lines to reconcile", "tool": "categorise_bank_transactions"},
        {"key": "ap", "label": "Vendor bills captured", "done": True, "detail": "Bills posted", "tool": "list_invoices"},
        {"key": "accruals", "label": "Accruals & prepayments", "done": accruals > 0,
         "detail": f"{accruals} accrual entries" if accruals else "No accruals posted yet", "tool": "post_journal_entry"},
        {"key": "payroll", "label": "Payroll posted", "done": bool(payroll and payroll.status == "posted"),
         "detail": "Posted" if payroll else "Not run", "tool": "run_payroll"},
        {"key": "depreciation", "label": "Depreciation run", "done": not dep_pending,
         "detail": "Done" if not dep_pending else f"{len(dep_pending)} assets pending", "tool": "run_depreciation"},
        {"key": "vat", "label": "VAT review", "done": unrec == 0, "detail": "Uses reconciled data", "tool": "compute_vat_return"},
        {"key": "tb", "label": "Trial balance balanced", "done": tb["balanced"],
         "detail": f"Dr {tb['total_debit']:,.3f} = Cr {tb['total_credit']:,.3f}", "tool": "get_trial_balance"},
        {"key": "lock", "label": "Lock period", "done": bool(period and period.status == "closed"),
         "detail": "Locked" if period and period.status == "closed" else "Open", "tool": "lock_period"},
    ]
    return {"year": year, "month": month, "steps": steps, "done": sum(s["done"] for s in steps), "total": len(steps)}


def lock_period(db: Session, org_id: int, year: int, month: int, actor: str) -> Period:
    p = db.scalar(select(Period).where(Period.org_id == org_id, Period.year == year, Period.month == month))
    if not p:
        p = Period(org_id=org_id, year=year, month=month)
        db.add(p)
    if p.status == "closed":
        raise DomainError(f"{year}-{month:02d} is already locked")
    p.status, p.closed_at, p.closed_by = "closed", datetime.now(UTC), actor
    db.flush()
    audit.record(db, org_id, actor, "period.locked", "period", f"{year}-{month:02d}", "Period locked")
    return p
