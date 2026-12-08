"""Monthly payroll with Oman Social Protection Fund (SPF) contributions and expat end-of-service accrual.

Rates are configuration, not code: see SPF_RATES and docs/knowledge/oman-payroll.md for sources.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee, PayrollRun, Payslip
from app.money import ZERO, d
from app.services import audit
from app.services.errors import DomainError
from app.services.ledger import LineIn, account_by_code, post_entry

SPF_WAGE_CAP = Decimal("3000")
SPF_RATES = {
    # Omani nationals (% of contributory wage)
    "omani": {"employee": Decimal("8.0"), "employer": Decimal("13.5")},  # 7.5 + 0.5 job security / 11 + 1 + 0.5 + 1
    # Non-Omani: maternity-leave branch only
    "expat": {"employee": Decimal("0"), "employer": Decimal("1.0")},
}


def calc_payslip(emp: Employee) -> dict:
    gross = d(Decimal(emp.basic_salary) + Decimal(emp.housing_allowance) + Decimal(emp.transport_allowance))
    base = min(gross, SPF_WAGE_CAP)
    r = SPF_RATES[emp.nationality]
    ee = d(base * r["employee"] / 100)
    er = d(base * r["employer"] / 100)
    # Expat end-of-service benefit: one month basic salary per year of service, accrued monthly
    eosb = d(Decimal(emp.basic_salary) / 12) if emp.nationality == "expat" else ZERO
    return {"gross": gross, "employee_contrib": ee, "employer_contrib": er, "eosb": eosb, "net": gross - ee}


def run_payroll(db: Session, org_id: int, year: int, month: int, actor: str, post: bool = True) -> PayrollRun:
    if db.scalar(select(PayrollRun).where(PayrollRun.org_id == org_id, PayrollRun.year == year,
                                          PayrollRun.month == month)):
        raise DomainError(f"Payroll for {year}-{month:02d} already exists", "duplicate_payroll")
    emps = list(db.scalars(select(Employee).where(Employee.org_id == org_id, Employee.is_active)))
    if not emps:
        raise DomainError("No active employees")
    run = PayrollRun(org_id=org_id, year=year, month=month, gross=ZERO, employee_contrib=ZERO,
                     employer_contrib=ZERO, eosb_accrual=ZERO, net=ZERO)
    for e in emps:
        c = calc_payslip(e)
        run.payslips.append(Payslip(employee_id=e.id, gross=c["gross"], employee_contrib=c["employee_contrib"],
                                    employer_contrib=c["employer_contrib"], eosb_accrual=c["eosb"], net=c["net"]))
        run.gross += c["gross"]
        run.employee_contrib += c["employee_contrib"]
        run.employer_contrib += c["employer_contrib"]
        run.eosb_accrual += c["eosb"]
        run.net += c["net"]
    db.add(run)
    db.flush()
    if post:
        post_payroll(db, org_id, run, actor)
    return run


def post_payroll(db: Session, org_id: int, run: PayrollRun, actor: str) -> PayrollRun:
    import calendar

    on = date(run.year, run.month, calendar.monthrange(run.year, run.month)[1])
    a = lambda code: account_by_code(db, org_id, code).id  # noqa: E731
    lines = [
        LineIn(a("6100"), debit=d(run.gross), description="Salaries and allowances"),
        LineIn(a("6110"), debit=d(run.employer_contrib), description="Employer SPF contribution"),
    ]
    if run.eosb_accrual:
        lines.append(LineIn(a("6115"), debit=d(run.eosb_accrual), description="End-of-service accrual"))
        lines.append(LineIn(a("2400"), credit=d(run.eosb_accrual), description="EOSB provision"))
    lines += [
        LineIn(a("2310"), credit=d(run.employee_contrib + run.employer_contrib), description="SPF payable"),
        LineIn(a("2300"), credit=d(run.net), description="Net salaries payable"),
    ]
    je = post_entry(db, org_id, on, f"Payroll {run.year}-{run.month:02d}", lines, source="payroll", actor=actor,
                    audit_log=False)
    run.journal_entry_id, run.status = je.id, "posted"
    audit.record(db, org_id, actor, "payroll.posted", "payroll_run", run.id,
                 f"{run.year}-{run.month:02d}: gross {run.gross:,.3f}, net {run.net:,.3f}")
    return run
