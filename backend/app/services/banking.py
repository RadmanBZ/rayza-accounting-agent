"""Bank feeds: idempotent CSV import, hybrid categorisation, invoice matching and posting.

Categorisation cascade (cheapest and most explainable first):
  1. user rules        - exact pattern -> account               (confidence 0.99)
  2. invoice matching  - amount + reference + counterparty name (0.70-0.98)
  3. vendor history    - same normalised payee posted before    (0.90-0.95)
  4. similarity (kNN)  - token Jaccard against posted history   (<= 0.85)
  5. LLM fallback      - only for what is left, via the agent tool
"""
import csv
import hashlib
import io
import re
from collections import Counter
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, BankAccount, BankRule, BankTransaction, Contact, Invoice
from app.money import ZERO, d
from app.services import audit
from app.services.errors import DomainError
from app.services.invoicing import record_payment
from app.services.ledger import LineIn, account_by_subtype, post_entry

NOISE = {
    "pos", "purchase", "trf", "transfer", "ref", "payment", "pmt", "to", "from", "inward", "outward",
    "ach", "card", "debit", "credit", "muscat", "om", "omr", "llc", "saog", "co", "the", "online", "ibft",
}


def normalise(desc: str) -> str:
    tokens = re.findall(r"[a-z]+", desc.lower())
    return " ".join(t for t in tokens if t not in NOISE and len(t) > 1)


def tokens(desc: str) -> set[str]:
    return set(normalise(desc).split())


def fingerprint(on: date, desc: str, amount: Decimal, ref: str) -> str:
    return hashlib.sha256(f"{on}|{desc.strip().lower()}|{d(amount)}|{ref}".encode()).hexdigest()


def import_csv(db: Session, org_id: int, bank_account_id: int, content: str, actor: str) -> dict:
    """CSV columns: date (YYYY-MM-DD or DD/MM/YYYY), description, amount (signed) or debit/credit, reference."""
    bank = db.get(BankAccount, bank_account_id)
    if not bank or bank.org_id != org_id:
        raise DomainError("Bank account not found", "not_found")
    reader = csv.DictReader(io.StringIO(content))
    cols = {c.lower().strip(): c for c in (reader.fieldnames or [])}
    if "date" not in cols or "description" not in cols:
        raise DomainError("CSV needs at least date and description columns", "bad_csv")
    created = skipped = 0
    for row in reader:
        raw_date = row[cols["date"]].strip()
        on = (datetime.strptime(raw_date, "%d/%m/%Y") if "/" in raw_date else datetime.fromisoformat(raw_date)).date()
        if "amount" in cols:
            amount = d(row[cols["amount"]] or 0)
        else:
            amount = d(row.get(cols.get("credit", ""), 0) or 0) - d(row.get(cols.get("debit", ""), 0) or 0)
        desc = row[cols["description"]].strip()
        ref = row.get(cols.get("reference", ""), "") or ""
        fp = fingerprint(on, desc, amount, ref)
        exists = db.scalar(select(BankTransaction.id).where(
            BankTransaction.bank_account_id == bank.id, BankTransaction.fingerprint == fp))
        if exists:
            skipped += 1
            continue
        db.add(BankTransaction(org_id=org_id, bank_account_id=bank.id, date=on, description=desc,
                               amount=amount, reference=ref, fingerprint=fp))
        created += 1
    db.flush()
    audit.record(db, org_id, actor, "bank.imported", "bank_account", bank.id,
                 f"{created} new lines, {skipped} duplicates skipped")
    return {"created": created, "duplicates": skipped}


