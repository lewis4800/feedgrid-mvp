#!/usr/bin/env python3
"""KoraKit Lab 50개 주 + DC pSEO '모기지 조기상환 + 주별 재산세/PITI' 계산기 51페이지 검증 (Playwright headless).

실행:
  python3 tools/test_states_mortgage_pseo.py

검증:
  - states-mortgage/{slug}-mortgage-extra-payment-calculator.html 51개 + index.html 허브 존재,
    제목·H1·메타 설명 51개 고유, 플레이스홀더 잔존 0, JSON-LD 3종(WebApplication + FAQPage 6 + BreadcrumbList),
    주별 박스·FAQ 51개 고유, 4구간 표(#bracket0..3) 존재, PITI 원장(#pitiLedger) 존재
  - 랜덤 10개 주(seed 20261220) + 핵심 6개(CA·TX·FL·NY·NJ·DC) — 데스크톱 1440 / 모바일 390:
      콘솔·pageerror 0, canonical·title·meta, 타입별 기본값(대출·재산세율·보험·집값),
      기본값 결과(절약 이자·기간·PITI·원장) JS↔Python 대조,
      4구간 표 4행 JS↔Python 대조, #stateBox 5수치+2노트, FAQ 6문항,
      #resCta + 하단 2열 CTA(../assets/previews/kit-55.webp 640x480 · 세일·신뢰 배지 · grid 2열),
      내부 상대링크 무결성, 가로 넘침 0, 입력↔결과 패널 겹침 없음,
      계산기 core()+pitiCalc() JS↔Python 4케이스, 프리셋 4종 왕복, 입력 변경(재산세율·보험·HOA·추가상환),
      추가상환 0 경고, 재산세율 0 경고
  - states-mortgage/index.html 허브: 51행 표·51개 주 링크, ItemList 51, FAQ 6, CTA, 모바일 넘침 0
  - mortgage-extra-payment-payoff-calculator.html: 기본값 $150,067 유지, states-mortgage/index.html 링크 3+,
    'Browse All 50 State Mortgage Calculators' 문구, 콘솔 에러 0
  - kits.html: states-mortgage/index.html 링크, #free-tools 링크 21개 유지, 카드 59개 유지, 콘솔 에러 0
  - 기존 무료 계산기 21종: 콘솔 에러 0 (스위트 깨짐 없음)
  - sitemap.xml: 루트 21 + states 52 + states-mortgage 52 + states-airbnb 52 = 180개 URL, 중복 0
  - 스크린샷 저장 (screenshots/mort_*.png) — git add 하지 않음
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
import state_mortgage_data as D          # noqa: E402
import mortgage_calc as C                # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

SITE = "https://lewis4800.github.io/feedgrid-mvp"
HUB_URL = SITE + "/states-mortgage/index.html"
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


def state_path(sd):
    return "states-mortgage/%s-mortgage-extra-payment-calculator.html" % sd["slug"]


def state_url(sd):
    return "%s/states-mortgage/%s-mortgage-extra-payment-calculator.html" % (SITE, sd["slug"])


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
        for tok in ("@@", "%(", "%%", "__LOAN__", "__HOME__", "__PTAX__", "__INS__"):
            if tok in s:
                problems.append(sd["abbr"] + " leftover token " + tok)
        mleft = re.search(r"\{(tax_annual|tax_monthly|home|ins|loan|ptax)\}", s)
        if mleft:
            problems.append(sd["abbr"] + " leftover placeholder " + mleft.group(0))
        m = re.search(r"<title>(.*?)</title>", s, re.S)
        titles.add(m.group(1).strip() if m else "")
        m = re.search(r"<h1>(.*?)</h1>", s, re.S)
        h1s.add(m.group(1).strip() if m else "")
        m = re.search(r'<meta name="description" content="(.*?)"', s, re.S)
        descs.add(m.group(1).strip() if m else "")
        for needle in ('id="stateBox"', 'id="resCta"', "../assets/previews/kit-55.webp",
                       'href="./index.html"', "../mortgage-extra-payment-payoff-calculator.html",
                       "../kits.html#kit-55-finance", "../states/index.html",
                       'id="bracketSec"', 'id="bracket0"', 'id="bracket1"', 'id="bracket2"', 'id="bracket3"',
                       'id="pitiLedger"', 'id="pitiTotal"', 'id="pitiExtra"', 'id="homeValue"', 'id="ptaxRate"',
                       'id="insAnnual"', 'id="hoaMonthly"', 'id="faq"', 'class="cta-grid two-up"',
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
    log(len(boxes) == 51, "정적: 주별 재산세/PITI 주의사항 박스 51개 전부 고유", str(len(boxes)))
    log(len(faq_sigs) == 51, "정적: 주별 FAQ 51개 전부 고유", str(len(faq_sigs)))

    hub = os.path.join(ROOT, "states-mortgage", "index.html")
    log(os.path.exists(hub), "정적: states-mortgage/index.html 허브 존재", "")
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
    sm_hub = [u for u in locs if u.endswith("/states-mortgage/index.html")]
    states_hub = [u for u in locs if u.endswith("/states/index.html")]
    sa_urls = [u for u in locs if "/states-airbnb/" in u and u.endswith("-calculator.html")]
    sa_hub = [u for u in locs if u.endswith("/states-airbnb/index.html")]
    sr_urls = [u for u in locs if "/states-renovation/" in u and u.endswith("-calculator.html")]
    sr_hub = [u for u in locs if u.endswith("/states-renovation/index.html")]
    log(len(locs) == 235 and len(set(locs)) == 235, "sitemap.xml: 총 235개 URL · 중복 0", "total %d unique %d" % (len(locs), len(set(locs))))
    log(len(root_calcs) == 23 and len(state_urls) == 51 and len(states_hub) == 1 and len(sm_urls) == 51 and len(sm_hub) == 1
        and len(sa_urls) == 51 and len(sa_hub) == 1 and len(sr_urls) == 51 and len(sr_hub) == 1,
        "sitemap.xml: 루트 23 + states 51+허브 + states-mortgage 51+허브 + states-airbnb 51+허브 + states-renovation 51+허브 = 235",
        "%d / %d / %d / %d / %d / %d / %d / %d / %d" % (len(root_calcs), len(state_urls), len(states_hub), len(sm_urls), len(sm_hub), len(sa_urls), len(sa_hub), len(sr_urls), len(sr_hub)))
    missing = [u for u in sm_urls + sm_hub if not os.path.exists(os.path.join(ROOT, u.replace(SITE + "/", "")))]
    log(len(missing) == 0, "sitemap.xml: states-mortgage 52개 URL 모두 로컬 파일 존재", str(missing[:3]))


# ------------------------------------------------------------------ page checks
def check_state_page(page, base, sd, mobile=False):
    tag = "%s%s" % (sd["abbr"], "-mobile" if mobile else "")
    d = C.state_defaults(sd)
    r = C.calculate_mortgage(d)
    p = C.piti(d)
    brackets = C.bracket_rows(sd)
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
               and "Mortgage" in cont["title"] and types == ["BreadcrumbList", "FAQPage", "WebApplication"] and faq_n == 6)
    log(ok_meta, "%s: canonical·title·meta·JSON-LD(WebApplication+FAQPage 6+Breadcrumb)" % tag,
        "%s | faq %d" % (types, faq_n))

    if not mobile:
        inp = page.evaluate("""() => ({
            loan: document.getElementById('loan').value,
            rate: document.getElementById('rate').value,
            term: document.getElementById('term').value,
            startMonth: document.getElementById('startMonth').value,
            extraMonthly: document.getElementById('extraMonthly').value,
            extraAnnual: document.getElementById('extraAnnual').value,
            lumpSum: document.getElementById('lumpSum').value,
            lumpMonth: document.getElementById('lumpMonth').value,
            homeValue: document.getElementById('homeValue').value,
            ptaxRate: document.getElementById('ptaxRate').value,
            insAnnual: document.getElementById('insAnnual').value,
            hoaMonthly: document.getElementById('hoaMonthly').value,
            bracketRows: document.querySelectorAll('#bracketTable tbody tr').length,
            bracketSecRows: document.querySelectorAll('#bracketSec tbody tr').length,
            sbItems: document.querySelectorAll('#stateBox .sb-item').length,
            sbNotes: document.querySelectorAll('#stateBox .sb-note').length,
            faqCnt: document.querySelectorAll('details.qa').length,
            ctaCards: document.querySelectorAll('section.cta-grid.two-up .cta').length
        })""")
        ok_def = (int(inp["loan"]) == d["loan"] and close(inp["rate"], 6.5, 1e-6) and close(inp["term"], 30, 1e-6)
                  and inp["startMonth"] == "2027-01" and close(inp["extraMonthly"], 200) and close(inp["extraAnnual"], 1200)
                  and close(inp["lumpSum"], 5000) and close(inp["lumpMonth"], 12)
                  and int(inp["homeValue"]) == sd["home"] and close(inp["ptaxRate"], sd["ptax"], 1e-6)
                  and int(inp["insAnnual"]) == sd["ins"] and close(inp["hoaMonthly"], 0)
                  and inp["bracketRows"] == 4 and inp["sbItems"] == 5 and inp["sbNotes"] == 2
                  and inp["faqCnt"] == 6 and inp["ctaCards"] == 2)
        log(ok_def, "%s: 타입별 기본 입력값 (대출 %d · 재산세 %.2f%% · 집값 %d · 보험 %d)" % (
            tag, d["loan"], sd["ptax"], sd["home"], sd["ins"]), json.dumps(inp)[:220])

        got = page.evaluate("""() => ({
            saveBig: document.getElementById('saveBig').textContent.trim(),
            saveLab: document.getElementById('saveLab').textContent,
            rsSave: document.getElementById('rsSave').textContent.trim(),
            rsTime: document.getElementById('rsTime').textContent.trim(),
            rsDate: document.getElementById('rsDate').textContent.trim(),
            rsPiti: document.getElementById('rsPiti').textContent.trim(),
            cmpIntBase: document.getElementById('cmpIntBase').textContent.trim(),
            cmpIntExtra: document.getElementById('cmpIntExtra').textContent.trim(),
            cmpSaved: document.getElementById('cmpSaved').textContent.trim(),
            lPay: document.getElementById('lPay').textContent.trim(),
            lIntBase: document.getElementById('lIntBase').textContent.trim(),
            lIntExtra: document.getElementById('lIntExtra').textContent.trim(),
            lMonths: document.getElementById('lMonths').textContent.trim(),
            lDate: document.getElementById('lDate').textContent.trim(),
            coBaseInt: document.getElementById('coBaseInt').textContent.trim(),
            coExtraInt: document.getElementById('coExtraInt').textContent.trim(),
            pitiHome: document.getElementById('pitiHome').textContent.trim(),
            pitiRate: document.getElementById('pitiRate').textContent.trim(),
            pitiTax: document.getElementById('pitiTax').textContent.trim(),
            pitiIns: document.getElementById('pitiIns').textContent.trim(),
            pitiHoa: document.getElementById('pitiHoa').textContent.trim(),
            pitiPI: document.getElementById('pitiPI').textContent.trim(),
            pitiTotal: document.getElementById('pitiTotal').textContent.trim(),
            pitiExtra: document.getElementById('pitiExtra').textContent.trim(),
            warnHidden: document.getElementById('warn').hidden,
            warn: document.getElementById('warn').textContent.trim(),
            rc: {
                save: document.getElementById('rcSave').textContent.trim(),
                months: document.getElementById('rcMonths').textContent.trim(),
                loan: document.getElementById('rcLoan').textContent.trim(),
                date: document.getElementById('rcDate').textContent.trim()
            },
            extraRows: document.querySelectorAll('#extraBody tr').length,
            rateRows: document.querySelectorAll('#rateBody tr').length,
            schedRows: document.querySelectorAll('#schedBody tr').length
        })""")
        exp_date = C.date_label(C.date_at(C.parse_start("2027-01"), r["extra"]["months"] - 1))
        exp_base_date = C.date_label(C.date_at(C.parse_start("2027-01"), r["base"]["months"] - 1))
        ok_res = (got["saveBig"] == C.money0(r["interestSaved"])
                  and got["rsSave"] == C.money0(r["interestSaved"])
                  and got["rsTime"] == C.span_text(r["monthsSaved"])
                  and got["rsDate"] == exp_date and got["lDate"] == exp_date
                  and got["rsPiti"] == C.money0(p["monthlyPITI"]) + "/mo"
                  and got["cmpIntBase"] == C.money2(r["base"]["totalInterest"])
                  and got["cmpIntExtra"] == C.money2(r["extra"]["totalInterest"])
                  and got["cmpSaved"] == C.signed_money2(r["interestSaved"])
                  and got["lPay"] == C.money2(r["base"]["payment"])
                  and got["lIntBase"] == C.money2(r["base"]["totalInterest"])
                  and got["lIntExtra"] == C.money2(r["extra"]["totalInterest"])
                  and got["lMonths"] == str(r["extra"]["months"])
                  and got["coBaseInt"] == C.money0(r["base"]["totalInterest"])
                  and got["coExtraInt"] == C.money0(r["extra"]["totalInterest"])
                  and got["pitiHome"] == C.money0(sd["home"])
                  and got["pitiRate"] == ("%.2f%%" % sd["ptax"])
                  and got["pitiTax"] == C.money2(p["monthlyTax"]) + " / mo"
                  and got["pitiIns"] == C.money2(p["monthlyIns"]) + " / mo"
                  and got["pitiHoa"] == "$0.00 / mo"
                  and got["pitiPI"] == C.money2(p["pi"])
                  and got["pitiTotal"] == C.money0(p["monthlyPITI"]) + " / mo"
                  and got["pitiExtra"] == C.money0(p["monthlyPITI"] + r["extraMonthly"]) + " / mo"
                  and got["warnHidden"] is True
                  and got["rc"]["save"] == C.money0(r["interestSaved"])
                  and got["rc"]["months"] == "%d months" % r["monthsSaved"]
                  and got["rc"]["loan"] == C.money0(r["loan"]) and got["rc"]["date"] == exp_date
                  and ("paid off " + C.span_text(r["monthsSaved"]) + " earlier") in got["saveLab"]
                  and (exp_date + " instead of " + exp_base_date) in got["saveLab"]
                  and got["extraRows"] >= 5 and got["rateRows"] >= 5 and got["schedRows"] == r["extra"]["months"])
        log(ok_res, "%s: 기본값 결과 — 절약 %s · %s · PITI %s (원장·원금·일정 %d행)" % (
            tag, C.money0(r["interestSaved"]), C.span_text(r["monthsSaved"]), C.money0(p["monthlyPITI"]), r["extra"]["months"]),
            "%s | %s | %s" % (got["saveBig"], got["rsPiti"], got["pitiTotal"]))

        # 4-bracket table vs Python
        br_ok = True
        br_detail = []
        for i, b in enumerate(brackets):
            txt = norm(page.inner_text("#bracket%d" % i))
            yy, mm = divmod(b["monthsSaved"], 12)
            yrs = "\u2014" if i == 0 else (("%d yr %d mo" % (yy, mm)) if (yy and mm) else ("%d yr" % yy if yy else "%d mo" % mm))
            exp = " ".join([b["label"], C.money2(b["totalExtra"]), b["payoff"], "%d mo" % b["months"],
                            "%d mo" % b["monthsSaved"], yrs, C.money0(b["interestSaved"]), C.money2(b["totalInterest"])])
            if txt != norm(exp):
                br_ok = False
                br_detail.append("row%d: %r != %r" % (i, txt[:80], exp[:80]))
        log(br_ok, "%s: 4구간 추가상환 표 4행 JS↔Python 일치 (원금·$200·$500·$200+$5k)" % tag, "; ".join(br_detail)[:200])

        # state box
        sb = norm(page.inner_text("#stateBox"))
        sb_ok = (sd["name"] in sb and ("%.2f%%" % sd["ptax"]) in sb and ("${:,}".format(sd["home"])) in sb
                 and ("${:,}".format(sd["ins"])) in sb and ("${:,.2f}".format(p["annualTax"])) in sb
                 and C.money0(p["monthlyPITI"]) in sb and sd["src_name"] in sb)
        log(sb_ok, "%s: #stateBox 주별 재산세/PITI 5수치+2노트 (율·집값·보험·세액·PITI·출처)" % tag, sb[:100])

        # FAQ
        faq_cnt = page.locator("details.qa").count()
        first_q = norm(page.locator("details.qa summary").first.inner_text())
        faq_ok = faq_cnt == 6 and (sd["name"] in first_q) and ("property tax" in first_q.lower())
        log(faq_ok, "%s: 주별 FAQ 6문항 (첫 질문: %s)" % (tag, first_q[:64]), str(faq_cnt))

        # CTA: #resCta + bottom 2-column CTA with kit-55 image + sale label + trust badges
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
            const big = document.querySelector('#saveBig');
            const cols = grid ? getComputedStyle(grid).gridTemplateColumns.split(' ').length : 0;
            return {
                rcExists: !!rc,
                rcSale: rc ? (rc.querySelector('a.rc-sale')||{}).textContent : null,
                rcSaleHref: rc ? ((rc.querySelector('a.rc-sale')||{}).getAttribute('href')||'') : '',
                rcBtn: rc ? ((rc.querySelector('a.rc-btn')||{}).getAttribute('href')||'') : '',
                rcAfterBig: !!(rc && big && (big.compareDocumentPosition(rc) & Node.DOCUMENT_POSITION_FOLLOWING)),
                rcHas55: rc ? rc.textContent.includes('N\u00b055') && rc.textContent.includes('$11.90') && rc.textContent.includes('$9.52') : false,
                imgSrc: img ? img.getAttribute('src') : null, imgComplete: img ? img.complete : false,
                imgW: img ? img.naturalWidth : 0, imgH: img ? img.naturalHeight : 0,
                flag: flag ? flag.textContent.trim() : null,
                flagHref: flag ? flag.getAttribute('href') : '',
                trust: tr ? Array.from(tr.querySelectorAll('span')).map(s => s.textContent.trim()) : null,
                cards: grid ? grid.querySelectorAll('.cta').length : 0,
                cols: cols
            };
        }""")
        exp_trust = ["Instant download", "0 formula errors verified \u00b7 5,631 live formulas",
                     "9-tab Excel & Google Sheets + 14-page PDF playbook", "New What-If Scenario Studio tab"]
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
                  and cta["imgSrc"] == "../assets/previews/kit-55.webp" and cta["imgComplete"] and cta["imgW"] == 640 and cta["imgH"] == 480
                  and cta["trust"] == exp_trust and cta["cards"] == 2 and cta["cols"] == 2)
        log(cta_ok, "%s: #resCta + 하단 2열 CTA (kit-55.webp 640x480 · 세일·신뢰 배지 · grid 2열)" % tag,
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
            fp = os.path.normpath(os.path.join(ROOT, "states-mortgage", target))
            if not os.path.exists(fp):
                bad.append(h)
        need = ["./index.html", "../mortgage-extra-payment-payoff-calculator.html", "../kits.html",
                "../kits.html#kit-55-finance", "../states/index.html", "../llc-vs-scorp-tax-savings-calculator.html"]
        missing_need = [n for n in need if n not in hrefs]
        log(len(bad) == 0 and len(missing_need) == 0,
            "%s: 내부 링크 무결성 · 허브/전국 계산기/키트/타 주허브 링크 포함" % tag, "bad %s missing %s" % (bad[:3], missing_need))

        # JS vs Python: 4 core cases (calculateMortgage + pitiCalc)
        base_inp = {k: v for k, v in d.items() if k != "startMonth"}
        cases = [
            base_inp,
            {"loan": d["loan"] + 50000, "rate": 7.1, "term": 20, "extraMonthly": 350, "lumpSum": 8000,
             "lumpMonth": 6, "extraAnnual": 600, "homeValue": d["homeValue"] + 30000,
             "ptaxRate": round(min(5.0, sd["ptax"] + 0.4), 2), "insAnnual": d["insAnnual"] + 400, "hoaMonthly": 85},
            {"loan": 0, "rate": 6.5, "term": 30, "extraMonthly": 0, "lumpSum": 0, "lumpMonth": 1, "extraAnnual": 0,
             "homeValue": 0, "ptaxRate": 0, "insAnnual": 0, "hoaMonthly": 0},
            {"loan": d["loan"], "rate": 0, "term": 15, "extraMonthly": 0, "lumpSum": 0, "lumpMonth": 1, "extraAnnual": 0,
             "homeValue": d["homeValue"], "ptaxRate": sd["ptax"], "insAnnual": d["insAnnual"], "hoaMonthly": 120},
        ]
        fields = ["loan", "rate", "term", "extraMonthly", "lumpSum", "lumpMonth", "extraAnnual",
                  "interestSaved", "monthsSaved", "pctOfBase"]
        snake = {"basePayment": ("base", "payment"), "baseInt": ("base", "totalInterest"),
                 "basePaid": ("base", "totalPaid"), "baseMonths": ("base", "months"),
                 "extraInt": ("extra", "totalInterest"), "extraPaid": ("extra", "totalPaid"),
                 "extraExtra": ("extra", "totalExtra"), "extraMonths": ("extra", "months"),
                 "lumpIgnored": ("extra", "lumpIgnored")}
        piti_fields = ["annualTax", "monthlyTax", "monthlyIns", "hoa", "monthlyPITI", "annualPITI"]
        all_ok = True
        detail = []
        for i, c in enumerate(cases):
            js = page.evaluate("(inp) => window.KoraKitStateMortgage.calculateMortgage(inp)", c)
            ref = C.calculate_mortgage(c)
            badf = [f for f in fields if not close(js[f], ref[f], 0.011)]
            for k, (a, b) in snake.items():
                jv = js[a][b]
                rv = ref[a][b]
                if isinstance(rv, bool):
                    if bool(jv) != rv:
                        badf.append(k)
                elif not close(jv, rv, 0.011):
                    badf.append(k)
            jp = page.evaluate("(o) => window.KoraKitStateMortgage.pitiCalc(o.inp, o.pay)", {"inp": c, "pay": ref["base"]["payment"] if ref["base"]["valid"] else 0})
            rp = C.piti(c)
            badp = [f for f in piti_fields if not close(jp[f], rp[f], 0.011)]
            if badf or badp:
                all_ok = False
                detail.append("case%d %s %s" % (i + 1, badf, badp))
        log(all_ok, "%s: core()+pitiCalc() JS↔Python 4케이스 (기본·수정·0·무이자+HOA) 일치" % tag, "; ".join(detail)[:160])

        # preset round trip
        page.click(".presets button[data-preset='fivehundred']")
        page.wait_for_timeout(150)
        d5 = dict(d, extraMonthly=500, extraAnnual=0, lumpSum=0)
        r5 = C.calculate_mortgage(d5)
        s5 = page.inner_text("#saveBig")
        p5 = C.piti(d5)
        ok5 = (s5 == C.money0(r5["interestSaved"]) and close(page.input_value("#extraMonthly"), 500)
               and close(page.input_value("#lumpSum"), 0) and close(page.input_value("#extraAnnual"), 0)
               and page.inner_text("#pitiTotal") == C.money0(p5["monthlyPITI"]) + " / mo")
        page.click(".presets button[data-preset='fifteen']")
        page.wait_for_timeout(150)
        d15 = dict(d, term=15, extraMonthly=0, extraAnnual=0, lumpSum=0)
        r15 = C.calculate_mortgage(d15)
        s15 = page.inner_text("#saveBig")
        ok15 = (s15 == C.money0(r15["interestSaved"]) and close(page.input_value("#term"), 15))
        page.click(".presets button[data-preset='none']")
        page.wait_for_timeout(150)
        s0 = page.inner_text("#saveBig")
        warn_none = page.inner_text("#warn")
        none_hidden = page.evaluate("document.getElementById('warn').hidden")
        page.click(".presets button[data-preset='typical']")
        page.wait_for_timeout(150)
        back = page.inner_text("#saveBig")
        log(ok5 and ok15 and s0 == "$0" and (not none_hidden) and "No extra payment entered" in warn_none
            and back == C.money0(r["interestSaved"]) and int(page.input_value("#loan")) == d["loan"],
            "%s: 프리셋 4종 왕복 ($500 %s · 15yr %s · none $0+경고 · typical 복귀 %s)" % (tag, s5, s15, back),
            warn_none[:70])

        # input changes: extra monthly, property tax rate, insurance, HOA, home value
        page.fill("#extraMonthly", "500")
        page.fill("#extraAnnual", "0")
        page.fill("#lumpSum", "0")
        page.wait_for_timeout(150)
        s_em500 = page.inner_text("#saveBig")
        page.fill("#ptaxRate", "2.5")
        page.fill("#insAnnual", "3000")
        page.fill("#hoaMonthly", "150")
        page.fill("#homeValue", "400000")
        page.wait_for_timeout(150)
        dx = dict(d, extraMonthly=500, extraAnnual=0, lumpSum=0, ptaxRate=2.5, insAnnual=3000, hoaMonthly=150, homeValue=400000)
        rx = C.calculate_mortgage(dx)
        px = C.piti(dx)
        ok_chg = (s_em500 == C.money0(C.calculate_mortgage(dict(d, extraMonthly=500, extraAnnual=0, lumpSum=0))["interestSaved"])
                  and page.inner_text("#saveBig") == C.money0(rx["interestSaved"])
                  and page.inner_text("#pitiTax") == C.money2(px["monthlyTax"]) + " / mo"
                  and page.inner_text("#pitiIns") == C.money2(px["monthlyIns"]) + " / mo"
                  and page.inner_text("#pitiHoa") == "$150.00 / mo"
                  and page.inner_text("#pitiTotal") == C.money0(px["monthlyPITI"]) + " / mo"
                  and page.inner_text("#pitiExtra") == C.money0(px["monthlyPITI"] + 500) + " / mo"
                  and page.inner_text("#pitiHome") == "$400,000")
        log(ok_chg, "%s: 입력 변경 — 추가상환 $500 · 재산세율 2.5%% · 보험 $3,000 · HOA $150 · 집값 $400,000" % tag,
            "%s | %s | %s" % (s_em500, page.inner_text("#pitiTotal"), page.inner_text("#pitiExtra")))

        page.fill("#ptaxRate", "0")
        page.wait_for_timeout(150)
        warn_tax = page.inner_text("#warn")
        log("Property tax rate is 0%" in warn_tax, "%s: 재산세율 0 입력 → 경고 표시" % tag, warn_tax[:80])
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
    page.goto(base + "states-mortgage/index.html", wait_until="networkidle")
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
    exp_links = set("./%s-mortgage-extra-payment-calculator.html" % sd["slug"] for sd in D.STATES)
    types = sorted(x["t"] for x in info["lds"])
    faq_n = max([x["n"] for x in info["lds"] if x["t"] == "FAQPage"] or [0])
    item_n = max([x["n"] for x in info["lds"] if x["t"] == "ItemList"] or [0])
    log(info["n"] == 51 and set(info["links"]) == exp_links,
        "hub: 51개 주 행 · 51개 주 페이지 링크", "%d rows, %d links" % (info["n"], len(set(info["links"]))))
    log(info["canon"] == HUB_URL and "Mortgage Payoff" in info["title"] and "50 States" in info["title"]
        and types == ["BreadcrumbList", "CollectionPage", "FAQPage", "ItemList"] and faq_n == 6 and item_n == 51,
        "hub: canonical·title·JSON-LD(CollectionPage+ItemList 51+FAQPage 6)", "%s faq=%d item=%d" % (types, faq_n, item_n))
    log(info["img"] == "../assets/previews/kit-55.webp" and info["imgW"] == 640,
        "hub: N°55 kit-55.webp 프리뷰(640px) 로드", "%s %s" % (info["img"], info["imgW"]))
    need_txt = ("New Jersey", "1.88%", "Illinois", "Hawaii", "0.29%", "four-bracket", "N\u00b055")
    log(all(t in info["hubText"] for t in need_txt), "hub: 핵심 문구 (NJ/IL 1.88% · HI 0.29% · four-bracket · N°55)",
        str([t for t in need_txt if t not in info["hubText"]]))
    hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
    bad = []
    for h in hrefs:
        if h.startswith("#") or h.startswith("http") or h.startswith("mailto:"):
            continue
        target = h.split("#")[0]
        if target and not os.path.exists(os.path.normpath(os.path.join(ROOT, "states-mortgage", target))):
            bad.append(h)
    need = ["../mortgage-extra-payment-payoff-calculator.html", "../kits.html", "../kits.html#kit-55-finance",
            "../states/index.html", "../llc-vs-scorp-tax-savings-calculator.html"]
    log(len(bad) == 0 and all(n in hrefs for n in need), "hub: 내부 링크 무결성 · 전국 계산기·키트·타 허브 링크", "%s" % bad[:3])
    sw = page.evaluate("document.documentElement.scrollWidth")
    iw = page.evaluate("window.innerWidth")
    log(sw <= iw, "hub: 데스크톱 1440 가로 넘침 없음", "%s <= %s" % (sw, iw))
    page.screenshot(path=os.path.join(SHOTS, "mort_hub_desktop.png"), full_page=False)
    page.close()


def check_base_and_kits(page, base):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "mortgage-extra-payment-payoff-calculator.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
    hub_links = [h for h in hrefs if h == "./states-mortgage/index.html"]
    txt = page.locator("body").inner_text()
    log(len(errors) == 0 and page.inner_text("#saveBig") == "$150,067"
        and len(hub_links) >= 3 and "Browse All 50 State Mortgage Calculators" in txt,
        "기존 계산기(16호): 기본값 $150,067 유지 · states-mortgage/index.html 링크 %d개 · 문구 확인" % len(hub_links),
        page.inner_text("#saveBig"))

    errors.clear()
    page.goto(base + "kits.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    k = page.evaluate("""() => ({
        hub: Array.from(document.querySelectorAll('#mortgage-states-hub-link a')).map(a => [a.getAttribute('href'), a.textContent.trim()]),
        oldHub: Array.from(document.querySelectorAll('#states-hub-link a')).map(a => a.getAttribute('href')),
        freeA: document.querySelectorAll('#free-tools a').length,
        cards: document.querySelectorAll('#grid .card').length
    })""")
    log(len(errors) == 0 and len(k["hub"]) == 1 and k["hub"][0][0] == "./states-mortgage/index.html"
        and "Browse All 50 State Mortgage Calculators" in k["hub"][0][1]
        and k["oldHub"] == ["./states/index.html"]
        and k["freeA"] == 23 and k["cards"] == 60,
        "kits.html: states-mortgage/index.html 링크 · #free-tools 23 · 카드 60 유지 · 콘솔 에러 0", json.dumps(k))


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
            keys = [D.BY_ABBR[a] for a in ("CA", "TX", "FL", "NY", "NJ", "DC")]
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
            hp2.goto(base + "states-mortgage/index.html", wait_until="networkidle")
            hp2.wait_for_timeout(200)
            sw = hp2.evaluate("document.documentElement.scrollWidth")
            iw = hp2.evaluate("window.innerWidth")
            log(sw <= iw, "hub: 모바일 390 가로 넘침 없음", "%s <= %s" % (sw, iw))
            hp2.screenshot(path=os.path.join(SHOTS, "mort_hub_mobile.png"), full_page=False)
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
            sp.screenshot(path=os.path.join(SHOTS, "mort_ca_desktop.png"), full_page=True)
            sp.close()
            sp = mob.new_page()
            sp.goto(base + state_path(D.BY_ABBR["TX"]), wait_until="networkidle")
            sp.wait_for_timeout(250)
            sp.screenshot(path=os.path.join(SHOTS, "mort_tx_mobile.png"), full_page=True)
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
