#!/usr/bin/env python3
"""내보내기 검증: PNG(무손실) / JPG 두 형식의 ZIP을 받아 크기·해상도를 확인.

BASE=http://127.0.0.1:8099/ python3 tools/test_export.py
"""
import io, os, sys, zipfile
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://127.0.0.1:8099/")
# The FeedGrid app moved from the repo root to feedgrid.html (2026-12-22); the root now serves the KoraKit Lab hub.
if not BASE.endswith(".html"):
    BASE = BASE.rstrip("/") + "/feedgrid.html"
HERE = os.path.dirname(os.path.abspath(__file__))

for _p in ("/workspace/work/.pwlibs/root/usr/lib/x86_64-linux-gnu",
           "/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu"):
    if os.path.isdir(_p):
        _cur = os.environ.get("LD_LIBRARY_PATH", "")
        if _p not in _cur.split(":"):
            os.environ["LD_LIBRARY_PATH"] = _p + ((":" + _cur) if _cur else "")


def run(pg, fmt, ratio):
    pg.click(f".ratio-btn[data-ratio='{ratio}']")
    pg.click(f".fmt-btn[data-fmt='{fmt}']")
    pg.wait_for_timeout(400)
    path = os.path.join(HERE, f"_exp_{fmt}.zip")
    with pg.expect_download(timeout=180000) as d:
        pg.click("#zipBtn")
    d.value.save_as(path)
    z = zipfile.ZipFile(path)
    names = sorted(z.namelist())
    im = Image.open(io.BytesIO(z.read(names[0])))
    size = os.path.getsize(path) / 1024 / 1024
    print(f"{fmt.upper()} ratio={ratio}: {len(names)}장 · {names[0]} · {im.size[0]}×{im.size[1]} · {size:.1f}MB")
    z.close()
    os.remove(path)
    return len(names), im.size, size


def main():
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_context(viewport={"width": 1440, "height": 1000}).new_page()
        pg.goto(BASE, wait_until="networkidle")
        pg.wait_for_timeout(1600)
        n1, s1, m1 = run(pg, "png", "1")
        n2, s2, m2 = run(pg, "jpg", "0.8")
        b.close()
    ok = ok and n1 == 9 and s1 == (1080, 1080) and n2 == 9 and s2 == (1080, 1350)
    print("OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
