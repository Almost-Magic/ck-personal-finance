"""Export or delete everything stored in the local data folder."""

from __future__ import annotations

import io
import shutil
import zipfile
from pathlib import Path
from typing import Any

from app.clock import sydney_stamp
from app.config import DATA_DIR


def export_everything() -> tuple[bytes, str]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    stamp = sydney_stamp().replace(":", "").replace("+", "p")
    filename = f"ck-personal-finance-export-{stamp}.zip"
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "README.txt",
            "CK Personal Finance local export.\n"
            "This archive holds the records stored on this machine.\n"
            "Nothing was sent anywhere else.\n",
        )
        for path in sorted(DATA_DIR.rglob("*")):
            if path.is_file():
                archive.write(path, arcname=str(path.relative_to(DATA_DIR)))
    return buffer.getvalue(), filename


def delete_everything(confirm: str) -> dict[str, Any]:
    if (confirm or "").strip().upper() != "DELETE":
        raise ValueError("Type DELETE to confirm. Nothing was removed.")
    removed = 0
    if DATA_DIR.exists():
        for path in list(DATA_DIR.iterdir()):
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            removed += 1
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "uploads").mkdir(exist_ok=True)
    from app.services.personal_finance_store import init_personal_finance_store
    from app.services.household import init_household
    from app.services.statement_import import init_import_store

    init_personal_finance_store()
    init_household()
    init_import_store()
    return {
        "deleted": True,
        "items_removed": removed,
        "note": "All local records were deleted. The app is empty until you import a statement.",
        "external_send": False,
    }
