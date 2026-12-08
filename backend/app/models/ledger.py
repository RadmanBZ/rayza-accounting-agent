from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models._types import Money, OrgScoped, Timestamped

ACCOUNT_TYPES = ("asset", "liability", "equity", "income", "expense")


class Account(Base, OrgScoped):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("org_id", "code"),
        CheckConstraint("type in ('asset','liability','equity','income','expense')", name="ck_account_type"),
    )
    code: Mapped[str] = mapped_column(String(12))
    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(12))
    # bank, cash, receivable, payable, vat_output, vat_input, fixed_asset, accum_dep,
    # retained_earnings, payroll_liability, cogs, revenue, opex, other
    subtype: Mapped[str] = mapped_column(String(24), default="other")
    cash_flow_class: Mapped[str] = mapped_column(String(12), default="operating")  # operating|investing|financing
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    description: Mapped[str] = mapped_column(Text, default="")

    @property
    def normal_side(self) -> str:
        return "debit" if self.type in ("asset", "expense") else "credit"


class Period(Base, OrgScoped):
    __tablename__ = "periods"
    __table_args__ = (UniqueConstraint("org_id", "year", "month"),)
    year: Mapped[int] = mapped_column(Integer)
    month: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | closed
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)


class JournalEntry(Base, OrgScoped, Timestamped):
    __tablename__ = "journal_entries"
    __table_args__ = (UniqueConstraint("org_id", "number"),)
    number: Mapped[str] = mapped_column(String(20))
    date: Mapped[date] = mapped_column(Date, index=True)
    memo: Mapped[str] = mapped_column(String(300), default="")
    # manual | invoice | bill | payment | bank | payroll | depreciation | agent | opening | fx
    source: Mapped[str] = mapped_column(String(16), default="manual")
    source_ref: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="posted")  # draft | posted | void
    currency: Mapped[str] = mapped_column(String(3), default="OMR")
    fx_rate: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=1)
    created_by: Mapped[str] = mapped_column(String(120), default="system")
    reversal_of: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"), nullable=True)

    lines: Mapped[list["JournalLine"]] = relationship(
        back_populates="entry", cascade="all, delete-orphan", order_by="JournalLine.id"
    )


class JournalLine(Base):
    __tablename__ = "journal_lines"
    __table_args__ = (
        CheckConstraint("debit >= 0 and credit >= 0", name="ck_line_nonneg"),
        CheckConstraint("(debit = 0) or (credit = 0)", name="ck_line_one_side"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("journal_entries.id", ondelete="CASCADE"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    debit: Mapped[Decimal] = mapped_column(Money, default=0)
    credit: Mapped[Decimal] = mapped_column(Money, default=0)
    description: Mapped[str] = mapped_column(String(200), default="")
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("contacts.id"), nullable=True)
    tax_code: Mapped[str | None] = mapped_column(String(8), nullable=True)

    entry: Mapped[JournalEntry] = relationship(back_populates="lines")
    account: Mapped[Account] = relationship()


class ExchangeRate(Base):
    __tablename__ = "exchange_rates"
    __table_args__ = (UniqueConstraint("currency", "date"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    currency: Mapped[str] = mapped_column(String(3))
    date: Mapped[date] = mapped_column(Date)
    rate_to_omr: Mapped[Decimal] = mapped_column(Numeric(18, 6))


class Budget(Base, OrgScoped):
    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("org_id", "account_id", "year", "month"),)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    year: Mapped[int] = mapped_column(Integer)
    month: Mapped[int] = mapped_column(Integer)
    amount: Mapped[Decimal] = mapped_column(Money)
