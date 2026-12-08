"""Oman VAT (5%) return, built from tax-coded journal lines.

Box mapping follows the Oman Tax Authority return:
1a standard-rated supplies, 1b zero-rated, 1c exempt, 2b purchases subject to reverse charge,
3a exports, 6a input VAT on purchases, 6c input VAT on fixed assets.
"""
import calendar
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Account, JournalEntry, JournalLine, TaxCode
from app.money import ZERO, d

OMAN_TAX_CODES = [
    # code, name, rate, sales_box, purchase_box, reverse_charge
    ("SR", "Standard rated 5%", Decimal("5"), "1a", "6a", False),
    ("ZR", "Zero rated", Decimal("0"), "1b", None, False),
    ("EX", "Exempt", Decimal("0"), "1c", None, False),
    ("EXP", "Export of goods/services", Decimal("0"), "3a", None, False),
    ("RC", "Reverse charge (imported services)", Decimal("5"), None, "2b", True),
    ("OOS", "Out of scope", Decimal("0"), None, None, False),
]

BOX_LABELS = {
    "1a": "Supplies taxed at 5%",
    "1b": "Zero-rated supplies",
    "1c": "Exempt supplies",
    "2b": "Purchases subject to reverse charge",
    "3a": "Exports",
    "6a": "Purchases (input VAT)",
    "6c": "Fixed assets (input VAT)",
}


def quarter_bounds(year: int, quarter: int) -> tuple[date, date]:
    m1 = 3 * (quarter - 1) + 1
    return date(year, m1, 1), date(year, m1 + 2, calendar.monthrange(year, m1 + 2)[1])


def vat_return(db: Session, org_id: int, start: date, end: date) -> dict:
    codes = {t.code: t for t in db.scalars(select(TaxCode).where(TaxCode.org_id == org_id))}
    q = (
        select(JournalLine.tax_code, Account.type, Account.subtype,
               func.sum(JournalLine.debit), func.sum(JournalLine.credit))
        .join(JournalEntry).join(Account)
        .where(JournalEntry.org_id == org_id, JournalEntry.date >= start, JournalEntry.date <= end,
               JournalEntry.status.in_(("posted", "void")), JournalLine.tax_code.is_not(None))
        .group_by(JournalLine.tax_code, Account.type, Account.subtype)
    )
    boxes = {k: {"box": k, "label": v, "net": ZERO, "vat": ZERO} for k, v in BOX_LABELS.items()}
    for code, typ, sub, dr, cr in db.execute(q):
        tc = codes.get(code)
        if not tc:
            continue
        dr, cr = Decimal(dr or 0), Decimal(cr or 0)
        if sub == "vat_output":
            box = tc.sales_box if not tc.reverse_charge else tc.purchase_box
            if box:
                boxes[box]["vat"] += cr - dr
        elif sub == "vat_input":
            boxes["6a"]["vat"] += dr - cr  # split to 6c below
        elif typ == "income" and tc.sales_box:
            boxes[tc.sales_box]["net"] += cr - dr
        elif typ in ("expense", "asset") and tc.purchase_box:
            box = "6c" if sub == "fixed_asset" and tc.purchase_box == "6a" else tc.purchase_box
            boxes[box]["net"] += dr - cr
    # input VAT on fixed assets is tracked separately on asset lines
    fa_vat = d(boxes["6c"]["net"] * Decimal("0.05"))
    boxes["6c"]["vat"] = fa_vat
    boxes["6a"]["vat"] -= fa_vat
    output = boxes["1a"]["vat"] + boxes["2b"]["vat"]
    input_ = boxes["6a"]["vat"] + boxes["6c"]["vat"]
    rows = [{**b, "net": float(d(b["net"])), "vat": float(d(b["vat"]))} for b in boxes.values()]
    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "boxes": rows,
        "output_vat": float(d(output)),
        "input_vat": float(d(input_)),
        "net_payable": float(d(output - input_)),
        "due_date": _due_date(end).isoformat(),
    }


def _due_date(period_end: date) -> date:
    # Returns are due within 30 days after the end of the tax period
    m = period_end.month % 12 + 1
    y = period_end.year + (1 if period_end.month == 12 else 0)
    return date(y, m, min(30, calendar.monthrange(y, m)[1]))
