"""Tool registry. Each tool declares a pydantic argument model, a risk level and an executor.

Risk levels:
  read   - no side effects, executed immediately
  low    - reversible, non-financial side effects (memory, suggestions): executed immediately
  medium - changes the books or sends messages: needs human approval (unless org auto-approve limit)
  high   - irreversible / period-level (lock period, payroll): always needs human approval
"""
import calendar
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Account,
    BankAccount,
    BankTransaction,
    Contact,
    Invoice,
    JournalEntry,
    MemoryFact,
    Organization,
)
from app.money import d
from app.services import anomalies, banking, close, forecast, invoicing, reports, tax
from app.services import assets as asset_svc
from app.services import payroll as payroll_svc
from app.services.errors import DomainError
from app.services.ledger import LineIn, account_balance, post_entry


@dataclass
class Ctx:
    db: Session
    org: Organization
    actor: str
    today: date


@dataclass
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    risk: Literal["read", "low", "medium", "high"]
    fn: Callable[[Ctx, Any], dict]
    summarize: Callable[[Any], tuple[str, Decimal]] | None = None  # approval title + amount


REGISTRY: dict[str, Tool] = {}


def tool(name: str, description: str, args: type[BaseModel], risk: str = "read", summarize=None):
    def deco(fn):
        REGISTRY[name] = Tool(name, description, args, risk, fn, summarize)  # type: ignore[arg-type]
        return fn
    return deco


def gemini_schema(model: type[BaseModel]) -> dict:
    raw = model.model_json_schema()
    defs = raw.get("$defs", {})

    def clean(s: dict) -> dict:
        if "$ref" in s:
            s = defs[s["$ref"].split("/")[-1]]
        if "anyOf" in s:  # Optional[X]
            non_null = [x for x in s["anyOf"] if x.get("type") != "null"]
            out = clean(non_null[0])
            out["nullable"] = True
            if "description" in s:
                out["description"] = s["description"]
            return out
        out: dict = {"type": s.get("type", "string")}
        for k in ("description", "enum", "format"):
            if k in s:
                out[k] = s[k]
        if out["type"] == "object":
            out["properties"] = {k: clean(v) for k, v in s.get("properties", {}).items()}
            if s.get("required"):
                out["required"] = s["required"]
        if out["type"] == "array":
            out["items"] = clean(s.get("items", {}))
        return out

    schema = clean(raw)
    if not schema.get("properties"):
        return {"type": "object", "properties": {}}
    return schema


def declarations() -> list[dict]:
    return [{"name": t.name, "description": f"[{t.risk}] {t.description}", "parameters": gemini_schema(t.args)}
            for t in REGISTRY.values()]


# ----------------------------------------------------------------- helpers
def _month_bounds(ctx: Ctx, year: int | None, month: int | None) -> tuple[date, date]:
    y, m = year or ctx.today.year, month or ctx.today.month
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def _find_account(ctx: Ctx, ref: str) -> Account:
    accs = list(ctx.db.scalars(select(Account).where(Account.org_id == ctx.org.id, Account.is_active)))
    ref_l = ref.lower().strip()
    for a in accs:
        if a.code == ref_l or a.name.lower() == ref_l:
            return a
    words = set(ref_l.replace("&", " ").split())
    best = max(accs, key=lambda a: len(words & set(a.name.lower().split())), default=None)
    if best and words & set(best.name.lower().split()):
        return best
    raise DomainError(f"No account matches '{ref}'", "unknown_account")


def _invoice_row(i: Invoice, today: date) -> dict:
    return {"id": i.id, "number": i.number, "kind": i.kind, "contact": i.contact.name if i.contact else "",
            "issue_date": i.issue_date.isoformat(), "due_date": i.due_date.isoformat(), "currency": i.currency,
            "total": float(i.total), "balance": float(i.balance), "status": i.status,
            "days_overdue": max(0, (today - i.due_date).days)}


# ----------------------------------------------------------------- planning & memory
class PlanStep(BaseModel):
    title: str
    tool: str = Field(description="Name of the tool that will do this step")


class PlanArgs(BaseModel):
    goal: str
    steps: list[PlanStep] = Field(description="Ordered steps; each maps to one tool")


@tool("create_plan", "Record a step-by-step plan before multi-step work. Call first for tasks with 3+ steps.",
      PlanArgs)
def create_plan(ctx: Ctx, a: PlanArgs) -> dict:
    return {"goal": a.goal, "steps": [s.model_dump() for s in a.steps]}


class RecallArgs(BaseModel):
    query: str = ""


