from io import BytesIO

from app.clock import sydney_clock
from app.services.merchants_au import merchant_count
from app.services.statement_import import suggest_category_detail


def test_sydney_clock_labels():
    clock = sydney_clock()
    assert clock["locale"] == "en-AU"
    assert clock["timezone"] == "Australia/Sydney"
    assert clock["tz_abbrev"] in {"AEST", "AEDT"}
    assert "Sydney time" in clock["tz_label"]


def test_merchant_catalogue_covers_bible_floor():
    assert merchant_count() >= 1000
    detail = suggest_category_detail("WOOLWORTHS TOWN HALL")
    assert detail["category"] == "Groceries"
    assert "Woolworths" in detail["reason"] or "woolworths" in detail["reason"]


def test_rule18_preview_shows_disagreement_and_reasons(client):
    first = b"date,description,amount\n15/03/2026,Woolworths Town Hall,-42.50\n16/03/2026,Salary,2000.00\n"
    preview = client.post(
        "/api/personal-finance/import/preview?new_account_name=Everyday",
        files={"file": ("cba-statement.csv", BytesIO(first), "text/csv")},
    )
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["bank_profile"] == "CBA"
    assert body["disagreement"]["new"]
    assert body["rows"][0]["category_reason"]
    token = body["token"]
    confirm = client.post("/api/personal-finance/import/confirm", json={"token": token})
    assert confirm.status_code == 200, confirm.text

    second = b"date,description,amount\n15/03/2026,Woolworths Town Hall,-45.00\n17/03/2026,Cafe Local,-8.00\n"
    preview2 = client.post(
        "/api/personal-finance/import/preview?new_account_name=Everyday",
        files={"file": ("cba-statement-2.csv", BytesIO(second), "text/csv")},
    )
    assert preview2.status_code == 200, preview2.text
    body2 = preview2.json()
    assert body2["rows_changed"] >= 1
    assert body2["rows_missing"] >= 1
    assert body2["rows_new"] == 1
    assert any(item["description"] == "Salary" for item in body2["disagreement"]["missing"])
    changed = body2["disagreement"]["changed"][0]
    assert changed["statement_amount"] == -45.0
    assert changed["ledger_amount"] == -42.5
    assert changed["statement_source"]
    assert changed["ledger_source"]
    confirm2 = client.post("/api/personal-finance/import/confirm", json={"token": body2["token"]})
    assert confirm2.status_code == 200, confirm2.text

    history = client.get("/api/personal-finance/import/history")
    assert history.status_code == 200
    assert history.json()["count"] >= 1
    last = client.get("/api/personal-finance/import/last-change")
    assert last.status_code == 200
    assert last.json()["present"] is True
    assert last.json()["lines"]
    asked = client.post(
        "/api/personal-finance/ai/complete",
        json={"prompt": "What changed since my last import?", "task_kind": "ask_money"},
    )
    assert asked.status_code == 200
    text = asked.json()["text"]
    assert "Last import" in text
    assert "Lines:" in text
    assert asked.json().get("lines")


def test_cgt_applies_carried_forward_losses(client):
    lot = client.post(
        "/api/personal-finance/portfolio/lots",
        json={"asset_name": "BHP", "acquired_on": "2024-01-15", "quantity": 10, "cost_base": 400, "current_price": 50},
    )
    assert lot.status_code == 200
    loss = client.post("/api/personal-finance/cgt/losses", json={"tax_year": "2025-26", "amount": 50})
    assert loss.status_code == 200
    wizard = client.post(
        "/api/personal-finance/cgt/wizard",
        json={"asset_name": "BHP", "quantity": 10, "proceeds": 500, "disposed_on": "2026-03-01"},
    )
    assert wizard.status_code == 200
    body = wizard.json()
    assert body["carried_forward_losses"] == 50
    assert "carried-forward capital losses" in body["loss_note"]
    assert body["net_taxable_gain_after_losses"] <= body["optimiser"]["net_taxable_gain"]


def test_export_and_delete_everything(client):
    exported = client.get("/api/personal-finance/export-all")
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("application/zip")
    denied = client.post("/api/personal-finance/delete-all", json={"confirm": "no"})
    assert denied.status_code == 400
    deleted = client.post("/api/personal-finance/delete-all", json={"confirm": "DELETE"})
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
    today = client.get("/api/personal-finance/modules/today")
    assert today.status_code == 200
    assert "Import a statement" in (today.json().get("safe_to_spend_empty") or "")


def test_custom_reports_and_clock_routes(client):
    fields = client.get("/api/personal-finance/reports/custom/fields")
    assert fields.status_code == 200
    clock = client.get("/api/personal-finance/clock")
    assert clock.status_code == 200
    body = clock.json()
    assert body["timezone"] == "Australia/Sydney"
    assert body["location"] == "Sydney"
    assert len(body["date_ddmmyy"]) == 6
    assert "no live feed" in body["weather"]


def test_ui_copy_is_honest_and_sydney_labelled():
    html = open("public/index.html", encoding="utf-8").read()
    assert "Australia/Sydney" in html
    assert "Sydney time" in html
    assert "Preview tabs need their workflows implemented" not in html
    assert "Save a synthetic CSV" not in html
    assert "Export everything" in html
    js = open("public/round1.js", encoding="utf-8").read()
    assert "Delete all local records" in js
