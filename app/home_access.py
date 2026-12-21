"""Home versus outside access.

Loopback and private home-network addresses open the app with no sign-in.
Anyone arriving from outside the home network must sign in.
Credentials come from the environment; nothing is stored in source.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import os
import secrets
from typing import Iterable

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

PUBLIC_PATHS = {"/api/health", "/api/personal-finance/health", "/api/personal-finance/launch-identity"}
SESSION_COOKIE = "ckpf_home_session"
_sessions: set[str] = set()

_PRIVATE_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return ""


def is_home_request(request: Request) -> bool:
    raw = _client_ip(request)
    if not raw:
        return False
    if raw in {"localhost", "testclient"}:
        return True
    try:
        addr = ipaddress.ip_address(raw)
    except ValueError:
        return False
    return any(addr in network for network in _PRIVATE_NETWORKS)


def _password_ok(username: str, password: str) -> bool:
    expected_user = os.environ.get("CKPF_SIGNIN_USERNAME", "").strip()
    expected_password = os.environ.get("CKPF_SIGNIN_PASSWORD", "")
    expected_hash = os.environ.get("CKPF_SIGNIN_PASSWORD_HASH", "").strip()
    if not expected_user:
        return False
    if not hmac.compare_digest(username, expected_user):
        return False
    if expected_hash:
        digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(digest, expected_hash)
    if expected_password:
        return hmac.compare_digest(password, expected_password)
    return False


def signin_configured() -> bool:
    return bool(os.environ.get("CKPF_SIGNIN_USERNAME", "").strip()) and bool(
        os.environ.get("CKPF_SIGNIN_PASSWORD") or os.environ.get("CKPF_SIGNIN_PASSWORD_HASH")
    )


def issue_session() -> str:
    token = secrets.token_urlsafe(32)
    _sessions.add(token)
    return token


def session_valid(token: str | None) -> bool:
    return bool(token) and token in _sessions


class HomeAccessMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        if path in PUBLIC_PATHS or path.startswith("/static/"):
            return await call_next(request)
        if is_home_request(request):
            request.state.access = "home"
            return await call_next(request)
        cookie = request.cookies.get(SESSION_COOKIE)
        if session_valid(cookie):
            request.state.access = "signed_in"
            return await call_next(request)
        if path in {"/signin", "/api/signin"}:
            return await call_next(request)
        if path.startswith("/api/"):
            return JSONResponse(
                status_code=401,
                content={"error": "Sign in to continue.", "signin_required": True},
            )
        from fastapi.responses import HTMLResponse

        return HTMLResponse(_signin_page(), status_code=401)


def _signin_page() -> str:
    return """<!DOCTYPE html>
<html lang="en-AU">
<head>
  <meta charset="utf-8">
  <title>CK Personal Finance — sign in</title>
  <style>
    body { font-family: "Segoe UI", sans-serif; background:#10120f; color:#f0eee7; display:flex; min-height:100vh; align-items:center; justify-content:center; }
    form { background:#171a15; border:1px solid #3a3429; border-radius:12px; padding:24px; width:min(360px, 92vw); }
    label { display:block; margin:10px 0 4px; }
    input { width:100%; padding:8px; border-radius:6px; border:1px solid #3a3429; background:#10130f; color:#f0eee7; }
    button { margin-top:14px; width:100%; padding:10px; border-radius:8px; border:1px solid #c9a96e; background:#24231c; color:#f0eee7; cursor:pointer; }
    p { color:#b9b1a0; }
  </style>
</head>
<body>
  <form method="post" action="/api/signin">
    <h1>CK Personal Finance</h1>
    <p>This copy is outside the home network. Sign in to continue.</p>
    <label for="username">Username</label>
    <input id="username" name="username" autocomplete="username" required>
    <label for="password">Password</label>
    <input id="password" name="password" type="password" autocomplete="current-password" required>
    <button type="submit">Sign in</button>
  </form>
</body>
</html>
"""


def parse_signin_body(form: dict[str, str] | None, json_body: dict | None) -> tuple[str, str]:
    source = form or json_body or {}
    return str(source.get("username") or ""), str(source.get("password") or "")