@tool("recall_memory", "Read the company's saved preferences, policies and facts.", RecallArgs)
def recall_memory(ctx: Ctx, a: RecallArgs) -> dict:
    facts = ctx.db.scalars(select(MemoryFact).where(MemoryFact.org_id == ctx.org.id)).all()
    q = a.query.lower()
    return {"facts": [{"key": f.key, "value": f.value} for f in facts if not q or q in (f.key + f.value).lower()]}


class RememberArgs(BaseModel):
    key: str = Field(description="short snake_case key, e.g. reminder_tone")
    value: str


@tool("remember_fact", "Save a lasting company preference or policy to memory.", RememberArgs, risk="low")
def remember_fact(ctx: Ctx, a: RememberArgs) -> dict:
    existing = ctx.db.scalar(select(MemoryFact).where(MemoryFact.org_id == ctx.org.id, MemoryFact.key == a.key))
    if existing:
        existing.value = a.value
    else:
        ctx.db.add(MemoryFact(org_id=ctx.org.id, key=a.key, value=a.value, source=ctx.actor))
    ctx.db.flush()
    return {"saved": a.key}


class KnowledgeArgs(BaseModel):
    query: str
    k: int = 4


@tool("search_knowledge", "Search the tax & accounting knowledge base (Oman VAT law, SPF payroll, IFRS). "
      "Use for any rule or treatment question and cite the sources.", KnowledgeArgs)
def search_knowledge(ctx: Ctx, a: KnowledgeArgs) -> dict:
    from app.agent.rag import search

    return {"results": search(ctx.db, a.query, k=min(a.k, 6))}


# ----------------------------------------------------------------- reports (read)
class PeriodArgs(BaseModel):
    year: int | None = None
    month: int | None = Field(None, description="1-12; omit for the current month")
    months: int = Field(1, description="Number of months ending at year/month")


def _range(ctx: Ctx, a: PeriodArgs) -> tuple[date, date]:
    start, end = _month_bounds(ctx, a.year, a.month)
    m = start.month - (a.months - 1)
    y = start.year
    while m <= 0:
        m += 12
        y -= 1
    return date(y, m, 1), end


@tool("get_profit_and_loss", "Income statement (IFRS) for a period.", PeriodArgs)
def get_pl(ctx: Ctx, a: PeriodArgs) -> dict:
    return reports.profit_and_loss(ctx.db, ctx.org.id, *_range(ctx, a))


@tool("get_balance_sheet", "Statement of financial position at the end of a month.", PeriodArgs)
def get_bs(ctx: Ctx, a: PeriodArgs) -> dict:
    return reports.balance_sheet(ctx.db, ctx.org.id, _month_bounds(ctx, a.year, a.month)[1])


@tool("get_cash_flow", "Cash-flow statement (indirect method) for a period.", PeriodArgs)
def get_cf(ctx: Ctx, a: PeriodArgs) -> dict:
    return reports.cash_flow(ctx.db, ctx.org.id, *_range(ctx, a))


@tool("get_trial_balance", "Trial balance at the end of a month.", PeriodArgs)
def get_tb(ctx: Ctx, a: PeriodArgs) -> dict:
    return reports.trial_balance(ctx.db, ctx.org.id, _month_bounds(ctx, a.year, a.month)[1])


class AgingArgs(BaseModel):
    kind: Literal["sales", "purchase"] = "sales"


@tool("get_aging", "Receivables (sales) or payables (purchase) aging by customer/vendor.", AgingArgs)
def get_aging(ctx: Ctx, a: AgingArgs) -> dict:
    return reports.aging(ctx.db, ctx.org.id, a.kind, ctx.today)


class BudgetArgs(BaseModel):
    year: int | None = None
    through_month: int | None = None


@tool("budget_vs_actual", "Budget vs actual by account, year to date.", BudgetArgs)
def get_budget(ctx: Ctx, a: BudgetArgs) -> dict:
    return reports.budget_vs_actual(ctx.db, ctx.org.id, a.year or ctx.today.year, a.through_month or ctx.today.month)


class AccountArgs(BaseModel):
    account: str = Field(description="Account code or name")


@tool("get_account_balance", "Current balance of one ledger account.", AccountArgs)
def get_account(ctx: Ctx, a: AccountArgs) -> dict:
    acc = _find_account(ctx, a.account)
    return {"code": acc.code, "name": acc.name, "type": acc.type,
            "balance": float(account_balance(ctx.db, ctx.org.id, acc))}


class SearchArgs(BaseModel):
    text: str = ""
    min_amount: float | None = None
    days: int = 90


