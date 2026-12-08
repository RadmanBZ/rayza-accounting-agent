from datetime import date
from decimal import Decimal

from app.models import AuditLog, BankTransaction, Employee
from app.services import audit, banking, invoicing, reports
from app.services import payroll as payroll_svc
from app.services.invoicing import InvoiceLineIn
from tests.conftest import TODAY


def test_spf_contributions_and_cap(db, org):
    omani = Employee(org_id=org.id, name="A", nationality="omani", basic_salary=Decimal(1000), housing_allowance=Decimal(200),
                     transport_allowance=Decimal(0), join_date=date(2024, 1, 1))
    rich = Employee(org_id=org.id, name="B", nationality="omani", basic_salary=Decimal(4000), housing_allowance=Decimal(0),
                    transport_allowance=Decimal(0), join_date=date(2024, 1, 1))
    expat = Employee(org_id=org.id, name="C", nationality="expat", basic_salary=Decimal(600), housing_allowance=Decimal(100),
                     transport_allowance=Decimal(0), join_date=date(2024, 1, 1))
    c = payroll_svc.calc_payslip(omani)
    assert c["employee_contrib"] == Decimal("96.000") and c["employer_contrib"] == Decimal("162.000")
    assert payroll_svc.calc_payslip(rich)["employee_contrib"] == Decimal("240.000")  # capped at 3,000
    e = payroll_svc.calc_payslip(expat)
    assert e["employee_contrib"] == 0 and e["eosb"] == Decimal("50.000") and e["employer_contrib"] == Decimal("7.000")
    db.add_all([omani, expat])
    db.flush()
    run = payroll_svc.run_payroll(db, org.id, 2026, 11, "tester")
    assert run.status == "posted" and run.net == Decimal("1804.000")


def test_csv_import_is_idempotent_and_matches_invoices(db, org):
    inv = invoicing.create_invoice(db, org.id, kind="sales", contact_id=org.cust.id, issue_date=date(2026, 11, 1),
                                   lines=[InvoiceLineIn("Goods", Decimal(1), Decimal(100), org.acc["4000"].id, "SR")])
    csv = f"date,description,amount,reference\n2026-11-25,TRF FROM ACME OMAN LLC {inv.number},105.000,\n2026-11-26,NAMA ELECTRICITY,-55.250,\n"
    assert banking.import_csv(db, org.id, org.bank.id, csv, "tester") == {"created": 2, "duplicates": 0}
    assert banking.import_csv(db, org.id, org.bank.id, csv, "tester") == {"created": 0, "duplicates": 2}
    banking.categorise(db, org.id)
    tx = db.query(BankTransaction).filter_by(org_id=org.id, amount=Decimal("105.000")).one()
    assert tx.suggested_invoice_id == inv.id and float(tx.confidence) >= 0.9
    banking.confirm(db, org.id, tx, "tester")
    assert inv.status == "paid"


def test_categoriser_learns_from_history(db, org):
    rows = [BankTransaction(org_id=org.id, bank_account_id=org.bank.id, date=date(2026, 10, i + 1), description=f"OMANTEL POSTPAID BILL {i}",
                            amount=Decimal(-90), fingerprint=f"h{i}", status="matched", suggested_account_id=org.acc["6130"].id)
            for i in range(3)]
    new = BankTransaction(org_id=org.id, bank_account_id=org.bank.id, date=date(2026, 11, 6), description="OMANTEL POSTPAID BILL 99",
                          amount=Decimal(-95), fingerprint="new")
    db.add_all(rows + [new])
    db.flush()
    banking.categorise(db, org.id)
    assert new.suggested_account_id == org.acc["6130"].id and new.category_source == "history"


def test_seeded_statements_tie_out(db):
    assert reports.trial_balance(db, 1, TODAY)["balanced"]
    assert reports.balance_sheet(db, 1, TODAY)["balanced"]
    assert reports.cash_flow(db, 1, date(2026, 10, 1), date(2026, 11, 30))["reconciles"]
    assert banking.reconciliation(db, 1, 1)["difference"] == 0


def test_audit_chain_detects_tampering(db):
    assert audit.verify_chain(db, 1)["valid"]
    row = db.query(AuditLog).filter_by(org_id=1).order_by(AuditLog.id).offset(3).first()
    row.summary = "edited by an attacker"
    db.flush()
    res = audit.verify_chain(db, 1)
    assert not res["valid"] and res["broken_at"] == row.id