class Categoriser:
    """Learns from posted history of one entity. Pure python, deterministic, explainable."""

    def __init__(self, db: Session, org_id: int):
        self.db, self.org_id = db, org_id
        self.rules = list(db.scalars(select(BankRule).where(BankRule.org_id == org_id)))
        history = db.execute(
            select(BankTransaction.description, BankTransaction.suggested_account_id)
            .where(BankTransaction.org_id == org_id, BankTransaction.status == "matched",
                   BankTransaction.suggested_account_id.is_not(None))
        ).all()
        self.by_payee: dict[str, Counter] = {}
        self.examples: list[tuple[set[str], int]] = []
        for desc, acc in history:
            self.by_payee.setdefault(normalise(desc), Counter())[acc] += 1
            self.examples.append((tokens(desc), acc))
        self.open_invoices = list(db.scalars(
            select(Invoice).where(Invoice.org_id == org_id, Invoice.status.in_(("posted", "partial")))))
        self.contacts = {c.id: c for c in db.scalars(select(Contact).where(Contact.org_id == org_id))}

    def match_invoice(self, tx: BankTransaction) -> tuple[Invoice | None, float, str]:
        kind = "sales" if tx.amount > 0 else "purchase"
        amt = abs(Decimal(tx.amount))
        text = f"{tx.description} {tx.reference}".lower()
        best, best_score, why = None, 0.0, ""
        for inv in self.open_invoices:
            if inv.kind != kind:
                continue
            score, reasons = 0.0, []
            bal = d(Decimal(inv.total) - Decimal(inv.amount_paid)) * Decimal(inv.fx_rate)
            if d(bal) == d(amt):
                score += 0.55
                reasons.append("exact amount")
            elif bal and abs(bal - amt) / bal < Decimal("0.01"):
                score += 0.35
                reasons.append("amount within 1%")
            if inv.number.lower() in text or (inv.reference and inv.reference.lower() in text):
                score += 0.35
                reasons.append(f"reference {inv.number}")
            contact = self.contacts.get(inv.contact_id)
            if contact and tokens(contact.name) & tokens(tx.description):
                score += 0.15
                reasons.append("counterparty name")
            days = abs((tx.date - inv.due_date).days)
            if days <= 10:
                score += 0.05
            if score > best_score:
                best, best_score, why = inv, score, ", ".join(reasons)
        return (best, min(best_score, 0.98), why) if best_score >= 0.7 else (None, 0.0, "")

    def suggest(self, tx: BankTransaction) -> tuple[int | None, float, str, str]:
        text = tx.description.lower()
        for r in self.rules:
            if r.pattern.lower() in text:
                return r.account_id, 0.99, "rule", f"Rule '{r.pattern}'"
        payee = normalise(tx.description)
        if payee in self.by_payee:
            acc, n = self.by_payee[payee].most_common(1)[0]
            total = sum(self.by_payee[payee].values())
            return acc, round(0.88 + 0.07 * n / total, 3), "history", f"Same payee posted {total}x before"
        tk = tokens(tx.description)
        if tk and self.examples:
            scored = Counter()
            for ex_tokens, acc in self.examples:
                inter = len(tk & ex_tokens)
                if inter:
                    scored[acc] += inter / len(tk | ex_tokens)
            if scored:
                acc, s = scored.most_common(1)[0]
                share = s / sum(scored.values())
                conf = round(min(0.85, 0.45 + 0.4 * share), 3)
                if conf >= 0.6:
                    return acc, conf, "similar", "Similar to past transactions"
        return None, 0.0, "", ""


def categorise(db: Session, org_id: int, actor: str = "system", ids: list[int] | None = None) -> dict:
    cat = Categoriser(db, org_id)
    q = select(BankTransaction).where(BankTransaction.org_id == org_id,
                                      BankTransaction.status.in_(("unmatched", "suggested")))
    if ids:
        q = q.where(BankTransaction.id.in_(ids))
    stats = Counter()
    for tx in db.scalars(q):
        inv, score, why = cat.match_invoice(tx)
        if inv:
            tx.suggested_invoice_id, tx.suggested_account_id = inv.id, None
            tx.confidence, tx.category_source, tx.explanation = score, "invoice", f"{inv.number}: {why}"
            tx.status = "suggested"
            stats["invoice"] += 1
            continue
        acc, conf, src, why = cat.suggest(tx)
        if acc:
            tx.suggested_account_id, tx.suggested_invoice_id = acc, None
            tx.confidence, tx.category_source, tx.explanation, tx.status = conf, src, why, "suggested"
            stats[src] += 1
        else:
            stats["unknown"] += 1
    db.flush()
    audit.record(db, org_id, actor, "bank.categorised", "bank_transactions", "", str(dict(stats)))
    return dict(stats)


