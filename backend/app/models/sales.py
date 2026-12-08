from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models._types import Money, OrgScoped, Timestamped


class Contact(Base, OrgScoped, Timestamped):
    __tablename__ = "contacts"
    kind: Mapped[str] = mapped_column(String(10), default="customer")  # customer | vendor | both
    name: Mapped[str] = mapped_column(String(160), index=True)
    email: Mapped[str] = mapped_column(String(160), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    vat_number: Mapped[str] = mapped_column(String(40), default="")
    country: Mapped[str] = mapped_column(String(2), default="OM")
    payment_terms_days: Mapped[int] = mapped_column(Integer, default=30)
    default_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)


class TaxCode(Base, OrgScoped):
    """VAT treatment. Box mapping follows the Oman VAT return (1a..6d)."""

    __tablename__ = "tax_codes"
    __table_args__ = (UniqueConstraint("org_id", "code"),)
    code: Mapped[str] = mapped_column(String(8))
    name: Mapped[str] = mapped_column(String(80))
    rate: Mapped[Decimal] = mapped_column(Numeric(6, 3), default=0)
    sales_box: Mapped[str | None] = mapped_column(String(4), nullable=True)
    purchase_box: Mapped[str | None] = mapped_column(String(4), nullable=True)
    reverse_charge: Mapped[bool] = mapped_column(default=False)


class Invoice(Base, OrgScoped, Timestamped):
    """Sales invoice (kind=sales) or vendor bill (kind=purchase)."""

    __tablename__ = "invoices"
    __table_args__ = (UniqueConstraint("org_id", "kind", "number"),)
    kind: Mapped[str] = mapped_column(String(10), default="sales")
    number: Mapped[str] = mapped_column(String(30))
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), index=True)
    issue_date: Mapped[date] = mapped_column(Date, index=True)
    due_date: Mapped[date] = mapped_column(Date, index=True)
    currency: Mapped[str] = mapped_column(String(3), default="OMR")
    fx_rate: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=1)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft|posted|partial|paid|void
    subtotal: Mapped[Decimal] = mapped_column(Money, default=0)
    tax_total: Mapped[Decimal] = mapped_column(Money, default=0)
    total: Mapped[Decimal] = mapped_column(Money, default=0)
    amount_paid: Mapped[Decimal] = mapped_column(Money, default=0)
    reference: Mapped[str] = mapped_column(String(60), default="")
    notes: Mapped[str] = mapped_column(String(400), default="")
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"), nullable=True)
    reminders_sent: Mapped[int] = mapped_column(Integer, default=0)

    contact = relationship("Contact")
    lines: Mapped[list["InvoiceLine"]] = relationship(cascade="all, delete-orphan", order_by="InvoiceLine.id")

    @property
    def balance(self) -> Decimal:
        return Decimal(self.total) - Decimal(self.amount_paid)


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True)
    description: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=1)
    unit_price: Mapped[Decimal] = mapped_column(Money)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    tax_code: Mapped[str] = mapped_column(String(8), default="SR")
    net: Mapped[Decimal] = mapped_column(Money, default=0)
    tax: Mapped[Decimal] = mapped_column(Money, default=0)


class Payment(Base, OrgScoped, Timestamped):
    __tablename__ = "payments"
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Money)
    bank_account_id: Mapped[int] = mapped_column(ForeignKey("bank_accounts.id"))
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"), nullable=True)
    bank_transaction_id: Mapped[int | None] = mapped_column(ForeignKey("bank_transactions.id"), nullable=True)


class OutboxMessage(Base, OrgScoped, Timestamped):
    """Emails the system would send (reminders, statements). Delivery is pluggable; demo keeps them here."""

    __tablename__ = "outbox"
    to: Mapped[str] = mapped_column(String(160))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(4000))
    related: Mapped[str] = mapped_column(String(60), default="")
    status: Mapped[str] = mapped_column(String(10), default="queued")
