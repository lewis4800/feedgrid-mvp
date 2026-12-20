#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 8호 (TikTok Shop Net Margin) 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators4.py
검증:
  - tiktok-shop-margin-calculator.html 콘솔 에러 0
  - 데스크톱 1440px · 모바일 390px 가로 넘침 없음(scrollWidth <= innerWidth)
  - 계산 함수를 JS에서 직접 호출해 파이썬 독립 계산과 대조 (7케이스)
  - 기본값 표시, 프리셋 4종, UI 입력 변경 → 화면 숫자 갱신
  - 결과 큰 숫자 직하 CTA(키트 N°51 Ko-fi + Payhip + Etsy), 교차링크(푸터 8종) 확인
  - sitemap.xml 8종, kits.html 무료 계산기 카드 8개
  - 스크린샷 저장 (screenshots/calc_tiktok_*.png) — git add 하지 않음
"""
import os
import sys
import threading
import functools
import http.server
import socketserver
from decimal import Decimal, ROUND_HALF_UP

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)


def r2(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def money(v):
    neg = v < 0
    a = r2(abs(v) + 1e-9)
    s = f"{a:,.2f}"
    return ("\u2212$" if neg else "$") + s


def tiktok_ref(price, cogs, refpct, affpct, fbt, roas, refund, retproc=3.50, radpct=0.20,
               radcap=5.0, target=0.32, floor=0.27):
    kept = 1 - refund
    kept_price = kept * price
    ref = price * refpct
    aff = price * affpct
    rad = min(ref * radpct, radcap)
    referral = kept * ref
    affiliate = kept * aff
    admin = refund * rad
    postage = refund * retproc
    retcost = admin + postage
    ad = price / roas if roas > 0 else 0.0
    net = kept_price - referral - affiliate - fbt - ad - cogs - retcost
    margin = net / price if price > 0 else 0.0
    contribution = net + ad
    be = price / contribution if contribution > 0 else None
    maxaff = (1 - refpct - (target * price + fbt + ad + cogs + retcost) / kept_price) if kept_price > 0 else None
    maxaff0 = (1 - refpct - (fbt + ad + cogs + retcost) / kept_price) if kept_price > 0 else None
    verdict = "SCALE" if margin >= target else ("WATCH" if margin >= floor else "REPRICE")
    return dict(kept=kept, ref=ref, aff=aff, rad=rad, referral=referral, affiliate=affiliate, admin=admin,
                postage=postage, retcost=retcost, ad=ad, net=net, margin=margin, contribution=contribution,
                be=be, maxaff=maxaff, maxaff0=maxaff0, verdict=verdict)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, port


results = []


def log(ok, name, detail=""):
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))


def close(a, b, tol=0.02):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return False


KEYS = ["price", "cogs", "referralPct", "affiliatePct", "fbt", "roas", "refundPct",
        "returnProcessing", "refundAdminPct", "refundAdminCap", "targetMargin", "floorMargin"]


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))

            page.goto(base + "tiktok-shop-margin-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "tiktok: 콘솔 에러 0", str(errors[:2]))

            d0 = dict(price=34.90, cogs=7.75, refpct=0.06, affpct=0.15, fbt=4.70, roas=9.0, refund=0.035)
            r0 = tiktok_ref(**d0)
            log(page.inner_text("#netBig") == money(r0["net"]), "tiktok: 기본값 net 표시",
                page.inner_text("#netBig") + " vs " + money(r0["net"]))
            log(page.inner_text("#netBig") == "$10.14", "tiktok: 샘플 body butter $10.14", page.inner_text("#netBig"))
            log(page.inner_text("#rsMargin") == "29.1%", "tiktok: 샘플 net margin 29.1%", page.inner_text("#rsMargin"))
            log(page.inner_text("#rsBeRoas") == "2.49×", "tiktok: 샘플 break-even ROAS 2.49×", page.inner_text("#rsBeRoas"))
            log(page.inner_text("#rsMaxAff") == "12.0%", "tiktok: 샘플 max affiliate 12.0%", page.inner_text("#rsMaxAff"))
            log(page.inner_text("#verdBig") == "WATCH", "tiktok: 샘플 verdict WATCH", page.inner_text("#verdBig"))

            cases = [
                dict(d0),
                dict(price=17.90, cogs=2.70, refpct=0.06, affpct=0.20, fbt=4.28, roas=8.0, refund=0.02),
                dict(price=49.90, cogs=11.65, refpct=0.06, affpct=0.15, fbt=4.52, roas=8.75, refund=0.06),
                dict(price=44.90, cogs=10.45, refpct=0.05, affpct=0.15, fbt=4.28, roas=11.1, refund=0.03),
                dict(price=79.90, cogs=22.40, refpct=0.06, affpct=0.12, fbt=6.27, roas=4.0, refund=0.06),
                dict(price=24.99, cogs=5.00, refpct=0.06, affpct=0.25, fbt=4.70, roas=2.0, refund=0.10),
                dict(price=59.90, cogs=17.55, refpct=0.06, affpct=0.0, fbt=4.70, roas=0.0, refund=0.025),
            ]
            for i, c in enumerate(cases):
                inp = {
                    "price": c["price"], "cogs": c["cogs"], "referralPct": c["refpct"],
                    "affiliatePct": c["affpct"], "fbt": c["fbt"], "roas": c["roas"],
                    "refundPct": c["refund"], "returnProcessing": 3.50, "refundAdminPct": 0.20,
                    "refundAdminCap": 5.0, "targetMargin": 0.32, "floorMargin": 0.27,
                }
                js = page.evaluate("(i) => window.KoraKitTikTok.calculateTikTokShop(i)", inp)
                ref = tiktok_ref(**c)
                ok = (close(js["net"], ref["net"]) and close(js["margin"], ref["margin"], 1e-6)
                      and close(js["contribution"], ref["contribution"])
                      and ((js["breakEvenRoas"] is None and ref["be"] is None) or close(js["breakEvenRoas"], ref["be"], 1e-6))
                      and close(js["maxAff"], ref["maxaff"], 1e-6) and close(js["maxAffBreakEven"], ref["maxaff0"], 1e-6)
                      and js["verdict"] == ref["verdict"] and close(js["ad"], ref["ad"])
                      and close(js["referralFee"], ref["referral"]) and close(js["affiliateFee"], ref["affiliate"])
                      and close(js["returnCost"], ref["retcost"]))
                log(ok, f"tiktok: 계산 대조 케이스 {i + 1} ({ref['verdict']})",
                    f"js net {js['net']:.2f} margin {js['margin']*100:.1f}% be {js['breakEvenRoas']} maxaff {js['maxAff']} vs ref {ref['net']:.2f} {ref['margin']*100:.1f}% {ref['be']} {ref['maxaff']}")

            # UI change: affiliate 15 → 25 → net drops
            before = page.inner_text("#netBig")
            page.fill("#aff", "25")
            page.wait_for_timeout(120)
            after = page.inner_text("#netBig")
            ref2 = tiktok_ref(**{**d0, "affpct": 0.25})
            log(after == money(ref2["net"]) and after != before, "tiktok: affiliate 25% → net 갱신",
                f"{before} → {after}")
            page.fill("#aff", "15")
            page.wait_for_timeout(100)
            log(page.inner_text("#netBig") == "$10.14", "tiktok: affiliate 15% 복귀", page.inner_text("#netBig"))

            # UI change: referral select 5%
            page.select_option("#referral", "5")
            page.wait_for_timeout(120)
            ref3 = tiktok_ref(**{**d0, "refpct": 0.05})
            log(page.inner_text("#netBig") == money(ref3["net"]), "tiktok: referral 5% → net 갱신",
                page.inner_text("#netBig") + " vs " + money(ref3["net"]))
            page.select_option("#referral", "6")
            page.wait_for_timeout(100)
            log(page.inner_text("#netBig") == "$10.14", "tiktok: referral 6% 복귀", page.inner_text("#netBig"))

            # UI change: ROAS 9 → 3
            page.fill("#roas", "3")
            page.wait_for_timeout(120)
            ref4 = tiktok_ref(**{**d0, "roas": 3.0})
            log(page.inner_text("#netBig") == money(ref4["net"]), "tiktok: ROAS 3× → net 갱신",
                page.inner_text("#netBig") + " vs " + money(ref4["net"]))
            log(page.inner_text("#rsBeRoas") == "2.49×", "tiktok: ROAS 변경에도 break-even 유지", page.inner_text("#rsBeRoas"))
            page.fill("#roas", "9.0")
            page.wait_for_timeout(100)
            log(page.inner_text("#netBig") == "$10.14", "tiktok: ROAS 9× 복귀", page.inner_text("#netBig"))

            # UI change: refund 3.5 → 15
            page.fill("#refund", "15")
            page.wait_for_timeout(120)
            ref5 = tiktok_ref(**{**d0, "refund": 0.15})
            log(page.inner_text("#netBig") == money(ref5["net"]), "tiktok: refund 15% → net 갱신",
                page.inner_text("#netBig") + " vs " + money(ref5["net"]))
            page.fill("#refund", "3.5")
            page.wait_for_timeout(100)

            # presets
            page.click(".presets button[data-preset='clip']")
            page.wait_for_timeout(150)
            rc = tiktok_ref(17.90, 2.70, 0.06, 0.20, 4.28, 8.0, 0.02)
            log(page.inner_text("#netBig") == money(rc["net"]) and page.inner_text("#verdBig") == "REPRICE",
                "tiktok: 프리셋 claw clip → REPRICE", page.inner_text("#netBig") + " " + page.inner_text("#verdBig"))
            page.click(".presets button[data-preset='earcuff']")
            page.wait_for_timeout(150)
            re_ = tiktok_ref(44.90, 10.45, 0.05, 0.15, 4.28, 11.1, 0.03)
            log(page.inner_text("#netBig") == money(re_["net"]) and page.inner_text("#verdBig") == "SCALE",
                "tiktok: 프리셋 gold ear cuff → SCALE", page.inner_text("#netBig") + " " + page.inner_text("#verdBig"))
            log(page.input_value("#referral") == "5", "tiktok: 프리셋 referral 5% 선택", page.input_value("#referral"))
            page.click(".presets button[data-preset='pillow']")
            page.wait_for_timeout(150)
            rp = tiktok_ref(49.90, 11.65, 0.06, 0.15, 4.52, 8.75, 0.06)
            log(page.inner_text("#netBig") == money(rp["net"]), "tiktok: 프리셋 silk pillowcase",
                page.inner_text("#netBig") + " vs " + money(rp["net"]))
            page.click(".presets button[data-preset='butter']")
            page.wait_for_timeout(150)
            log(page.inner_text("#netBig") == "$10.14", "tiktok: 프리셋 body butter 복귀", page.inner_text("#netBig"))

            # ladders
            rows = page.evaluate("document.querySelectorAll('#tierBody tr').length")
            log(rows == 5, "tiktok: 커미션 민감도 5행", str(rows))
            here = page.evaluate("document.querySelectorAll('#tierBody tr.here').length")
            log(here == 1, "tiktok: 커미션 표 현재 행 표시", str(here))
            rows2 = page.evaluate("document.querySelectorAll('#roasBody tr').length")
            log(rows2 >= 4, "tiktok: ROAS 사다리 4행 이상", str(rows2))
            stackseg = page.evaluate("document.querySelectorAll('#stack span').length")
            log(stackseg == 8, "tiktok: 스택바 8세그먼트(원가·환불·수수료·FBT·광고·반품·순이익)", str(stackseg))

            # the ledger must add up: price - every line = net
            def num(t):
                return float(t.replace("\u2212", "-").replace("$", "").replace(",", ""))
            vals = {k: num(page.inner_text("#" + k)) for k in
                    ["lPrice", "lRefund", "lRef", "lAff", "lFbt", "lAd", "lCogs", "lRet", "lNet"]}
            tot = vals["lPrice"] + (vals["lRefund"] + vals["lRef"] + vals["lAff"] + vals["lFbt"] + vals["lAd"] + vals["lCogs"] + vals["lRet"])
            log(abs(tot - vals["lNet"]) <= 0.02, "tiktok: 원장 합계 = 순이익",
                f"{tot:.2f} vs {vals['lNet']:.2f}")

            # negative case → warning
            page.fill("#aff", "80")
            page.wait_for_timeout(150)
            warn_txt = page.inner_text("#warn")
            log("loses" in warn_txt and "above the" in warn_txt, "tiktok: 적자·초과 커미션 경고 표시", warn_txt[:80])
            page.click(".presets button[data-preset='butter']")
            page.wait_for_timeout(150)

            # CTA placement and links
            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.href)")
            log(any("ko-fi.com/s/0007c1c3fe" in h for h in hrefs), "tiktok: Ko-fi N°51 CTA 링크", "")
            log(any("2aafbf8a34" in h for h in hrefs), "tiktok: Ko-fi N°35 링크", "")
            rc_links = page.evaluate("Array.from(document.querySelectorAll('#resCta a')).map(a => a.href)")
            log(len(rc_links) >= 2 and any("ko-fi.com/s/0007c1c3fe" in h for h in rc_links),
                "tiktok: 결과 직하 CTA (Ko-fi + Payhip + Etsy)", str(rc_links))
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#netBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "tiktok: CTA가 결과 big number 직하에 위치", "")
            page.screenshot(path=os.path.join(SHOTS, "calc_tiktok_desktop.png"), full_page=True)

            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "tiktok: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")

            # mobile 390
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "tiktok-shop-margin-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "tiktok: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "tiktok: 모바일 콘솔 에러 0", str(merr[:2]))
            mp.screenshot(path=os.path.join(SHOTS, "calc_tiktok_mobile.png"), full_page=True)
            mob.close()

            # cross-links: all 8 calculators footers link the new one
            for name in ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
                         "homebuyer-cash-to-close-calculator.html", "import-tariff-landed-cost-calculator.html",
                         "restaurant-food-cost-calculator.html", "saas-unit-economics-runway-calculator.html",
                         "tiktok-shop-margin-calculator.html"]:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('footer a')).map(a => a.getAttribute('href'))")
                calc_links = [h for h in hrefs if h and h.endswith("-calculator.html")]
                # the original four calculators do not link to themselves: 7 links is the full set for them
                log(len(calc_links) >= 7 and any("tiktok-shop-margin-calculator.html" in h for h in hrefs),
                    f"교차링크: {name} 푸터에 계산기 7종 이상 + 신규 8호", str(len(calc_links)))

            page.goto(base + "sitemap.xml", wait_until="domcontentloaded")
            body = page.inner_text("body")
            log("tiktok-shop-margin-calculator.html" in body, "sitemap.xml: 신규 URL 포함", "")
            log(body.count("-calculator.html") >= 10, "sitemap.xml: 계산기 10종 URL", str(body.count("-calculator.html")))
            page.goto(base + "kits.html", wait_until="domcontentloaded")
            hrefs = page.evaluate("Array.from(document.querySelectorAll('#free-tools a')).map(a => a.getAttribute('href'))")
            log(len(hrefs) == 17 and any("tiktok-shop-margin-calculator.html" in h for h in hrefs),
                "kits.html: 무료 계산기 카드 17개", str(len(hrefs)))

            browser.close()
    finally:
        srv.shutdown()

    fails = [r for r in results if not r[0]]
    print("\n%d checks, %d passed, %d failed" % (len(results), len(results) - len(fails), len(fails)))
    if fails:
        for ok, name, detail in fails:
            print("  FAIL: " + name + (" — " + detail if detail else ""))
        sys.exit(1)


if __name__ == "__main__":
    main()
