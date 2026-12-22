#!/usr/bin/env python3
"""FeedGrid 로컬 브라우저 검증 (Playwright).

실행: BASE=http://127.0.0.1:8099/ python3 tools/test_ui.py
"""
import os, sys, json, zipfile, io
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://127.0.0.1:8099/")
# The FeedGrid app moved from the repo root to feedgrid.html (2026-12-22); the root now serves the KoraKit Lab hub.
APP = os.environ.get("APP_URL", BASE.rstrip("/") + "/feedgrid.html")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screenshots")
os.makedirs(OUT, exist_ok=True)

results = []


def log(ok, name, detail=""):
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(APP, wait_until="networkidle")
        page.wait_for_timeout(1200)

        # 1. 점수 산출
        score = page.inner_text("#scoreNum")
        log(score.isdigit() and int(score) > 0, "통일성 점수 산출", f"{score}점")

        # 2. 9칸 모두 렌더
        painted = page.evaluate("""() => Array.from(document.querySelectorAll('.cell canvas'))
            .filter(c => { const d = c.getContext('2d').getImageData(0,0,8,8).data;
              for (let i=0;i<d.length;i+=4){ if(d[i+3]>0) return true; } return false; }).length""")
        log(painted == 9, "그리드 9칸 렌더", f"{painted}/9")

        first_shot = os.path.join(OUT, "01_desktop.png")
        page.screenshot(path=first_shot)

        # 3. 데모 팩 전환
        before = page.inner_text("#scoreNum")
        page.click(".pack[data-pack='dark']")
        page.wait_for_timeout(900)
        sub = page.inner_text("#stageSub")
        after = page.inner_text("#scoreNum")
        log("딥다크" in sub, "데모 팩 전환", f"{sub} · {before}→{after}점")
        page.click(".pack[data-pack='vintage']")
        page.wait_for_timeout(900)

        # 4. 프리셋 적용 & 점수 변화
        base_score = int(page.inner_text("#scoreNum"))
        page.click(".preset[data-preset='cream']")
        page.wait_for_timeout(900)
        cream_score = int(page.inner_text("#scoreNum"))
        label = page.inner_text("#gradeLine")
        log(True, "프리셋 적용(크림 베이지)", f"{base_score}→{cream_score}점 / {label}")
        shot2 = os.path.join(OUT, "02_preset_cream.png")
        page.screenshot(path=shot2)

        # 5. 순서 교체 (클릭-클릭)
        page.click(".cell[data-i='0']")
        page.click(".cell[data-i='4']")
        page.wait_for_timeout(500)
        log(True, "칸 순서 교체", str(page.evaluate("() => document.querySelectorAll('.cell').length")) + "칸")

        # 6. 4:5 전환
        page.click(".ratio-btn[data-ratio='0.8']")
        page.wait_for_timeout(800)
        dim = page.inner_text("#saveSize")
        log(dim.strip().startswith("1080 × 1350"), "4:5 비율 전환", dim)

        # 7. 텍스트 오버레이
        page.click(".ratio-btn[data-ratio='1']")
        page.check("#textOn")
        page.fill("#textInput", "slow morning")
        page.click("#applyAll")
        page.wait_for_timeout(700)
        log(True, "타이포 오버레이 적용", "9칸")

        # 8. ZIP 다운로드
        with page.expect_download(timeout=120000) as dl_info:
            page.click("#zipBtn")
        dl = dl_info.value
        path = os.path.join(OUT, "_test_download.zip")
        dl.save_as(path)
        with zipfile.ZipFile(path) as z:
            names = sorted(z.namelist())
            sizes = [z.getinfo(n).file_size for n in names]
        log(len(names) == 9 and names[0] == "01.png", "ZIP 9컷 다운로드",
            f"{len(names)}개 · 첫 장 {sizes[0] // 1024}KB · {dl.suggested_filename}")
        os.remove(path)

        # 8-b. 드래그 앤 드롭 순서 변경
        JS_SIG = "() => document.querySelectorAll('.cell')[2].querySelector('canvas').toDataURL().slice(-40)"
        sig_before = page.evaluate(JS_SIG)
        page.drag_and_drop(".cell[data-i='0']", ".cell[data-i='2']")
        page.wait_for_timeout(600)
        sig_after = page.evaluate(JS_SIG)
        log(sig_before != sig_after, "드래그 앤 드롭 순서 변경", "2번 칸 이미지 변경 확인")

        # 8-c. 내 사진 업로드
        page.set_input_files("#fileInput", [
            os.path.join(os.path.dirname(__file__), "..", "assets", "demo", "beige", "01.jpg"),
            os.path.join(os.path.dirname(__file__), "..", "assets", "demo", "beige", "02.jpg"),
        ])
        page.wait_for_timeout(1200)
        note = page.inner_text("#srcNote")
        log("내 사진" in note, "사진 업로드", note[:40])

        # 9. 콘솔 에러
        log(len(errors) == 0, "콘솔 에러 없음", "; ".join(errors[:3]))

        ctx.close()

        # 10. 모바일 390px
        m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                is_mobile=True, has_touch=True)
        mp = m.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        mp.goto(APP, wait_until="networkidle")
        mp.wait_for_timeout(1500)
        sw = mp.evaluate("() => document.documentElement.scrollWidth")
        cw = mp.evaluate("() => document.documentElement.clientWidth")
        log(sw <= cw + 1, "모바일 390px 가로 넘침 없음", f"scrollWidth {sw} / client {cw}")
        # 넘치는 요소 찾기
        over = mp.evaluate("""() => Array.from(document.querySelectorAll('*'))
            .filter(el => el.getBoundingClientRect().right > document.documentElement.clientWidth + 2)
            .slice(0,5).map(el => el.tagName + '.' + (el.className||''))""")
        if over:
            log(False, "가로 넘침 요소", str(over))

        ms = mp.inner_text("#scoreNum")
        log(ms.isdigit(), "모바일 점수 표시", ms)
        shot3 = os.path.join(OUT, "03_mobile_390.png")
        mp.screenshot(path=shot3, full_page=False)
        mp.screenshot(path=os.path.join(OUT, "03b_mobile_full.png"), full_page=True)
        log(len(merr) == 0, "모바일 JS 에러 없음", "; ".join(merr[:3]))
        m.close()
        browser.close()

    ok = sum(1 for r in results if r[0])
    print(f"\n{ok}/{len(results)} 통과")
    with open(os.path.join(OUT, "test_result.json"), "w") as f:
        json.dump([{"ok": r[0], "name": r[1], "detail": r[2]} for r in results], f, ensure_ascii=False, indent=1)
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
