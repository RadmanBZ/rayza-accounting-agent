"""Sales invoices and vendor bills, with VAT and multi-currency posting."""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import BankAccount, Contact, Invoice, InvoiceLine, OutboxMessage, Payment, TaxCode
from app.money import ZERO, d, vat
from app.services import audit
from app.services.errors import DomainError
from app.services.ledger import LineIn, account_by_subtype, post_entry, reverse_entry


@dataclass
class InvoiceLineIn:
    description: str
    quantity: Decimal
    unit_price: Decimal
    account_id: int
    tax_code: str = "SR"


def tax_code(db: Session, org_id: int, code: str) -> TaxCode:
    tc = db.scalar(select(TaxCode).where(TaxCode.org_id == org_id, TaxCode.code == code))
    if not tc:
        raise DomainError(f"Unknown tax code {code}", "unknown_tax_code")
    return tc


def next_invoice_number(db: Session, org_id: int, kind: str, on: date) -> str:
    prefix = ("INV" if kind == "sales" else "BILL") + f"-{on.year}-"
    last = db.scalar(
        select(func.max(Invoice.number)).where(
            Invoice.org_id == org_id, Invoice.kind == kind, Invoice.number.like(prefix + "%")
        )
    )
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:04d}"


def create_invoice(
    db: Session, org_id: int, *, kind: str, contact_id: int, issue_date: date, lines: list[InvoiceLineIn],
    due_date: date | None = None, currency: str = "OMR", fx_rate: Decimal = Decimal(1),
    reference: str = "", number: str | None = None, actor: str = "system", post: bool = True,
) -> Invoice:
    if kind not in ("sales", "purchase"):
        raise DomainError("kind must be sales or purchase")
    contact = db.get(Contact, contact_id)
    if not contact or contact.org_id != org_id:
        raise DomainError("Contact not found", "not_found")
    if not lines:
        raise DomainError("Invoice needs at least one line")
    inv = Invoice(
        org_id=org_id, kind=kind, contact_id=contact_id, issue_date=issue_date,
        due_date=due_date or issue_date + timedelta(days=contact.payment_terms_days),
        currency=currency, fx_rate=fx_rate, reference=reference, status="draft",
        number=number or next_invoice_number(db, org_id, kind, issue_date),
    )
    subtotal = tax_total = ZERO
    for ln in lines:
        if d(ln.quantity) <= 0 or d(ln.unit_price) < 0:
            raise DomainError("Quantity must be positive and price non-negative")
        tc = tax_code(db, org_id, ln.tax_code)
        net = d(Decimal(ln.quantity) * Decimal(ln.unit_price))
        # Reverse-charge: supplier charges no VAT; buyer self-assesses (doesn't change invoice total)
        tax = ZERO if tc.reverse_charge else vat(net, tc.rate)
        subtotal += net
        tax_total += tax
        inv.lines.append(InvoiceLine(
            description=ln.description, quantity=ln.quantity, unit_price=ln.unit_price,
            account_id=ln.account_id, tax_code=tc.code, net=net, tax=tax,
        ))
    inv.subtotal, inv.tax_total, inv.total = subtotal, tax_total, subtotal + tax_total
    db.add(inv)
    db.flush()
    audit.record(db, org_id, actor, f"{kind}.created", "invoice", inv.number,
                 f"{contact.name} {currency} {inv.total:,.3f}")
    if post:
        post_invoice(db, org_id, inv, actor=actor)
    return inv


def post_invoice(db: Session, org_id: int, inv: Invoice, actor: str = "system") -> Invoice:
    if inv.status != "draft":
        raise DomainError(f"Invoice {inv.number} is already {inv.status}")
    rate = Decimal(inv.fx_rate)
    base = lambda amt: d(Decimal(amt) * rate)  # noqa: E731
    lines: list[LineIn] = []
    if inv.kind == "sales":
        ar = account_by_subtype(db, org_id, "receivable")
        vat_out = account_by_subtype(db, org_id, "vat_output")
        for ln in inv.lines:
            lines.append(LineIn(ln.account_id, credit=base(ln.net), description=ln.description, tax_code=ln.tax_code))
            if ln.tax:
                lines.append(LineIn(vat_out.id, credit=base(ln.tax), description=f"VAT {inv.number}", tax_code=ln.tax_code))
        # control account = sum of converted lines, so FX rounding never unbalances the entry
        lines.insert(0, LineIn(ar.id, debit=sum((ln.credit for ln in lines), ZERO), description=inv.number,
                               contact_id=inv.contact_id))
    else:
        ap = account_by_subtype(db, org_id, "payable")
        vat_in = account_by_subtype(db, org_id, "vat_input")
        vat_out = account_by_subtype(db, org_id, "vat_output")
        for ln in inv.lines:
            lines.append(LineIn(ln.account_id, debit=base(ln.net), description=ln.description, tax_code=ln.tax_code))
            tc = tax_code(db, org_id, ln.tax_code)
            if ln.tax:
                lines.append(LineIn(vat_in.id, debit=base(ln.tax), description=f"VAT {inv.number}", tax_code=ln.tax_code))
            elif tc.reverse_charge and tc.rate:
                rc = vat(base(ln.net), tc.rate)
                lines.append(LineIn(vat_in.id, debit=rc, description=f"RCM input {inv.number}", tax_code=ln.tax_code))
                lines.append(LineIn(vat_out.id, credit=rc, description=f"RCM output {inv.number}", tax_code=ln.tax_code))
        control = sum((ln.debit for ln in lines), ZERO) - sum((ln.credit for ln in lines), ZERO)
        lines.append(LineIn(ap.id, credit=control, description=inv.number, contact_id=inv.contact_id))
    je = post_entry(db, org_id, inv.issue_date, f"{'Invoice' if inv.kind == 'sales' else 'Bill'} {inv.number}",
                    lines, source="invoice" if inv.kind == "sales" else "bill", source_ref=inv.number,
                    actor=actor, currency=inv.currency, fx_rate=rate, audit_log=False)
    inv.journal_entry_id = je.id
    inv.status = "posted"
    return inv


