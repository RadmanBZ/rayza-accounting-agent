from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models._types import Money, Timestamped


class Organization(Base, Timestamped):
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    legal_name: Mapped[str] = mapped_column(String(200), default="")
    country: Mapped[str] = mapped_column(String(2), default="OM")
    base_currency: Mapped[str] = mapped_column(String(3), default="OMR")
    vat_number: Mapped[str] = mapped_column(String(40), default="")
    fiscal_year_start_month: Mapped[int] = mapped_column(Integer, default=1)
    group_id: Mapped[str] = mapped_column(String(60), default="default", index=True)
    # Agent policy: amounts under this may be auto-executed when auto_approve is on
    auto_approve: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_approve_limit: Mapped[float] = mapped_column(Money, default=0)
    min_cash_buffer: Mapped[float] = mapped_column(Money, default=15000)
    settings: Mapped[dict] = mapped_column(JSONB, default=dict)


class User(Base, Timestamped):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Membership(Base):
    """Role of a user inside one entity. Roles: owner, accountant, approver, viewer."""

    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("user_id", "org_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20), default="accountant")
