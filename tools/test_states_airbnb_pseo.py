#!/usr/bin/env python3
"""KoraKit Lab 50개 주 + DC pSEO 'Airbnb STR 세금·감가상각' 계산기 51페이지 검증 (Playwright headless).

실행:
  python3 tools/test_states_airbnb_pseo.py

검증:
  - states-airbnb/{slug}-airbnb-str-tax-calculator.html 51개 + index.html 허브 존재,
    제목·H1·메타 설명 51개 고유, 플레이스홀더 잔존 0, JSON-LD 3종(WebApplication + FAQPage 6 + BreadcrumbList),
    주별 STR Tax & Filing Notes 박스·FAQ 51개 고유, 4시나리오 표(#scenarioTable) 4행, #lLodging 원장 행
  - 랜덤 10개 주(seed 20261220) + 핵심 6개(CA·TX·FL·NY·HI·DC) — 데스크톱 1440 / 모바일 390:
      콘솔·pageerror 0, canonical·title·meta, 주별 기본값(집값·렌트·한계세율·숙박세율 등),
      기본값 결과(세금 스윙·감가상각·Schedule E·숙박세) JS↔Python 대조,
      4시나리오 표 4행 JS↔Python 대조, #stateBox 5수치+2노트, FAQ 6문항,
      #resCta + 하단 2열 CTA(../assets/previews/kit-42-v3.webp 640x480 · 세일·신뢰 배지 · grid 2열),
      내부 상대링크 무결성, 가로 넘침 0, 입력↔결과 패널 겹침 없음,
      calculateStrTax() JS↔Python 4케이스, 프리셋 4종 왕복, 입력 변경(렌트·한계세율·숙박세율),
      nocs/passive 경고 표시
  - states-airbnb/index.html 허브: 51행 표·51개 주 링크, ItemList 51, FAQ 6, CTA, 모바일 넘침 0
  - airbnb-str-tax-depreciation-calculator.html: 기본값 +$31,556 유지, states-airbnb/index.html 링크 3+,
    'Browse All 50 State Airbnb STR Tax Calculators' 문구, 콘솔 에러 0
  - kits.html: states-airbnb/index.html 링크, #free-tools 링크 21개 유지, 카드 59개 유지, 콘솔 에러 0
  - 기존 무료 계산기 21종: 콘솔 에러 0 (스위트 깨짐 없음)
  - sitemap.xml: 루트 21 + states 52 + states-mortgage 52 + states-airbnb 52 = 180개 URL, 중복 0
  - 스크린샷 저장 (screenshots/airbnb_*.png) — git add 하지 않음
"""
import functools
import http.server
import json
import os
import random
import re
import socketserver
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

for _p in ("/workspace/work/.pwlibs/root/usr/lib/x86_64-linux-gnu",
           "/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu"):
    if os.path.isdir(_p):
        _cur = os.environ.get("LD_LIBRARY_PATH", "")
        if _p not in _cur.split(":"):
            os.environ["LD_LIBRARY_PATH"] = _p + ((":" + _cur) if _cur else "")

sys.path.insert(0, HERE)
import state_str_data as D          # noqa: E402
import str_calc as C                # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

SITE = "https://lewis4800.github.io/feedgrid-mvp"
HUB_URL = SITE + "/states-airbnb/index.html"
SALE_LABEL = "Launch Sale: 20% Off on Etsy (Dec 20\u201327)"
CALCS21 = ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
           "homebuyer-cash-to-close-calculator.html", "import-tariff-landed-cost-calculator.html",
           "restaurant-food-cost-calculator.html", "saas-unit-economics-runway-calculator.html",
           "tiktok-shop-margin-calculator.html", "debt-snowball-avalanche-fire-calculator.html",
           "small-business-quarterly-tax-calculator.html", "wedding-budget-vendor-calculator.html",
           "home-renovation-roi-bid-calculator.html", "airbnb-str-tax-depreciation-calculator.html",
           "youtube-rpm-creator-profit-calculator.html", "gc-construction-job-cost-retainage-calculator.html",
           "mortgage-extra-payment-payoff-calculator.html", "llc-vs-scorp-tax-savings-calculator.html",
           "etsy-vs-shopify-profit-margin-calculator.html", "401k-roth-ira-fire-retirement-calculator.html",
           "freelance-hourly-rate-retainer-calculator.html", "ecommerce-roas-break-even-calculator.html"]

results = []


def log(ok, name, detail=""):
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (" \u2014 " + detail if detail else ""))


def norm(t):
    return " ".join((t or "").replace("\u00a0", " ").split())


def close(a, b, tol=0.011):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return False


def pct_txt(v):
    return "%g" % v


def state_path(sd):
    return "states-airbnb/%s-airbnb-str-tax-calculator.html" % sd["slug"]


def state_url(sd):
    return "%s/states-airbnb/%s-airbnb-str-tax-calculator.html" % (SITE, sd["slug"])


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


