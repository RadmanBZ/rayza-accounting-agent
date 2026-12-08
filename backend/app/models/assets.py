from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models._types import Money, OrgScoped


class FixedAsset(Base, OrgScoped):
    __tablename__ = "fixed_assets"
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40))  # vehicles, it, furniture, machinery, rou
    cost: Mapped[Decimal] = mapped_column(Money)
    salvage_value: Mapped[Decimal] = mapped_column(Money, default=0)
    useful_life_months: Mapped[int] = mapped_column(Integer)
    acquired_on: Mapped[date] = mapped_column(Date)
    accumulated_depreciation: Mapped[Decimal] = mapped_column(Money, default=0)
    last_depreciated: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="active")  # active | disposed
    asset_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))

    @property
    def monthly_depreciation(self) -> Decimal:
        return (Decimal(self.cost) - Decimal(self.salvage_value)) / Decimal(self.useful_life_months)

    @property
    def net_book_value(self) -> Decimal:
        return Decimal(self.cost) - Decimal(self.accumulated_depreciation)
