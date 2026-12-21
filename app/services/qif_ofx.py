"""Parse OFX/QFX and QIF statement files into the same row shape as CSV import."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any


def _iso_from_ofx(raw: str) -> str | None:
    digits = re.sub(r"[^0-9]", "", raw)[:8]
    if len(digits) != 8:
        return None
    try:
        return datetime.strptime(digits, "%Y%m%d").date().isoformat()
    except ValueError:
        return None


def _iso_from_qif(raw: str) -> str | None:
    raw = raw.strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%Y-%m-%d", "%m/%d/%Y", "%d/%m'%y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_ofx_text(text: str) -> tuple[list[dict[str, Any]], str]:
    blocks = re.findall(r"<STMTTRN>(.*?)</STMTTRN>", text, flags=re.I | re.S)
    if not blocks:
        # SGML OFX without closing tags
        chunks = re.split(r"<STMTTRN>", text, flags=re.I)[1:]
        blocks = chunks
    rows: list[dict[str, Any]] = []
    skipped = 0
    for block in blocks:
        def tag(name: str) -> str:
            match = re.search(rf"<{name}>([^<\r\n]+)", block, flags=re.I)
            return match.group(1).strip() if match else ""

        tx_date = _iso_from_ofx(tag("DTPOSTED") or tag("DTUSER"))
        amount_raw = tag("TRNAMT")
        desc = tag("MEMO") or tag("NAME") or tag("PAYEE")
        try:
            amount = float(amount_raw)
        except ValueError:
            amount = None
        if not tx_date or amount is None or not desc:
            skipped += 1
            continue
        rows.append({"date": tx_date, "description": desc, "amount": amount, "balance": None})
    info = f"OFX/QFX: {len(rows)} rows parsed, {skipped} skipped."
    return rows, info


def parse_qif_text(text: str) -> tuple[list[dict[str, Any]], str]:
    rows: list[dict[str, Any]] = []
    skipped = 0
    current: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("!"):
            continue
        if line == "^":
            tx_date = _iso_from_qif(current.get("D", ""))
            desc = current.get("P") or current.get("M") or ""
            amount_raw = (current.get("T") or current.get("U") or "").replace(",", "").replace("$", "")
            try:
                amount = float(amount_raw)
            except ValueError:
                amount = None
            if tx_date and desc and amount is not None:
                rows.append({"date": tx_date, "description": desc, "amount": amount, "balance": None})
            else:
                skipped += 1
            current = {}
            continue
        current[line[0]] = line[1:].strip()
    info = f"QIF: {len(rows)} rows parsed, {skipped} skipped."
    return rows, info
