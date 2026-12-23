"""Sydney clock for CK Personal Finance.

All user-facing dates and times use Australia/Sydney, with AEDT or AEST labels.
"""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

SYDNEY = ZoneInfo("Australia/Sydney")
LOCALE = "en-AU"
TIMEZONE_NAME = "Australia/Sydney"


def sydney_now() -> datetime:
    return datetime.now(SYDNEY)


def sydney_today() -> date:
    return sydney_now().date()


def sydney_stamp() -> str:
    """ISO timestamp in Sydney time, including the offset."""
    return sydney_now().isoformat(timespec="seconds")


def sydney_clock() -> dict[str, str]:
    now = sydney_now()
    abbrev = now.tzname() or "AEST"
    return {
        "locale": LOCALE,
        "timezone": TIMEZONE_NAME,
        "tz_abbrev": abbrev,
        "tz_label": f"Sydney time ({abbrev})",
        "date_iso": now.date().isoformat(),
        "date_display": now.strftime("%d %b"),
        "date_ddmmyy": now.strftime("%d%m%y"),
        "location": "Sydney",
        "weather": "Weather: not available — no live feed on this computer",
        "day": now.strftime("%A"),
        "time_display": now.strftime("%H:%M"),
        "datetime_display": now.strftime("%d/%m/%Y %H:%M") + f" {abbrev}",
        "generated_at": now.isoformat(timespec="seconds"),
    }
