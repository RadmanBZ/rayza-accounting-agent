from dataclasses import dataclass
from datetime import date

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Membership, Organization, User
from app.security import decode_token

bearer = HTTPBearer(auto_error=False)
WRITE_ROLES = {"owner", "accountant", "approver"}


@dataclass
class Scope:
    db: Session
    user: User
    org: Organization
    role: str

    @property
    def actor(self) -> str:
        return self.user.name

    @property
    def today(self) -> date:
        from app.config import get_settings

        t = get_settings().demo_today
        return date.fromisoformat(t) if t else date.today()

    def require_write(self) -> None:
        if self.role not in WRITE_ROLES:
            raise HTTPException(403, "Your role is read-only")

    def require_approver(self) -> None:
        if self.role not in {"owner", "approver"}:
            raise HTTPException(403, "Only owners and approvers can approve agent proposals")


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not creds:
        raise HTTPException(401, "Not authenticated")
    try:
        uid = decode_token(creds.credentials)
    except Exception as e:
        raise HTTPException(401, "Invalid or expired token") from e
    user = db.get(User, uid)
    if not user or not user.is_active:
        raise HTTPException(401, "User disabled")
    return user


def scope(
    x_org_id: int | None = Header(default=None), user: User = Depends(current_user), db: Session = Depends(get_db),
) -> Scope:
    q = select(Membership).where(Membership.user_id == user.id)
    if x_org_id:
        q = q.where(Membership.org_id == x_org_id)
    m = db.scalar(q.order_by(Membership.org_id))
    if not m:
        raise HTTPException(403, "No access to this entity")
    return Scope(db=db, user=user, org=db.get(Organization, m.org_id), role=m.role)
