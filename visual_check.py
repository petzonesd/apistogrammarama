#!/usr/bin/env python3
"""Quick visual/console check via Playwright against the already-running local server."""
import sys
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8911"
PAGES = [
    "/index.html",
    "/species/index.html",
    "/species/rupununi.html",
    "/species/cacatuoides.html",
    "/species/megastoma.html",
]

viewports = {
    "desktop": {"width": 1440, "height": 900},
    "mobile": {"width": 390, "height": 844},
}

issues = []
with sync_playwright() as p:
    browser = p.chromium.launch()
    for vp_name, vp in viewports.items():
        page = browser.new_page(viewport=vp)
        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        for path in PAGES:
            url = BASE + path
            page.goto(url, wait_until="load")
            overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 2")
            if overflow:
                issues.append(f"{vp_name} {path}: horizontal overflow")
        for err in console_errors:
            if "cdn.shopify.com" not in err and "upload.wikimedia.org" not in err and "fonts.g" not in err:
                issues.append(f"{vp_name} console error: {err[:200]}")
        page.close()
    browser.close()

if issues:
    print("ISSUES FOUND:")
    for i in issues:
        print(" -", i)
    sys.exit(1)
else:
    print("Clean: no overflow, no unexpected console errors across", len(PAGES), "pages x", len(viewports), "viewports")
