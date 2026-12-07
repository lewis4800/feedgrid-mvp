#!/usr/bin/env python3
"""FeedGrid 화면 캡처 (검토용). BASE=http://127.0.0.1:8099/ python3 tools/shots.py"""
import os, sys, time
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://127.0.0.1:8099/")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screenshots")
os.makedirs(OUT, exist_ok=True)
TAG = time.strftime("%H%M%S")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()

        # 데스크톱
        ctx = b.new_context(viewport={"width": 1440, "height": 1150}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(BASE, wait_until="networkidle")
        pg.wait_for_timeout(1600)
        pg.screenshot(path=os.path.join(OUT, f"d_top_{TAG}.png"))
        pg.locator("#studio").scroll_into_view_if_needed()
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(OUT, f"d_studio_{TAG}.png"))
        pg.locator(".score-panel").screenshot(path=os.path.join(OUT, f"d_score_{TAG}.png"))
        pg.locator(".phone").screenshot(path=os.path.join(OUT, f"d_phone_{TAG}.png"))
        # 프리셋별 비교
        for key in ["original", "vintage", "cream", "editorial", "cool"]:
            pg.click(f".preset[data-preset='{key}']")
            pg.wait_for_timeout(650)
            pg.locator(".phone").screenshot(path=os.path.join(OUT, f"d_phone_{key}_{TAG}.png"))
        pg.locator(".score-panel").screenshot(path=os.path.join(OUT, f"d_score_cool_{TAG}.png"))
        # 전체 페이지
        pg.click(".preset[data-preset='vintage']")
        pg.wait_for_timeout(700)
        pg.screenshot(path=os.path.join(OUT, f"d_full_{TAG}.png"), full_page=True)
        ctx.close()

        # 모바일
        m = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = m.new_page()
        mp.goto(BASE, wait_until="networkidle")
        mp.wait_for_timeout(1500)
        mp.screenshot(path=os.path.join(OUT, f"m_top_{TAG}.png"))
        mp.locator("#studio").scroll_into_view_if_needed()
        mp.wait_for_timeout(400)
        mp.screenshot(path=os.path.join(OUT, f"m_studio_{TAG}.png"))
        mp.screenshot(path=os.path.join(OUT, f"m_full_{TAG}.png"), full_page=True)
        m.close()
        b.close()
    print("tag", TAG)


if __name__ == "__main__":
    sys.exit(main())
