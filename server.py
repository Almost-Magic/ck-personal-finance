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


@app.on_event("startup")
async def startup():
    init_data_dir()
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
            os._exit(0)

        asyncio.create_task(_deadline())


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
