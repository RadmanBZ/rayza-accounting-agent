def test_login_and_me(client, auth):
    r = client.get("/api/me", headers=auth)
    assert r.status_code == 200 and len(r.json()["entities"]) == 3


def test_requires_auth(client):
    assert client.get("/api/dashboard").status_code == 401
    assert client.post("/api/auth/login", json={"email": "admin@rayza.demo", "password": "nope"}).status_code == 401


def test_entity_isolation(client, auth):
    assert client.get("/api/dashboard", headers={**auth, "X-Org-Id": "999"}).status_code == 403


def test_dashboard_and_reports(client, auth):
    d = client.get("/api/dashboard", headers=auth).json()
    assert {"cash", "revenue_mtd", "receivables", "vat_payable"} <= set(d["kpis"])
    for path in ["reports/pl", "reports/bs", "reports/cf", "reports/tb", "reports/aging", "reports/consolidated",
                 "tax/vat-return", "payroll", "assets", "banking/transactions", "close", "audit/verify"]:
        assert client.get(f"/api/{path}", headers=auth).status_code == 200, path


def test_domain_errors_map_to_422(client, auth):
    accts = client.get("/api/accounts", headers=auth).json()["accounts"]
    body = {"date": "2026-12-01", "memo": "bad", "lines": [{"account_id": accts[0]["id"], "debit": 10},
                                                           {"account_id": accts[1]["id"], "credit": 9}]}
    r = client.post("/api/journals", json=body, headers=auth)
    assert r.status_code == 422 and r.json()["code"] == "unbalanced"


def test_chat_roundtrip(client, auth):
    r = client.post("/api/agent/chat", json={"message": "Show me the VAT return"}, headers=auth)
    assert r.status_code == 200 and "VAT" in r.json()["message"]["content"]
