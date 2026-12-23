"""Local contact and feedback notes. Nothing is sent."""

from __future__ import annotations

import json
from typing import Any

from app.clock import sydney_stamp
from app.config import DATA_DIR

STORE = DATA_DIR / "feedback.jsonl"


def save_feedback(kind: str, message: str, contact: str = "") -> dict[str, Any]:
    text = (message or "").strip()
    if not text:
        raise ValueError("Write a short note first. Nothing was saved.")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    row = {
        "kind": (kind or "feedback").strip() or "feedback",
        "message": text,
        "contact": (contact or "").strip(),
        "created_at": sydney_stamp(),
        "external_send": False,
    }
    with STORE.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")
    return {
        "saved": True,
        "note": "Saved on this computer only. Nothing was sent.",
        "external_send": False,
        "contact_email": "advisory@almostmagic.net.au",
    }
