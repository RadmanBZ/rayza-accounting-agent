"""Ledger, sales & purchases, banking, tax, payroll, assets, reports and close."""
import calendar
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select

from app.api.deps import Scope, scope
from app.models import (
    Account,
    BankAccount,
    BankRule,
    BankTransaction,
    Contact,
    Employee,
    FixedAsset,
    Invoice,
    JournalEntry,
    Payment,
    PayrollRun,
    TaxCode,
)
from app.money import d
from app.services import anomalies, audit, banking, close, forecast, invoicing, reports, tax
from app.services import assets as asset_svc
from app.services import payroll as payroll_svc
from app.services.ledger import LineIn, balances, post_entry, reverse_entry

router = APIRouter()


def _month(y: int | None, m: int | None, s: Scope) -> tuple[date, date]:
    y, m = y or s.today.year, m or s.today.month
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def _range(start: str | None, end: str | None, s: Scope) -> tuple[date, date]:
    e = date.fromisoformat(end) if end else s.today
    st = date.fromisoformat(start) if start else e.replace(day=1)
    return st, e


# ------------------------------------------------------------------ accounts & journals
@router.get("/accounts")
def accounts(s: Scope = Depends(scope)):
    bal = balances(s.db, s.org.id, end=s.today)
    rows = []
    for a in s.db.scalars(select(Account).where(Account.org_id == s.org.id).order_by(Account.code)):
        net = bal.get(a.id, Decimal(0))
        rows.append({"id": a.id, "code": a.code, "name": a.name, "type": a.type, "subtype": a.subtype,
                     "is_active": a.is_active, "balance": float(net if a.normal_side == "debit" else -net)})
    return {"accounts": rows}


class AccountIn(BaseModel):
    code: str
    name: str
    type: str
    subtype: str = "other"


@router.post("/accounts")
def create_account(body: AccountIn, s: Scope = Depends(scope)):
    s.require_write()
    if body.type not in ("asset", "liability", "equity", "income", "expense"):
        raise HTTPException(422, "Invalid account type")
    a = Account(org_id=s.org.id, **body.model_dump())
    s.db.add(a)
    s.db.flush()
    audit.record(s.db, s.org.id, s.actor, "account.created", "account", a.code, a.name)
    s.db.commit()
    return {"id": a.id}


@router.get("/journals")
def journals(q: str = "", source: str | None = None, page: int = 1, s: Scope = Depends(scope)):
    stmt = select(JournalEntry).where(JournalEntry.org_id == s.org.id)
    if q:
        stmt = stmt.where(or_(JournalEntry.memo.ilike(f"%{q}%"), JournalEntry.number.ilike(f"%{q}%")))
    if source:
        stmt = stmt.where(JournalEntry.source == source)
    total = s.db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = s.db.scalars(stmt.order_by(JournalEntry.date.desc(), JournalEntry.id.desc()).offset((page - 1) * 50).limit(50))
    return {"total": total, "page": page, "entries": [_je(e) for e in rows]}


def _je(e: JournalEntry, lines: bool = False) -> dict:
    out = {"id": e.id, "number": e.number, "date": e.date.isoformat(), "memo": e.memo, "source": e.source,
           "status": e.status, "created_by": e.created_by, "total": float(sum(ln.debit for ln in e.lines))}
    if lines:
        out["lines"] = [{"account": f"{ln.account.code} {ln.account.name}", "account_id": ln.account_id,
                         "debit": float(ln.debit), "credit": float(ln.credit), "description": ln.description,
                         "tax_code": ln.tax_code} for ln in e.lines]
    return out


@router.get("/journals/{jid}")
def journal(jid: int, s: Scope = Depends(scope)):
    e = s.db.get(JournalEntry, jid)
    if not e or e.org_id != s.org.id:
        raise HTTPException(404)
    return _je(e, lines=True)


