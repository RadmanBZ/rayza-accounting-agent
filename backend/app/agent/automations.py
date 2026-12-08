"""Scheduled agent automations. Read/low-risk work runs directly; anything that changes the books
is turned into proposals in the approval queue. Each run is traced like a chat run."""
import calendar
import time
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.runner import Recorder, _propose
from app.agent.tools import REGISTRY, Ctx
from app.models import AgentRun, Approval, Automation, Organization
from app.services import anomalies, banking, invoicing
from app.services.assets import depreciation_preview

DEFAULTS = [
    ("categorise_bank", "Categorise new bank lines", "daily 02:00"),
    ("anomaly_scan", "Scan for duplicates and anomalies", "daily 02:15"),
    ("overdue_reminders", "Draft reminders for overdue invoices", "daily 08:00"),
    ("depreciation", "Propose month-end depreciation", "monthly last day"),
]


def install(db: Session, org_id: int) -> None:
    for kind, name, sched in DEFAULTS:
        db.add(Automation(org_id=org_id, kind=kind, name=name, schedule=sched))
    db.flush()


def _pending(db: Session, org_id: int, tool: str) -> list[Approval]:
    return list(db.scalars(select(Approval).where(Approval.org_id == org_id, Approval.tool == tool,
                                                  Approval.status == "pending")))


def run_all(db: Session, org: Organization, today: date | None = None) -> dict:
    today = today or date.today()
    run = AgentRun(org_id=org.id, trigger="automation", prompt="Nightly automations", model="automation", status="running")
    db.add(run)
    db.flush()
    rec = Recorder(db, run)
    ctx = Ctx(db=db, org=org, actor=f"agent:run:{run.id}", today=today)
    payload: dict = {"plan": [], "blocks": [], "citations": [], "approvals": [], "guardrails": []}
    summary: dict = {}
    t0 = time.perf_counter()
    autos = {a.kind: a for a in db.scalars(select(Automation).where(Automation.org_id == org.id, Automation.enabled))}

    def call(name: str, args: dict):
        from app.agent.llm import ToolCall
        tool = REGISTRY[name]
        return _propose(ctx, rec, run, tool, tool.args.model_validate(args), ToolCall(name, args), payload, {},
                        time.perf_counter())

    if "categorise_bank" in autos:
        t = time.perf_counter()
        res = banking.categorise(db, org.id, ctx.actor)
        rec.step("tool", "categorise_bank_transactions", {}, res, ms=int((time.perf_counter() - t) * 1000))
        summary["categorised"] = sum(v for k, v in res.items() if k != "unknown")
        from app.models import BankTransaction
        ready = list(db.scalars(select(BankTransaction.id).where(
            BankTransaction.org_id == org.id, BankTransaction.status == "suggested", BankTransaction.confidence >= 0.9)))
        if ready and not _pending(db, org.id, "match_bank_transactions"):
            call("match_bank_transactions", {"bank_transaction_ids": ready})
    if "anomaly_scan" in autos:
        findings = anomalies.scan(db, org.id, today)
        rec.step("tool", "detect_anomalies", {}, {"findings": len(findings)})
        summary["anomalies"] = len(findings)
        pending_voids = {a.args.get("invoice_number") for a in _pending(db, org.id, "void_invoice")}
        for f in findings:
            if f["kind"] == "duplicate_bill" and f["ref"] not in pending_voids:
                call("void_invoice", {"invoice_number": f["ref"], "reason": f["detail"]})
    if "overdue_reminders" in autos:
        due = [i.number for i in invoicing.overdue(db, org.id, "sales", today) if (today - i.due_date).days >= 14]
        summary["overdue"] = len(due)
        if due and not _pending(db, org.id, "send_payment_reminders"):
            call("send_payment_reminders", {"invoice_numbers": due[:8], "tone": "polite"})
    if "depreciation" in autos:
        last_day = calendar.monthrange(today.year, today.month)[1]
        prev = today.replace(day=1) - timedelta(days=1)
        target = (today.year, today.month) if today.day == last_day else (prev.year, prev.month)
        if depreciation_preview(db, org.id, *target) and not _pending(db, org.id, "run_depreciation"):
            call("run_depreciation", {"year": target[0], "month": target[1]})
    for a in autos.values():
        a.last_run_at = datetime.now(UTC)
        a.last_result = summary
    run.status = "awaiting" if payload["approvals"] else "done"
    run.answer = (f"Categorised {summary.get('categorised', 0)} bank lines, found {summary.get('anomalies', 0)} anomalies, "
                  f"{summary.get('overdue', 0)} overdue invoices. {len(payload['approvals'])} proposals need approval.")
    run.latency_ms = int((time.perf_counter() - t0) * 1000)
    db.flush()
    return {"run_id": run.id, "summary": summary, "approvals": payload["approvals"]}
