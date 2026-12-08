import os
from datetime import date

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/rayza_test")
os.environ["LLM_PROVIDER"] = "local"
os.environ["DEMO_TODAY"] = "2026-12-08"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import BankAccount, Contact, Organization  # noqa: E402
from app.seed import seed  # noqa: E402

TODAY = date(2026, 12, 8)


@pytest.fixture(scope="session", autouse=True)
def seeded():
    seed(months=3, today=TODAY, verbose=False)


@pytest.fixture
def db():
    s = SessionLocal()
    yield s
    s.rollback()
    s.close()


@pytest.fixture
def org(db):
    """A fresh, empty entity with the default chart, isolated per test (rolled back)."""
    from app.chart import install_chart

    o = Organization(name="Test Co", group_id="test")
    db.add(o)
    db.flush()
    acc = install_chart(db, o.id)
    bank = BankAccount(org_id=o.id, name="Test Bank", bank="TB", gl_account_id=acc["1010"].id)
    cust = Contact(org_id=o.id, kind="customer", name="Acme Oman LLC", email="ap@acme.example")
    vend = Contact(org_id=o.id, kind="vendor", name="Gulf Paper Co")
    db.add_all([bank, cust, vend])
    db.flush()
    o.acc, o.bank, o.cust, o.vend = acc, bank, cust, vend
    return o


@pytest.fixture(scope="session")
def client():
    from app.main import app

    return TestClient(app)


@pytest.fixture(scope="session")
def token(client):
    r = client.post("/api/auth/login", json={"email": "admin@rayza.demo", "password": "Rayza-Demo-2026"})
    return r.json()["token"]


@pytest.fixture(scope="session")
def auth(token):
    return {"Authorization": f"Bearer {token}"}