class JLineIn(BaseModel):
    account_id: int
    debit: float = 0
    credit: float = 0
    description: str = ""


class JournalIn(BaseModel):
    date: date
    memo: str
    lines: list[JLineIn] = Field(min_length=2)


@router.post("/journals")
def create_journal(body: JournalIn, s: Scope = Depends(scope)):
    s.require_write()
    e = post_entry(s.db, s.org.id, body.date, body.memo,
                   [LineIn(ln.account_id, d(ln.debit), d(ln.credit), ln.description) for ln in body.lines],
                   source="manual", actor=s.actor)
    s.db.commit()
    return _je(e, lines=True)


@router.post("/journals/{jid}/reverse")
def reverse(jid: int, s: Scope = Depends(scope)):
    s.require_write()
    e = reverse_entry(s.db, s.org.id, jid, s.today, s.actor)
    s.db.commit()
    return _je(e, lines=True)


@router.get("/ledger/{account_id}")
def ledger(account_id: int, start: str | None = None, end: str | None = None, s: Scope = Depends(scope)):
    a = s.db.get(Account, account_id)
    if not a or a.org_id != s.org.id:
        raise HTTPException(404)
    st, e = _range(start, end, s)
    return reports.general_ledger(s.db, s.org.id, account_id, st, e)


# ------------------------------------------------------------------ contacts & invoices
@router.get("/contacts")
def contacts(kind: str | None = None, s: Scope = Depends(scope)):
    q = select(Contact).where(Contact.org_id == s.org.id)
    if kind:
        q = q.where(Contact.kind.in_((kind, "both")))
    open_bal = dict(s.db.execute(select(Invoice.contact_id, func.sum((Invoice.total - Invoice.amount_paid) * Invoice.fx_rate))
                                 .where(Invoice.org_id == s.org.id, Invoice.status.in_(("posted", "partial")))
                                 .group_by(Invoice.contact_id)).all())
    return {"contacts": [{"id": c.id, "name": c.name, "kind": c.kind, "email": c.email, "country": c.country,
                          "vat_number": c.vat_number, "terms": c.payment_terms_days,
                          "open_balance": float(open_bal.get(c.id) or 0)} for c in s.db.scalars(q.order_by(Contact.name))]}


class ContactIn(BaseModel):
    name: str
    kind: str = "customer"
    email: str = ""
    country: str = "OM"
    vat_number: str = ""
    payment_terms_days: int = 30


@router.post("/contacts")
def create_contact(body: ContactIn, s: Scope = Depends(scope)):
    s.require_write()
    c = Contact(org_id=s.org.id, **body.model_dump())
    s.db.add(c)
    s.db.commit()
    return {"id": c.id}


def _inv(i: Invoice, full: bool = False) -> dict:
    out = {"id": i.id, "kind": i.kind, "number": i.number, "contact": i.contact.name, "contact_id": i.contact_id,
           "issue_date": i.issue_date.isoformat(), "due_date": i.due_date.isoformat(), "currency": i.currency,
           "fx_rate": float(i.fx_rate), "status": i.status, "subtotal": float(i.subtotal), "tax_total": float(i.tax_total),
           "total": float(i.total), "amount_paid": float(i.amount_paid), "balance": float(i.balance),
           "reference": i.reference, "reminders_sent": i.reminders_sent}
    if full:
        out["lines"] = [{"description": ln.description, "quantity": float(ln.quantity), "unit_price": float(ln.unit_price),
                         "tax_code": ln.tax_code, "net": float(ln.net), "tax": float(ln.tax), "account_id": ln.account_id}
                        for ln in i.lines]
    return out


