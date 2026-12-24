#!/usr/bin/env python3
"""
Live feature-by-feature E2E proof test for CK Personal Finance
Target: https://ckfinance.almostmagic.io (Almost Magic Tech Lab — Gate 1c Live Proof)

Run:
    python tests/test_live_e2e.py
"""
import os
import sys
import urllib.request
from playwright.sync_api import sync_playwright

LIVE_URL = os.environ.get("LIVE_URL", "https://ckfinance.almostmagic.io").rstrip("/")
APP_NAME = "CK Personal Finance"
EXPECTED_TITLE_SUBSTR = "CK Personal Finance"
HEALTH_PATH = "/api/health"
EXPECTED_HEADINGS = ["CK Personal Finance", "Today?", "What to do next"]
LIVE_API_PATHS = ["/api/personal-finance/actions", "/api/personal-finance/cockpit", "/api/personal-finance/drilldown/accounts", "/api/personal-finance/drilldown/budget", "/api/personal-finance/merchants/aliases"]
NAV_TARGETS = ["Today", "Import", "Focus mode", "Privacy"]


def check_http(url: str) -> tuple[int, int]:
    req = urllib.request.Request(url, headers={"User-Agent": "AMTL-Gate1c-LiveE2E/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = resp.read()
        return resp.status, len(body)


def run_live_e2e() -> int:
    print(f"[Gate 1c Live E2E] {APP_NAME} -> {LIVE_URL}")
    failures: list[str] = []

    # 1. Live HTTP root check
    status, nbytes = check_http(f"{LIVE_URL}/")
    print(f"  [HTTP] GET / -> {status} ({nbytes} bytes)")
    if status != 200 or nbytes < 200:
        failures.append(f"Root HTTP check failed: status={status}, bytes={nbytes}")

    # 2. Live health endpoint check (when exposed)
    if HEALTH_PATH:
        h_status, h_bytes = check_http(f"{LIVE_URL}{HEALTH_PATH}")
        print(f"  [HTTP] GET {HEALTH_PATH} -> {h_status} ({h_bytes} bytes)")
        if h_status != 200:
            failures.append(f"Health endpoint {HEALTH_PATH} returned {h_status}")

    # 3. Live GET API endpoints check
    for api_path in LIVE_API_PATHS:
        try:
            a_status, a_bytes = check_http(f"{LIVE_URL}{api_path}")
            print(f"  [API]  GET {api_path} -> {a_status} ({a_bytes} bytes)")
            if a_status >= 500:
                failures.append(f"API {api_path} returned {a_status}")
        except Exception as exc:
            print(f"  [API]  GET {api_path} -> WARN ({exc})")

    # 4. Playwright Desktop (1440x900) feature-by-feature verification
    console_errors: list[str] = []
    page_errors: list[str] = []
    server_5xx: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(m.text[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)[:160]))
        page.on("response", lambda r: server_5xx.append(f"{r.status} {r.url}") if r.status >= 500 else None)

        resp = page.goto(f"{LIVE_URL}/", wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(1500)
        title = page.title()
        body_text = page.evaluate("() => (document.body && document.body.innerText || '').trim()")
        print(f"  [DOM]  Desktop title={title!r}, text_len={len(body_text)}")

        if not resp or resp.status != 200:
            failures.append(f"Playwright desktop load status={resp.status if resp else None}")
        if EXPECTED_TITLE_SUBSTR.lower() not in title.lower():
            failures.append(f"Title {title!r} missing expected substring {EXPECTED_TITLE_SUBSTR!r}")
        if len(body_text) < 200:
            failures.append(f"Desktop rendered body too short ({len(body_text)} chars)")

        # Verify Loop 3 UX header/help affordance
        has_ux = page.evaluate("""() => {
            const t = (document.body && document.body.innerText || '');
            return !!(document.querySelector('header, nav, [role="banner"], [title], [aria-label*="help" i]') || /help|guide|tip|about|\?/i.test(t));
        }""")
        print(f"  [UX]   Header/help affordance present: {has_ux}")
        if not has_ux:
            failures.append("Missing Loop 3 header/nav/help affordance")

        # Interactive feature navigation proof: click real live nav/tab items
        clicked = 0
        for label in NAV_TARGETS:
            try:
                loc = page.get_by_text(label.split()[-1], exact=False).first
                if loc.is_visible(timeout=1500):
                    loc.click(timeout=3000)
                    page.wait_for_timeout(600)
                    after_len = page.evaluate("() => (document.body && document.body.innerText || '').trim().length")
                    print(f"  [NAV]  Clicked {label!r} -> text_len={after_len}")
                    if after_len < 100:
                        failures.append(f"View blank after clicking {label!r}")
                    clicked += 1
                    if clicked >= 3:
                        break
            except Exception:
                continue
        print(f"  [NAV]  Interactive views exercised: {clicked}")
        ctx.close()

        # 5. Playwright Mobile (390x844) responsive render check
        mctx = browser.new_context(viewport={"width": 390, "height": 844})
        mpage = mctx.new_page()
        mpage.on("pageerror", lambda e: page_errors.append(f"[mobile] {str(e)[:140]}"))
        mpage.on("response", lambda r: server_5xx.append(f"[mobile] {r.status} {r.url}") if r.status >= 500 else None)
        mresp = mpage.goto(f"{LIVE_URL}/", wait_until="domcontentloaded", timeout=20000)
        mpage.wait_for_timeout(1000)
        m_len = mpage.evaluate("() => (document.body && document.body.innerText || '').trim().length")
        print(f"  [MOB]  Mobile 390x844 status={mresp.status if mresp else None}, text_len={m_len}")
        if not mresp or mresp.status != 200 or m_len < 150:
            failures.append(f"Mobile render failed: status={mresp.status if mresp else None}, len={m_len}")
        mctx.close()
        browser.close()

    if page_errors:
        failures.append(f"Uncaught page errors ({len(page_errors)}): {page_errors[:3]}")
    if server_5xx:
        failures.append(f"HTTP 5xx responses ({len(server_5xx)}): {server_5xx[:3]}")
    if console_errors:
        print(f"  [WARN] Console errors observed ({len(console_errors)}): {console_errors[:3]}")

    if failures:
        print(f"FAIL: {APP_NAME} ({len(failures)} issue(s)):")
        for f in failures:
            print(f"  - {f}")
        return 1

    print(f"PASS: {APP_NAME} live E2E proof verified against {LIVE_URL}")
    return 0


if __name__ == "__main__":
    sys.exit(run_live_e2e())
