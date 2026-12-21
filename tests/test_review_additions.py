from io import BytesIO


def test_nas_index_reads_local_folder_and_respects_exclusions(client, tmp_path, monkeypatch):
    root = tmp_path / "nas"
    (root / "statements").mkdir(parents=True)
    (root / "private").mkdir()
    (root / "statements" / "woolworths-notes.txt").write_text("Woolworths receipt groceries 42.50", encoding="utf-8")
    (root / "private" / "secret.txt").write_text("Woolworths hidden", encoding="utf-8")
    monkeypatch.setenv("CKPF_NAS_ROOTS", str(root))
    monkeypatch.setenv("CKPF_NAS_EXCLUDE", str(root / "private"))
    result = client.post("/api/personal-finance/sources/nas/index", json={"max_files": 50, "max_chunks_per_file": 2})
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["receipt_id"]
    assert body["indexed_chunks"] >= 1
    assert body["blocked_files"] >= 1
    assert body["external_send"] is False
    found = client.get("/api/personal-finance/rag/search", params={"q": "woolworths", "limit": 20}).json()["results"]
    paths = " ".join(str(r.get("source_path")) for r in found)
    assert "woolworths-notes" in paths
    assert "secret" not in paths
    status = client.get("/api/personal-finance/sources/nas/status").json()
    assert status["indexed_chunks"] >= 1


def test_nas_index_unreachable_root_is_reported(client, monkeypatch):
    monkeypatch.setenv("CKPF_NAS_ROOTS", "/nonexistent/nas-root")
    body = client.post("/api/personal-finance/sources/nas/index", json={}).json()
    assert body["indexed_chunks"] == 0
    assert "not reachable" in body["notes"]


def test_sms_drafts_stay_local_and_never_send_without_setup(client, monkeypatch):
    monkeypatch.delenv("CKPF_TEXTBEE_API_KEY", raising=False)
    monkeypatch.delenv("CKPF_TEXTBEE_DEVICE_ID", raising=False)
    saved = client.post("/api/personal-finance/sms/drafts", json={"body": "Reminder: rent is due", "recipient": "0400000000"})
    assert saved.status_code == 200
    draft = saved.json()["drafts"][0]
    assert draft["status"] == "draft"
    assert saved.json()["textbee_configured"] is False
    unapproved = client.post(f"/api/personal-finance/sms/drafts/{draft['id']}/send")
    assert unapproved.status_code == 403
    approved = client.post(f"/api/personal-finance/sms/drafts/{draft['id']}/approve").json()
    assert approved["drafts"][0]["status"] == "approved"
    sent = client.post(f"/api/personal-finance/sms/drafts/{draft['id']}/send")
    assert sent.status_code == 403
    assert "nothing was sent" in sent.json()["detail"]
    prepared = client.post("/api/personal-finance/sms/prepare-bills")
    assert prepared.status_code == 200
    assert prepared.json()["external_send"] is False


def test_calm_navigation_markup():
    html = open("public/index.html", encoding="utf-8").read()
    assert "calmPrimary" in html and "More screens" in html
