#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 22·23호 (62·63호 전용) 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  LD_LIBRARY_PATH=... python3 tools/test_calculators13.py
검증:
  - w2-tips-overtime-deduction-calculator.html (22호, N°62) 콘솔 에러 0, JS↔Python 12케이스 대조
  - education-freedom-tax-credit-calculator.html (23호, N°63) 콘솔 에러 0, JS↔Python 10케이스 대조
  - 기본값·프리셋·경고(phase-out, W-2 vs log gap, MFS, expiry, low liability)
  - UTM 5종 파라미터 100% (9 external anchors/page), 키트 CTA 상수 스왑(live=true) 동작
  - 2026-12-27 23:59 KST 이후 세일 배지·할인가 자동 제거
  - sitemap 237 URL, kits.html 25 free tools + Twenty-five + sample-cards, index.html 링크, 25종 푸터 교차링크 (N°64/N°65 추가 후)
"""
import os, sys, json, math, re, threading, functools, http.server, socketserver
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

SALE_END_JS = "Date.now = () => Date.parse('2026-12-28T00:00:05+09:00');"
P1 = "w2-tips-overtime-deduction-calculator.html"
P2 = "education-freedom-tax-credit-calculator.html"

CALCS25 = ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
           "homebuyer-cash-to-close-calculator.html", "import-tariff-landed-cost-calculator.html",
           "restaurant-food-cost-calculator.html", "saas-unit-economics-runway-calculator.html",
           "tiktok-shop-margin-calculator.html", "debt-snowball-avalanche-fire-calculator.html",
           "small-business-quarterly-tax-calculator.html", "wedding-budget-vendor-calculator.html",
           "home-renovation-roi-bid-calculator.html", "airbnb-str-tax-depreciation-calculator.html",
           "youtube-rpm-creator-profit-calculator.html", "gc-construction-job-cost-retainage-calculator.html",
           "mortgage-extra-payment-payoff-calculator.html", "llc-vs-scorp-tax-savings-calculator.html",
           "etsy-vs-shopify-profit-margin-calculator.html", "401k-roth-ira-fire-retirement-calculator.html",
           "freelance-hourly-rate-retainer-calculator.html", "ecommerce-roas-break-even-calculator.html",
           P1, P2, "sports-betting-tax-calculator.html", "adoption-tax-credit-calculator.html"]


def rh(x):
    return math.floor(x + 0.5 + 1e-9)


def r2(v):
    return rh(v * 100 + 1e-9) / 100.0


def money0(v):
    return ("\u2212$" if v < 0 else "$") + f"{int(math.floor(abs(v) + 0.5)):,}"


def money2(v):
    return ("\u2212$" if v < 0 else "$") + f"{r2(abs(v)):,.2f}"


# ------------------------------------------------------------------ 22호 reference: §224/§225
def w2_ref(i):
    status = i.get("filing", "single")
    joint = status == "mfj"
    mfs = status == "mfs"
    tips = max(0.0, float(i.get("tips", 0)))
    ot = max(0.0, float(i.get("ot", 0)))
    magi = max(0.0, float(i.get("magi", 0)))
    wages = max(0.0, float(i.get("wages", 0)))
    marginal = min(100.0, max(0.0, float(i.get("marginal", 22)))) / 100.0
    fica = min(100.0, max(0.0, float(i.get("fica", 7.65)))) / 100.0
    tips_cap = 0 if mfs else 25000
    ot_cap = 0 if mfs else (25000 if joint else 12500)
    thr = 300000 if joint else 150000
    excess = max(0.0, magi - thr)
    steps = math.floor(excess / 1000.0 + 1e-12)
    red = steps * 100
    tc = min(tips, tips_cap)
    oc = min(ot, ot_cap)
    td = max(0.0, tc - red)
    od = max(0.0, oc - red)
    total = r2(td + od)
    saved = r2(total * marginal)
    fica_due = r2((tips + ot) * fica)
    zero = 0
    if tc > 0:
        zero = max(zero, thr + math.ceil(tc / 100.0) * 1000)
    if oc > 0:
        zero = max(zero, thr + math.ceil(oc / 100.0) * 1000)
    return dict(tipsCap=tips_cap, otCap=ot_cap, threshold=thr, excess=r2(excess), steps=steps,
                reduction=r2(red), tipsCapped=r2(tc), otCapped=r2(oc), tipsDed=r2(td), otDed=r2(od),
                total=total, saved=saved, ficaDue=fica_due, zeroMagi=zero,
                taxableWages=r2(max(0.0, wages - total)))


W2_CASES = [
    dict(filing="single", tips=22169, ot=2242, magi=59509, wages=59097, marginal=22, fica=7.65),
    dict(filing="single", tips=3200, ot=30000, magi=86500, wages=68200, marginal=22, fica=7.65),
    dict(filing="single", tips=25000, ot=6000, magi=162400, wages=78000, marginal=24, fica=7.65),
    dict(filing="mfj", tips=30000, ot=22000, magi=318000, wages=152000, marginal=24, fica=7.65),
    dict(filing="mfs", tips=20000, ot=5000, magi=50000, wages=40000, marginal=22, fica=7.65),
    dict(filing="hoh", tips=30000, ot=13000, magi=150000, wages=52000, marginal=12, fica=7.65),
    dict(filing="single", tips=20000, ot=4000, magi=150999, wages=50000, marginal=22, fica=7.65),
    dict(filing="single", tips=20000, ot=4000, magi=151000, wages=50000, marginal=22, fica=7.65),
    dict(filing="mfj", tips=20000, ot=4000, magi=300000, wages=70000, marginal=12, fica=7.65),
    dict(filing="mfj", tips=40000, ot=30000, magi=400000, wages=150000, marginal=24, fica=7.65),
    dict(filing="single", tips=0, ot=0, magi=40000, wages=0, marginal=22, fica=7.65),
    dict(filing="single", tips=12345.67, ot=987.65, magi=99999.99, wages=40000.5, marginal=12, fica=7.65),
]


# ------------------------------------------------------------------ 23호 reference: §25F
def donor_ref(gift, rate_pct, cap):
    g = max(0.0, float(gift))
    rate = min(100.0, max(0.0, float(rate_pct))) / 100.0
    capd = max(0.0, float(cap))
    state = min(r2(g * rate), capd, g)
    if state < 0:
        state = 0.0
    state = r2(state)
    net = r2(max(0.0, g - state))
    credit = r2(min(net, 1700.0))
    return dict(gift=g, state=state, net=net, credit=credit)


def f25_ref(i):
    joint = i.get("filing", "mfj") == "mfj"
    d1 = donor_ref(i.get("gift1", 0), i.get("rate1", 0), i.get("cap1", 0))
    d2 = donor_ref(i.get("gift2", 0), i.get("rate2", 0), i.get("cap2", 0)) if joint else dict(gift=0, state=0, net=0, credit=0)
    gen = r2(d1["credit"] + d2["credit"])
    liab0 = max(0.0, float(i.get("liability", 0)))
    growth = float(i.get("growth", 0))
    used27 = r2(min(gen, liab0))
    carry = r2(max(0.0, gen - used27))
    years = [2027, 2028, 2029, 2030, 2031, 2032]
    cohorts = {}
    ledger = []
    exp_total = 0.0
    used_total = 0.0
    for idx, y in enumerate(years):
        opening = r2(sum(cohorts.get(years[k], 0.0) for k in range(idx)))
        generated = gen if (idx == 0 or i.get("repeat", True)) else 0.0
        cohorts[y] = generated
        liab = max(0.0, r2(liab0 + growth * idx))
        need = liab
        used = 0.0
        for j in range(idx + 1):
            if need <= 0:
                break
            o = years[j]
            take = min(cohorts.get(o, 0.0), need)
            cohorts[o] = r2(cohorts.get(o, 0.0) - take)
            need = r2(need - take)
            used = r2(used + take)
        expired = 0.0
        for j in range(idx + 1):
            o2 = years[j]
            if o2 + 5 == y and cohorts.get(o2, 0.0) > 0:
                expired = r2(expired + cohorts[o2])
                cohorts[o2] = 0.0
        closing = r2(sum(cohorts.get(years[k], 0.0) for k in range(idx + 1)))
        exp_total = r2(exp_total + expired)
        used_total = r2(used_total + used)
        ledger.append(dict(year=y, opening=opening, generated=r2(generated), liability=liab, used=used,
                           expired=expired, closing=closing))
    return dict(d1=d1, d2=d2, gen2027=gen, used2027=used27, carryTo2028=carry,
                endBalance=ledger[-1]["closing"], expiredTotal=exp_total, usedTotal=used_total,
                ledger=ledger)


F25_CASES = [
    dict(filing="mfj", gift1=1700, rate1=100, cap1=1300, gift2=1700, rate2=0, cap2=0, liability=1200, growth=100, repeat=True),
    dict(filing="single", gift1=1700, rate1=0, cap1=0, gift2=0, rate2=0, cap2=0, liability=800, growth=100, repeat=True),
    dict(filing="single", gift1=1700, rate1=0, cap1=0, gift2=0, rate2=0, cap2=0, liability=200, growth=0, repeat=True),
    dict(filing="mfj", gift1=1700, rate1=100, cap1=1300, gift2=1700, rate2=0, cap2=0, liability=1200, growth=100, repeat=False),
    dict(filing="mfj", gift1=1700, rate1=0, cap1=0, gift2=1700, rate2=0, cap2=0, liability=5000, growth=0, repeat=True),
    dict(filing="single", gift1=5000, rate1=0, cap1=0, gift2=0, rate2=0, cap2=0, liability=1700, growth=0, repeat=False),
    dict(filing="single", gift1=1700, rate1=50, cap1=300, gift2=0, rate2=0, cap2=0, liability=2000, growth=0, repeat=False),
    dict(filing="single", gift1=0, rate1=0, cap1=0, gift2=0, rate2=0, cap2=0, liability=1000, growth=0, repeat=True),
    dict(filing="mfj", gift1=1700, rate1=50, cap1=750, gift2=1700, rate2=60, cap2=1000, liability=0, growth=50, repeat=True),
    dict(filing="mfj", gift1=2500, rate1=40, cap1=600, gift2=1000, rate2=25, cap2=0, liability=1500, growth=200, repeat=True),
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


results = []


def log(ok, name, detail=""):
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (" \u2014 " + detail if detail else ""))


def close(a, b, tol=0.02):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return False


def check_meta(page, label, faq_n):
    lds = page.evaluate("Array.from(document.querySelectorAll('script[type=\"application/ld+json\"]')).map(s => s.textContent)")
    types, faq, app = [], 0, ""
    ok = True
    for t in lds:
        try:
            o = json.loads(t)
            types.append(o.get("@type"))
            if o.get("@type") == "FAQPage":
                faq = len(o.get("mainEntity", []))
            if o.get("@type") == "WebApplication":
                app = o.get("name", "")
        except Exception as e:
            ok = False
            types.append("ERR:" + str(e)[:30])
    desc = page.evaluate("(document.querySelector('meta[name=description]')||{}).content || ''")
    canon = page.evaluate("(document.querySelector('link[rel=canonical]')||{}).href || ''")
    og = page.evaluate("['og:title','og:description','og:image','og:url','og:image:width','og:image:height','og:image:alt'].map(p => { const m=document.querySelector('meta[property=\"'+p+'\"]'); return m ? m.content : ''; })")
    tw = page.evaluate("['twitter:card','twitter:title','twitter:description','twitter:image','twitter:image:alt'].map(p => { const m=document.querySelector('meta[name=\"'+p+'\"]'); return m ? m.content : ''; })")
    log(ok and "WebApplication" in types and "FAQPage" in types and faq == faq_n and app.startswith("KoraKit"),
        f"{label}: JSON-LD WebApplication + FAQPage({faq})", str(types))
    log(len(desc) <= 160 and len(desc) >= 100 and canon.endswith(label) and all(og) and all(tw),
        f"{label}: meta description {len(desc)} chars, canonical, OG 7 + Twitter 5 완비")


def check_utm_and_links(page, label, campaign):
    info = page.evaluate("""() => Array.from(document.querySelectorAll('a[href^="http"]'))
        .filter(a => /payhip\\.com|etsy\\.com|ko-fi\\.com|gumroad\\.com|whop\\.com|itch\\.io|teacherspayteachers\\.com|buymeacoffee\\.com/.test(a.href))
        .map(a => a.href)""")
    bad, campaigns = [], set()
    for u in info:
        q = parse_qs(urlsplit(u).query)
        if not all(k in q for k in ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term")):
            bad.append(u)
        else:
            campaigns.add((q["utm_source"][0], q["utm_campaign"][0], q["utm_term"][0]))
    log(len(info) >= 26 and not bad and all(c[0] == "korakit_calc" and c[1] == campaign and c[2] == label[:-5] for c in campaigns),
        f"{label}: 외부 마켓 CTA {len(info)}개(핵심 4 + 오픈 3 포함) 전부 UTM 5종 · campaign={campaign}", str(sorted(campaigns)))
    foot = page.evaluate("Array.from(document.querySelectorAll('footer a[href$=\".html\"]')).map(a => a.getAttribute('href'))")
    need = {"./w2-tips-overtime-deduction-calculator.html", "./education-freedom-tax-credit-calculator.html", "./sports-betting-tax-calculator.html", "./adoption-tax-credit-calculator.html", "./privacy.html"}
    log(need.issubset(set(foot)) and len(foot) == 26, f"{label}: 푸터 계산기 교차링크 {len(foot)}개 (kits + 25 tools minus self)")


def no_overlap(page, label):
    b = page.evaluate("""() => { const f=document.querySelector('#form').getBoundingClientRect(), r=document.querySelector('#result').getBoundingClientRect();
        return {fw:f.width, fh:f.height, fl:f.left, fr:f.right, ft:f.top, fb:f.bottom, rl:r.left, rr:r.right, rt:r.top, rb:r.bottom}; }""")
    horiz = b["fr"] <= b["rl"] + 0.5 or b["rr"] <= b["fl"] + 0.5
    vert = b["fb"] <= b["rt"] + 0.5 or b["rb"] <= b["ft"] + 0.5
    log(b["fw"] > 100 and b["fh"] > 100 and (horiz or vert), f"{label}: 입력 카드·결과 패널 겹침 없음",
        json.dumps({k: round(v) for k, v in b.items()}))


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        # ============================================== PAGE 1
        page.goto(base + P1, wait_until="networkidle")
        page.wait_for_timeout(400)
        log(len(errors) == 0, f"{P1}: 콘솔 에러 0", str(errors[:2]))
        check_meta(page, P1, 7)
        check_utm_and_links(page, P1, "calc_w2_tips_overtime_deduction")
        no_overlap(page, P1)

        txt = lambda sel: page.inner_text(sel).strip()
        log(txt("#totalBig") == "$24,411" and "41.3%" in txt("#totalLab"), "22호 기본값: line 44 $24,411 · W-2 box 1의 41.3%", txt("#totalLab"))
        log(txt("#tipsDedAmt") == "$22,169" and txt("#otDedAmt") == "$2,242" and txt("#savedAmt") == "$5,370",
            "22호 기본값: tips $22,169 · OT $2,242 · 절세 $5,370")
        log(txt("#bSteps") == "0 × $100" and txt("#bFica") == "$1,867.44" and txt("#headroomAmt") == "$90,491"
            and txt("#zeroAmt") == "$372,000", "22호 기본값: phase-out 0 · FICA $1,867.44 · headroom $90,491 · zero $372,000")
        log("22.0% marginal rate" in txt("#savedSub") and "7.7%" in txt("#bFicaSub") and "22.0% marginal rate" in txt("#bSavedSub"),
            "22호 비율 표기: 22.0% 한계세율 · 7.7% FICA (100 배 아님)", txt("#savedSub") + " / " + txt("#bFicaSub"))
        log("below your shift log" in txt("#warn") and "$135.00" in txt("#warn") and "red" in page.get_attribute("#warn", "class"),
            "22호 W-2 vs log 대조 플래그: box 12 TP가 log보다 $135.00 낮음", txt("#warn")[:110])

        # presets
        page.click('.presets button[data-preset="phase"]')
        page.wait_for_timeout(120)
        log(txt("#totalBig") == "$28,600" and txt("#bSteps") == "12 × $100" and txt("#bRed") == "\u2212$1,200.00" and txt("#savedAmt") == "$6,864",
            "22호 프리셋 phase: 12×$100 상한 감소 → $28,600 · 24% 절세 $6,864", txt("#bRed"))
        page.click('.presets button[data-preset="joint"]')
        page.wait_for_timeout(120)
        log(txt("#totalBig") == "$43,400" and "25,000" in txt("#bOtCapSub") and "300,000" in txt("#bThrSub"),
            "22호 프리셋 joint: 부부 OT 상한 $25,000·임계 $300,000 → $43,400", txt("#bOtCapSub"))
        page.click('.presets button[data-preset="ot"]')
        page.wait_for_timeout(120)
        log(txt("#totalBig") == "$15,700" and "above the $12,500" in txt("#warn"),
            "22호 프리셋 ot: OT $30,000 → $12,500 상한, 총 $15,700", txt("#warn")[:100])

        # MFS
        page.select_option("#filing", "mfs")
        page.wait_for_timeout(100)
        log(txt("#totalBig") == "$0" and "Married filing separately cannot claim" in txt("#warn") and "red" in page.get_attribute("#warn", "class"),
            "22호 MFS: 두 공제 불가 ($0) · 경고", txt("#totalBig"))
        page.click('.presets button[data-preset="server"]')
        page.wait_for_timeout(100)

        # JS↔Python parity
        ok_all = True
        detail = ""
        for c in W2_CASES:
            ref = w2_ref(c)
            got = page.evaluate("(i) => window.KoraKitW2.calculateW2(i)", c)
            for k in ("tipsCap", "otCap", "threshold", "excess", "steps", "reduction", "tipsCapped", "otCapped",
                      "tipsDed", "otDed", "total", "saved", "ficaDue", "zeroMagi", "taxableWages"):
                if not close(got.get(k), ref[k]):
                    ok_all = False
                    detail = f"{k}: js={got.get(k)} py={ref[k]} case={c}"
                    break
            if not ok_all:
                break
        log(ok_all, f"22호 JS↔Python {len(W2_CASES)}케이스 대조 (상한·phase-out·MFS·HOH·절사)", detail)

        page.screenshot(path=os.path.join(SHOTS, "calc_w2_tips_overtime_desktop.png"), full_page=False)

        # ============================================== PAGE 2
        errors.clear()
        page.goto(base + P2, wait_until="networkidle")
        page.wait_for_timeout(400)
        log(len(errors) == 0, f"{P2}: 콘솔 에러 0", str(errors[:2]))
        check_meta(page, P2, 7)
        check_utm_and_links(page, P2, "calc_education_freedom_tax_credit")
        no_overlap(page, P2)

        log(txt("#usedBig") == "$1,200" and "$900 carries forward" in txt("#usedLab") and "$2,100" in txt("#usedLab"),
            "23호 기본값: 2027 사용 $1,200 · $900 이월 (생성 $2,100)", txt("#usedLab"))
        log(txt("#genAmt") == "$2,100" and txt("#carryAmt") == "$900" and txt("#stateAmt") == "$1,300",
            "23호 기본값: 생성 $2,100 · 이월 $900 · 주 크레딧 $1,300")
        log(txt("#bCredit1") == "$400.00" and txt("#bCredit2") == "$1,700.00" and txt("#bUsed") == "$1,200.00"
            and txt("#bCarry") == "$900.00" and txt("#endBal") == "$3,900" and txt("#benAmt") == "$3,400",
            "23호 기본값: Diane $400 · Robert $1,700 · 2032 말 이월 $3,900 · 혜택 $3,400")
        log(txt("#bState1Note").startswith("100.0% · capped at $1,300") and txt("#bState2Note") == "no state credit",
            "23호 주 크레딧 표기: 100.0% · cap $1,300 (10000% 아님)", txt("#bState1Note"))
        rows = page.evaluate("Array.from(document.querySelectorAll('#cfBody tr')).map(tr => Array.from(tr.querySelectorAll('td')).map(td => td.textContent.trim()))")
        log(len(rows) == 6 and rows[0][0].startswith("2027") and rows[-1][0].startswith("2032") and "$3,900" in rows[-1][-1],
            "23호 FIFO 원장 2027–2032 6행 · 2032 말 잔액 $3,900", str(rows[-1]) if rows else "")

        # presets
        page.click('.presets button[data-preset="low"]')
        page.wait_for_timeout(150)
        log(txt("#endBal") == "$8,500" and "expires unused at the end of 2032" in txt("#warn") and "$500" in txt("#warn")
            and "red" in page.get_attribute("#warn", "class"),
            "23호 프리셋 low: 5년 이월 만료 $500 · 2032 말 $8,500 · 빨간 경고", txt("#warn")[:120])
        page.click('.presets button[data-preset="single"]')
        page.wait_for_timeout(150)
        log(txt("#usedBig") == "$800" and page.evaluate("getComputedStyle(document.getElementById('spouseBody')).display") == "none"
            and page.evaluate("getComputedStyle(document.getElementById('spouseFields')).display") == "none",
            "23호 프리셋 single: 1인 $800 사용 · 배우자 필드 숨김")
        page.click('.presets button[data-preset="castellano"]')
        page.wait_for_timeout(150)

        # JS↔Python parity
        ok_all = True
        detail = ""
        for c in F25_CASES:
            ref = f25_ref(c)
            got = page.evaluate("(i) => window.KoraKit25F.calculate25F(i)", c)
            checks = [("gen2027", ref["gen2027"]), ("used2027", ref["used2027"]), ("carryTo2028", ref["carryTo2028"]),
                      ("endBalance", ref["endBalance"]), ("expiredTotal", ref["expiredTotal"]), ("usedTotal", ref["usedTotal"]),
                      ("d1.credit", got["d1"]["credit"]), ("d2.credit", got["d2"]["credit"]),
                      ("d1.state", got["d1"]["state"]), ("d2.state", got["d2"]["state"])]
            for k, exp in checks:
                val = got
                for part in k.split("."):
                    val = val.get(part) if isinstance(val, dict) else None
                if not close(val, exp):
                    ok_all = False
                    detail = f"{k}: js={val} py={exp} case={c}"
                    break
            if ok_all:
                for a, b in zip(got["ledger"], ref["ledger"]):
                    for k in ("opening", "generated", "liability", "used", "expired", "closing"):
                        if not close(a.get(k), b[k]):
                            ok_all = False
                            detail = f"ledger {b['year']} {k}: js={a.get(k)} py={b[k]}"
                            break
                    if not ok_all:
                        break
            if not ok_all:
                break
        log(ok_all, f"23호 JS↔Python {len(F25_CASES)}케이스 대조 (주 크레딧 선차감·상한·FIFO·만료)", detail)

        page.screenshot(path=os.path.join(SHOTS, "calc_education_freedom_credit_desktop.png"), full_page=False)

        # ============================================== kit CTA live URLs
        for label, kit, expect in ((P1, "62", "https://payhip.com/b/W1ywp"), (P2, "63", "https://payhip.com/b/kSX2i")):
            page2 = ctx.new_page()
            page2.set_content(open(os.path.join(ROOT, label), encoding="utf-8").read(), wait_until="domcontentloaded")
            page2.wait_for_timeout(200)
            href = page2.evaluate(f"document.querySelector('a.rc-btn[data-kit=\"{kit}\"]').getAttribute('href')")
            cfg = page2.evaluate("window.KORAKIT_KIT_CTA")
            ok = (href.startswith(expect + "?utm_source=korakit_calc") and "utm_content=result_cta" in href
                  and cfg.get("live") is True and cfg.get("payhip") == expect)
            log(ok, f"{label}: KIT CTA 라이브 목록 URL + UTM 유지", href[:120])
            page2.close()

        # ============================================== sale auto-retire
        for label in (P1, P2):
            pg = ctx.new_page()
            pg.add_init_script(SALE_END_JS)
            pg.goto(base + label, wait_until="domcontentloaded")
            pg.wait_for_timeout(300)
            left = pg.evaluate("document.querySelectorAll('.sale-flag, .rc-sale, .sale-only').length")
            trust = pg.evaluate("document.querySelectorAll('.cta-trust span').length")
            log(left == 0 and trust >= 3, f"{label}: 12-27 23:59 KST 이후 세일 배지·할인가 자동 제거 (남은 {left}) · 신뢰 배지 {trust}")
            pg.close()

        # ============================================== site-wide files
        sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
        locs = re.findall(r"<loc>(.*?)</loc>", sm)
        log(len(locs) == 237 and any(P1 in u for u in locs) and any(P2 in u for u in locs)
            and any("sports-betting-tax-calculator.html" in u for u in locs) and any("adoption-tax-credit-calculator.html" in u for u in locs),
            "sitemap.xml: 237 URL · 계산기 25종 전부 포함", str(len(locs)))

        pg = ctx.new_page()
        pg.goto(base + "kits.html", wait_until="domcontentloaded")
        pg.wait_for_timeout(300)
        cards = pg.evaluate("document.querySelectorAll('#free-tools .sample-card').length")
        title = pg.title()
        para = pg.inner_text("#free-tools p:first-of-type")
        stat = pg.evaluate("Array.from(document.querySelectorAll('.stats .stat')).map(s => s.textContent.trim())")
        log(cards == 25 and "62 Digital Kits" in title and "3 Extensions" in title and "25 Tools" in title
            and "Twenty-five working calculators" in para
            and any("25 free calculators" in s for s in stat),
            "kits.html: 무료 계산기 카드 25개 · title 62 Digital Kits / 3 Extensions / 25 Tools · Twenty-five · stat 25", f"cards={cards}")
        ext = pg.evaluate("""() => Array.from(document.querySelectorAll('a[href^="http"]'))
            .filter(a => /payhip\\.com|etsy\\.com|ko-fi\\.com|gumroad\\.com|whop\\.com|itch\\.io|teacherspayteachers\\.com|buymeacoffee\\.com/.test(a.href)).map(a => a.href)""")
        bad = [u for u in ext if not all(k in parse_qs(urlsplit(u).query) for k in ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"))]
        log(len(ext) >= 100 and not bad, f"kits.html: 외부 마켓 CTA {len(ext)}개 UTM 5종 유지 · 누락 {len(bad)}")
        pg.close()

        idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        log(P1 in idx and P2 in idx, "index.html: 새 계산기 2종 한국어 링크 추가")

        okf = True
        for f in CALCS25:
            s = open(os.path.join(ROOT, f), encoding="utf-8").read()
            if "./w2-tips-overtime-deduction-calculator.html" not in s or "./education-freedom-tax-credit-calculator.html" not in s:
                okf = False
                print("  missing footer links in", f)
        log(okf, f"{len(CALCS25)}개 계산기 전부 푸터에 새 계산기 2종 링크 포함")

        browser.close()
    srv.shutdown()

    passed = sum(1 for ok, _, _ in results if ok)
    print(f"\n{passed}/{len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
