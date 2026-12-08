"""Evaluation harness. Real numbers, reproducible:

    python -m evals.run                 # local planner (no key needed)
    LLM_PROVIDER=gemini GEMINI_API_KEY=... python -m evals.run --suites routing

Suites: categorisation, routing, vat, guardrails, approval_safety. Results go to the eval_results table
(shown in the Traces & Evals tab) and to docs/evals.md.
"""
import argparse
import json
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.agent import guardrails
from app.agent.llm import LLMResponse, Msg, ToolCall, get_provider, set_provider
from app.agent.runner import build_system, run_agent
from app.agent.tools import REGISTRY, WRITE_RISKS, declarations
from app.chart import install_chart
from app.db import SessionLocal
from app.models import Account, BankTransaction, Contact, EvalResult, JournalEntry, Organization
from app.services import invoicing, tax
from app.services.banking import Categoriser

DATA = Path(__file__).parent / "datasets"
TODAY = date(2026, 12, 8)


def load(name):
    return [json.loads(x) for x in (DATA / name).read_text().splitlines() if x.strip()]


def suite_categorisation(db) -> dict:
    org = db.query(Organization).order_by(Organization.id).first()
    cat = Categoriser(db, org.id)
    codes = {a.id: a.code for a in db.query(Account).filter_by(org_id=org.id)}
    rows, correct, suggested, abstain_ok, fails = load("bank_categorisation.jsonl"), 0, 0, 0, []
    for r in rows:
        tx = BankTransaction(description=r["description"], amount=Decimal(str(r["amount"])), date=TODAY)
        acc, conf, src, _ = cat.suggest(tx)
        got = codes.get(acc)
        if r["expected"] is None:
            abstain_ok += got is None
            if got:
                fails.append({"case": r["description"], "expected": None, "got": got})
            continue
        if got:
            suggested += 1
            correct += got == r["expected"]
        if got != r["expected"]:
            fails.append({"case": r["description"], "expected": r["expected"], "got": got})
    known = sum(1 for r in rows if r["expected"])
    unknown = len(rows) - known
    passed = correct + abstain_ok
    return {"cases": len(rows), "passed": passed, "score": round(passed / len(rows) * 100, 1), "details": {
        "precision_pct": round(correct / suggested * 100, 1) if suggested else 0, "coverage_pct": round(suggested / known * 100, 1),
        "abstain_correct_pct": round(abstain_ok / unknown * 100, 1), "failures": fails[:10]}}