@router.get("/invoices")
def invoices(kind: str = "sales", status: str = "all", q: str = "", page: int = 1, s: Scope = Depends(scope)):
    stmt = select(Invoice).where(Invoice.org_id == s.org.id, Invoice.kind == kind)
    if status == "open":
        stmt = stmt.where(Invoice.status.in_(("posted", "partial")))
    elif status == "overdue":
        stmt = stmt.where(Invoice.status.in_(("posted", "partial")), Invoice.due_date < s.today)
    elif status != "all":
        stmt = stmt.where(Invoice.status == status)
    if q:
        stmt = stmt.join(Contact).where(or_(Invoice.number.ilike(f"%{q}%"), Contact.name.ilike(f"%{q}%")))
    total = s.db.scalar(select(func.count()).select_from(stmt.subquery()))
    sums = s.db.execute(select(func.coalesce(func.sum(Invoice.total * Invoice.fx_rate), 0),
                               func.coalesce(func.sum((Invoice.total - Invoice.amount_paid) * Invoice.fx_rate), 0))
                        .where(Invoice.id.in_(stmt.with_only_columns(Invoice.id)))).one()
    rows = s.db.scalars(stmt.order_by(Invoice.issue_date.desc(), Invoice.id.desc()).offset((page - 1) * 50).limit(50))
    return {"total": total, "sum_total": float(sums[0]), "sum_balance": float(sums[1]), "invoices": [_inv(i) for i in rows]}


@router.get("/invoices/{iid}")
def invoice(iid: int, s: Scope = Depends(scope)):
    i = s.db.get(Invoice, iid)
    if not i or i.org_id != s.org.id:
        raise HTTPException(404)
    out = _inv(i, full=True)
    out["payments"] = [{"date": p.date.isoformat(), "amount": float(p.amount)}
                       for p in s.db.scalars(select(Payment).where(Payment.invoice_id == i.id))]
    return out


class InvLineIn(BaseModel):
    description: str
    quantity: float = 1
    unit_price: float
    account_id: int
    tax_code: str = "SR"


class InvoiceIn(BaseModel):
    kind: str = "sales"
    contact_id: int
    issue_date: date
    due_date: date | None = None
    currency: str = "OMR"
    fx_rate: float = 1
    reference: str = ""
    lines: list[InvLineIn] = Field(min_length=1)


@router.post("/invoices")
def create_invoice(body: InvoiceIn, s: Scope = Depends(scope)):
    s.require_write()
    inv = invoicing.create_invoice(
        s.db, s.org.id, kind=body.kind, contact_id=body.contact_id, issue_date=body.issue_date, due_date=body.due_date,
        currency=body.currency, fx_rate=Decimal(str(body.fx_rate)), reference=body.reference, actor=s.actor,
        lines=[invoicing.InvoiceLineIn(ln.description, Decimal(str(ln.quantity)), Decimal(str(ln.unit_price)),
                                       ln.account_id, ln.tax_code) for ln in body.lines])
    s.db.commit()
    return _inv(inv, full=True)


class PaymentIn(BaseModel):
    amount: float
    date: date
    bank_account_id: int


@router.post("/invoices/{iid}/payments")
def pay(iid: int, body: PaymentIn, s: Scope = Depends(scope)):
    s.require_write()
    i = s.db.get(Invoice, iid)
    if not i or i.org_id != s.org.id:
        raise HTTPException(404)
    invoicing.record_payment(s.db, s.org.id, i, amount=Decimal(str(body.amount)), on=body.date,
                             bank_account_id=body.bank_account_id, actor=s.actor)
    s.db.commit()
    return _inv(i)


@router.post("/invoices/{iid}/void")
def void(iid: int, s: Scope = Depends(scope)):
    s.require_write()
    i = s.db.get(Invoice, iid)
    if not i or i.org_id != s.org.id:
        raise HTTPException(404)
    invoicing.void_invoice(s.db, s.org.id, i, s.today, s.actor)
    s.db.commit()
    return _inv(i)


# ------------------------------------------------------------------ banking
@router.get("/banking/accounts")
def bank_accounts(s: Scope = Depends(scope)):
    return {"accounts": [banking.reconciliation(s.db, s.org.id, b.id) | {"id": b.id, "bank": b.bank, "iban_last4": b.iban_last4}
                         for b in s.db.scalars(select(BankAccount).where(BankAccount.org_id == s.org.id))]}


