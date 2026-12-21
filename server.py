"""CK Personal Finance - free personal finance tool from Almost Magic Tech Lab.

Author: Mani Padisetti
Organisation: Almost Magic Tech Lab
Licence: PROPRIETARY
"""

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pathlib import Path
import os

from app.config import PORT, init_data_dir
from app.home_access import (
    HomeAccessMiddleware,
    SESSION_COOKIE,
    _password_ok,
    issue_session,
    parse_signin_body,
    signin_configured,
)
from app.services.household import init_household
from app.services.personal_finance_store import init_personal_finance_store
from app.routes import health, personal_finance, household
from app.version import APP_VERSION

app = FastAPI(
    title="CK Personal Finance",
    description="Private personal finance for individuals and families",
    version=APP_VERSION,
)
app.add_middleware(HomeAccessMiddleware)

_LOCK_OPEN_PATHS = {"/api/health", "/api/personal-finance/health", "/api/personal-finance/unlock-records", "/vault-unlock"}


@app.middleware("http")
async def records_lock_gate(request: Request, call_next):
    from app.services import vault as _vault
    path = request.url.path
    if _vault.db_locked() and path not in _LOCK_OPEN_PATHS and not path.startswith("/static/"):
        if path.startswith("/api/"):
            return JSONResponse(status_code=423, content={"error": "Your saved records are encrypted. Enter your vault password to unlock them.", "records_locked": True})
        from fastapi.responses import HTMLResponse
        return HTMLResponse(_unlock_page(), status_code=423)
    return await call_next(request)


def _unlock_page() -> str:
    return """<!DOCTYPE html><html lang="en-AU"><head><meta charset="utf-8"><title>CK Personal Finance - unlock</title>
<style>body{font-family:"Segoe UI",sans-serif;background:#10120f;color:#f0eee7;display:flex;min-height:100vh;align-items:center;justify-content:center}
form{background:#171a15;border:1px solid #3a3429;border-radius:12px;padding:24px;width:min(380px,92vw)}input{width:100%;padding:8px;border-radius:6px;border:1px solid #3a3429;background:#10130f;color:#f0eee7}
button{margin-top:14px;width:100%;padding:10px;border-radius:8px;border:1px solid #c9a96e;background:#24231c;color:#f0eee7;cursor:pointer}p{color:#b9b1a0}</style></head>
<body><form method="post" action="/api/personal-finance/unlock-records"><h1>CK Personal Finance</h1>
<p>Your saved records are encrypted. Enter your vault password to unlock them.</p>
<label for="password">Vault password</label><input id="password" name="password" type="password" autocomplete="current-password" required>
<button type="submit">Unlock</button><p>If the password is forgotten, the records cannot be recovered.</p></form></body></html>"""


@app.post("/api/personal-finance/unlock-records")
async def unlock_records(request: Request):
    from app.services import vault as _vault
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        body = await request.json()
        password = str((body or {}).get("password") or "")
        form = False
    else:
        body = dict(await request.form())
        password = str(body.get("password") or "")
        form = True
    try:
        result = _vault.unlock_db(password)
    except ValueError as exc:
        if form:
            from fastapi.responses import HTMLResponse
            return HTMLResponse(_unlock_page().replace("</form>", f"<p>{exc}</p></form>"), status_code=401)
        return JSONResponse(status_code=401, content={"error": str(exc)})
    finish_startup_once()
    if form:
        return RedirectResponse(url="/", status_code=303)
    return result


@app.on_event("startup")
async def startup():
    init_data_dir()
    from app.services import vault as _vault
    _vault.startup_records()
    if _vault.db_locked():
        return
    _finish_startup()


def _finish_startup():
    init_personal_finance_store()
    init_household()
    from app.config import get_stop_token
    get_stop_token()
    max_run = int(os.environ.get("CKPF_MAX_RUN_SECONDS", "0") or 0)
    if max_run > 0:
        import asyncio

        async def _deadline():
            await asyncio.sleep(max_run)
            print("CKPF: run deadline reached (%ss), stopping." % max_run, flush=True)
            _seal_on_exit()
            os._exit(0)

        asyncio.create_task(_deadline())