# ------------------------------------------------------------------ static checks
def static_checks():
    titles, h1s, descs = set(), set(), set()
    problems = []
    boxes = set()
    faq_sigs = set()
    for sd in D.STATES:
        p = os.path.join(ROOT, state_path(sd))
        if not os.path.exists(p):
            problems.append("missing " + p)
            continue
        s = open(p, encoding="utf-8").read()
        for tok in ("@@", "%(", "%%", "__PRICE__", "__RENT__", "__OPEX__", "__RATE__", "__LODGING__", "__STATE__"):
            if tok in s:
                problems.append(sd["abbr"] + " leftover token " + tok)
        mleft = re.search(r"\{(lodging|lodging_tax|income|marginal|rent|adr|occ|swing|dep|loss)\}", s)
        if mleft:
            problems.append(sd["abbr"] + " leftover placeholder " + mleft.group(0))
        m = re.search(r"<title>(.*?)</title>", s, re.S)
        titles.add(m.group(1).strip() if m else "")
        m = re.search(r"<h1>(.*?)</h1>", s, re.S)
        h1s.add(m.group(1).strip() if m else "")
        m = re.search(r'<meta name="description" content="(.*?)"', s, re.S)
        descs.add(m.group(1).strip() if m else "")
        for needle in ('id="stateBox"', 'id="resCta"', "../assets/previews/kit-42-v3.webp",
                       'href="./index.html"', "../airbnb-str-tax-depreciation-calculator.html",
                       "../kits.html#kit-42", "../states/index.html", "../states-mortgage/index.html",
                       'id="scenarioSec"', 'id="scenarioTable"', 'id="scenario0"', 'id="scenario1"',
                       'id="scenario2"', 'id="scenario3"', 'id="lodgingRate"', 'id="lLodging"',
                       'id="price"', 'id="rent"', 'id="opex"', 'id="rentalSharePct"', 'id="marginalRatePct"',
                       'id="s5Pct"', 'id="s7Pct"', 'id="s15Pct"', 'id="bonusPct"', 'id="mp"',
                       'id="faq"', 'class="cta-grid two-up"', 'id="shareBody"', 'id="yearBody"', 'id="bonusBody"',
                       '<link rel="canonical" href="%s"' % state_url(sd)):
            if needle not in s:
                problems.append(sd["abbr"] + " missing " + needle[:44])
        if "<h1>" in s and sd["name"] not in re.search(r"<h1>(.*?)</h1>", s, re.S).group(1):
            problems.append(sd["abbr"] + " h1 lacks state name")
        if sd["name"] not in (m2.group(1) if (m2 := re.search(r"<title>(.*?)</title>", s, re.S)) else ""):
            problems.append(sd["abbr"] + " title lacks state name")
        lds = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', s, re.S)
        types = []
        faq_n = 0
        for t in lds:
            try:
                o = json.loads(t)
                types.append(o.get("@type"))
                if o.get("@type") == "FAQPage":
                    faq_n = len(o.get("mainEntity", []))
            except Exception as e:
                problems.append(sd["abbr"] + " jsonld " + str(e)[:30])
        if sorted(types) != ["BreadcrumbList", "FAQPage", "WebApplication"] or faq_n != 6:
            problems.append(sd["abbr"] + " ld %s faq %d" % (types, faq_n))
        if s.count('<details class="qa">') != 6:
            problems.append(sd["abbr"] + " details.qa != 6")
        m = re.search(r'<section class="state-box" id="stateBox".*?</section>', s, re.S)
        boxes.add(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))).strip() if m else "")
        m = re.search(r'<section class="faq" id="faq">.*?</section>', s, re.S)
        faq_sigs.add(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))).strip() if m else "")
    log(len(problems) == 0, "정적: 51개 주 페이지 존재·플레이스홀더 0·필수 요소·JSON-LD 3종(FAQ 6)", str(problems[:5]))
    log(len(titles) == 51 and len(h1s) == 51 and len(descs) == 51,
        "정적: 제목·H1·메타 설명 51개 전부 고유", "%d/%d/%d" % (len(titles), len(h1s), len(descs)))
    log(len(boxes) == 51, "정적: 주별 STR Tax & Filing Notes 박스 51개 전부 고유", str(len(boxes)))
    log(len(faq_sigs) == 51, "정적: 주별 FAQ 51개 전부 고유", str(len(faq_sigs)))

    hub = os.path.join(ROOT, "states-airbnb", "index.html")
    log(os.path.exists(hub), "정적: states-airbnb/index.html 허브 존재", "")
    s = open(hub, encoding="utf-8").read()
    lds = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', s, re.S)
    types = []
    for t in lds:
        try:
            types.append(json.loads(t).get("@type"))
        except Exception as e:
            types.append("ERR " + str(e)[:30])
    log(sorted(types) == ["BreadcrumbList", "CollectionPage", "FAQPage", "ItemList"], "정적: 허브 JSON-LD 4종", str(types))

    sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    root_calcs = [u for u in locs if u.endswith("-calculator.html") and "/states/" not in u and "/states-mortgage/" not in u and "/states-airbnb/" not in u and "/states-renovation/" not in u]
    state_urls = [u for u in locs if "/states/" in u and u.endswith("-calculator.html")]
    sm_urls = [u for u in locs if "/states-mortgage/" in u and u.endswith("-calculator.html")]
    sa_urls = [u for u in locs if "/states-airbnb/" in u and u.endswith("-calculator.html")]
    sa_hub = [u for u in locs if u.endswith("/states-airbnb/index.html")]
    sr_urls = [u for u in locs if "/states-renovation/" in u and u.endswith("-calculator.html")]
    sr_hub = [u for u in locs if u.endswith("/states-renovation/index.html")]
    sm_hub = [u for u in locs if u.endswith("/states-mortgage/index.html")]
    states_hub = [u for u in locs if u.endswith("/states/index.html")]
    log(len(locs) == 235 and len(set(locs)) == 235, "sitemap.xml: 총 235개 URL · 중복 0", "total %d unique %d" % (len(locs), len(set(locs))))
    log(len(root_calcs) == 23 and len(state_urls) == 51 and len(states_hub) == 1 and len(sm_urls) == 51 and len(sm_hub) == 1
        and len(sa_urls) == 51 and len(sa_hub) == 1 and len(sr_urls) == 51 and len(sr_hub) == 1,
        "sitemap.xml: 루트 23 + states 51+허브 + states-mortgage 51+허브 + states-airbnb 51+허브 + states-renovation 51+허브 = 235",
        "%d / %d / %d / %d / %d / %d / %d / %d / %d" % (len(root_calcs), len(state_urls), len(states_hub), len(sm_urls), len(sm_hub), len(sa_urls), len(sa_hub), len(sr_urls), len(sr_hub)))
    missing = [u for u in sa_urls + sa_hub if not os.path.exists(os.path.join(ROOT, u.replace(SITE + "/", "")))]
    log(len(missing) == 0, "sitemap.xml: states-airbnb 52개 URL 모두 로컬 파일 존재", str(missing[:3]))


