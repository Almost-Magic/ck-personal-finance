from datetime import date
from io import BytesIO


def test_health_version_matches_release(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["version"] == "1.4.0"
    assert body["name"] == "CK Personal Finance"


def test_home_loopback_does_not_require_signin(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "CK Personal Finance" in response.text


def test_outside_home_requires_signin(client, monkeypatch):
    monkeypatch.setenv("CKPF_SIGNIN_USERNAME", "mani")
    monkeypatch.setenv("CKPF_SIGNIN_PASSWORD", "home-secret")
    response = client.get("/", headers={"X-Forwarded-For": "8.8.8.8"})
    assert response.status_code == 401
    assert "Sign in" in response.text
    denied = client.post("/api/signin", json={"username": "mani", "password": "wrong"}, headers={"X-Forwarded-For": "8.8.8.8"})
    assert denied.status_code == 401
    ok = client.post("/api/signin", json={"username": "mani", "password": "home-secret"}, headers={"X-Forwarded-For": "8.8.8.8"})
    assert ok.status_code == 200
    again = client.get("/api/personal-finance/budget", headers={"X-Forwarded-For": "8.8.8.8"})
    assert again.status_code == 200


def test_qif_and_ofx_preview(client):
    qif = b"!Type:Bank\nD15/03/2026\nT-42.50\nPWoolworths Town Hall\n^\n"
    preview = client.post(
        "/api/personal-finance/import/preview?new_account_name=Everyday",
        files={"file": ("statement.qif", BytesIO(qif), "application/octet-stream")},
    )
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["rows"]
    ofx = b"<OFX><STMTTRN><DTPOSTED>20260316<TRNAMT>-18.00<MEMO>Cafe Local</STMTTRN></OFX>"
    preview_ofx = client.post(
        "/api/personal-finance/import/preview?new_account_name=Everyday",
        files={"file": ("statement.ofx", BytesIO(ofx), "application/octet-stream")},
    )
    assert preview_ofx.status_code == 200, preview_ofx.text


def test_budget_vs_actual_after_import(client):
    csv = b"date,description,amount\n15/03/2026,Woolworths Town Hall,-42.50\n16/03/2026,Salary,2000.00\n"
    preview = client.post(
        "/api/personal-finance/import/preview?new_account_name=Everyday",
        files={"file": ("statement.csv", BytesIO(csv), "text/csv")},
    )
    assert preview.status_code == 200, preview.text
    token = preview.json()["token"]
    confirm = client.post("/api/personal-finance/import/confirm", json={"token": token})
    assert confirm.status_code == 200, confirm.text
    saved = client.post("/api/personal-finance/budget", json={"category": "Groceries", "monthly_amount": 200})
    assert saved.status_code == 200
    budget = client.get("/api/personal-finance/budget?month=2026-03")
    assert budget.status_code == 200
    rows = budget.json()["rows"]
    groceries = next(row for row in rows if row["category"] == "Groceries")
    assert groceries["actual"] == 42.5
    assert groceries["variance"] == -157.5


def test_goals_show_progress_and_back_on_track(client):
    created = client.post(
        "/api/personal-finance/goals",
        json={"name": "Holiday", "target_amount": 2000, "saved_amount": 500, "target_date": "2026-12-01"},
    )
    assert created.status_code == 200
    goal = created.json()["goals"][0]
    assert "25" in goal["progress_wording"] or goal["progress_percent"] == 25
    assert goal["back_on_track"]["monthly_needed"] > 0


def test_named_reports_are_working(client):
    for report_id in [
        "forecast-report",
        "subscription-report",
        "renewals-report",
        "evidence-report",
        "refunds-report",
        "spending-change-report",
        "data-quality-report",
    ]:
        response = client.get(f"/api/personal-finance/reports/named/{report_id}")
        assert response.status_code == 200, report_id
        assert response.json()["preview"] is False


def test_calculators_are_session_only(client):
    listed = client.get("/api/personal-finance/calculators")
    assert listed.status_code == 200
    assert len(listed.json()["calculators"]) == 15
    loan = client.post("/api/personal-finance/calculators/loan", json={"payload": {"principal": 10000, "annual_rate": 6, "years": 5}})
    assert loan.status_code == 200
    assert loan.json()["stored"] is False
    assert loan.json()["result"]["monthly_repayment"] > 0
    duty = client.post("/api/personal-finance/calculators/stamp_duty", json={"payload": {"state": "NSW", "property_value": 800000}})
    assert duty.json()["result"]["estimated_duty"] > 0


def test_vault_round_trip(client):
    setup = client.post("/api/personal-finance/vault/setup", json={"password": "correct-horse", "payload": {"note": "keep"}})
    assert setup.status_code == 200
    client.post("/api/personal-finance/vault/lock")
    bad = client.post("/api/personal-finance/vault/unlock", json={"password": "wrong-password"})
    assert bad.status_code == 400
    good = client.post("/api/personal-finance/vault/unlock", json={"password": "correct-horse"})
    assert good.status_code == 200
    assert good.json()["payload"]["note"] == "keep"


def test_cgt_portfolio_super_tax_insurance_net_worth(client):
    lot = client.post(
        "/api/personal-finance/portfolio/lots",
        json={"asset_name": "BHP", "acquired_on": "2024-01-15", "quantity": 10, "cost_base": 400, "current_price": 45, "franking_percent": 100},
    )
    assert lot.status_code == 200
    wizard = client.post(
        "/api/personal-finance/cgt/wizard",
        json={"asset_name": "BHP", "quantity": 10, "proceeds": 450, "disposed_on": "2026-03-01"},
    )
    assert wizard.status_code == 200
    assert {m["method"] for m in wizard.json()["methods"]} == {"FIFO", "LIFO", "SPECIFIC"}
    super_fund = client.post("/api/personal-finance/super", json={"fund_name": "Hostplus", "balance": 50000, "fee_percent": 0.8})
    assert super_fund.status_code == 200
    tax = client.post("/api/personal-finance/tax/estimate", json={"salary": 90000, "franking_credits": 200, "dividends": 400, "private_health": True})
    assert tax.status_code == 200
    assert "estimate only" in tax.json()["disclaimer"]
    policy = client.post("/api/personal-finance/insurance", json={"kind": "Home and contents", "provider": "Example", "renewal_date": date.today().isoformat(), "annual_premium": 1200})
    assert policy.status_code == 200
    worth = client.get("/api/personal-finance/net-worth")
    assert worth.status_code == 200
    snap = client.post("/api/personal-finance/net-worth/snapshot")
    assert snap.status_code == 200
    assert snap.json()["snapshots"]


def test_safe_to_spend_empty_state(client):
    drill = client.get("/api/personal-finance/drilldown/safe-to-spend")
    assert drill.status_code == 200
    sts = drill.json()["named_rows"]["safe_to_spend"]
    assert sts["transactions_seen"] == 0
    assert sts["safe_total"] is None
    assert "Import a statement" in (sts.get("empty_message") or sts.get("honesty") or "")


def test_ask_works_without_ollama(client):
    response = client.post("/api/personal-finance/ai/complete", json={"prompt": "How much did I spend?", "task_kind": "ask_money"})
    assert response.status_code == 200
    assert response.json()["external_calls"] is False
    assert response.json()["text"]


def test_business_finance_routes_are_not_served(client):
    response = client.get("/finance")
    assert response.status_code in {403, 404}


def test_preview_label_removed_from_ui():
    html = open("public/index.html", encoding="utf-8").read()
    assert "Preview: this tab describes a planned workflow." not in html
    assert "1.4.0" in open("README.md", encoding="utf-8").read()
