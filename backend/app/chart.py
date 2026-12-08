"""Default IFRS-style chart of accounts and tax codes for a GCC trading company."""
from sqlalchemy.orm import Session

from app.models import Account, TaxCode
from app.services.tax import OMAN_TAX_CODES

# code, name, type, subtype, cash-flow class
CHART = [
    ("1000", "Cash on hand", "asset", "cash", "operating"),
    ("1010", "Bank Muscat - Current", "asset", "bank", "operating"),
    ("1020", "Bank Dhofar - Savings", "asset", "bank", "operating"),
    ("1100", "Accounts receivable", "asset", "receivable", "operating"),
    ("1150", "Prepaid expenses", "asset", "prepaid", "operating"),
    ("1200", "Inventory", "asset", "inventory", "operating"),
    ("1300", "VAT input", "asset", "vat_input", "operating"),
    ("1500", "Vehicles", "asset", "fixed_asset", "investing"),
    ("1510", "IT equipment", "asset", "fixed_asset", "investing"),
    ("1520", "Furniture and fittings", "asset", "fixed_asset", "investing"),
    ("1590", "Accumulated depreciation", "asset", "accum_dep", "investing"),
    ("2000", "Accounts payable", "liability", "payable", "operating"),
    ("2100", "VAT output", "liability", "vat_output", "operating"),
    ("2150", "Accrued expenses", "liability", "accrual", "operating"),
    ("2300", "Salaries payable", "liability", "payroll_liability", "operating"),
    ("2310", "SPF contributions payable", "liability", "payroll_liability", "operating"),
    ("2400", "End-of-service provision", "liability", "provision", "operating"),
    ("2500", "Bank loan", "liability", "loan", "financing"),
    ("3000", "Share capital", "equity", "capital", "financing"),
    ("3100", "Retained earnings", "equity", "retained_earnings", "financing"),
    ("4000", "Sales - goods", "income", "revenue", "operating"),
    ("4100", "Services revenue", "income", "revenue", "operating"),
    ("4900", "Other income", "income", "other_income", "operating"),
    ("5000", "Cost of goods sold", "expense", "cogs", "operating"),
    ("5100", "Freight and customs", "expense", "cogs", "operating"),
    ("6000", "Rent", "expense", "opex", "operating"),
    ("6100", "Salaries and allowances", "expense", "opex", "operating"),
    ("6110", "Employer SPF contributions", "expense", "opex", "operating"),
    ("6115", "End-of-service expense", "expense", "opex", "operating"),
    ("6120", "Utilities", "expense", "opex", "operating"),
    ("6130", "Telecom and internet", "expense", "opex", "operating"),
    ("6140", "Fuel and vehicle running", "expense", "opex", "operating"),
    ("6150", "Marketing", "expense", "opex", "operating"),
    ("6160", "Professional fees", "expense", "opex", "operating"),
    ("6170", "Insurance", "expense", "opex", "operating"),
    ("6180", "Office supplies", "expense", "opex", "operating"),
    ("6190", "Bank charges", "expense", "opex", "operating"),
    ("6200", "Software subscriptions", "expense", "opex", "operating"),
    ("6210", "Travel", "expense", "opex", "operating"),
    ("6400", "Depreciation", "expense", "depreciation", "operating"),
    ("7000", "Interest expense", "expense", "finance", "operating"),
]


def install_chart(db: Session, org_id: int) -> dict[str, Account]:
    accounts = {}
    for code, name, typ, sub, cf in CHART:
        a = Account(org_id=org_id, code=code, name=name, type=typ, subtype=sub, cash_flow_class=cf)
        db.add(a)
        accounts[code] = a
    for code, name, rate, sbox, pbox, rc in OMAN_TAX_CODES:
        db.add(TaxCode(org_id=org_id, code=code, name=name, rate=rate, sales_box=sbox, purchase_box=pbox,
                       reverse_charge=rc))
    db.flush()
    return accounts