# ------------------------------------------------------------------ page checks
def check_state_page(page, base, sd, mobile=False):
    tag = "%s%s" % (sd["abbr"], "-mobile" if mobile else "")
    d = C.state_defaults(sd)
    r = C.calculate_str_tax(d)
    std, cs = r["std"], r["cs"]
    scenarios = C.scenario_rows(sd)
    vals = {
        "lodging": pct_txt(sd["lodging_rate"]), "lodging_tax": "{:,}".format(int(round(r["lodgingTax"]))),
        "income": pct_txt(sd["income"]), "marginal": pct_txt(sd["marginal"]),
        "rent": "${:,}".format(d["rent"]), "adr": str(sd["adr"]), "occ": pct_txt(sd["occ"]),
        "swing": "{:,}".format(int(round(r["taxSwing"]))), "dep": "{:,}".format(int(round(cs["dep"]))),
        "loss": "{:,}".format(int(round(-cs["taxable"]))) if cs["taxable"] < 0 else "0",
    }
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + state_path(sd), wait_until="networkidle")
    page.wait_for_timeout(250)
    log(len(errors) == 0, "%s: 콘솔·pageerror 0" % tag, str(errors[:2]))

    cont = page.evaluate("""() => {
        const canon = (document.querySelector('link[rel=canonical]') || {}).href || '';
        const desc = (document.querySelector('meta[name=description]') || {}).content || '';
        const ld = Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(s => {
            try { const o = JSON.parse(s.textContent); return {t: o['@type'], n: o['@type']==='FAQPage' ? (o.mainEntity||[]).length : 0}; }
            catch(e) { return {t:'ERR', n:0}; }
        });
        return {canon, desc, title: document.title, ld};
    }""")
    types = sorted(x["t"] for x in cont["ld"])
    faq_n = max([x["n"] for x in cont["ld"] if x["t"] == "FAQPage"] or [0])
    ok_meta = (cont["canon"] == state_url(sd) and len(cont["desc"]) > 90 and sd["name"] in cont["title"]
               and "Airbnb" in cont["title"] and types == ["BreadcrumbList", "FAQPage", "WebApplication"] and faq_n == 6)
    log(ok_meta, "%s: canonical·title·meta·JSON-LD(WebApplication+FAQPage 6+Breadcrumb)" % tag,
        "%s | faq %d" % (types, faq_n))

    if not mobile:
        inp = page.evaluate("""() => ({
            price: document.getElementById('price').value,
            landPct: document.getElementById('landPct').value,
            buildingPct: document.getElementById('buildingPct').value,
            rent: document.getElementById('rent').value,
            opex: document.getElementById('opex').value,
            rentalSharePct: document.getElementById('rentalSharePct').value,
            marginalRatePct: document.getElementById('marginalRatePct').value,
            month: document.getElementById('month').value,
            mp: document.getElementById('mp').value,
            lodgingRate: document.getElementById('lodgingRate').value,
            s5Pct: document.getElementById('s5Pct').value,
            s7Pct: document.getElementById('s7Pct').value,
            s15Pct: document.getElementById('s15Pct').value,
            bonusPct: document.getElementById('bonusPct').value,
            scenarioRows: document.querySelectorAll('#scenarioTable tbody tr').length,
            sbItems: document.querySelectorAll('#stateBox .sb-item').length,
            sbNotes: document.querySelectorAll('#stateBox .sb-note').length,
            faqCnt: document.querySelectorAll('details.qa').length,
            ctaCards: document.querySelectorAll('section.cta-grid.two-up .cta').length
        })""")
        ok_def = (int(inp["price"]) == sd["home"] and close(inp["landPct"], 22.5) and close(inp["buildingPct"], 77.5)
                  and int(inp["rent"]) == d["rent"] and close(inp["opex"], d["opex"], 0.02)
                  and close(inp["rentalSharePct"], 92.16) and close(inp["marginalRatePct"], sd["marginal"], 1e-6)
                  and inp["month"] == "4" and inp["mp"] == "yes"
                  and close(inp["lodgingRate"], sd["lodging_rate"], 1e-6)
                  and close(inp["s5Pct"], 9.5) and close(inp["s7Pct"], 1.6) and close(inp["s15Pct"], 14.9)
                  and close(inp["bonusPct"], 100)
                  and inp["scenarioRows"] == 4 and inp["sbItems"] == 5 and inp["sbNotes"] == 2
                  and inp["faqCnt"] == 6 and inp["ctaCards"] == 2)
        log(ok_def, "%s: 주별 기본 입력값 (집값 %d · 렌트 %d · 한계세율 %s%% · 숙박세 %s%%)" % (
            tag, sd["home"], d["rent"], pct_txt(sd["marginal"]), pct_txt(sd["lodging_rate"])), json.dumps(inp)[:220])

        got = page.evaluate("""() => ({
            taxSwingBig: document.getElementById('taxSwingBig').textContent.trim(),
            taxSwingLab: document.getElementById('taxSwingLab').textContent,
            rsStdDep: document.getElementById('rsStdDep').textContent.trim(),
            rsCsDep: document.getElementById('rsCsDep').textContent.trim(),
            rsCsCash: document.getElementById('rsCsCash').textContent.trim(),
            cmpStdDep: document.getElementById('cmpStdDep').textContent.trim(),
            cmpCsDep: document.getElementById('cmpCsDep').textContent.trim(),
            cmpStdDepR: document.getElementById('cmpStdDepR').textContent.trim(),
            cmpCsDepR: document.getElementById('cmpCsDepR').textContent.trim(),
            cmpStdTaxable: document.getElementById('cmpStdTaxable').textContent.trim(),
            cmpCsTaxable: document.getElementById('cmpCsTaxable').textContent.trim(),
            cmpStdTax: document.getElementById('cmpStdTax').textContent.trim(),
            cmpCsTax: document.getElementById('cmpCsTax').textContent.trim(),
            cmpStdCash: document.getElementById('cmpStdCash').textContent.trim(),
            cmpCsCash: document.getElementById('cmpCsCash').textContent.trim(),
            lPrice: document.getElementById('lPrice').textContent.trim(),
            lLand: document.getElementById('lLand').textContent.trim(),
            lBasis: document.getElementById('lBasis').textContent.trim(),
            lB27: document.getElementById('lB27').textContent.trim(),
            lB5: document.getElementById('lB5').textContent.trim(),
            lB7: document.getElementById('lB7').textContent.trim(),
            lB15: document.getElementById('lB15').textContent.trim(),
            lAccel: document.getElementById('lAccel').textContent.trim(),
            lBonus: document.getElementById('lBonus').textContent.trim(),
            lShare: document.getElementById('lShare').textContent.trim(),
            lCash: document.getElementById('lCash').textContent.trim(),
            lLodging: document.getElementById('lLodging').textContent.trim(),
            lLodgingSub: document.getElementById('lLodgingSub').textContent.trim(),
            coCsDep: document.getElementById('coCsDep').textContent.trim(),
            coStdDep: document.getElementById('coStdDep').textContent.trim(),
            warnHidden: document.getElementById('warn').hidden,
            warn: document.getElementById('warn').textContent.trim(),
            rc: {
                loss: document.getElementById('rcLoss').textContent.trim(),
                dep: document.getElementById('rcDep').textContent.trim(),
                swing: document.getElementById('rcSwing').textContent.trim()
            },
            shareRows: document.querySelectorAll('#shareBody tr').length,
            yearRows: document.querySelectorAll('#yearBody tr').length,
            bonusRows: document.querySelectorAll('#bonusBody tr').length
        })""")
        ok_res = (got["taxSwingBig"] == C.signed_money0(r["taxSwing"])
                  and got["rsStdDep"] == C.money0(std["dep"]) and got["rsCsDep"] == C.money0(cs["dep"])
                  and got["rsCsCash"] == C.money0(cs["afterTaxCash"])
                  and got["cmpStdDep"] == C.money2(std["dep"]) and got["cmpCsDep"] == C.money2(cs["dep"])
                  and got["cmpStdDepR"] == C.money2(std["depRental"]) and got["cmpCsDepR"] == C.money2(cs["depRental"])
                  and got["cmpStdTaxable"] == C.signed_money0(std["taxable"]) and got["cmpCsTaxable"] == C.signed_money0(cs["taxable"])
                  and got["cmpStdTax"] == C.signed_money2(std["saving"]) and got["cmpCsTax"] == C.signed_money2(cs["saving"])
                  and got["cmpStdCash"] == C.money2(std["afterTaxCash"]) and got["cmpCsCash"] == C.money2(cs["afterTaxCash"])
                  and got["lPrice"] == C.money0(sd["home"]) and got["lLand"] == C.money0(r["landValue"])
                  and got["lBasis"] == C.money0(r["buildingBasis"])
                  and got["lB27"] == C.money2(r["b27"]) and got["lB5"] == C.money2(r["b5"])
                  and got["lB7"] == C.money2(r["b7"]) and got["lB15"] == C.money2(r["b15"])
                  and got["lAccel"] == C.money2(r["bonusEligible"]) and got["lBonus"] == C.money2(r["bonusAmt"])
                  and got["lShare"] == "92.16%"
                  and got["lCash"] == C.money2(std["cashBeforeTax"])
                  and got["lLodging"] == C.money2(r["lodgingTax"])
                  and got["coCsDep"] == C.money0(cs["dep"]) and got["coStdDep"] == C.money0(std["dep"])
                  and got["warnHidden"] is False and "Rental-use share 92.16%" in got["warn"]
                  and got["rc"]["loss"] == C.signed_money0(cs["taxable"])
                  and got["rc"]["dep"] == C.money0(cs["dep"]) and got["rc"]["swing"] == C.signed_money0(r["taxSwing"])
                  and ("year-1 tax swing" in got["taxSwingLab"])
                  and (C.signed_money0(cs["taxable"]) + " vs " + C.signed_money0(std["taxable"])) in got["taxSwingLab"]
                  and got["shareRows"] >= 5 and got["yearRows"] == 5 and got["bonusRows"] == 4)
        log(ok_res, "%s: 기본값 결과 — 스윙 %s · 감가상각 %s · Schedule E %s · 숙박세 %s" % (
            tag, C.signed_money0(r["taxSwing"]), C.money0(cs["dep"]), C.signed_money0(cs["taxable"]), C.money2(r["lodgingTax"])),
            "%s | %s | %s" % (got["taxSwingBig"], got["rsCsDep"], got["lLodging"]))

        # 4-scenario table vs Python
        sc_ok = True
        sc_detail = []
        for i, s in enumerate(scenarios):
            txt = norm(page.inner_text("#scenario%d" % i))
            subst = ""
            if (not s["participation"]) and s["taxable"] < 0:
                subst = " \u00b7 $%s suspended" % "{:,}".format(int(round(s["suspended"])))
            exp = " ".join([s["label"], C.money0(s["dep"]), C.signed_money0(s["taxable"]),
                            C.signed_money0(s["saving"]) + subst, C.money0(s["afterTaxCash"])])
            exp = " ".join(exp.split())
            if txt != exp:
                sc_ok = False
                sc_detail.append("row%d: %r != %r" % (i, txt[:90], exp[:90]))
        log(sc_ok, "%s: 4시나리오 표 4행 JS↔Python 일치 (27.5yr/코스트세그 × passive/능동)" % tag, "; ".join(sc_detail)[:200])

        # state box
        sb = norm(page.inner_text("#stateBox"))
        sb_ok = (sd["name"] in sb and (pct_txt(sd["lodging_rate"]) + "%") in sb and (pct_txt(sd["income"]) + "%") in sb
                 and (pct_txt(sd["marginal"]) + "%") in sb and ("$%d" % sd["adr"]) in sb and (pct_txt(sd["occ"]) + "%") in sb
                 and ("$" + vals["rent"].replace("$", "")) in sb and ("$" + vals["lodging_tax"]) in sb
                 and sd["src_name"] in sb and "STR Tax & Filing Notes" in sb)
        log(sb_ok, "%s: #stateBox STR Tax & Filing Notes 5수치+2노트 (숙박세·소득세·ADRA·가동률·숙박세액·출처)" % tag, sb[:100])

        # FAQ
        faq_cnt = page.locator("details.qa").count()
        first_q = norm(page.locator("details.qa summary").first.inner_text())
        last_q = norm(page.locator("details.qa summary").last.inner_text())
        faq_ok = faq_cnt == 6 and (sd["name"] in first_q) and (sd["name"] in last_q or sd["abbr"] in last_q)
        log(faq_ok, "%s: 주별 FAQ 6문항 (첫 질문: %s · 주별 질문: %s)" % (tag, first_q[:48], last_q[:48]), str(faq_cnt))

        # CTA: #resCta + bottom 2-column CTA with kit-42 image + sale label + trust badges
        # 2026-12-22: CTA preview images are loading="lazy" — scroll the CTA block into view first.
        page.locator('section.cta-grid').scroll_into_view_if_needed()
        page.wait_for_timeout(350)
        cta = page.evaluate("""() => {
            const rc = document.querySelector('#resCta');
            const grid = document.querySelector('section.cta-grid.two-up');
            const card = grid ? grid.querySelector('.cta.cta-main') : null;
            const img = card ? card.querySelector('img.cta-prev') : null;
            const flag = card ? card.querySelector('a.sale-flag') : null;
            const tr = card ? card.querySelector('.cta-trust') : null;
            const big = document.querySelector('#taxSwingBig');
            const cols = grid ? getComputedStyle(grid).gridTemplateColumns.split(' ').length : 0;
            return {
                rcExists: !!rc,
                rcSale: rc ? (rc.querySelector('a.rc-sale')||{}).textContent : null,
                rcSaleHref: rc ? ((rc.querySelector('a.rc-sale')||{}).getAttribute('href')||'') : '',
                rcBtn: rc ? ((rc.querySelector('a.rc-btn')||{}).getAttribute('href')||'') : '',
                rcAfterBig: !!(rc && big && (big.compareDocumentPosition(rc) & Node.DOCUMENT_POSITION_FOLLOWING)),
                rcHas42: rc ? rc.textContent.includes('N\\u00b042') && rc.textContent.includes('$10.90') && rc.textContent.includes('$8.72') : false,
                imgSrc: img ? img.getAttribute('src') : null, imgComplete: img ? img.complete : false,
                imgW: img ? img.naturalWidth : 0, imgH: img ? img.naturalHeight : 0,
                flag: flag ? flag.textContent.trim() : null,
                flagHref: flag ? flag.getAttribute('href') : '',
                trust: tr ? Array.from(tr.querySelectorAll('span')).map(s => s.textContent.trim()) : null,
                cards: grid ? grid.querySelectorAll('.cta').length : 0,
                cols: cols
            };
        }""")
        exp_trust = ["Instant download", "0 formula errors verified \u00b7 818 live formulas",
                     "8-tab Excel & Google Sheets + 14-page PDF playbook", "New What-If Scenario Studio tab"]
        # 2026-12-22 marketplace rebalance: primary market rotates per page; the sale link,
        # button and sale-flag must agree on one market + UTM instead of a fixed Etsy URL.
        def _mk(u):
            return next((m for m in ("etsy.com", "gumroad.com", "whop.com", "payhip.com", "itch.io") if m in u), None)
        _sale_mk = _mk(cta["rcSaleHref"])
        cta_ok = (cta["rcExists"] and _sale_mk is not None and _sale_mk == _mk(cta["rcBtn"]) == _mk(cta["flagHref"])
                  and "utm_source=korakit_calc" in cta["rcSaleHref"] and "utm_source=korakit_calc" in cta["rcBtn"]
                  and norm(cta["rcSale"]).endswith("\u2192")
                  and norm(cta["rcSale"]).rstrip(" \u2192").strip() == norm(cta["flag"])
                  and cta["rcAfterBig"]
                  and cta["imgSrc"] == "../assets/previews/kit-42-v3.webp" and cta["imgComplete"] and cta["imgW"] == 640 and cta["imgH"] == 480
                  and cta["trust"] == exp_trust and cta["cards"] == 2 and cta["cols"] == 2)
        log(cta_ok, "%s: #resCta + 하단 2열 CTA (kit-42-v3.webp 640x480 · 세일·신뢰 배지 · grid 2열)" % tag,
            "%s | %sx%s | cards %s cols %s" % (cta["imgSrc"], cta["imgW"], cta["imgH"], cta["cards"], cta["cols"]))

        # internal links integrity
        hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
        bad = []
        for h in hrefs:
            if h.startswith("#") or h.startswith("http") or h.startswith("mailto:"):
                continue
            target = h.split("#")[0]
            if not target:
                continue
            fp = os.path.normpath(os.path.join(ROOT, "states-airbnb", target))
            if not os.path.exists(fp):
                bad.append(h)
        need = ["./index.html", "../airbnb-str-tax-depreciation-calculator.html", "../kits.html",
                "../kits.html#kit-42", "../states/index.html", "../states-mortgage/index.html"]
        missing_need = [n for n in need if n not in hrefs]
        log(len(bad) == 0 and len(missing_need) == 0,
            "%s: 내부 링크 무결성 · 허브/전국 계산기/키트/타 주허브 링크 포함" % tag, "bad %s missing %s" % (bad[:3], missing_need))

        # JS vs Python: 4 core cases
        base_inp = dict(d)
        base_inp["materialParticipation"] = True
        cases = [
            base_inp,
            {"price": d["price"] + 50000, "landPct": 30, "rent": round(d["rent"] * 1.2), "opex": round(d["opex"] * 1.1, 2),
             "rentalSharePct": 85, "marginalRatePct": min(60.0, round(sd["marginal"] + 5, 2)), "month": 7,
             "materialParticipation": True, "lodgingRate": round(sd["lodging_rate"] + 1, 2),
             "s5Pct": 15, "s7Pct": 2, "s15Pct": 10, "bonusPct": 60},
            {"price": 0, "landPct": 0, "rent": 0, "opex": 0, "rentalSharePct": 0, "marginalRatePct": 0, "month": 1,
             "materialParticipation": True, "lodgingRate": 0, "s5Pct": 0, "s7Pct": 0, "s15Pct": 0, "bonusPct": 0},
            {"price": 500000, "landPct": 20, "rent": 60000, "opex": 40000, "rentalSharePct": 100, "marginalRatePct": 30,
             "month": 1, "materialParticipation": False, "lodgingRate": 8.5,
             "s5Pct": 60, "s7Pct": 20, "s15Pct": 40, "bonusPct": 0},
        ]
        scalar_fields = ["price", "landPct", "buildingPct", "buildingBasis", "landValue", "b27", "b5", "b7", "b15",
                         "totalSharePct", "bonusAmt", "b27Dep", "firstYearRate", "rent", "opex", "rentalShare",
                         "rate", "lodgingRate", "lodgingTax", "taxSwing", "bonusEligible"]
        sub_fields = ["dep", "depRental", "opexRental", "taxable", "taxEffect", "saving", "suspended",
                      "cashBeforeTax", "afterTaxCash"]
        all_ok = True
        detail = []
        for i, c in enumerate(cases):
            js = page.evaluate("(inp) => window.KoraKitStateStr.calculateStrTax(inp)", c)
            ref = C.calculate_str_tax(c)
            badf = [f for f in scalar_fields if not close(js[f], ref[f], 0.011)]
            if bool(js["rescaled"]) != bool(ref["rescaled"]):
                badf.append("rescaled")
            for side in ("std", "cs"):
                for f in sub_fields:
                    if not close(js[side][f], ref[side][f], 0.011):
                        badf.append("%s.%s" % (side, f))
            for y in range(5):
                for f in ("std", "cs", "diff", "benefit", "cumStd", "cumCs", "cumDiff", "cumBenefit"):
                    if not close(js["years"][y][f], ref["years"][y][f], 0.011):
                        badf.append("years%d.%s" % (y, f))
            if badf:
                all_ok = False
                detail.append("case%d %s" % (i + 1, badf[:6]))
        log(all_ok, "%s: calculateStrTax() JS↔Python 4케이스 (기본·수정·0·passive+rescale) 일치" % tag, "; ".join(detail)[:200])

        # presets round trip
        page.click(".presets button[data-preset='nocs']")
        page.wait_for_timeout(150)
        nocs_sw = page.inner_text("#taxSwingBig")
        nocs_warn = page.inner_text("#warn")
        nocs_hidden = page.evaluate("document.getElementById('warn').hidden")
        page.click(".presets button[data-preset='passive']")
        page.wait_for_timeout(150)
        pas_sw = page.inner_text("#taxSwingBig")
        pas_lab = page.inner_text("#taxSwingLab")
        pas_warn = page.inner_text("#warn")
        pas_exp = C.calculate_str_tax(dict(d, materialParticipation=False))
        page.click(".presets button[data-preset='nobonus']")
        page.wait_for_timeout(150)
        nob = page.evaluate("document.getElementById('bonusPct').value")
        nob_sw = page.inner_text("#taxSwingBig")
        nob_exp = C.calculate_str_tax(dict(d, bonusPct=0, materialParticipation=True))
        page.click(".presets button[data-preset='typical']")
        page.wait_for_timeout(150)
        back = page.inner_text("#taxSwingBig")
        ok_pre = (nocs_sw == "$0" and (not nocs_hidden) and "No property reclassified" in nocs_warn
                  and pas_sw == C.signed_money0(pas_exp["taxSwing"]) and "passive owner" in pas_lab and "suspended" in pas_warn
                  and close(nob, 0) and nob_sw == C.signed_money0(nob_exp["taxSwing"])
                  and back == C.signed_money0(r["taxSwing"]) and int(page.input_value("#price")) == sd["home"])
        log(ok_pre, "%s: 프리셋 4종 왕복 (nocs $0+경고 · passive %s+유예 · nobonus %s · typical 복귀 %s)" % (tag, pas_sw, nob_sw, back),
            (nocs_warn[:60] + " | " + pas_lab[:60]))

        # input changes: rent, marginal rate, lodging rate, price
        page.fill("#rent", "120000")
        page.fill("#marginalRatePct", "32")
        page.fill("#lodgingRate", "10.5")
        page.fill("#price", "500000")
        page.wait_for_timeout(150)
        dx = dict(d, rent=120000, marginalRatePct=32, lodgingRate=10.5, price=500000, materialParticipation=True)
        rx = C.calculate_str_tax(dx)
        ok_chg = (page.inner_text("#taxSwingBig") == C.signed_money0(rx["taxSwing"])
                  and page.inner_text("#lLodging") == C.money2(rx["lodgingTax"])
                  and page.inner_text("#cmpCsDep") == C.money2(rx["cs"]["dep"])
                  and page.inner_text("#lPrice") == "$500,000")
        log(ok_chg, "%s: 입력 변경 — 렌트 $120,000 · 한계세율 32%% · 숙박세 10.5%% · 집값 $500,000" % tag,
            "%s | %s" % (page.inner_text("#taxSwingBig"), page.inner_text("#lLodging")))
        page.click(".presets button[data-preset='typical']")
        page.wait_for_timeout(150)

        sw = page.evaluate("document.documentElement.scrollWidth")
        iw = page.evaluate("window.innerWidth")
        log(sw <= iw, "%s: 데스크톱 1440 가로 넘침 없음" % tag, "%s <= %s" % (sw, iw))
        boxes = page.evaluate("""() => {
            const f = document.querySelector('#form').getBoundingClientRect();
            const r = document.querySelector('#result').getBoundingClientRect();
            return {fr: f.right, rl: r.left, fb: f.bottom, rt: r.top, fw: f.width, fh: f.height};
        }""")
        log(boxes["fw"] > 100 and boxes["fh"] > 100 and (boxes["fr"] <= boxes["rl"] + 0.5 or boxes["fb"] <= boxes["rt"] + 0.5),
            "%s: 입력 카드·결과 패널 겹침 없음" % tag, json.dumps({k: round(v) for k, v in boxes.items()}))

    if mobile:
        sw = page.evaluate("document.documentElement.scrollWidth")
        iw = page.evaluate("window.innerWidth")
        log(sw <= iw, "%s: 모바일 390 가로 넘침 없음" % tag, "%s <= %s" % (sw, iw))


