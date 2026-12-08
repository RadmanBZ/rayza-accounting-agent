"""Fixed assets register with straight-line depreciation (IAS 16)."""
import calendar
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FixedAsset
from app.money import ZERO, d
from app.services import audit
from app.services.ledger import LineIn, account_by_code, post_entry


def _month_end(y: int, m: int) -> date:
    return date(y, m, calendar.monthrange(y, m)[1])


def depreciation_preview(db: Session, org_id: int, year: int, month: int) -> list[dict]:
    end = _month_end(year, month)
    out = []
    for a in db.scalars(select(FixedAsset).where(FixedAsset.org_id == org_id, FixedAsset.status == "active")):
        if a.acquired_on > end or (a.last_depreciated and a.last_depreciated >= end):
            continue
        remaining = Decimal(a.cost) - Decimal(a.salvage_value) - Decimal(a.accumulated_depreciation)
        amt = d(min(a.monthly_depreciation, remaining))
        if amt > 0:
            out.append({"asset_id": a.id, "name": a.name, "amount": amt})
    return out


def run_depreciation(db: Session, org_id: int, year: int, month: int, actor: str) -> dict:
    items = depreciation_preview(db, org_id, year, month)
    total = sum((i["amount"] for i in items), ZERO)
    if not items:
        return {"posted": 0, "total": 0.0}
    end = _month_end(year, month)
    lines = [LineIn(account_by_code(db, org_id, "6400").id, debit=total, description=f"Depreciation {end:%b %Y}"),
             LineIn(account_by_code(db, org_id, "1590").id, credit=total, description="Accumulated depreciation")]
    je = post_entry(db, org_id, end, f"Depreciation {end:%b %Y}", lines, source="depreciation", actor=actor,
                    audit_log=False)
    for i in items:
        a = db.get(FixedAsset, i["asset_id"])
        a.accumulated_depreciation = d(Decimal(a.accumulated_depreciation) + i["amount"])
        a.last_depreciated = end
    audit.record(db, org_id, actor, "depreciation.posted", "journal_entry", je.number,
                 f"{len(items)} assets, {total:,.3f}")
    return {"posted": len(items), "total": float(total), "entry": je.number}