@router.get("/banking/transactions")
def bank_txs(status: str = "open", page: int = 1, s: Scope = Depends(scope)):
    q = select(BankTransaction).where(BankTransaction.org_id == s.org.id)
    if status == "open":
        q = q.where(BankTransaction.status.in_(("unmatched", "suggested")))
    elif status != "all":
        q = q.where(BankTransaction.status == status)
    accs = {a.id: a for a in s.db.scalars(select(Account).where(Account.org_id == s.org.id))}
    rows = s.db.scalars(q.order_by(BankTransaction.date.desc(), BankTransaction.id.desc()).offset((page - 1) * 60).limit(60))
    out = []
    for t in rows:
        a = accs.get(t.suggested_account_id) if t.suggested_account_id else None
        inv = s.db.get(Invoice, t.suggested_invoice_id) if t.suggested_invoice_id else None
        out.append({"id": t.id, "date": t.date.isoformat(), "description": t.description, "amount": float(t.amount),
                    "status": t.status, "confidence": float(t.confidence), "source": t.category_source,
                    "explanation": t.explanation, "account": {"id": a.id, "label": f"{a.code} {a.name}"} if a else None,
                    "invoice": {"id": inv.id, "number": inv.number} if inv else None})
    return {"transactions": out}


@router.post("/banking/import")
async def bank_import(bank_account_id: int, file: UploadFile = File(...), s: Scope = Depends(scope)):
    s.require_write()
    raw = (await file.read())[:2_000_000].decode("utf-8-sig", errors="replace")
    res = banking.import_csv(s.db, s.org.id, bank_account_id, raw, s.actor)
    res["categorised"] = banking.categorise(s.db, s.org.id, s.actor)
    s.db.commit()
    return res


@router.post("/banking/categorise")
def bank_categorise(s: Scope = Depends(scope)):
    s.require_write()
    res = banking.categorise(s.db, s.org.id, s.actor)
    s.db.commit()
    return res


class ConfirmIn(BaseModel):
    account_id: int | None = None
    invoice_id: int | None = None
    tax_code: str = "OOS"
    create_rule: bool = False


@router.post("/banking/transactions/{tid}/confirm")
def bank_confirm(tid: int, body: ConfirmIn, s: Scope = Depends(scope)):
    s.require_write()
    t = s.db.get(BankTransaction, tid)
    if not t or t.org_id != s.org.id:
        raise HTTPException(404)
    banking.confirm(s.db, s.org.id, t, s.actor, body.account_id, body.invoice_id, body.tax_code)
    if body.create_rule and body.account_id:
        s.db.add(BankRule(org_id=s.org.id, pattern=banking.normalise(t.description)[:60].upper(), account_id=body.account_id,
                          tax_code=body.tax_code, created_by=s.actor))
    s.db.commit()
    return {"ok": True}


@router.post("/banking/transactions/{tid}/exclude")
def bank_exclude(tid: int, s: Scope = Depends(scope)):
    s.require_write()
    t = s.db.get(BankTransaction, tid)
    if not t or t.org_id != s.org.id:
        raise HTTPException(404)
    t.status = "excluded"
    audit.record(s.db, s.org.id, s.actor, "bank.excluded", "bank_transaction", t.id, t.description[:100])
    s.db.commit()
    return {"ok": True}


@router.get("/banking/rules")
def bank_rules(s: Scope = Depends(scope)):
    accs = {a.id: a for a in s.db.scalars(select(Account).where(Account.org_id == s.org.id))}
    return {"rules": [{"id": r.id, "pattern": r.pattern, "account": f"{accs[r.account_id].code} {accs[r.account_id].name}",
                       "tax_code": r.tax_code, "created_by": r.created_by}
                      for r in s.db.scalars(select(BankRule).where(BankRule.org_id == s.org.id))]}


