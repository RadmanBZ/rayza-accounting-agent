"""Financial statements (IFRS presentation) computed straight from the ledger."""
import calendar
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Account, Budget, Contact, Invoice, JournalEntry, JournalLine, Organization
from app.money import ZERO, d
from app.services.ledger import balances

PL_SECTIONS = [("revenue", "Revenue"), ("other_income", "Other income"), ("cogs", "Cost of sales"),
               ("opex", "Operating expenses"), ("depreciation", "Depreciation"), ("finance", "Finance costs")]


def _accounts(db: Session, org_id: int) -> list[Account]:
    return list(db.scalars(select(Account).where(Account.org_id == org_id).order_by(Account.code)))


def _signed(a: Account, net: Decimal) -> Decimal:
    return net if a.normal_side == "debit" else -net


def trial_balance(db: Session, org_id: int, end: date) -> dict:
    bal = balances(db, org_id, end=end)
    rows, tdr, tcr = [], ZERO, ZERO
    for a in _accounts(db, org_id):
        net = bal.get(a.id, ZERO)
        if not net:
            continue
        dr, cr = (net, ZERO) if net > 0 else (ZERO, -net)
        tdr += dr
        tcr += cr
        rows.append({"code": a.code, "name": a.name, "type": a.type, "debit": float(d(dr)), "credit": float(d(cr))})
    return {"as_of": end.isoformat(), "rows": rows, "total_debit": float(d(tdr)), "total_credit": float(d(tcr)),
            "balanced": d(tdr) == d(tcr)}


def _pl_bucket(a: Account) -> str | None:
    if a.type == "income":
        return "revenue" if a.subtype == "revenue" else "other_income"
    if a.type == "expense":
        return {"cogs": "cogs", "depreciation": "depreciation", "finance": "finance"}.get(a.subtype, "opex")
    return None


def profit_and_loss(db: Session, org_id: int, start: date, end: date, org_ids: list[int] | None = None) -> dict:
    bal = balances(db, org_id, start=start, end=end, org_ids=org_ids)
    sections = {k: {"key": k, "label": lbl, "rows": [], "total": ZERO} for k, lbl in PL_SECTIONS}
    accounts = _accounts(db, org_id)
    if org_ids:  # consolidation: same chart in every entity, merge by code
        merged: dict[str, Decimal] = {}
        by_code: dict[str, Account] = {}
        for a in db.scalars(select(Account).where(Account.org_id.in_(org_ids))):
            merged[a.code] = merged.get(a.code, ZERO) + bal.get(a.id, ZERO)
            by_code.setdefault(a.code, a)
        items = [(by_code[c], v) for c, v in sorted(merged.items())]
    else:
        items = [(a, bal.get(a.id, ZERO)) for a in accounts]
    for a, net in items:
        b = _pl_bucket(a)
        if not b or not net:
            continue
        amt = _signed(a, net)
        sections[b]["rows"].append({"code": a.code, "name": a.name, "amount": float(d(amt))})
        sections[b]["total"] += amt
    rev = sections["revenue"]["total"] + sections["other_income"]["total"]
    gross = sections["revenue"]["total"] - sections["cogs"]["total"]
    ebitda = gross + sections["other_income"]["total"] - sections["opex"]["total"]
    net = ebitda - sections["depreciation"]["total"] - sections["finance"]["total"]
    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "sections": [{**s, "total": float(d(s["total"]))} for s in sections.values()],
        "revenue": float(d(rev)), "gross_profit": float(d(gross)), "ebitda": float(d(ebitda)),
        "net_profit": float(d(net)),
        "gross_margin": round(float(gross / sections["revenue"]["total"] * 100), 1) if sections["revenue"]["total"] else 0,
        "net_margin": round(float(net / rev * 100), 1) if rev else 0,
    }