@tool("search_journal", "Search posted journal entries by memo text and amount.", SearchArgs)
def search_journal(ctx: Ctx, a: SearchArgs) -> dict:
    q = select(JournalEntry).where(JournalEntry.org_id == ctx.org.id,
                                   JournalEntry.date >= ctx.today - timedelta(days=a.days))
    if a.text:
        q = q.where(JournalEntry.memo.ilike(f"%{a.text}%"))
    rows = []
    for je in ctx.db.scalars(q.order_by(JournalEntry.date.desc()).limit(40)):
        total = sum(float(ln.debit) for ln in je.lines)
        if a.min_amount and total < a.min_amount:
            continue
        rows.append({"number": je.number, "date": je.date.isoformat(), "memo": je.memo, "source": je.source,
                     "total": total, "lines": [{"account": ln.account.code + " " + ln.account.name,
                                                "debit": float(ln.debit), "credit": float(ln.credit)} for ln in je.lines]})
    return {"entries": rows[:15]}


class ListInvArgs(BaseModel):
    kind: Literal["sales", "purchase"] = "sales"
    status: Literal["open", "overdue", "paid", "all"] = "open"
    contact: str = ""


@tool("list_invoices", "List sales invoices or vendor bills, e.g. open or overdue ones.", ListInvArgs)
def list_invoices(ctx: Ctx, a: ListInvArgs) -> dict:
    q = select(Invoice).where(Invoice.org_id == ctx.org.id, Invoice.kind == a.kind)
    if a.status in ("open", "overdue"):
        q = q.where(Invoice.status.in_(("posted", "partial")))
    if a.status == "overdue":
        q = q.where(Invoice.due_date < ctx.today)
    if a.status == "paid":
        q = q.where(Invoice.status == "paid")
    if a.contact:
        q = q.join(Contact).where(Contact.name.ilike(f"%{a.contact}%"))
    rows = [_invoice_row(i, ctx.today) for i in ctx.db.scalars(q.order_by(Invoice.due_date).limit(50))]
    return {"invoices": rows, "count": len(rows), "total_balance": round(sum(r["balance"] for r in rows), 3)}


@tool("compute_vat_return", "Prepare the Oman VAT return (boxes 1a-6c) for a quarter or month range.", PeriodArgs)
def compute_vat(ctx: Ctx, a: PeriodArgs) -> dict:
    if a.months == 1 and not a.month:
        q = (ctx.today.month - 1) // 3 + 1
        start, end = tax.quarter_bounds(ctx.today.year, q)
    else:
        start, end = _range(ctx, a)
    return tax.vat_return(ctx.db, ctx.org.id, start, end)


class WhatIf(BaseModel):
    date: str = Field(description="ISO date")
    amount: float
    kind: Literal["once", "monthly"] = "once"
    months: int = 1
    label: str = ""


class ForecastArgs(BaseModel):
    days: int = 90
    scenarios: list[WhatIf] = Field(default_factory=list, description="Optional what-if cash outflows")


@tool("forecast_cash", "Forecast daily cash for the next N days with optional what-if purchases or leases.",
      ForecastArgs)
def forecast_cash(ctx: Ctx, a: ForecastArgs) -> dict:
    base = forecast.forecast(ctx.db, ctx.org.id, ctx.today, a.days)
    if not a.scenarios:
        return base
    alt = forecast.forecast(ctx.db, ctx.org.id, ctx.today, a.days, [s.model_dump() for s in a.scenarios])
    return {"baseline": base, "scenario": alt, "scenarios": [s.model_dump() for s in a.scenarios]}


class EmptyArgs(BaseModel):
    pass


@tool("detect_anomalies", "Scan the books for duplicates, unusual amounts, stale bank lines and AR risk.", EmptyArgs)
def detect_anomalies(ctx: Ctx, a: EmptyArgs) -> dict:
    return {"findings": anomalies.scan(ctx.db, ctx.org.id, ctx.today)}


class BankArgs(BaseModel):
    bank_account_id: int | None = None


@tool("get_bank_reconciliation", "Bank vs ledger reconciliation status.", BankArgs)
def bank_recon(ctx: Ctx, a: BankArgs) -> dict:
    banks = ctx.db.scalars(select(BankAccount).where(BankAccount.org_id == ctx.org.id)).all()
    return {"accounts": [banking.reconciliation(ctx.db, ctx.org.id, b.id) for b in banks
                         if not a.bank_account_id or b.id == a.bank_account_id]}