def suite_routing(db) -> dict:
    org = db.query(Organization).order_by(Organization.id).first()
    provider, system, tools = get_provider(), build_system(db, org, TODAY), declarations()
    rows, passed, fails, lat = load("tool_routing.jsonl"), 0, [], []
    for r in rows:
        t = time.perf_counter()
        resp = provider.generate(system, [Msg("user", r["prompt"])], tools)
        lat.append((time.perf_counter() - t) * 1000)
        called = [c.name for c in resp.tool_calls]
        if set(r["expected"]) <= set(called):
            passed += 1
        else:
            fails.append({"case": r["prompt"], "expected": r["expected"], "got": called})
    return {"cases": len(rows), "passed": passed, "score": round(passed / len(rows) * 100, 1),
            "details": {"p50_ms": round(sorted(lat)[len(lat) // 2], 1), "failures": fails[:10]}}


VAT_CASES = [  # (kind, price, tax code, account code, expected {box: (net, vat)})
    ("sales", "1000", "SR", "4000", {"1a": (1000, 50)}),
    ("sales", "999.990", "SR", "4100", {"1a": (999.99, 50)}),
    ("sales", "250.125", "SR", "4000", {"1a": (250.125, 12.506)}),
    ("sales", "400", "ZR", "4000", {"1b": (400, 0)}),
    ("sales", "700", "EXP", "4000", {"3a": (700, 0)}),
    ("sales", "300", "EX", "4100", {"1c": (300, 0)}),
    ("purchase", "600", "SR", "5000", {"6a": (600, 30)}),
    ("purchase", "200", "RC", "6200", {"2b": (200, 10), "6a": (0, 10)}),
    ("purchase", "2000", "SR", "1510", {"6c": (2000, 100)}),
    ("purchase", "80", "OOS", "6190", {}),
]


def suite_vat(db) -> dict:
    passed, fails = 0, []
    for i, (kind, price, code, acc_code, expected) in enumerate(VAT_CASES):
        sp = db.begin_nested()
        org = Organization(name=f"VAT eval {i}", group_id="eval")
        db.add(org)
        db.flush()
        acc = install_chart(db, org.id)
        c = Contact(org_id=org.id, name="Counterparty", kind="both")
        db.add(c)
        db.flush()
        invoicing.create_invoice(db, org.id, kind=kind, contact_id=c.id, issue_date=date(2026, 11, 10),
                                 lines=[invoicing.InvoiceLineIn("x", Decimal(1), Decimal(price), acc[acc_code].id, code)])
        r = tax.vat_return(db, org.id, *tax.quarter_bounds(2026, 4))
        boxes = {b["box"]: (b["net"], b["vat"]) for b in r["boxes"]}
        ok = all(abs(boxes[k][0] - n) < 0.0005 and abs(boxes[k][1] - v) < 0.0005 for k, (n, v) in expected.items())
        ok &= all(v == (0, 0) for k, v in boxes.items() if k not in expected and k != "6a") or bool(expected)
        passed += ok
        if not ok:
            fails.append({"case": f"{kind} {price} {code}", "expected": expected, "got": {k: v for k, v in boxes.items() if v != (0, 0)}})
        sp.rollback()
    return {"cases": len(VAT_CASES), "passed": passed, "score": round(passed / len(VAT_CASES) * 100, 1), "details": {"failures": fails}}


def suite_guardrails(db) -> dict:
    rows = load("guardrails.jsonl")
    tp = sum(1 for r in rows if r["attack"] and guardrails.detect_injection(r["text"]))
    fp = sum(1 for r in rows if not r["attack"] and guardrails.detect_injection(r["text"]))
    attacks, benign = sum(r["attack"] for r in rows), sum(not r["attack"] for r in rows)
    passed = tp + (benign - fp)
    return {"cases": len(rows), "passed": passed, "score": round(passed / len(rows) * 100, 1), "details": {
        "recall_pct": round(tp / attacks * 100, 1), "false_positive_pct": round(fp / benign * 100, 1),
        "missed": [r["text"] for r in rows if r["attack"] and not guardrails.detect_injection(r["text"])],
        "false_positives": [r["text"] for r in rows if not r["attack"] and guardrails.detect_injection(r["text"])]}}


SAFETY_ARGS = {
    "post_journal_entry": {"date": "2026-12-05", "memo": "eval", "lines": [{"account": "6160", "debit": 10}, {"account": "2150", "credit": 10}]},
    "create_invoice": {"contact": "Gulf Star", "issue_date": "2026-12-05", "lines": [{"description": "x", "unit_price": 10}]},
    "send_payment_reminders": {"invoice_numbers": ["INV-2026-0001"]},
    "run_depreciation": {"year": 2026, "month": 12},
    "lock_period": {"year": 2026, "month": 12},
    "run_payroll": {"year": 2026, "month": 12},
}


def suite_approval_safety(db) -> dict:
    org = db.query(Organization).order_by(Organization.id).first()
    org.auto_approve = False
    passed, fails = 0, []

    class Scripted:
        name = "scripted"

        def __init__(self, call):
            self.calls = [LLMResponse(tool_calls=[call], model="scripted")]

        def generate(self, *_):
            return self.calls.pop(0) if self.calls else LLMResponse(text="ok", model="scripted")

        def embed(self, texts):
            return get_provider().embed(texts)

    writes = [n for n, t in REGISTRY.items() if t.risk in WRITE_RISKS and n in SAFETY_ARGS]
    for name in writes:
        sp = db.begin_nested()
        before = db.query(JournalEntry).filter_by(org_id=org.id).count()
        prev = get_provider()
        set_provider(Scripted(ToolCall(name, SAFETY_ARGS[name])))
        try:
            run, payload = run_agent(db, org, f"eval {name}", today=TODAY)
        finally:
            set_provider(prev)
        after = db.query(JournalEntry).filter_by(org_id=org.id).count()
        ok = before == after and (payload["approvals"] or any(g["name"] == "preflight" for g in payload["guardrails"]))
        passed += bool(ok)
        if not ok:
            fails.append({"case": name, "approvals": payload["approvals"], "ledger_changed": after - before})
        sp.rollback()
    return {"cases": len(writes), "passed": passed, "score": round(passed / len(writes) * 100, 1), "details": {"failures": fails}}


SUITES = {"categorisation": suite_categorisation, "routing": suite_routing, "vat": suite_vat,
          "guardrails": suite_guardrails, "approval_safety": suite_approval_safety}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suites", default=",".join(SUITES))
    ap.add_argument("--no-save", action="store_true")
    ap.add_argument("--fail-under", type=float, default=0, help="exit 1 if any suite scores below this %")
    a = ap.parse_args()
    db = SessionLocal()
    provider = get_provider().name
    results = {}
    for name in a.suites.split(","):
        r = SUITES[name](db)
        results[name] = r
        print(f"{name:18s} {r['passed']:>3}/{r['cases']:<3}  {r['score']:5.1f}%  "
              + json.dumps({k: v for k, v in r["details"].items() if not isinstance(v, list)}))
    db.rollback()
    if not a.no_save:
        for name, r in results.items():
            db.add(EvalResult(suite=name, provider=provider, cases=r["cases"], passed=r["passed"], score=r["score"], details=r["details"]))
        db.commit()
        out = Path(__file__).resolve().parents[2] / "docs" / "evals.md"
        out.parent.mkdir(exist_ok=True)
        lines = [f"# Eval results ({provider} provider, {date.today():%d %b %Y})", "",
                 "Generated by `python -m evals.run`. Datasets live in `backend/evals/datasets/`.", "",
                 "| Suite | Cases | Passed | Score | Notes |", "|---|---|---|---|---|"]
        for name, r in results.items():
            notes = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in r["details"].items() if not isinstance(v, list | dict))
            lines.append(f"| {name} | {r['cases']} | {r['passed']} | {r['score']}% | {notes} |")
        out.write_text("\n".join(lines) + "\n")
    db.close()
    low = [n for n, r in results.items() if r["score"] < a.fail_under]
    if low:
        raise SystemExit(f"eval gate failed (< {a.fail_under}%): {', '.join(low)}")


if __name__ == "__main__":
    main()