def balance_sheet(db: Session, org_id: int, end: date) -> dict:
    bal = balances(db, org_id, end=end)
    groups = {"asset": [], "liability": [], "equity": []}
    totals = {"asset": ZERO, "liability": ZERO, "equity": ZERO}
    earnings = ZERO
    for a in _accounts(db, org_id):
        net = bal.get(a.id, ZERO)
        if a.type in ("income", "expense"):
            earnings -= net  # income credit-normal -> positive earnings
            continue
        if not net:
            continue
        amt = _signed(a, net)
        groups[a.type].append({"code": a.code, "name": a.name, "subtype": a.subtype, "amount": float(d(amt))})
        totals[a.type] += amt
    groups["equity"].append({"code": "—", "name": "Current year earnings", "subtype": "earnings",
                             "amount": float(d(earnings))})
    totals["equity"] += earnings
    current = {"bank", "cash", "receivable", "vat_input", "prepaid", "inventory"}
    cur_assets = sum((Decimal(str(r["amount"])) for r in groups["asset"] if r["subtype"] in current), ZERO)
    cur_liab = sum((Decimal(str(r["amount"])) for r in groups["liability"]
                    if r["subtype"] in {"payable", "vat_output", "payroll_liability", "accrual"}), ZERO)
    return {
        "as_of": end.isoformat(),
        "assets": groups["asset"], "liabilities": groups["liability"], "equity": groups["equity"],
        "total_assets": float(d(totals["asset"])), "total_liabilities": float(d(totals["liability"])),
        "total_equity": float(d(totals["equity"])),
        "balanced": d(totals["asset"]) == d(totals["liability"] + totals["equity"]),
        "current_ratio": round(float(cur_assets / cur_liab), 2) if cur_liab else None,
    }


def cash_flow(db: Session, org_id: int, start: date, end: date) -> dict:
    """Indirect method (IAS 7)."""
    pl = profit_and_loss(db, org_id, start, end)
    open_bal = balances(db, org_id, end=start - timedelta(days=1))
    close_bal = balances(db, org_id, end=end)
    ops, inv, fin = [], [], []
    dep = ZERO
    cash_open = cash_close = ZERO
    for a in _accounts(db, org_id):
        delta = close_bal.get(a.id, ZERO) - open_bal.get(a.id, ZERO)
        if a.subtype in ("bank", "cash"):
            cash_open += open_bal.get(a.id, ZERO)
            cash_close += close_bal.get(a.id, ZERO)
            continue
        if a.type in ("income", "expense"):
            if a.subtype == "depreciation":
                dep += delta
            continue
        if not delta:
            continue
        if a.subtype == "accum_dep":
            continue  # captured via depreciation add-back
        effect = -delta  # increase in asset = cash outflow; increase in liability (credit) = inflow
        row = {"name": a.name, "amount": float(d(effect))}
        {"investing": inv, "financing": fin}.get(a.cash_flow_class, ops).append(row)
    net_income = Decimal(str(pl["net_profit"]))
    op_total = net_income + dep + sum((Decimal(str(r["amount"])) for r in ops), ZERO)
    inv_total = sum((Decimal(str(r["amount"])) for r in inv), ZERO)
    fin_total = sum((Decimal(str(r["amount"])) for r in fin), ZERO)
    return {
        "period": pl["period"],
        "operating": {"net_income": float(net_income), "depreciation": float(d(dep)), "working_capital": ops,
                      "total": float(d(op_total))},
        "investing": {"rows": inv, "total": float(d(inv_total))},
        "financing": {"rows": fin, "total": float(d(fin_total))},
        "net_change": float(d(op_total + inv_total + fin_total)),
        "cash_open": float(d(cash_open)), "cash_close": float(d(cash_close)),
        "reconciles": d(op_total + inv_total + fin_total) == d(cash_close - cash_open),
    }


