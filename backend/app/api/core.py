"""Auth, entities, dashboard, search, settings, audit, memory, automations."""
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.agent import automations
from app.api.deps import Scope, current_user, scope
from app.db import get_db
from app.models import (
    Account,
    AgentRun,
    Approval,
    AuditLog,
    Automation,
    Contact,
    Invoice,
    Membership,
    MemoryFact,
    Organization,
    OutboxMessage,
    User,
)
from app.money import d
from app.security import create_token, verify_password
from app.services import anomalies, audit, close, forecast, reports, tax
from app.services.ledger import monthly_series

router = APIRouter()


class LoginIn(BaseModel):
    email: str
    password: str


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == body.email.lower().strip()))
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"token": create_token(u.id), "user": {"id": u.id, "name": u.name, "email": u.email}}


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(select(Organization, Membership.role).join(Membership, Membership.org_id == Organization.id)
                      .where(Membership.user_id == user.id).order_by(Organization.id)).all()
    return {"user": {"id": user.id, "name": user.name, "email": user.email},
            "entities": [{"id": o.id, "name": o.name, "role": r, "currency": o.base_currency, "vat_number": o.vat_number,
                          "group": o.group_id} for o, r in rows]}


@router.get("/dashboard")
def dashboard(s: Scope = Depends(scope)):
    db, oid, today = s.db, s.org.id, s.today
    m_start = today.replace(day=1)
    prev_end = m_start - timedelta(days=1)
    prev_start = prev_end.replace(day=1)
    pl = reports.profit_and_loss(db, oid, m_start, today)
    pl_prev = reports.profit_and_loss(db, oid, prev_start, prev_end.replace(day=min(today.day, prev_end.day)))
    cash = float(forecast.cash_now(db, oid))
    cash_prev = 0.0
    from app.services.ledger import account_balance
    for a in db.scalars(select(Account).where(Account.org_id == oid, Account.subtype.in_(("bank", "cash")))):
        cash_prev += float(account_balance(db, oid, a, prev_end))
    ar = reports.aging(db, oid, "sales", today)
    overdue_n = db.scalar(select(func.count()).select_from(Invoice).where(
        Invoice.org_id == oid, Invoice.kind == "sales", Invoice.status.in_(("posted", "partial")),
        Invoice.due_date < today)) or 0
    q = (today.month - 1) // 3 + 1
    vat = tax.vat_return(db, oid, *tax.quarter_bounds(today.year, q))
    fc = forecast.forecast(db, oid, today, 90)
    history = []
    for i in range(5, -1, -1):
        y, m = today.year, today.month - i
        while m <= 0:
            m += 12
            y -= 1
        end = date(y, m, 28) if (y, m) != (today.year, today.month) else today
        bal = 0.0
        for a in db.scalars(select(Account).where(Account.org_id == oid, Account.subtype.in_(("bank", "cash")))):
            from calendar import monthrange
            e = today if (y, m) == (today.year, today.month) else date(y, m, monthrange(y, m)[1])
            bal += float(account_balance(db, oid, a, e))
        history.append({"date": end.isoformat(), "balance": round(bal, 3)})
    last_auto = db.scalar(select(AgentRun).where(AgentRun.org_id == oid, AgentRun.trigger == "automation")
                          .order_by(AgentRun.id.desc()).limit(1))
    pending = db.scalars(select(Approval).where(Approval.org_id == oid, Approval.status == "pending")
                         .order_by(Approval.id.desc())).all()
    ck = close.checklist(db, oid, prev_end.year, prev_end.month)
    pct = lambda a, b: round((a - b) / abs(b) * 100, 1) if b else 0.0  # noqa: E731
    return {
        "entity": s.org.name, "today": today.isoformat(),
        "kpis": {
            "cash": {"value": cash, "change_pct": pct(cash, cash_prev)},
            "revenue_mtd": {"value": pl["revenue"], "change_pct": pct(pl["revenue"], pl_prev["revenue"])},
            "receivables": {"value": ar["total"], "overdue_count": overdue_n},
            "vat_payable": {"value": vat["net_payable"], "due": vat["due_date"]},
            "net_profit_mtd": {"value": pl["net_profit"], "margin": pl["net_margin"]},
        },
        "cash_history": history, "forecast": fc, "pnl": pl, "aging": ar["buckets"],
        "approvals": [_approval(a) for a in pending[:6]], "approvals_count": len(pending),
        "close": ck, "anomalies": anomalies.scan(db, oid, today)[:5],
        "agent_summary": {"text": last_auto.answer, "at": last_auto.created_at.isoformat()} if last_auto else None,
        "trend": monthly_series(db, oid, ("income", "expense"), 12, today),
    }


def _approval(a: Approval) -> dict:
    return {"id": a.id, "tool": a.tool, "title": a.title, "detail": a.detail, "risk": a.risk, "amount": float(a.amount),
            "status": a.status, "run_id": a.run_id, "created_at": a.created_at.isoformat(), "decided_by": a.decided_by,
            "decided_at": a.decided_at.isoformat() if a.decided_at else None, "result": a.result, "args": a.args}