def confirm(db: Session, org_id: int, tx: BankTransaction, actor: str, account_id: int | None = None,
            invoice_id: int | None = None, tax_code: str = "OOS") -> BankTransaction:
    """Post a bank line: either settle an invoice or book directly to an account (optionally with 5% VAT)."""
    if tx.org_id != org_id:
        raise DomainError("Not found", "not_found")
    if tx.status == "matched":
        raise DomainError("Bank line already matched")
    bank = db.get(BankAccount, tx.bank_account_id)
    invoice_id = invoice_id or (None if account_id else tx.suggested_invoice_id)
    account_id = account_id or (None if invoice_id else tx.suggested_account_id)
    if invoice_id:
        inv = db.get(Invoice, invoice_id)
        if not inv or inv.org_id != org_id:
            raise DomainError("Invoice not found", "not_found")
        amount = min(abs(Decimal(tx.amount)) / Decimal(inv.fx_rate), Decimal(inv.total) - Decimal(inv.amount_paid))
        pay = record_payment(db, org_id, inv, amount=d(amount), on=tx.date, bank_account_id=bank.id,
                             actor=actor, bank_transaction_id=tx.id)
        tx.journal_entry_id, tx.suggested_invoice_id = pay.journal_entry_id, inv.id
    elif account_id:
        acc = db.get(Account, account_id)
        if not acc or acc.org_id != org_id:
            raise DomainError("Account not found", "not_found")
        gross = abs(Decimal(tx.amount))
        net, tax = gross, ZERO
        if tax_code == "SR":
            net = d(gross / Decimal("1.05"))
            tax = gross - net
        lines: list[LineIn]
        if tx.amount < 0:
            lines = [LineIn(acc.id, debit=net, description=tx.description, tax_code=tax_code)]
            if tax:
                lines.append(LineIn(account_by_subtype(db, org_id, "vat_input").id, debit=tax, tax_code=tax_code))
            lines.append(LineIn(bank.gl_account_id, credit=gross, description=tx.description))
        else:
            lines = [LineIn(bank.gl_account_id, debit=gross, description=tx.description),
                     LineIn(acc.id, credit=net, description=tx.description, tax_code=tax_code)]
            if tax:
                lines.append(LineIn(account_by_subtype(db, org_id, "vat_output").id, credit=tax, tax_code=tax_code))
        je = post_entry(db, org_id, tx.date, tx.description[:120], lines, source="bank", actor=actor,
                        source_ref=str(tx.id), audit_log=False)
        tx.journal_entry_id, tx.suggested_account_id = je.id, acc.id
    else:
        raise DomainError("Choose an account or an invoice for this bank line")
    tx.status = "matched"
    if not tx.category_source:
        tx.category_source = "manual"
    db.flush()
    audit.record(db, org_id, actor, "bank.matched", "bank_transaction", tx.id, tx.description[:120])
    return tx


def reconciliation(db: Session, org_id: int, bank_account_id: int) -> dict:
    from app.services.ledger import account_balance

    bank = db.get(BankAccount, bank_account_id)
    if not bank or bank.org_id != org_id:
        raise DomainError("Bank account not found", "not_found")
    rows = list(db.scalars(select(BankTransaction).where(BankTransaction.bank_account_id == bank.id)))
    statement = sum((Decimal(r.amount) for r in rows), ZERO)
    unposted = sum((Decimal(r.amount) for r in rows if r.status != "matched" and r.status != "excluded"), ZERO)
    gl = account_balance(db, org_id, db.get(Account, bank.gl_account_id))
    counts = Counter(r.status for r in rows)
    return {
        "bank_account": bank.name, "statement_balance": float(d(statement)), "ledger_balance": float(gl),
        "unposted_total": float(d(unposted)), "difference": float(d(statement - unposted - gl)),
        "counts": dict(counts), "matched_pct": round(100 * counts.get("matched", 0) / max(len(rows), 1), 1),
    }