def check_hub(page, base):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "states-airbnb/index.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    log(len(errors) == 0, "hub: 콘솔·pageerror 0", str(errors[:2]))
    page.locator('section.cta-grid').scroll_into_view_if_needed()
    page.wait_for_timeout(350)
    info = page.evaluate("""() => {
        const rows = Array.from(document.querySelectorAll('#hubTable tbody tr'));
        const links = Array.from(document.querySelectorAll('#hubTable a')).map(a => a.getAttribute('href'));
        const lds = Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(s => {
            try { const o = JSON.parse(s.textContent); return {t: o['@type'], n: o['@type']==='ItemList' ? (o.itemListElement||[]).length : (o['@type']==='CollectionPage' && o.hasPart ? o.hasPart.numberOfItems : (o['@type']==='FAQPage' ? (o.mainEntity||[]).length : 0))}; }
            catch(e) { return {t:'ERR', n:0}; }
        });
        const img = document.querySelector('section.cta-grid .cta-main img.cta-prev');
        return {n: rows.length, links, lds, title: document.title,
                canon: (document.querySelector('link[rel=canonical]')||{}).href||'',
                img: img ? img.getAttribute('src') : null, imgW: img ? img.naturalWidth : 0,
                hubText: document.body.innerText};
    }""")
    exp_links = set("./%s-airbnb-str-tax-calculator.html" % sd["slug"] for sd in D.STATES)
    types = sorted(x["t"] for x in info["lds"])
    faq_n = max([x["n"] for x in info["lds"] if x["t"] == "FAQPage"] or [0])
    item_n = max([x["n"] for x in info["lds"] if x["t"] == "ItemList"] or [0])
    log(info["n"] == 51 and set(info["links"]) == exp_links,
        "hub: 51개 주 행 · 51개 주 페이지 링크", "%d rows, %d links" % (info["n"], len(set(info["links"]))))
    log(info["canon"] == HUB_URL and "Airbnb STR Tax" in info["title"] and "50 States" in info["title"]
        and types == ["BreadcrumbList", "CollectionPage", "FAQPage", "ItemList"] and faq_n == 6 and item_n == 51,
        "hub: canonical·title·JSON-LD(CollectionPage+ItemList 51+FAQPage 6)", "%s faq=%d item=%d" % (types, faq_n, item_n))
    log(info["img"] == "../assets/previews/kit-42-v3.webp" and info["imgW"] == 640,
        "hub: N°42 kit-42-v3.webp 프리뷰(640px) 로드", "%s %s" % (info["img"], info["imgW"]))
    need_txt = ("District of Columbia", "15.95%", "Rhode Island", "14%", "Hawaii", "15%", "four-scenario", "N\u00b042")
    log(all(t in info["hubText"] for t in need_txt), "hub: 핵심 문구 (DC 15.95% · RI 14% · HI 15% · four-scenario · N°42)",
        str([t for t in need_txt if t not in info["hubText"]]))
    hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
    bad = []
    for h in hrefs:
        if h.startswith("#") or h.startswith("http") or h.startswith("mailto:"):
            continue
        target = h.split("#")[0]
        if target and not os.path.exists(os.path.normpath(os.path.join(ROOT, "states-airbnb", target))):
            bad.append(h)
    need = ["../airbnb-str-tax-depreciation-calculator.html", "../kits.html", "../kits.html#kit-42",
            "../states/index.html", "../states-mortgage/index.html"]
    log(len(bad) == 0 and all(n in hrefs for n in need), "hub: 내부 링크 무결성 · 전국 계산기·키트·타 허브 링크", "%s" % bad[:3])
    sw = page.evaluate("document.documentElement.scrollWidth")
    iw = page.evaluate("window.innerWidth")
    log(sw <= iw, "hub: 데스크톱 1440 가로 넘침 없음", "%s <= %s" % (sw, iw))
    page.screenshot(path=os.path.join(SHOTS, "airbnb_hub_desktop.png"), full_page=False)
    page.close()


