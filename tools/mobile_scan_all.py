#!/usr/bin/env python3
"""Scan every HTML page at 390px width for horizontal overflow (2026-12-22).

Usage: BASE=http://127.0.0.1:8099/ python3 tools/mobile_scan_all.py
"""
import os
import sys
import glob
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://127.0.0.1:8099/").rstrip("/") + "/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

pages = []
for pat in ("*.html", "states/*.html", "states-mortgage/*.html", "states-airbnb/*.html", "states-renovation/*.html"):
    for f in sorted(glob.glob(os.path.join(ROOT, pat))):
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        if rel == "404.html" or rel.startswith("tools/"):
            continue
        pages.append(rel)

print("pages:", len(pages))
bad = []
errors = []
with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    for i, rel in enumerate(pages):
        try:
            page.goto(BASE + rel, wait_until="load", timeout=15000)
            page.wait_for_timeout(120)
            sw = page.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body ? document.body.scrollWidth : 0)")
        except Exception as e:  # noqa: BLE001
            bad.append((rel, "ERR " + str(e)[:80]))
            continue
        if sw > 391:
            bad.append((rel, sw))
        if i % 40 == 0:
            print(f"  {i}/{len(pages)} scanned")
    browser.close()

print("overflow/failed:", len(bad))
for b in bad[:30]:
    print("  ", b)
print("js page errors:", len(errors))
for e in errors[:10]:
    print("  ", e[:120])
sys.exit(1 if bad else 0)
