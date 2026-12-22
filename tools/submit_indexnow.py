#!/usr/bin/env python3
"""Submit every URL in sitemap.xml to IndexNow (Bing / Yandex / Seznam / Naver ...).

Key file: {BASE}{KEY}.txt  (already live at the repo root)
Endpoint: https://api.indexnow.org/indexnow  (shared endpoint)

Usage: python3 tools/submit_indexnow.py [--dry-run]
"""
import json
import os
import sys
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://lewis4800.github.io/feedgrid-mvp/"
KEY = "3512b60b568c6966dde490829db15a07"
KEY_LOCATION = BASE + KEY + ".txt"
HOST = "lewis4800.github.io"
ENDPOINT = "https://api.indexnow.org/indexnow"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def main():
    dry = "--dry-run" in sys.argv
    root = ET.parse(os.path.join(ROOT, "sitemap.xml")).getroot()
    urls = [u.find("s:loc", NS).text.strip() for u in root.findall("s:url", NS)]
    # never send duplicates; keep order
    seen = set()
    urls = [u for u in urls if not (u in seen or seen.add(u))]
    payload = {"host": HOST, "key": KEY, "keyLocation": KEY_LOCATION, "urlList": urls}
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    print(f"urls: {len(urls)} | key file: {KEY_LOCATION} | payload: {len(body)} bytes | dry_run={dry}")
    if dry:
        return 0
    req = urllib.request.Request(ENDPOINT, data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            print("HTTP", r.status, r.reason)
            print("response body:", r.read().decode("utf-8", "replace")[:400])
            return 0 if r.status in (200, 202) else 1
    except urllib.error.HTTPError as e:
        print("HTTPError", e.code, e.reason)
        print(e.read().decode("utf-8", "replace")[:600])
        return 1
    except Exception as e:  # noqa: BLE001
        print("error:", repr(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