def check_base_and_kits(page, base):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "airbnb-str-tax-depreciation-calculator.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
    hub_links = [h for h in hrefs if h == "./states-airbnb/index.html"]
    txt = page.locator("body").inner_text()
    log(len(errors) == 0 and page.inner_text("#taxSwingBig") == "+$31,556"
        and len(hub_links) >= 3 and "Browse All 50 State Airbnb STR Tax Calculators" in txt,
        "기존 계산기(13호): 기본값 +$31,556 유지 · states-airbnb/index.html 링크 %d개 · 문구 확인" % len(hub_links),
        page.inner_text("#taxSwingBig"))

    errors.clear()
    page.goto(base + "kits.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    k = page.evaluate("""() => ({
        hub: Array.from(document.querySelectorAll('#airbnb-states-hub-link a')).map(a => [a.getAttribute('href'), a.textContent.trim()]),
        oldHub: Array.from(document.querySelectorAll('#states-hub-link a')).map(a => a.getAttribute('href')),
        mortgageHub: Array.from(document.querySelectorAll('#mortgage-states-hub-link a')).map(a => a.getAttribute('href')),
        freeA: document.querySelectorAll('#free-tools a').length,
        cards: document.querySelectorAll('#grid .card').length
    })""")
    log(len(errors) == 0 and len(k["hub"]) == 1 and k["hub"][0][0] == "./states-airbnb/index.html"
        and "Browse All 50 State Airbnb STR Tax Calculators" in k["hub"][0][1]
        and k["oldHub"] == ["./states/index.html"] and k["mortgageHub"] == ["./states-mortgage/index.html"]
        and k["freeA"] == 23 and k["cards"] == 60,
        "kits.html: states-airbnb/index.html 링크 · #free-tools 23 · 카드 60 유지 · 콘솔 에러 0", json.dumps(k))


def check_existing_calculators(page, base):
    bad = []
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    for name in CALCS21:
        errs.clear()
        page.goto(base + name, wait_until="domcontentloaded")
        page.wait_for_timeout(180)
        if errs:
            bad.append(name + ": " + errs[0][:60])
    log(len(bad) == 0, "기존 무료 계산기 21종 로드 · 콘솔·pageerror 0", str(bad[:3]))


def main():
    static_checks()
    srv, port = start_server()
    base = "http://127.0.0.1:%d/" % port
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)

            rnd = random.Random(20261220)
            picked = rnd.sample(D.STATES, 10)
            keys = [D.BY_ABBR[a] for a in ("CA", "TX", "FL", "NY", "HI", "DC")]
            states = list(picked) + [k for k in keys if k not in picked]
            print("random 10 states (seed 20261220): " + ", ".join(s["abbr"] for s in picked))
            print("key states added: " + ", ".join(k["abbr"] for k in keys))

            page = ctx.new_page()
            for sd in states:
                check_state_page(page, base, sd, mobile=False)
            page.close()

            # mobile 390: one random state + Texas + DC
            mpage = mob.new_page()
            mob_states = [picked[0], D.BY_ABBR["TX"], D.BY_ABBR["DC"]]
            seen = set()
            for sd in mob_states:
                if sd["abbr"] in seen:
                    continue
                seen.add(sd["abbr"])
                check_state_page(mpage, base, sd, mobile=True)
            mpage.close()

            # hub desktop + mobile
            hpage = ctx.new_page()
            check_hub(hpage, base)
            hp2 = mob.new_page()
            hp2.goto(base + "states-airbnb/index.html", wait_until="networkidle")
            hp2.wait_for_timeout(200)
            sw = hp2.evaluate("document.documentElement.scrollWidth")
            iw = hp2.evaluate("window.innerWidth")
            log(sw <= iw, "hub: 모바일 390 가로 넘침 없음", "%s <= %s" % (sw, iw))
            hp2.screenshot(path=os.path.join(SHOTS, "airbnb_hub_mobile.png"), full_page=False)
            hp2.close()

            # base calculator + kits + existing calculators
            bpage = ctx.new_page()
            check_base_and_kits(bpage, base)
            check_existing_calculators(bpage, base)
            bpage.close()

            # screenshots for review (not committed)
            sp = ctx.new_page()
            sp.goto(base + state_path(D.BY_ABBR["CA"]), wait_until="networkidle")
            sp.wait_for_timeout(250)
            sp.screenshot(path=os.path.join(SHOTS, "airbnb_ca_desktop.png"), full_page=True)
            sp.close()
            sp = mob.new_page()
            sp.goto(base + state_path(D.BY_ABBR["TX"]), wait_until="networkidle")
            sp.wait_for_timeout(250)
            sp.screenshot(path=os.path.join(SHOTS, "airbnb_tx_mobile.png"), full_page=True)
            sp.close()

            browser.close()
    finally:
        srv.shutdown()

    fails = [r for r in results if not r[0]]
    print("\n%d checks, %d passed, %d failed" % (len(results), len(results) - len(fails), len(fails)))
    if fails:
        for ok, name, detail in fails:
            print("  FAIL: " + name + (" \u2014 " + detail if detail else ""))
        sys.exit(1)


if __name__ == "__main__":
    main()