def aging(db: Session, org_id: int, kind: str, as_of: date) -> dict:
    buckets = [("current", "Current"), ("1_30", "1–30"), ("31_60", "31–60"), ("61_90", "61–90"), ("90_plus", "90+")]
    invs = db.scalars(select(Invoice).where(Invoice.org_id == org_id, Invoice.kind == kind,
                                            Invoice.status.in_(("posted", "partial"))))
    by_contact: dict[int, dict] = {}
    totals = {k: ZERO for k, _ in buckets}
    for inv in invs:
        bal = d((Decimal(inv.total) - Decimal(inv.amount_paid)) * Decimal(inv.fx_rate))
        days = (as_of - inv.due_date).days
        key = "current" if days <= 0 else "1_30" if days <= 30 else "31_60" if days <= 60 else "61_90" if days <= 90 else "90_plus"
        row = by_contact.setdefault(inv.contact_id, {"contact_id": inv.contact_id, **{k: ZERO for k, _ in buckets}})
        row[key] += bal
        totals[key] += bal
    names = {c.id: c.name for c in db.scalars(select(Contact).where(Contact.id.in_(by_contact)))}
    rows = []
    for cid, r in by_contact.items():
        total = sum((r[k] for k, _ in buckets), ZERO)
        rows.append({"contact": names.get(cid, "?"), "contact_id": cid, "total": float(total),
                     **{k: float(r[k]) for k, _ in buckets}})
    rows.sort(key=lambda r: -r["total"])
    return {"as_of": as_of.isoformat(), "kind": kind, "buckets": [{"key": k, "label": lbl, "amount": float(totals[k])}
            for k, lbl in buckets], "rows": rows, "total": float(sum(totals.values(), ZERO))}


def budget_vs_actual(db: Session, org_id: int, year: int, month_to: int) -> dict:
    start, end = date(year, 1, 1), date(year, month_to, calendar.monthrange(year, month_to)[1])
    bal = balances(db, org_id, start=start, end=end)
    budgets = db.execute(select(Budget.account_id, func.sum(Budget.amount)).where(
        Budget.org_id == org_id, Budget.year == year, Budget.month <= month_to).group_by(Budget.account_id)).all()
    accs = {a.id: a for a in _accounts(db, org_id)}
    rows = []
    for aid, budget in budgets:
        a = accs[aid]
        actual = _signed(a, bal.get(aid, ZERO))
        var = actual - Decimal(budget)
        rows.append({"code": a.code, "name": a.name, "type": a.type, "budget": float(d(budget)),
                     "actual": float(d(actual)), "variance": float(d(var)),
                     "variance_pct": round(float(var / Decimal(budget) * 100), 1) if budget else 0,
                     "favourable": (var >= 0) if a.type == "income" else (var <= 0)})
    rows.sort(key=lambda r: r["code"])
    return {"year": year, "through_month": month_to, "rows": rows}


def general_ledger(db: Session, org_id: int, account_id: int, start: date, end: date) -> dict:
    a = db.get(Account, account_id)
    opening = balances(db, org_id, end=start - timedelta(days=1)).get(a.id, ZERO)
    q = (select(JournalEntry.date, JournalEntry.number, JournalEntry.memo, JournalEntry.source,
                JournalLine.debit, JournalLine.credit, JournalLine.description)
         .join(JournalEntry).where(JournalEntry.org_id == org_id, JournalLine.account_id == a.id,
                                   JournalEntry.date >= start, JournalEntry.date <= end)
         .order_by(JournalEntry.date, JournalEntry.id))
    running = opening
    rows = []
    for on, num, memo, src, dr, cr, desc in db.execute(q):
        running += Decimal(dr) - Decimal(cr)
        rows.append({"date": on.isoformat(), "number": num, "memo": desc or memo, "source": src,
                     "debit": float(dr), "credit": float(cr), "balance": float(d(_signed(a, running)))})
    return {"account": {"id": a.id, "code": a.code, "name": a.name, "type": a.type},
            "opening": float(d(_signed(a, opening))), "closing": float(d(_signed(a, running))), "rows": rows}


def group_entities(db: Session, org_id: int) -> list[Organization]:
    org = db.get(Organization, org_id)
    return list(db.scalars(select(Organization).where(Organization.group_id == org.group_id).order_by(Organization.id)))


def consolidated(db: Session, org_id: int, start: date, end: date) -> dict:
    ents = group_entities(db, org_id)
    per = [{"entity": e.name, "org_id": e.id, **{k: v for k, v in profit_and_loss(db, e.id, start, end).items()
            if k in ("revenue", "gross_profit", "net_profit", "net_margin")}} for e in ents]
    total = profit_and_loss(db, org_id, start, end, org_ids=[e.id for e in ents])
    return {"entities": per, "group": total}
