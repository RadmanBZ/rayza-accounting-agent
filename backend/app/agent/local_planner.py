"""Deterministic planner used when no LLM key is configured (tests, CI, evals, offline demo).

It routes a request to tools with keyword intents and writes the answer from tool results with
templates. It is intentionally simple and transparent; GeminiProvider replaces it in production.
"""
import calendar
import re
from datetime import date, timedelta

from app.agent.llm import Msg, ToolCall

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})

ACCRUAL_MAP = {
    "electric": "Utilities", "utilit": "Utilities", "water": "Utilities", "internet": "Telecom", "phone": "Telecom",
    "rent": "Rent", "audit": "Professional fees", "legal": "Professional fees", "consult": "Professional fees",
    "salar": "Salaries", "insurance": "Insurance", "marketing": "Marketing",
}


def _today(system: str) -> date:
    m = re.search(r"Today is (\d{4}-\d{2}-\d{2})", system)
    return date.fromisoformat(m.group(1)) if m else date.today()


def _month(text: str, today: date) -> tuple[int, int]:
    t = text.lower()
    for name, num in sorted(MONTHS.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{name}\b", t):
            year = today.year if num <= today.month else today.year - 1
            return year, num
    if "last month" in t or "previous month" in t:
        prev = today.replace(day=1) - timedelta(days=1)
        return prev.year, prev.month
    return today.year, today.month


def _amounts(text: str) -> list[float]:
    return [float(x.replace(",", "")) for x in re.findall(r"(?<![\w-])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?!\w)", text)
            if float(x.replace(",", "")) >= 10]


def plan(text: str, today: date) -> list[ToolCall]:
    t = text.lower()
    y, m = _month(t, today)
    calls: list[ToolCall] = []
    add = lambda name, **args: calls.append(ToolCall(name, args))  # noqa: E731

    if re.search(r"\b(close|closing|month[- ]end)\b", t) and "closing balance" not in t:
        steps = [("Suggest matches for bank lines", "categorise_bank_transactions"),
                 ("Review close checklist", "get_close_checklist"),
                 ("Compute VAT for the quarter", "compute_vat_return"),
                 ("Scan for anomalies", "detect_anomalies"),
                 ("Lock the period", "lock_period")]
        add("create_plan", goal=f"Close {calendar.month_name[m]} {y}", steps=[{"title": a, "tool": b} for a, b in steps])
        add("categorise_bank_transactions")
        add("get_close_checklist", year=y, month=m)
        add("compute_vat_return")
        add("detect_anomalies")
        add("lock_period", year=y, month=m)
        return calls
    if re.search(r"\b(afford|buy|purchase|van|truck|forklift|car|equipment|capex|lease)\b", t):
        amts = _amounts(t) or [10000.0]
        price = max(amts)
        when = (today.replace(day=1) + timedelta(days=32)).replace(day=10)
        add("forecast_cash", days=90, scenarios=[{"date": when.isoformat(), "amount": price, "kind": "once", "label": "Cash purchase"}])
        add("forecast_cash", days=90, scenarios=[{"date": when.isoformat(), "amount": round(price * 1.12 / 36, 3),
                                                  "kind": "monthly", "months": 3, "label": "36-month lease"}])
        add("search_knowledge", query="IFRS 16 lease right-of-use asset cash buffer policy")
        return calls
    if re.search(r"\b(remind\w*|chase|overdue|collect\w*)\b", t):
        add("list_invoices", kind="sales", status="overdue")
        return calls
    if re.search(r"\b(accru\w*|journal|post an? entry|book an?)\b", t):
        amts = _amounts(t)
        target = next((v for k, v in ACCRUAL_MAP.items() if k in t), "Professional fees")
        if amts:
            end = date(y, m, calendar.monthrange(y, m)[1])
            add("post_journal_entry", date=end.isoformat(), memo=f"Accrue {target.lower()} {calendar.month_abbr[m]} {y}",
                lines=[{"account": target, "debit": amts[0]}, {"account": "Accrued expenses", "credit": amts[0]}])
            return calls
    if re.search(r"\b(anomal\w*|duplicates?|suspicious|fraud\w*|unusual|risks?)\b", t):
        add("detect_anomalies")
        return calls
    if re.search(r"\b(reconcil\w*|bank\w*|categori[sz]\w*|unmatched)\b", t):
        add("categorise_bank_transactions")
        add("get_bank_reconciliation")
        add("list_unmatched_bank_lines")
        return calls
    if "vat" in t or "tax return" in t:
        if re.search(r"\b(how|what|rule|treat|zero|exempt|reverse|register|threshold|invoice requirement)\b", t) and "return" not in t:
            add("search_knowledge", query=text)
        else:
            add("compute_vat_return")
        return calls
    if re.search(r"\b(payroll|salar\w*|spf|wps)\b", t):
        if re.search(r"\b(run|post|process)\b", t):
            add("preview_payroll", year=y, month=m)
            add("run_payroll", year=y, month=m)
        elif re.search(r"\b(how|what|rate|rule)\b", t):
            add("search_knowledge", query=text)
        else:
            add("preview_payroll", year=y, month=m)
        return calls
    if "depreciat" in t:
        add("run_depreciation", year=y, month=m)
        return calls
    if "balance sheet" in t or "financial position" in t:
        add("get_balance_sheet", year=y, month=m)
        return calls
    if "cash flow" in t and "forecast" not in t:
        add("get_cash_flow", year=y, month=m, months=3)
        return calls
    if re.search(r"\b(forecast|runway|cash position|liquidity)\b", t):
        add("forecast_cash", days=90)
        return calls
    if "trial balance" in t:
        add("get_trial_balance", year=y, month=m)
        return calls
    if "budget" in t or "variance" in t:
        add("budget_vs_actual")
        return calls
    if re.search(r"\b(receivables?|aging|ageing|who owes|debtors)\b", t):
        add("get_aging", kind="sales")
        return calls
    if re.search(r"\b(payables?|creditors|we owe)\b", t):
        add("get_aging", kind="purchase")
        return calls
    if re.search(r"\b(remember|always|from now on|prefer)\b", t):
        add("remember_fact", key=re.sub(r"\W+", "_", " ".join(t.split()[:4]))[:40].strip("_"), value=text.strip())
        return calls
    if re.search(r"\b(profit|p&l|p and l|income statement|revenue|margin|earn)\b", t):
        add("get_profit_and_loss", year=y, month=m)
        return calls
    if re.search(r"\b(ifrs|ias|how should|treatment|rule|law|explain|what is)\b", t):
        add("search_knowledge", query=text)
        return calls
    add("get_profit_and_loss", year=y, month=m)
    add("forecast_cash", days=90)
    return calls


def _omr(v: float) -> str:
    return f"OMR {v:,.3f}"


def compose(results: list[tuple[str, dict]], today: date) -> str:
    out: list[str] = []
    by = {}
    for name, r in results:
        by.setdefault(name, []).append(r)
    approvals = [r for _, r in results if isinstance(r, dict) and r.get("status") == "pending_approval"]
    errors = [r["error"] for _, r in results if isinstance(r, dict) and "error" in r]

    if "forecast_cash" in by and len(by["forecast_cash"]) == 2 and "scenario" in by["forecast_cash"][0]:
        buy, lease = by["forecast_cash"]
        buffer = buy["baseline"]["buffer"]
        lb, ll = buy["scenario"]["lowest"], lease["scenario"]["lowest"]
        price = buy["scenarios"][0]["amount"]
        if lb["balance"] >= buffer:
            out.append(f"**Yes, you can buy it with cash.** Paying {_omr(price)} keeps your lowest point at "
                       f"{_omr(lb['balance'])} on {lb['date']}, above your {_omr(buffer)} buffer.")
        elif ll["balance"] >= buffer:
            out.append(f"**Yes, but finance it.** Paying {_omr(price)} in cash drops your lowest cash to "
                       f"{_omr(lb['balance'])} on {lb['date']}, under your {_omr(buffer)} buffer. "
                       f"A 36-month lease keeps the low point at {_omr(ll['balance'])}.")
        else:
            out.append(f"**Not yet.** Both a cash purchase (low {_omr(lb['balance'])}) and a lease (low "
                       f"{_omr(ll['balance'])}) breach your {_omr(buffer)} buffer. Collect overdue receivables first.")
        out.append("Under IFRS 16 a lease adds a right-of-use asset and a lease liability, but spreads the cash out.")
    elif "forecast_cash" in by:
        f = by["forecast_cash"][0]
        out.append(f"**Cash today {_omr(f['start_cash'])}, forecast {_omr(f['end_cash'])} in 90 days.** "
                   f"Lowest point {_omr(f['lowest']['balance'])} on {f['lowest']['date']}"
                   + (" — below your buffer." if f["breaches_buffer"] else ", above your buffer."))
    if "create_plan" in by:
        out.insert(0, f"I'll run **{by['create_plan'][0]['goal']}** step by step. Read-only steps run now; "
                      "anything that changes the books waits for your approval.")
    if "categorise_bank_transactions" in by:
        r = by["categorise_bank_transactions"][0]["result"]
        n = sum(r.values()) - r.get("unknown", 0)
        out.append(f"Suggested matches for **{n} bank lines** ({r.get('invoice', 0)} to invoices, "
                   f"{r.get('history', 0) + r.get('rule', 0)} from payee history and rules, {r.get('similar', 0)} by similarity)"
                   + (f"; {r['unknown']} need your input." if r.get("unknown") else "."))
    if "get_close_checklist" in by:
        c = by["get_close_checklist"][0]
        left = [s["label"] for s in c["steps"] if not s["done"]]
        out.append(f"Close checklist: **{c['done']}/{c['total']} done**." + (f" Left: {', '.join(left)}." if left else ""))
    if "compute_vat_return" in by:
        v = by["compute_vat_return"][0]
        out.append(f"VAT for {v['period']['start']} to {v['period']['end']}: output {_omr(v['output_vat'])}, input "
                   f"{_omr(v['input_vat'])}, **net payable {_omr(v['net_payable'])}**, due {v['due_date']}.")
    if "detect_anomalies" in by:
        fs = by["detect_anomalies"][0]["findings"]
        if fs:
            top = "; ".join(f["title"] for f in fs[:3])
            out.append(f"Found **{len(fs)} items to review**: {top}.")
        else:
            out.append("No anomalies found.")
    if "list_invoices" in by:
        r = by["list_invoices"][0]
        out.append(f"**{r['count']} overdue invoices** worth {_omr(r['total_balance'])}." if r["count"]
                   else "No overdue invoices.")
    if "get_profit_and_loss" in by:
        p = by["get_profit_and_loss"][0]
        out.append(f"**Net profit {_omr(p['net_profit'])}** on revenue {_omr(p['revenue'])} "
                   f"({p['net_margin']}% net margin, {p['gross_margin']}% gross) for {p['period']['start'][:7]}.")
    if "get_balance_sheet" in by:
        b = by["get_balance_sheet"][0]
        out.append(f"Total assets {_omr(b['total_assets'])}, liabilities {_omr(b['total_liabilities'])}, equity "
                   f"{_omr(b['total_equity'])}. Current ratio {b['current_ratio']}. Balanced: {'yes' if b['balanced'] else 'NO'}.")
    if "get_cash_flow" in by:
        c = by["get_cash_flow"][0]
        out.append(f"Operating cash flow {_omr(c['operating']['total'])}, investing {_omr(c['investing']['total'])}, "
                   f"financing {_omr(c['financing']['total'])}; net change {_omr(c['net_change'])}.")
    if "get_trial_balance" in by:
        tb = by["get_trial_balance"][0]
        out.append(f"Trial balance: debits {_omr(tb['total_debit'])} = credits {_omr(tb['total_credit'])} "
                   f"({'balanced' if tb['balanced'] else 'NOT balanced'}).")
    if "get_aging" in by:
        a = by["get_aging"][0]
        over = sum(b["amount"] for b in a["buckets"] if b["key"] != "current")
        who = a["rows"][0]["contact"] if a["rows"] else "-"
        out.append(f"{'Receivables' if a['kind'] == 'sales' else 'Payables'} {_omr(a['total'])}, of which "
                   f"{_omr(over)} overdue. Largest balance: {who}.")
    if "budget_vs_actual" in by:
        rows = by["budget_vs_actual"][0]["rows"]
        bad = [r for r in rows if not r["favourable"]]
        bad.sort(key=lambda r: -abs(r["variance"]))
        out.append(f"{len(bad)} accounts are off budget." + (f" Biggest: {bad[0]['name']} ({bad[0]['variance_pct']}%)." if bad else ""))
    if "preview_payroll" in by:
        p = by["preview_payroll"][0]
        out.append(f"Payroll for {len(p['employees'])} employees: gross {_omr(p['gross'])}, net {_omr(p['net'])} after SPF.")
    if "get_bank_reconciliation" in by:
        for a in by["get_bank_reconciliation"][0]["accounts"]:
            out.append(f"{a['bank_account']}: {a['matched_pct']}% matched, {_omr(a['unposted_total'])} not yet posted.")
    if "search_knowledge" in by and not out:
        res = by["search_knowledge"][0]["results"]
        if res:
            first = res[0]["text"].split(". ")
            out.append(". ".join(first[:3]).strip() + ".")
            out.append("Sources: " + "; ".join(r["source"] for r in res[:2]) + ".")
    if "remember_fact" in by:
        out.append("Saved to company memory. I'll apply it from now on.")
    for ap in approvals:
        out.append(f"⏳ Proposal #{ap['approval_id']} is waiting in your approval queue.")
    for e in errors:
        out.append(f"⚠️ {e}")
    return "\n\n".join(out) or "Done."


def respond(system: str, messages: list[Msg]) -> tuple[str, list[ToolCall]]:
    today = _today(system)
    last_user = max(i for i, m in enumerate(messages) if m.role == "user")
    after = messages[last_user + 1:]
    tool_msgs = [m for m in after if m.role == "tool"]
    if not tool_msgs:
        return "", plan(messages[last_user].content, today)
    results = [(m.tool_name, m.tool_result or {}) for m in tool_msgs]
    # Follow-up turn: overdue invoices found -> propose reminders
    names = [n for n, _ in results]
    if names == ["list_invoices"] and results[0][1].get("count") and "remind" in messages[last_user].content.lower():
        nums = [i["number"] for i in results[0][1]["invoices"] if i["days_overdue"] >= 7][:10]
        if nums:
            tone = "firm" if "firm" in messages[last_user].content.lower() else "polite"
            return "", [ToolCall("send_payment_reminders", {"invoice_numbers": nums, "tone": tone})]
    return compose(results, today), []
