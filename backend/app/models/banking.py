from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models._types import Money, OrgScoped, Timestamped


class BankAccount(Base, OrgScoped):
    __tablename__ = "bank_accounts"
    name: Mapped[str] = mapped_column(String(120))
    bank: Mapped[str] = mapped_column(String(80))
    iban_last4: Mapped[str] = mapped_column(String(4), default="")
    currency: Mapped[str] = mapped_column(String(3), default="OMR")
    gl_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))


class BankTransaction(Base, OrgScoped, Timestamped):
    __tablename__ = "bank_transactions"
    __table_args__ = (UniqueConstraint("bank_account_id", "fingerprint"),)
    bank_account_id: Mapped[int] = mapped_column(ForeignKey("bank_accounts.id"), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    description: Mapped[str] = mapped_column(String(300))
    amount: Mapped[Decimal] = mapped_column(Money)  # + money in, - money out
    reference: Mapped[str] = mapped_column(String(80), default="")
    fingerprint: Mapped[str] = mapped_column(String(64))  # idempotent CSV import
    # unmatched | suggested | matched | excluded
    status: Mapped[str] = mapped_column(String(12), default="unmatched", index=True)
    suggested_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    suggested_invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"), nullable=True)
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 3), default=0)
    category_source: Mapped[str] = mapped_column(String(12), default="")  # rule|history|similar|llm|manual|invoice
    explanation: Mapped[str] = mapped_column(String(300), default="")
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"), nullable=True)


class BankRule(Base, OrgScoped):
    __tablename__ = "bank_rules"
    pattern: Mapped[str] = mapped_column(String(120))
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    tax_code: Mapped[str] = mapped_column(String(8), default="OOS")
    created_by: Mapped[str] = mapped_column(String(60), default="user")
