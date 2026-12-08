"""Double-entry ledger: the single write path for every financial event."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import Account, JournalEntry, JournalLine, Period
from app.money import ZERO, d
from app.services import audit
from app.services.errors import DomainError


@dataclass
class LineIn:
    account_id: int
    debit: Decimal = ZERO
    credit: Decimal = ZERO
    description: str = ""
    contact_id: int | None = None
    tax_code: str | None = None


def account_by_code(db: Session, org_id: int, code: str) -> Account:
    acc = db.scalar(select(Account).where(Account.org_id == org_id, Account.code == code))
    if not acc:
        raise DomainError(f"Account {code} not found", "unknown_account")
    return acc


def account_by_subtype(db: Session, org_id: int, subtype: str) -> Account:
    acc = db.scalar(
        select(Account).where(Account.org_id == org_id, Account.subtype == subtype).order_by(Account.code)
    )
    if not acc:
        raise DomainError(f"No account with subtype {subtype}", "unknown_account")
    return acc


def ensure_period_open(db: Session, org_id: int, on: date) -> None:
    p = db.scalar(select(Period).where(Period.org_id == org_id, Period.year == on.year, Period.month == on.month))
    if p and p.status == "closed":
        raise DomainError(f"Period {on.year}-{on.month:02d} is closed", "period_closed")


def validate_lines(db: Session, org_id: int, lines: list[LineIn]) -> tuple[Decimal, Decimal]:
    if len(lines) < 2:
        raise DomainError("A journal entry needs at least two lines", "too_few_lines")
    dr = cr = ZERO
    ids = {ln.account_id for ln in lines}
    found = {
        a.id: a for a in db.scalars(select(Account).where(Account.org_id == org_id, Account.id.in_(ids)))
    }
    for ln in lines:
        a = found.get(ln.account_id)
        if a is None:
            raise DomainError(f"Account id {ln.account_id} does not belong to this entity", "unknown_account")
        if not a.is_active:
            raise DomainError(f"Account {a.code} is inactive", "inactive_account")
        debit, credit = d(ln.debit), d(ln.credit)
        if debit < 0 or credit < 0:
            raise DomainError("Amounts must be positive", "negative_amount")
        if debit and credit:
            raise DomainError("A line cannot have both debit and credit", "two_sided_line")
        if not debit and not credit:
            raise DomainError("A line must have an amount", "empty_line")
        dr += debit
        cr += credit
    if dr != cr:
        raise DomainError(f"Entry is not balanced: debits {dr} vs credits {cr}", "unbalanced")
    return dr, cr


def next_number(db: Session, org_id: int, on: date) -> str:
    prefix = f"JE-{on.year}-"
    last = db.scalar(
        select(func.max(JournalEntry.number)).where(
            JournalEntry.org_id == org_id, JournalEntry.number.like(prefix + "%")
        )
    )
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:05d}"


def post_entry(
    db: Session,
    org_id: int,
    on: date,
    memo: str,
    lines: list[LineIn],
    *,
    source: str = "manual",
    source_ref: str | None = None,
    actor: str = "system",
    currency: str = "OMR",
    fx_rate: Decimal = Decimal(1),
    audit_log: bool = True,
) -> JournalEntry:
    ensure_period_open(db, org_id, on)
    total, _ = validate_lines(db, org_id, lines)
    entry = JournalEntry(
        org_id=org_id, number=next_number(db, org_id, on), date=on, memo=memo[:300], source=source,
        source_ref=source_ref, status="posted", created_by=actor, currency=currency, fx_rate=fx_rate,
    )
    entry.lines = [
        JournalLine(
            account_id=ln.account_id, debit=d(ln.debit), credit=d(ln.credit),
            description=ln.description[:200], contact_id=ln.contact_id, tax_code=ln.tax_code,
        )
        for ln in lines
    ]
    db.add(entry)
    db.flush()
    if audit_log:
        audit.record(
            db, org_id, actor, "journal.posted", "journal_entry", entry.number,
            f"{memo} ({total:,.3f})", {"lines": len(lines), "total": str(total), "source": source},
        )
    return entry


def reverse_entry(db: Session, org_id: int, entry_id: int, on: date, actor: str) -> JournalEntry:
    orig = db.get(JournalEntry, entry_id)
    if not orig or orig.org_id != org_id:
        raise DomainError("Entry not found", "not_found")
    if orig.status == "void":
        raise DomainError("Entry already reversed", "already_void")
    lines = [
        LineIn(ln.account_id, debit=ln.credit, credit=ln.debit, description=f"Reversal: {ln.description}")
        for ln in orig.lines
    ]
    rev = post_entry(db, org_id, on, f"Reversal of {orig.number}", lines, source="manual", actor=actor)
    rev.reversal_of = orig.id
    orig.status = "void"
    return rev


def balances(
    db: Session, org_id: int, *, start: date | None = None, end: date | None = None,
    org_ids: list[int] | None = None,
) -> dict[int, Decimal]:
    """Net (debit - credit) per account over a date range, posted + voided-with-reversal entries."""
    orgs = org_ids or [org_id]
    q = (
        select(JournalLine.account_id, func.coalesce(func.sum(JournalLine.debit - JournalLine.credit), 0))
        .join(JournalEntry)
        .where(JournalEntry.org_id.in_(orgs), JournalEntry.status.in_(("posted", "void")))
        .group_by(JournalLine.account_id)
    )
    if start:
        q = q.where(JournalEntry.date >= start)
    if end:
        q = q.where(JournalEntry.date <= end)
    return {aid: Decimal(v) for aid, v in db.execute(q)}


def account_balance(db: Session, org_id: int, account: Account, end: date | None = None) -> Decimal:
    net = balances(db, org_id, end=end).get(account.id, ZERO)
    return d(net if account.normal_side == "debit" else -net)


def monthly_series(db: Session, org_id: int, types: tuple[str, ...], months: int, end: date) -> list[dict]:
    """Per-month totals for account types, signed by normal side."""
    start = date(end.year - (1 if end.month <= months - 1 else 0), (end.month - months) % 12 + 1, 1)
    month = func.date_trunc("month", JournalEntry.date)
    signed = case(
        (Account.type.in_(("asset", "expense")), JournalLine.debit - JournalLine.credit),
        else_=JournalLine.credit - JournalLine.debit,
    )
    q = (
        select(month.label("m"), Account.type, func.sum(signed))
        .select_from(JournalLine)
        .join(JournalEntry)
        .join(Account)
        .where(JournalEntry.org_id == org_id, JournalEntry.date >= start, JournalEntry.date <= end,
               Account.type.in_(types), JournalEntry.status.in_(("posted", "void")))
        .group_by("m", Account.type)
        .order_by("m")
    )
    out: dict[str, dict] = {}
    for m, t, v in db.execute(q):
        key = m.strftime("%Y-%m")
        out.setdefault(key, {"month": key})[t] = float(v)
    return list(out.values())
