"""Text message reminders, prepared locally.

Drafts are written on this computer only. Nothing is sent unless the person has
configured TextBee themselves (CKPF_TEXTBEE_API_KEY, CKPF_TEXTBEE_DEVICE_ID) and
then approves that one message. Until both are true, sending is refused.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime, timezone
from typing import Any

from app.config import DATA_DIR

STORE = DATA_DIR / "personal-finance.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS sms_drafts(
  id INTEGER PRIMARY KEY,
  recipient TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'manual',
  status TEXT NOT NULL DEFAULT 'draft',
  created_at TEXT NOT NULL,
  approved_at TEXT,
  sent_at TEXT
);
"""


def _conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(STORE, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def textbee_configured() -> bool:
    return bool(os.environ.get("CKPF_TEXTBEE_API_KEY", "").strip()) and bool(
        os.environ.get("CKPF_TEXTBEE_DEVICE_ID", "").strip())


def _drafts(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM sms_drafts ORDER BY id DESC").fetchall()]


def list_drafts() -> dict[str, Any]:
    conn = _conn()
    try:
        return {
            "drafts": _drafts(conn),
            "textbee_configured": textbee_configured(),
            "sending": "off" if not textbee_configured() else "only after you approve each message",
            "note": (
                "Messages are prepared on this computer only. Nothing is sent unless you set up TextBee "
                "yourself and approve each message."
            ),
            "external_send": False,
        }
    finally:
        conn.close()


def add_draft(body: str, recipient: str = "", source: str = "manual") -> dict[str, Any]:
    body = (body or "").strip()
    if not body:
        raise ValueError("Write the message first.")
    conn = _conn()
    try:
        with conn:
            conn.execute(
                "INSERT INTO sms_drafts(recipient, body, source, status, created_at) VALUES (?, ?, ?, 'draft', ?)",
                ((recipient or "").strip(), body[:480], source, _now()),
            )
        return list_drafts()
    finally:
        conn.close()


def prepare_bill_reminders() -> dict[str, Any]:
    """Prepare one draft per upcoming bill. Saves drafts locally; sends nothing."""
    from app.services.insights import detect_recurring
    try:
        bills = [r for r in detect_recurring() if r.get("kind") == "bill"]
    except Exception:
        bills = []
    conn = _conn()
    made = 0
    try:
        existing = {r["body"] for r in _drafts(conn)}
        with conn:
            for bill in bills:
                merchant = bill.get("merchant") or "a bill"
                amount = bill.get("amount") or bill.get("typical_amount") or 0
                due = bill.get("next_due") or bill.get("next_date") or ""
                try:
                    due_txt = date.fromisoformat(str(due)[:10]).strftime("%d/%m/%Y") if due else "soon"
                except ValueError:
                    due_txt = str(due)
                body = f"Reminder: {merchant} of about ${abs(float(amount or 0)):.2f} is due {due_txt}."
                if body in existing:
                    continue
                conn.execute(
                    "INSERT INTO sms_drafts(recipient, body, source, status, created_at) VALUES ('', ?, 'bill', 'draft', ?)",
                    (body, _now()),
                )
                made += 1
    finally:
        conn.close()
    result = list_drafts()
    result["prepared"] = made
    result["bills_found"] = len(bills)
    return result


def approve_draft(draft_id: int) -> dict[str, Any]:
    conn = _conn()
    try:
        with conn:
            conn.execute(
                "UPDATE sms_drafts SET status = 'approved', approved_at = ? WHERE id = ? AND status = 'draft'",
                (_now(), int(draft_id)),
            )
        return list_drafts()
    finally:
        conn.close()


def delete_draft(draft_id: int) -> dict[str, Any]:
    conn = _conn()
    try:
        with conn:
            conn.execute("DELETE FROM sms_drafts WHERE id = ? AND status != 'sent'", (int(draft_id),))
        return list_drafts()
    finally:
        conn.close()


def send_draft(draft_id: int) -> dict[str, Any]:
    """Send one approved draft through TextBee, only when TextBee is configured by the person."""
    conn = _conn()
    try:
        row = conn.execute("SELECT * FROM sms_drafts WHERE id = ?", (int(draft_id),)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise ValueError("That draft was not found.")
    if row["status"] != "approved":
        raise PermissionError("Approve this message before it can be sent.")
    if not textbee_configured():
        raise PermissionError("TextBee is not set up, so nothing was sent. The draft stays on this computer.")
    if not str(row["recipient"] or "").strip():
        raise ValueError("Add the phone number before sending.")
    import httpx
    device = os.environ["CKPF_TEXTBEE_DEVICE_ID"].strip()
    response = httpx.post(
        f"https://api.textbee.dev/api/v1/gateway/devices/{device}/send-sms",
        headers={"x-api-key": os.environ["CKPF_TEXTBEE_API_KEY"].strip()},
        json={"recipients": [row["recipient"]], "message": row["body"]},
        timeout=20,
    )
    if response.status_code >= 300:
        raise RuntimeError("TextBee did not accept the message.")
    conn = _conn()
    try:
        with conn:
            conn.execute("UPDATE sms_drafts SET status = 'sent', sent_at = ? WHERE id = ?", (_now(), int(draft_id)))
    finally:
        conn.close()
    result = list_drafts()
    result["external_send"] = True
    return result
