from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models._types import Money, OrgScoped, Timestamped


class Employee(Base, OrgScoped):
    __tablename__ = "employees"
    name: Mapped[str] = mapped_column(String(120))
    position: Mapped[str] = mapped_column(String(80), default="")
    department: Mapped[str] = mapped_column(String(60), default="")
    nationality: Mapped[str] = mapped_column(String(10), default="omani")  # omani | expat
    basic_salary: Mapped[Decimal] = mapped_column(Money)
    housing_allowance: Mapped[Decimal] = mapped_column(Money, default=0)
    transport_allowance: Mapped[Decimal] = mapped_column(Money, default=0)
    join_date: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(default=True)


class PayrollRun(Base, OrgScoped, Timestamped):
    __tablename__ = "payroll_runs"
    __table_args__ = (UniqueConstraint("org_id", "year", "month"),)
    year: Mapped[int] = mapped_column(Integer)
    month: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft | posted
    gross: Mapped[Decimal] = mapped_column(Money, default=0)
    employee_contrib: Mapped[Decimal] = mapped_column(Money, default=0)
    employer_contrib: Mapped[Decimal] = mapped_column(Money, default=0)
    eosb_accrual: Mapped[Decimal] = mapped_column(Money, default=0)
    net: Mapped[Decimal] = mapped_column(Money, default=0)
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"), nullable=True)
    payslips: Mapped[list["Payslip"]] = relationship(cascade="all, delete-orphan")


class Payslip(Base):
    __tablename__ = "payslips"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("payroll_runs.id", ondelete="CASCADE"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    gross: Mapped[Decimal] = mapped_column(Money)
    employee_contrib: Mapped[Decimal] = mapped_column(Money)
    employer_contrib: Mapped[Decimal] = mapped_column(Money)
    eosb_accrual: Mapped[Decimal] = mapped_column(Money, default=0)
    net: Mapped[Decimal] = mapped_column(Money)
    employee = relationship("Employee")