@tool("list_unmatched_bank_lines", "Bank lines still to reconcile, with the agent's suggestions.", BankArgs)
def unmatched(ctx: Ctx, a: BankArgs) -> dict:
    q = select(BankTransaction).where(BankTransaction.org_id == ctx.org.id,
                                      BankTransaction.status.in_(("unmatched", "suggested")))
    rows = []
    for t in ctx.db.scalars(q.order_by(BankTransaction.date).limit(40)):
        acc = ctx.db.get(Account, t.suggested_account_id) if t.suggested_account_id else None
        rows.append({"id": t.id, "date": t.date.isoformat(), "description": t.description, "amount": float(t.amount),
                     "suggestion": (acc.code + " " + acc.name) if acc else (t.explanation or None),
                     "confidence": float(t.confidence), "source": t.category_source})
    return {"lines": rows, "count": len(rows)}


class CloseArgs(BaseModel):
    year: int | None = None
    month: int | None = None


@tool("get_close_checklist", "Month-end close checklist with what is done and what is left.", CloseArgs)
def close_checklist(ctx: Ctx, a: CloseArgs) -> dict:
    s, _ = _month_bounds(ctx, a.year, a.month)
    return close.checklist(ctx.db, ctx.org.id, s.year, s.month)


@tool("categorise_bank_transactions", "Suggest accounts/invoices for unreconciled bank lines (rules, history, "
      "similarity, invoice matching). Only writes suggestions; nothing is posted.", EmptyArgs, risk="low")
def categorise(ctx: Ctx, a: EmptyArgs) -> dict:
    return {"result": banking.categorise(ctx.db, ctx.org.id, ctx.actor)}


@tool("preview_payroll", "Preview payroll for a month with SPF contributions, without posting.", CloseArgs)
def preview_payroll(ctx: Ctx, a: CloseArgs) -> dict:
    from app.models import Employee

    emps = ctx.db.scalars(select(Employee).where(Employee.org_id == ctx.org.id, Employee.is_active)).all()
    rows = [{"name": e.name, "nationality": e.nationality, **{k: float(v) for k, v in payroll_svc.calc_payslip(e).items()}}
            for e in emps]
    return {"employees": rows, "gross": round(sum(r["gross"] for r in rows), 3), "net": round(sum(r["net"] for r in rows), 3)}


# ----------------------------------------------------------------- writes (approval)
class JLine(BaseModel):
    account: str = Field(description="Account code or name")
    debit: float = 0
    credit: float = 0
    description: str = ""


class JournalArgs(BaseModel):
    date: str = Field(description="ISO date")
    memo: str
    lines: list[JLine]


def _journal_summary(a: JournalArgs) -> tuple[str, Decimal]:
    total = d(sum(Decimal(str(ln.debit)) for ln in a.lines))
    return f"Journal: {a.memo}", total


@tool("post_journal_entry", "Propose a balanced journal entry (accruals, reclasses, corrections).", JournalArgs,
      risk="medium", summarize=_journal_summary)
def post_journal(ctx: Ctx, a: JournalArgs) -> dict:
    lines = [LineIn(_find_account(ctx, ln.account).id, debit=d(ln.debit), credit=d(ln.credit),
                    description=ln.description or a.memo) for ln in a.lines]
    je = post_entry(ctx.db, ctx.org.id, date.fromisoformat(a.date), a.memo, lines, source="agent", actor=ctx.actor)
    return {"posted": je.number}


class InvLine(BaseModel):
    description: str
    quantity: float = 1
    unit_price: float
    account: str = "4000"
    tax_code: Literal["SR", "ZR", "EX", "EXP", "RC", "OOS"] = "SR"


class CreateInvArgs(BaseModel):
    kind: Literal["sales", "purchase"] = "sales"
    contact: str
    issue_date: str
    lines: list[InvLine]
    currency: str = "OMR"
    reference: str = ""


def _inv_summary(a: CreateInvArgs) -> tuple[str, Decimal]:
    net = sum(Decimal(str(ln.quantity)) * Decimal(str(ln.unit_price)) for ln in a.lines)
    return f"Create {'invoice' if a.kind == 'sales' else 'bill'} for {a.contact}", d(net)


@tool("create_invoice", "Create and post a sales invoice or vendor bill with VAT.", CreateInvArgs, risk="medium",
      summarize=_inv_summary)
