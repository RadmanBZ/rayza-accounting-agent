from datetime import date
from decimal import Decimal

import pytest

from app.services import invoicing, tax
from app.services.errors import DomainError
from app.services.invoicing import InvoiceLineIn
from app.services.ledger import account_balance


def line(org, price, code="SR", acc="4000", qty=1):
    return InvoiceLineIn("Item", Decimal(qty), Decimal(str(price)), org.acc[acc].id, code)


def test_sales_invoice_posts_ar_revenue_and_vat(db, org):
    inv = invoicing.create_invoice(db, org.id, kind="sales", contact_id=org.cust.id, issue_date=date(2026, 11, 2),
                                   lines=[line(org, "100.000", qty=3), line(org, "50.500", "ZR")])
    assert inv.subtotal == Decimal("350.500") and inv.tax_total == Decimal("15.000") and inv.total == Decimal("365.500")
    assert account_balance(db, org.id, org.acc["1100"]) == Decimal("365.500")
    assert account_balance(db, org.id, org.acc["2100"]) == Decimal("15.000")
    assert inv.number == "INV-2026-0001" and inv.status == "posted"


def test_partial_then_full_payment_and_overpayment_guard(db, org):
    inv = invoicing.create_invoice(db, org.id, kind="sales", contact_id=org.cust.id, issue_date=date(2026, 11, 2),
                                   lines=[line(org, 200)])
    invoicing.record_payment(db, org.id, inv, amount=Decimal(100), on=date(2026, 11, 20), bank_account_id=org.bank.id)
    assert inv.status == "partial"
    with pytest.raises(DomainError):
        invoicing.record_payment(db, org.id, inv, amount=Decimal(500), on=date(2026, 11, 21), bank_account_id=org.bank.id)
    invoicing.record_payment(db, org.id, inv, amount=Decimal(110), on=date(2026, 11, 21), bank_account_id=org.bank.id)
    assert inv.status == "paid" and account_balance(db, org.id, org.acc["1100"]) == Decimal("0.000")
    with pytest.raises(DomainError):
        invoicing.void_invoice(db, org.id, inv, date(2026, 11, 22))


def test_foreign_currency_invoice_is_booked_in_base_currency(db, org):
    inv = invoicing.create_invoice(db, org.id, kind="sales", contact_id=org.cust.id, issue_date=date(2026, 11, 2),
                                   lines=[line(org, 1000, "EXP")], currency="USD", fx_rate=Decimal("0.3845"))
    assert inv.total == Decimal("1000.000")
    assert account_balance(db, org.id, org.acc["1100"]) == Decimal("384.500")


def test_reverse_charge_bill_self_assesses_vat_with_zero_net_effect(db, org):
    invoicing.create_invoice(db, org.id, kind="purchase", contact_id=org.vend.id, issue_date=date(2026, 11, 5),
                             lines=[line(org, 1000, "RC", acc="6200")])
    assert account_balance(db, org.id, org.acc["1300"]) == Decimal("50.000")
    assert account_balance(db, org.id, org.acc["2100"]) == Decimal("50.000")
    assert account_balance(db, org.id, org.acc["2000"]) == Decimal("1000.000")


def test_vat_return_boxes(db, org):
    d1 = date(2026, 11, 5)
    invoicing.create_invoice(db, org.id, kind="sales", contact_id=org.cust.id, issue_date=d1, lines=[line(org, 1000)])
    invoicing.create_invoice(db, org.id, kind="sales", contact_id=org.cust.id, issue_date=d1, lines=[line(org, 400, "EXP")])
    invoicing.create_invoice(db, org.id, kind="sales", contact_id=org.cust.id, issue_date=d1, lines=[line(org, 300, "EX", "4100")])
    invoicing.create_invoice(db, org.id, kind="purchase", contact_id=org.vend.id, issue_date=d1, lines=[line(org, 600, acc="5000")])
    invoicing.create_invoice(db, org.id, kind="purchase", contact_id=org.vend.id, issue_date=d1, lines=[line(org, 200, "RC", "6200")])
    invoicing.create_invoice(db, org.id, kind="purchase", contact_id=org.vend.id, issue_date=d1, lines=[line(org, 2000, acc="1510")])
    r = tax.vat_return(db, org.id, *tax.quarter_bounds(2026, 4))
    box = {b["box"]: b for b in r["boxes"]}
    assert box["1a"]["net"] == 1000 and box["1a"]["vat"] == 50
    assert box["3a"]["net"] == 400 and box["1c"]["net"] == 300
    assert box["2b"]["net"] == 200 and box["2b"]["vat"] == 10
    assert box["6c"]["net"] == 2000 and box["6c"]["vat"] == 100
    assert box["6a"]["vat"] == 40  # 30 on purchases + 10 reverse charge
    assert r["output_vat"] == 60 and r["input_vat"] == 140 and r["net_payable"] == -80
    assert r["due_date"] == "2027-01-30"