# ------------------------------------------------------------------ tax
@router.get("/tax/vat-return")
def vat_return(year: int | None = None, quarter: int | None = None, s: Scope = Depends(scope)):
    y = year or s.today.year
    q = quarter or (s.today.month - 1) // 3 + 1
    out = tax.vat_return(s.db, s.org.id, *tax.quarter_bounds(y, q))
    out["history"] = []
    for k in range(4, 0, -1):
        qq, yy = q - k, y
        while qq <= 0:
            qq += 4
            yy -= 1
        r = tax.vat_return(s.db, s.org.id, *tax.quarter_bounds(yy, qq))
        out["history"].append({"label": f"Q{qq} {yy}", "output": r["output_vat"], "input": r["input_vat"], "net": r["net_payable"]})
    out["vat_number"] = s.org.vat_number
    return out


@router.get("/tax/codes")
def tax_codes(s: Scope = Depends(scope)):
    return {"codes": [{"code": t.code, "name": t.name, "rate": float(t.rate), "sales_box": t.sales_box,
                       "purchase_box": t.purchase_box, "reverse_charge": t.reverse_charge}
                      for t in s.db.scalars(select(TaxCode).where(TaxCode.org_id == s.org.id))]}


# ------------------------------------------------------------------ payroll
@router.get("/payroll")
def payroll(s: Scope = Depends(scope)):
    emps = s.db.scalars(select(Employee).where(Employee.org_id == s.org.id).order_by(Employee.name)).all()
    runs = s.db.scalars(select(PayrollRun).where(PayrollRun.org_id == s.org.id).order_by(PayrollRun.year.desc(), PayrollRun.month.desc()).limit(12))
    return {
        "employees": [{"id": e.id, "name": e.name, "position": e.position, "department": e.department, "nationality": e.nationality,
                       "basic": float(e.basic_salary), "allowances": float(e.housing_allowance + e.transport_allowance),
                       **{k: float(v) for k, v in payroll_svc.calc_payslip(e).items()}} for e in emps],
        "runs": [{"id": r.id, "period": f"{r.year}-{r.month:02d}", "status": r.status, "gross": float(r.gross), "net": float(r.net),
                  "employee_contrib": float(r.employee_contrib), "employer_contrib": float(r.employer_contrib),
                  "eosb": float(r.eosb_accrual), "headcount": len(r.payslips)} for r in runs],
        "rates": {k: {kk: float(vv) for kk, vv in v.items()} for k, v in payroll_svc.SPF_RATES.items()},
        "wage_cap": float(payroll_svc.SPF_WAGE_CAP),
    }


class PeriodIn(BaseModel):
    year: int
    month: int


@router.post("/payroll/run")
def payroll_run(body: PeriodIn, s: Scope = Depends(scope)):
    s.require_write()
    r = payroll_svc.run_payroll(s.db, s.org.id, body.year, body.month, s.actor)
    s.db.commit()
    return {"id": r.id, "net": float(r.net)}


# ------------------------------------------------------------------ assets
@router.get("/assets")
def assets(s: Scope = Depends(scope)):
    rows = s.db.scalars(select(FixedAsset).where(FixedAsset.org_id == s.org.id).order_by(FixedAsset.id))
    return {"assets": [{"id": a.id, "name": a.name, "category": a.category, "cost": float(a.cost), "salvage": float(a.salvage_value),
                        "life_months": a.useful_life_months, "acquired_on": a.acquired_on.isoformat(),
                        "accumulated": float(a.accumulated_depreciation), "nbv": float(a.net_book_value),
                        "monthly": float(d(a.monthly_depreciation)), "status": a.status,
                        "last_depreciated": a.last_depreciated.isoformat() if a.last_depreciated else None} for a in rows]}