@router.get("/search")
def search(q: str, s: Scope = Depends(scope)):
    like = f"%{q}%"
    db, oid = s.db, s.org.id
    accs = db.scalars(select(Account).where(Account.org_id == oid, or_(Account.name.ilike(like), Account.code.ilike(like))).limit(5))
    invs = db.scalars(select(Invoice).where(Invoice.org_id == oid, Invoice.number.ilike(like)).limit(5))
    cons = db.scalars(select(Contact).where(Contact.org_id == oid, Contact.name.ilike(like)).limit(5))
    return {"results": [{"type": "account", "id": a.id, "label": f"{a.code} {a.name}", "href": f"/ledger?account={a.id}"} for a in accs]
            + [{"type": "invoice", "id": i.id, "label": f"{i.number} · {float(i.total):,.3f}", "href": f"/invoices/{i.id}"} for i in invs]
            + [{"type": "contact", "id": c.id, "label": c.name, "href": f"/contacts?id={c.id}"} for c in cons]}


@router.get("/entities")
def entities(s: Scope = Depends(scope)):
    return {"entities": [{"id": e.id, "name": e.name} for e in reports.group_entities(s.db, s.org.id)]}


class SettingsIn(BaseModel):
    auto_approve: bool | None = None
    auto_approve_limit: float | None = None
    min_cash_buffer: float | None = None


@router.get("/settings")
def get_settings_(s: Scope = Depends(scope)):
    o = s.org
    return {"name": o.name, "vat_number": o.vat_number, "currency": o.base_currency, "country": o.country,
            "auto_approve": o.auto_approve, "auto_approve_limit": float(o.auto_approve_limit),
            "min_cash_buffer": float(o.min_cash_buffer), "role": s.role}


@router.patch("/settings")
def patch_settings(body: SettingsIn, s: Scope = Depends(scope)):
    if s.role != "owner":
        raise HTTPException(403, "Only owners can change agent policy")
    before = get_settings_(s)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(s.org, k, d(v) if isinstance(v, float) else v)
    audit.record(s.db, s.org.id, s.actor, "settings.updated", "organization", s.org.id, "Agent policy changed",
                 {"before": before, "after": body.model_dump(exclude_none=True)})
    s.db.commit()
    return get_settings_(s)


@router.get("/audit")
def audit_log(limit: int = 100, actor_kind: str | None = None, s: Scope = Depends(scope)):
    q = select(AuditLog).where(AuditLog.org_id == s.org.id)
    if actor_kind:
        q = q.where(AuditLog.actor_kind == actor_kind)
    rows = s.db.scalars(q.order_by(AuditLog.id.desc()).limit(min(limit, 500)))
    return {"rows": [{"id": r.id, "at": r.at.isoformat(), "actor": r.actor, "actor_kind": r.actor_kind, "action": r.action,
                      "entity": r.entity, "entity_id": r.entity_id, "summary": r.summary, "hash": r.hash[:12]} for r in rows]}


@router.get("/audit/verify")
def audit_verify(s: Scope = Depends(scope)):
    return audit.verify_chain(s.db, s.org.id)


class MemoryIn(BaseModel):
    key: str
    value: str


@router.get("/memory")
def memory(s: Scope = Depends(scope)):
    return {"facts": [{"id": f.id, "key": f.key, "value": f.value, "source": f.source, "created_at": f.created_at.isoformat()}
                      for f in s.db.scalars(select(MemoryFact).where(MemoryFact.org_id == s.org.id).order_by(MemoryFact.id))]}


@router.post("/memory")
def add_memory(body: MemoryIn, s: Scope = Depends(scope)):
    s.require_write()
    s.db.add(MemoryFact(org_id=s.org.id, key=body.key, value=body.value, source=s.actor))
    s.db.commit()
    return memory(s)


@router.delete("/memory/{fid}")
def del_memory(fid: int, s: Scope = Depends(scope)):
    s.require_write()
    f = s.db.get(MemoryFact, fid)
    if not f or f.org_id != s.org.id:
        raise HTTPException(404)
    s.db.delete(f)
    s.db.commit()
    return {"ok": True}


@router.get("/automations")
def list_automations(s: Scope = Depends(scope)):
    rows = s.db.scalars(select(Automation).where(Automation.org_id == s.org.id).order_by(Automation.id))
    return {"automations": [{"id": a.id, "kind": a.kind, "name": a.name, "schedule": a.schedule, "enabled": a.enabled,
                             "last_run_at": a.last_run_at.isoformat() if a.last_run_at else None, "last_result": a.last_result}
                            for a in rows]}


class ToggleIn(BaseModel):
    enabled: bool


@router.patch("/automations/{aid}")
def toggle(aid: int, body: ToggleIn, s: Scope = Depends(scope)):
    s.require_write()
    a = s.db.get(Automation, aid)
    if not a or a.org_id != s.org.id:
        raise HTTPException(404)
    a.enabled = body.enabled
    s.db.commit()
    return {"ok": True}


@router.post("/automations/run")
def run_automations(s: Scope = Depends(scope)):
    s.require_write()
    out = automations.run_all(s.db, s.org, s.today)
    s.db.commit()
    return out


@router.get("/outbox")
def outbox(s: Scope = Depends(scope)):
    rows = s.db.scalars(select(OutboxMessage).where(OutboxMessage.org_id == s.org.id).order_by(OutboxMessage.id.desc()).limit(50))
    return {"messages": [{"id": m.id, "to": m.to, "subject": m.subject, "body": m.body, "status": m.status,
                          "created_at": m.created_at.isoformat()} for m in rows]}


_ = Decimal