def create_invoice(ctx: Ctx, a: CreateInvArgs) -> dict:
    c = ctx.db.scalar(select(Contact).where(Contact.org_id == ctx.org.id, Contact.name.ilike(f"%{a.contact}%")))
    if not c:
        raise DomainError(f"No contact named {a.contact}")
    inv = invoicing.create_invoice(
        ctx.db, ctx.org.id, kind=a.kind, contact_id=c.id, issue_date=date.fromisoformat(a.issue_date),
        lines=[invoicing.InvoiceLineIn(ln.description, Decimal(str(ln.quantity)), Decimal(str(ln.unit_price)),
                                       _find_account(ctx, ln.account).id, ln.tax_code) for ln in a.lines],
        currency=a.currency, reference=a.reference, actor=ctx.actor)
    return {"created": inv.number, "total": float(inv.total)}


class MatchArgs(BaseModel):
    bank_transaction_ids: list[int] = Field(description="Bank lines to post using their current suggestion")


def _match_summary(a: MatchArgs) -> tuple[str, Decimal]:
    return f"Post {len(a.bank_transaction_ids)} reconciled bank lines", Decimal(0)


@tool("match_bank_transactions", "Post bank lines using their suggested account or invoice.", MatchArgs,
      risk="medium", summarize=_match_summary)
def match_bank(ctx: Ctx, a: MatchArgs) -> dict:
    done = []
    for tid in a.bank_transaction_ids:
        t = ctx.db.get(BankTransaction, tid)
        if t and t.org_id == ctx.org.id and t.status == "suggested":
            banking.confirm(ctx.db, ctx.org.id, t, ctx.actor)
            done.append(tid)
    return {"matched": len(done)}


class VoidArgs(BaseModel):
    invoice_number: str
    reason: str


@tool("void_invoice", "Void an unpaid invoice or bill (e.g. a duplicate) by reversing its entry.", VoidArgs,
      risk="medium", summarize=lambda a: (f"Void {a.invoice_number}: {a.reason}", Decimal(0)))
def void(ctx: Ctx, a: VoidArgs) -> dict:
    inv = ctx.db.scalar(select(Invoice).where(Invoice.org_id == ctx.org.id, Invoice.number == a.invoice_number))
    if not inv:
        raise DomainError(f"Invoice {a.invoice_number} not found")
    invoicing.void_invoice(ctx.db, ctx.org.id, inv, ctx.today, ctx.actor)
    return {"voided": inv.number}


class RemindArgs(BaseModel):
    invoice_numbers: list[str]
    tone: Literal["polite", "firm"] = "polite"


@tool("send_payment_reminders", "Queue reminder emails for overdue customer invoices.", RemindArgs, risk="medium",
      summarize=lambda a: (f"Send {len(a.invoice_numbers)} {a.tone} payment reminders", Decimal(0)))
def remind(ctx: Ctx, a: RemindArgs) -> dict:
    ids = list(ctx.db.scalars(select(Invoice.id).where(Invoice.org_id == ctx.org.id,
                                                      Invoice.number.in_(a.invoice_numbers))))
    msgs = invoicing.queue_reminders(ctx.db, ctx.org.id, ids, a.tone, ctx.actor)
    return {"queued": len(msgs)}


@tool("run_depreciation", "Post monthly straight-line depreciation for all active assets.", CloseArgs,
      risk="medium", summarize=lambda a: (f"Run depreciation {a.year or ''}-{a.month or ''}".strip("-"), Decimal(0)))
def run_dep(ctx: Ctx, a: CloseArgs) -> dict:
    s, _ = _month_bounds(ctx, a.year, a.month)
    return asset_svc.run_depreciation(ctx.db, ctx.org.id, s.year, s.month, ctx.actor)


@tool("run_payroll", "Calculate and post monthly payroll with SPF contributions.", CloseArgs, risk="high",
      summarize=lambda a: (f"Run payroll {a.year or ''}-{a.month or ''}".strip("-"), Decimal(0)))
def run_payroll(ctx: Ctx, a: CloseArgs) -> dict:
    s, _ = _month_bounds(ctx, a.year, a.month)
    r = payroll_svc.run_payroll(ctx.db, ctx.org.id, s.year, s.month, ctx.actor)
    return {"gross": float(r.gross), "net": float(r.net), "employees": len(r.payslips)}


@tool("lock_period", "Close and lock an accounting month so no more entries can be posted.", CloseArgs, risk="high",
      summarize=lambda a: (f"Lock period {a.year}-{a.month:02d}" if a.year and a.month else "Lock period", Decimal(0)))
def lock(ctx: Ctx, a: CloseArgs) -> dict:
    s, _ = _month_bounds(ctx, a.year, a.month)
    p = close.lock_period(ctx.db, ctx.org.id, s.year, s.month, ctx.actor)
    return {"locked": f"{p.year}-{p.month:02d}"}


WRITE_RISKS = ("medium", "high")