class AssetIn(BaseModel):
    name: str
    category: str
    cost: float
    salvage_value: float = 0
    useful_life_months: int
    acquired_on: date
    asset_account_code: str = "1510"


@router.post("/assets")
def create_asset(body: AssetIn, s: Scope = Depends(scope)):
    s.require_write()
    acc = s.db.scalar(select(Account).where(Account.org_id == s.org.id, Account.code == body.asset_account_code))
    a = FixedAsset(org_id=s.org.id, name=body.name, category=body.category, cost=d(body.cost), salvage_value=d(body.salvage_value),
                   useful_life_months=body.useful_life_months, acquired_on=body.acquired_on, asset_account_id=acc.id)
    s.db.add(a)
    s.db.flush()
    audit.record(s.db, s.org.id, s.actor, "asset.created", "fixed_asset", a.id, a.name)
    s.db.commit()
    return {"id": a.id}


@router.post("/assets/depreciation")
def depreciation(body: PeriodIn, s: Scope = Depends(scope)):
    s.require_write()
    out = asset_svc.run_depreciation(s.db, s.org.id, body.year, body.month, s.actor)
    s.db.commit()
    return out


# ------------------------------------------------------------------ reports
@router.get("/reports/pl")
def pl(start: str | None = None, end: str | None = None, s: Scope = Depends(scope)):
    return reports.profit_and_loss(s.db, s.org.id, *_range(start, end, s))


@router.get("/reports/bs")
def bs(end: str | None = None, s: Scope = Depends(scope)):
    return reports.balance_sheet(s.db, s.org.id, date.fromisoformat(end) if end else s.today)


@router.get("/reports/cf")
def cf(start: str | None = None, end: str | None = None, s: Scope = Depends(scope)):
    return reports.cash_flow(s.db, s.org.id, *_range(start, end, s))


@router.get("/reports/tb")
def tb(end: str | None = None, s: Scope = Depends(scope)):
    return reports.trial_balance(s.db, s.org.id, date.fromisoformat(end) if end else s.today)


@router.get("/reports/aging")
def aging(kind: str = "sales", s: Scope = Depends(scope)):
    return reports.aging(s.db, s.org.id, kind, s.today)


@router.get("/reports/budget")
def budget(year: int | None = None, month: int | None = None, s: Scope = Depends(scope)):
    return reports.budget_vs_actual(s.db, s.org.id, year or s.today.year, month or s.today.month)


@router.get("/reports/consolidated")
def consolidated(start: str | None = None, end: str | None = None, s: Scope = Depends(scope)):
    return reports.consolidated(s.db, s.org.id, *_range(start, end, s))


@router.get("/reports/forecast")
def cash_forecast(days: int = 90, s: Scope = Depends(scope)):
    return forecast.forecast(s.db, s.org.id, s.today, min(days, 180))


@router.get("/reports/anomalies")
def anomaly_list(s: Scope = Depends(scope)):
    return {"findings": anomalies.scan(s.db, s.org.id, s.today)}


# ------------------------------------------------------------------ close
@router.get("/close")
def close_status(year: int | None = None, month: int | None = None, s: Scope = Depends(scope)):
    st, _ = _month(year, month, s)
    out = close.checklist(s.db, s.org.id, st.year, st.month)
    from app.models import Period
    out["periods"] = [{"period": f"{p.year}-{p.month:02d}", "status": p.status, "closed_by": p.closed_by,
                       "closed_at": p.closed_at.isoformat() if p.closed_at else None}
                      for p in s.db.scalars(select(Period).where(Period.org_id == s.org.id).order_by(Period.year.desc(), Period.month.desc()).limit(18))]
    return out


@router.post("/close/lock")
def lock(body: PeriodIn, s: Scope = Depends(scope)):
    s.require_approver()
    close.lock_period(s.db, s.org.id, body.year, body.month, s.actor)
    s.db.commit()
    return {"ok": True}
