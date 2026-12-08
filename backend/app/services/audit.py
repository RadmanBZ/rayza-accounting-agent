import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog


def _digest(prev: str, payload: dict) -> str:
    raw = prev + json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


def record(
    db: Session,
    org_id: int,
    actor: str,
    action: str,
    entity: str,
    entity_id: object = "",
    summary: str = "",
    data: dict | None = None,
) -> AuditLog:
    prev = db.scalar(
        select(AuditLog.hash).where(AuditLog.org_id == org_id).order_by(AuditLog.id.desc()).limit(1)
    ) or ""
    kind = "agent" if actor.startswith("agent") else "system" if actor == "system" else "user"
    payload = {
        "org": org_id, "actor": actor, "action": action, "entity": entity,
        "entity_id": str(entity_id), "summary": summary, "data": data or {},
    }
    row = AuditLog(
        org_id=org_id, actor=actor, actor_kind=kind, action=action, entity=entity,
        entity_id=str(entity_id), summary=summary[:300], data=data or {},
        prev_hash=prev, hash=_digest(prev, payload),
    )
    db.add(row)
    db.flush()
    return row


def verify_chain(db: Session, org_id: int) -> dict:
    """Recompute the hash chain. Any edited or deleted row breaks it."""
    prev = ""
    rows = db.scalars(select(AuditLog).where(AuditLog.org_id == org_id).order_by(AuditLog.id)).all()
    for r in rows:
        payload = {
            "org": r.org_id, "actor": r.actor, "action": r.action, "entity": r.entity,
            "entity_id": r.entity_id, "summary": r.summary, "data": r.data,
        }
        if r.prev_hash != prev or r.hash != _digest(prev, payload):
            return {"valid": False, "broken_at": r.id, "checked": len(rows)}
        prev = r.hash
    return {"valid": True, "checked": len(rows)}