_STARTED_STORES = {"done": False}


def finish_startup_once():
    if not _STARTED_STORES["done"]:
        _finish_startup()
        _STARTED_STORES["done"] = True


@app.on_event("startup")
async def _mark_started():
    from app.services import vault as _vault
    _STARTED_STORES["done"] = not _vault.db_locked()


def _seal_on_exit():
    try:
        from app.services import vault as _vault
        _vault.shutdown_records()
    except Exception:
        pass


import atexit as _atexit

if os.name == "nt":
    try:
        import ctypes as _ctypes
        _CTRL_HANDLER = _ctypes.WINFUNCTYPE(_ctypes.c_int, _ctypes.c_ulong)

        def _console_event(ctrl_type):
            # 0 Ctrl+C, 1 Ctrl+Break, 2 console window closed, 5 logoff, 6 shutdown
            if ctrl_type in (2, 5, 6):
                _seal_on_exit()
            return 0

        _console_handler_ref = _CTRL_HANDLER(_console_event)
        _ctypes.windll.kernel32.SetConsoleCtrlHandler(_console_handler_ref, True)
    except Exception:
        pass
import signal as _signal
_atexit.register(_seal_on_exit)


@app.on_event("shutdown")
async def _shutdown_seal():
    _seal_on_exit()


def _signal_exit(signum, frame):
    _seal_on_exit()
    os._exit(0)


for _sig in (getattr(_signal, "SIGTERM", None), getattr(_signal, "SIGINT", None), getattr(_signal, "SIGBREAK", None)):
    if _sig is not None:
        try:
            _signal.signal(_sig, _signal_exit)
        except (ValueError, OSError):
            pass


app.include_router(health.router, prefix="/api")
app.include_router(personal_finance.router, prefix="/api")
app.include_router(household.router, prefix="/api")

public_dir = Path(__file__).parent / "public"
if public_dir.exists():
    app.mount("/static", StaticFiles(directory=str(public_dir)), name="static")


@app.post("/api/signin")
async def signin(request: Request):
    form = None
    body = None
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        body = await request.json()
    else:
        form = dict(await request.form())
    username, password = parse_signin_body(form, body)
    if not signin_configured() or not _password_ok(username, password):
        return JSONResponse(status_code=401, content={"error": "Those sign-in details were not accepted."})
    token = issue_session()
    response = RedirectResponse(url="/", status_code=303) if form is not None else JSONResponse({"signed_in": True})
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax")
    return response


@app.api_route("/{full_path:path}", methods=["GET"])
async def spa_fallback(request: Request, full_path: str):
    if full_path.startswith("api/") or full_path == "finance" or full_path.startswith("finance/"):
        return JSONResponse(status_code=404, content={"error": "Not found"})
    index = public_dir / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return JSONResponse({"message": "CK Personal Finance API", "docs": "/docs"})


@app.exception_handler(Exception)
async def global_error_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=503, content={"error": "The local service could not complete this request. Check the database and try again."})


@app.middleware("http")
async def no_cache_dynamic(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/api/") or path == "/" or path.endswith(".html"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.middleware("http")
async def demo_scope(request: Request, call_next):
    if os.environ.get("PF_DEMO_MODE") == "1":
        path = request.url.path
        outside_api_scope = path.startswith("/api/") and not (
            path.startswith("/api/personal-finance/") or path in {"/api/health", "/api/signin"}
        )
        if outside_api_scope or path == "/finance" or path.startswith("/finance/"):
            return JSONResponse(status_code=403, content={"detail": "Only CK Personal Finance is available in this app."})
    return await call_next(request)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="127.0.0.1", port=PORT, reload=False)