def record_payment(
    db: Session, org_id: int, inv: Invoice, *, amount: Decimal, on: date, bank_account_id: int,
    actor: str = "system", bank_transaction_id: int | None = None,
) -> Payment:
    if inv.status not in ("posted", "partial"):
        raise DomainError(f"Invoice {inv.number} is {inv.status}; cannot take payment")
    amount = d(amount)
    if amount <= 0 or amount > d(inv.balance):
        raise DomainError(f"Payment {amount} must be between 0 and the open balance {d(inv.balance)}")
    bank = db.get(BankAccount, bank_account_id)
    if not bank or bank.org_id != org_id:
        raise DomainError("Bank account not found", "not_found")
    base_amt = d(amount * Decimal(inv.fx_rate))
    if inv.kind == "sales":
        ar = account_by_subtype(db, org_id, "receivable")
        lines = [LineIn(bank.gl_account_id, debit=base_amt, description=f"Receipt {inv.number}"),
                 LineIn(ar.id, credit=base_amt, description=f"Receipt {inv.number}", contact_id=inv.contact_id)]
    else:
        ap = account_by_subtype(db, org_id, "payable")
        lines = [LineIn(ap.id, debit=base_amt, description=f"Payment {inv.number}", contact_id=inv.contact_id),
                 LineIn(bank.gl_account_id, credit=base_amt, description=f"Payment {inv.number}")]
    je = post_entry(db, org_id, on, f"{'Receipt' if inv.kind == 'sales' else 'Payment'} {inv.number}", lines,
                    source="payment", source_ref=inv.number, actor=actor, audit_log=False)
    pay = Payment(org_id=org_id, invoice_id=inv.id, date=on, amount=amount, bank_account_id=bank.id,
                  journal_entry_id=je.id, bank_transaction_id=bank_transaction_id)
    db.add(pay)
    inv.amount_paid = d(Decimal(inv.amount_paid) + amount)
    inv.status = "paid" if d(inv.balance) == ZERO else "partial"
    db.flush()
    audit.record(db, org_id, actor, "payment.recorded", "invoice", inv.number, f"{amount:,.3f} via {bank.name}")
    return pay


def void_invoice(db: Session, org_id: int, inv: Invoice, on: date, actor: str = "system") -> Invoice:
    if Decimal(inv.amount_paid) > 0:
        raise DomainError("Cannot void an invoice with payments; issue a credit note instead")
    if inv.status == "void":
        raise DomainError("Already void")
    if inv.journal_entry_id:
        reverse_entry(db, org_id, inv.journal_entry_id, on, actor)
    inv.status = "void"
    audit.record(db, org_id, actor, "invoice.voided", "invoice", inv.number, inv.reference or "")
    return inv


def overdue(db: Session, org_id: int, kind: str, as_of: date) -> list[Invoice]:
    return list(db.scalars(
        select(Invoice).where(Invoice.org_id == org_id, Invoice.kind == kind,
                              Invoice.status.in_(("posted", "partial")), Invoice.due_date < as_of)
        .order_by(Invoice.due_date)
    ))


def queue_reminders(db: Session, org_id: int, invoice_ids: list[int], tone: str, actor: str) -> list[OutboxMessage]:
    out = []
    for iid in invoice_ids:
        inv = db.get(Invoice, iid)
        if not inv or inv.org_id != org_id or inv.kind != "sales" or inv.status not in ("posted", "partial"):
            continue
        n = inv.reminders_sent + 1
        body = (
            f"Dear {inv.contact.name},\n\nThis is a {'friendly' if tone == 'polite' else 'final'} reminder that "
            f"invoice {inv.number} for {inv.currency} {d(inv.balance):,.3f} was due on {inv.due_date:%d %b %Y}. "
            "Please arrange payment at your earliest convenience.\n\nKind regards,\nAccounts team"
        )
        msg = OutboxMessage(org_id=org_id, to=inv.contact.email or "accounts@example.com",
                            subject=f"Reminder {n}: invoice {inv.number}", body=body, related=inv.number)
        inv.reminders_sent = n
        db.add(msg)
        out.append(msg)
    db.flush()
    if out:
        audit.record(db, org_id, actor, "reminders.queued", "outbox", "", f"{len(out)} reminders ({tone})")
    return out
