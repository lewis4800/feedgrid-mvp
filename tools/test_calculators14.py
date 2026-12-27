#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 24·25호 (N°64 스포츠베팅·예측시장 세금, N°65 입양 세액공제) 검증 — Playwright headless.

실행:  LD_LIBRARY_PATH=/workspace/work/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu \
       python3 tools/test_calculators14.py
검증:
  - sports-betting-tax-calculator.html (24호, N°64) 콘솔 에러 0, JS↔Python 12케이스 대조 (90% cap·pre-2026·itemize·§1256·W-2G)
  - adoption-tax-credit-calculator.html (25호, N°65) 콘솔 에러 0, JS↔Python 12케이스 대조 (line 4–18b·특수아동·phase-out·carryforward)
  - 워크북(N°64·N°65) 재계산 검증값과 기본값·프리셋 100% 일치
  - 세일 문구 0 · 정가 CTA만 ($12.90 / $14.90, Payhip · Etsy · Gumroad 정가 링크, /FIRST10 없음)
  - UTM 5종 파라미터 100% · 메타(JSON-LD WebApplication + FAQPage 7, canonical, OG 7 + Twitter 5)
  - 푸터 교차링크 27개 (kits + 25 tools + privacy) · sitemap 237 URL · kits.html 25 카드 · index.html · llms.txt
  - 390px + 1440px: 오버플로 0 · 콘솔 에러 0
"""
import os, sys, json, math, re, threading, functools, http.server, socketserver
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

P1 = "sports-betting-tax-calculator.html"
P2 = "adoption-tax-credit-calculator.html"
SALE_RE = re.compile(r"data-sale-days|sale-only|rc-sale|rc-bundle|rc-clock|FIRST10|Launch Sale|70% off|70% OFF")


def rh(x):
    return math.floor(x + 0.5 + 1e-9)


def r2(v):
    return rh(v * 100 + 1e-9) / 100.0


def r3(v):
    return rh(v * 1000 + 1e-9) / 1000.0


def money0(v):
    return ("\u2212$" if v < 0 else "$") + f"{int(math.floor(abs(v) + 0.5)):,}"


def money2(v):
    return ("\u2212$" if v < 0 else "$") + f"{r2(abs(v)):,.2f}"


# ------------------------------------------------------------------ 24호 reference: 90% cap + §1256
def sports_ref(i):
    w = max(0.0, float(i.get("winnings", 0)))
    l = max(0.0, float(i.get("losses", 0)))
    m = min(100.0, max(0.0, float(i.get("marginal", 22)))) / 100.0
    lt = min(100.0, max(0.0, float(i.get("ltRate", 15)))) / 100.0
    wh = max(0.0, float(i.get("withholding", 0)))
    net = w - l
    cap90 = r2(l * 0.9)
    ded = r2(min(cap90, w))
    disallowed = r2(l - ded)
    taxable = r2(w - ded)
    tax = r2(taxable * m)
    pre_ded = r2(min(l, w))
    pre_taxable = r2(w - pre_ded)
    pre_tax = r2(pre_taxable * m)
    extra_tax = r2(tax - pre_tax)
    std_tax = r2(w * m)
    other = r2(max(0.0, float(i.get("stateTax", 0))) + max(0.0, float(i.get("mortgage", 0)))
               + max(0.0, float(i.get("charity", 0))))
    std_ded = max(0.0, float(i.get("stdDed", 0)))
    total_item = r2(other + ded)
    better = max(total_item, std_ded)
    extra_ded = r2(better - std_ded)
    itemize_saving = r2(std_tax - tax)
    balance = r2(tax - wh)
    kg = max(0.0, float(i.get("kg", 0)))
    kl = max(0.0, float(i.get("kl", 0)))
    kmtm = float(i.get("kmtm", 0))
    k_real = r2(kg - kl)
    k_total = r2(k_real + kmtm)
    k_long = r2(k_total * 0.6)
    k_short = r2(k_total - k_long)
    k_long_tax = r2(k_long * lt)
    k_short_tax = r2(k_short * m)
    k_tax = r2(k_long_tax + k_short_tax)
    k_gamb_ded = r2(min(r2(kl * 0.9), kg))
    k_gamb_taxable = r2(max(0.0, kg - k_gamb_ded))
    k_gamb_tax = r2(k_gamb_taxable * m)
    k_saving = r2(k_gamb_tax - k_tax)
    int_tax = r2(max(0.0, float(i.get("intIncome", 0))) * m)
    total_balance = r2(tax + k_tax - wh)
    return dict(net=net, cap90=cap90, deductible=ded, disallowed=disallowed, taxable=taxable, tax=tax,
                preDeductible=pre_ded, preTaxable=pre_taxable, preTax=pre_tax, extraTax=extra_tax,
                stdTaxable=w, stdTax=std_tax, otherItemized=other, totalItemized=total_item,
                extraDeduction=extra_ded, itemizeSaving=itemize_saving, balance=balance,
                kRealized=k_real, kTotal=k_total, kLong=k_long, kShort=k_short, kLongTax=k_long_tax,
                kShortTax=k_short_tax, kTax=k_tax, kGamblingTaxable=k_gamb_taxable, kGamblingTax=k_gamb_tax,
                kSaving=k_saving, intTax=int_tax, totalBalance=total_balance)


SPORTS_CASES = [
    dict(winnings=24900, losses=26300, marginal=22, withholding=1440, kg=2340, kl=1760, kmtm=186, ltRate=15, intIncome=318, stateTax=3120, mortgage=9800, charity=1500, stdDed=16100),
    dict(winnings=50000, losses=50000, marginal=22, withholding=0, kg=0, kl=0, kmtm=0, ltRate=15, intIncome=0, stateTax=3120, mortgage=9800, charity=1500, stdDed=16100),
    dict(winnings=40000, losses=10000, marginal=24, withholding=0, kg=0, kl=0, kmtm=0, ltRate=15, intIncome=0, stateTax=3120, mortgage=9800, charity=1500, stdDed=16100),
    dict(winnings=12000, losses=30000, marginal=22, withholding=0, kg=0, kl=0, kmtm=0, ltRate=15, intIncome=0, stateTax=3120, mortgage=9800, charity=1500, stdDed=16100),
    dict(winnings=18000, losses=16000, marginal=24, withholding=0, kg=5200, kl=3100, kmtm=640, ltRate=15, intIncome=420, stateTax=3120, mortgage=9800, charity=1500, stdDed=16100),
    dict(winnings=0, losses=0, marginal=22, withholding=0, kg=0, kl=0, kmtm=0, ltRate=15, intIncome=0, stateTax=0, mortgage=0, charity=0, stdDed=16100),
    dict(winnings=7500, losses=0, marginal=12, withholding=0, kg=0, kl=0, kmtm=0, ltRate=15, intIncome=0, stateTax=500, mortgage=0, charity=200, stdDed=16100),
    dict(winnings=100000.5, losses=89999.25, marginal=32, withholding=24000, kg=12000, kl=9000, kmtm=-450, ltRate=20, intIncome=1500, stateTax=12000, mortgage=14000, charity=3000, stdDed=32200),
    dict(winnings=3000, losses=10000, marginal=22, withholding=0, kg=0, kl=0, kmtm=0, ltRate=15, intIncome=0, stateTax=0, mortgage=0, charity=0, stdDed=16100),
    dict(winnings=9000, losses=20000, marginal=22, withholding=0, kg=1000, kl=4000, kmtm=-200, ltRate=15, intIncome=50, stateTax=1000, mortgage=0, charity=0, stdDed=16100),
    dict(winnings=8888.88, losses=7777.77, marginal=22, withholding=333.33, kg=1234.56, kl=789.01, kmtm=45.67, ltRate=15, intIncome=12.34, stateTax=100.5, mortgage=250.25, charity=75.75, stdDed=16100),
    dict(winnings=24900, losses=99999, marginal=35, withholding=5000, kg=500, kl=2500, kmtm=100, ltRate=20, intIncome=0, stateTax=3120, mortgage=9800, charity=1500, stdDed=16100),
]

# ------------------------------------------------------------------ 25호 reference: Form 8839 Part II
def adoption_ref(i):
    n = min(3, max(1, int(i.get("children", 1))))
    magi = max(0.0, float(i.get("magi", 0)))
    liab = max(0.0, float(i.get("liability", 0)))
    prior = max(0.0, float(i.get("priorCarry", 0)))
    excess = r2(max(0.0, magi - 265080))
    factor = min(1.0, r3(excess / 40000.0))
    cd = i.get("childrenData", [])
    rows, tot = [], dict(qae=0.0, emp=0.0, line5=0.0, line6=0.0, line10=0.0, line11a=0.0, line11b=0.0, overCap=0.0)
    for k in range(n):
        c = cd[k] if k < len(cd) else {}
        qae = max(0.0, float(c.get("qae", 0)))
        emp = max(0.0, float(c.get("emp", 0)))
        sn = bool(c.get("special", False))
        line5 = r2(max(0.0, qae - emp))
        line6 = 17670.0 if sn else min(17670.0, line5)
        line10 = r2(line6 * factor)
        line11a = r2(line6 - line10)
        line11b = r2(min(line11a, 5120.0))
        over = r2(max(0.0, line5 - 17670.0))
        rows.append(dict(line5=line5, line6=line6, line10=line10, line11a=line11a, line11b=line11b, overCap=over))
        tot["qae"] += qae; tot["emp"] += emp; tot["line5"] += line5; tot["line6"] += line6
        tot["line10"] += line10; tot["line11a"] += line11a; tot["line11b"] += line11b; tot["overCap"] += over
    for k in tot:
        tot[k] = r2(tot[k])
    credit = tot["line11a"]
    refundable = tot["line11b"]
    nonref = r2(credit - refundable)
    line16 = r2(nonref + prior)
    used = r2(min(line16, liab))
    carry = r2(line16 - used)
    return dict(excess=excess, factor=factor, rows=rows, tot=tot, credit=credit, refundable=refundable,
                nonrefAvailable=nonref, line16=line16, usedThisYear=used, carryForward=carry,
                rate=(credit / tot["line5"] if tot["line5"] > 0 else 0),
                lostPer1000=r2(n * 17670.0 / 40000.0 * 1000), room=r2(max(0.0, 305080 - magi)))


ADOPTION_CASES = [
    dict(children=3, magi=283000, liability=9400, priorCarry=0,
         childrenData=[dict(qae=28400, emp=6000, special=False), dict(qae=31900, emp=0, special=False), dict(qae=1850, emp=0, special=True)]),
    dict(children=3, magi=240000, liability=9400, priorCarry=0,
         childrenData=[dict(qae=28400, emp=6000, special=False), dict(qae=31900, emp=0, special=False), dict(qae=1850, emp=0, special=True)]),
    dict(children=1, magi=265080, liability=9400, priorCarry=0,
         childrenData=[dict(qae=28400, emp=6000, special=False)]),
    dict(children=1, magi=300000, liability=9400, priorCarry=0,
         childrenData=[dict(qae=1850, emp=0, special=True)]),
    dict(children=3, magi=305080, liability=9400, priorCarry=0,
         childrenData=[dict(qae=28400, emp=6000, special=False), dict(qae=31900, emp=0, special=False), dict(qae=1850, emp=0, special=True)]),
    dict(children=1, magi=283000, liability=0, priorCarry=0,
         childrenData=[dict(qae=20000, emp=0, special=False)]),
    dict(children=2, magi=275000, liability=12000, priorCarry=500,
         childrenData=[dict(qae=17670, emp=0, special=False), dict(qae=25000, emp=3000, special=False)]),
    dict(children=1, magi=265080, liability=5000, priorCarry=800,
         childrenData=[dict(qae=0, emp=0, special=True)]),
    dict(children=3, magi=400000, liability=9400, priorCarry=0,
         childrenData=[dict(qae=10000, emp=0, special=False), dict(qae=10000, emp=0, special=False), dict(qae=0, emp=0, special=False)]),
    dict(children=2, magi=283000.5, liability=99999, priorCarry=1234.56,
         childrenData=[dict(qae=12345.67, emp=2345.67, special=False), dict(qae=5, emp=0, special=True)]),
    dict(children=1, magi=265079, liability=9400, priorCarry=0,
         childrenData=[dict(qae=5120, emp=0, special=False)]),
    dict(children=3, magi=295000, liability=2500, priorCarry=0,
         childrenData=[dict(qae=17000, emp=0, special=False), dict(qae=17000, emp=500, special=False), dict(qae=100, emp=0, special=True)]),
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
    log(120 <= len(desc) <= 160 and canon.endswith(label) and all(og) and all(tw),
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
    log(len(info) >= 16 and not bad and all(c[0] == "korakit_calc" and c[1] == campaign and c[2] == label[:-5] for c in campaigns),
        f"{label}: 외부 마켓 CTA {len(info)}개 전부 UTM 5종 · campaign={campaign}", str(sorted(campaigns)))
    foot = page.evaluate("Array.from(document.querySelectorAll('footer a[href$=\".html\"]')).map(a => a.getAttribute('href'))")
    need = {"./w2-tips-overtime-deduction-calculator.html", "./education-freedom-tax-credit-calculator.html",
            "./sports-betting-tax-calculator.html", "./adoption-tax-credit-calculator.html", "./privacy.html"}
    log(need.issubset(set(foot)) and len(foot) == 26, f"{label}: 푸터 계산기 교차링크 {len(foot)}개 (kits + tools + privacy · 레거시 24 + 신규 2)", str(len(foot)))


def no_overlap(page, label):
    b = page.evaluate("""() => { const f=document.querySelector('#form').getBoundingClientRect(), r=document.querySelector('#result').getBoundingClientRect();
        return {fw:f.width, fh:f.height, fl:f.left, fr:f.right, ft:f.top, fb:f.bottom, rl:r.left, rr:r.right, rt:r.top, rb:r.bottom}; }""")
    horiz = b["fr"] <= b["rl"] + 0.5 or b["rr"] <= b["fl"] + 0.5
    vert = b["fb"] <= b["rt"] + 0.5 or b["rb"] <= b["ft"] + 0.5
    log(b["fw"] > 100 and b["fh"] > 100 and (horiz or vert), f"{label}: 입력 카드·결과 패널 겹침 없음",
        json.dumps({k: round(v) for k, v in b.items()}))


def main():
    # ------------------------------------------------ static checks
    for f in (P1, P2):
        s = open(os.path.join(ROOT, f), encoding="utf-8").read()
        log(len(SALE_RE.findall(s)) == 0, f"{f}: 세일 문구·세일 칩 0 (정가 기준 CTA)", str(SALE_RE.findall(s)[:3]))
        log("/FIRST10" not in s and "was $" not in s, f"{f}: Gumroad 정가 링크 (/FIRST10 없음)")
    s1 = open(os.path.join(ROOT, P1), encoding="utf-8").read()
    s2 = open(os.path.join(ROOT, P2), encoding="utf-8").read()
    log("payhip.com/b/ziJZt" in s1 and "etsy.com/listing/4645496143" in s1
        and "poloist28.gumroad.com/l/sports-betting-prediction-market-tax-tracker-2026-90-loss-cap" in s1
        and "$12.90" in s1 and "N&deg;64" in s1, "N°64 스포츠베팅: 정가 $12.90 · Payhip ziJZt · Etsy 4645496143 · Gumroad 정가")
    log("payhip.com/b/rTmjQ" in s2 and "etsy.com/listing/4645490328" in s2
        and "poloist28.gumroad.com/l/adoption-tax-credit-command-center-2026-form-8839" in s2
        and "$14.90" in s2 and "N&deg;65" in s2, "N°65 입양세액공제: 정가 $14.90 · Payhip rTmjQ · Etsy 4645490328 · Gumroad 정가")

    sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    log(len(locs) == 237 and any(P1 in u for u in locs) and any(P2 in u for u in locs),
        "sitemap.xml: 237 URL · 새 계산기 2종 포함", str(len(locs)))
    core = open(os.path.join(ROOT, "sitemap-core.xml"), encoding="utf-8").read()
    log(P1 in core and P2 in core, "sitemap-core.xml: 새 계산기 2종 포함")

    k = open(os.path.join(ROOT, "kits.html"), encoding="utf-8").read()
    ft = k[k.index('id="free-tools"'):]
    ft = ft[:ft.index("</section>")]
    ncards = ft.count('class="sample-card"')
    log(ncards == 25 and "Twenty-five working calculators" in k
        and P1 in k and P2 in k and "./sports-betting-tax-calculator.html\">Sports Betting Tax Calculator" in k
        and "./adoption-tax-credit-calculator.html\">Adoption Tax Credit Calculator" in k,
        "kits.html: #free-tools sample-card 25장 · Twenty-five · 새 계산기 카드·킷 링크 2종", str(ncards))

    ix = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    log(P1 in ix and P2 in ix and "All 25 free calculators" in ix and '"numberOfItems": 25' in ix
        and ix.count('"position": 25') == 1, "index.html: 계산기 카드·푸터 링크 2종 · All 25 · ItemList 25개")

    llms = open(os.path.join(ROOT, "llms.txt"), encoding="utf-8").read()
    log("Free calculators (25" in llms and P1 in llms and P2 in llms, "llms.txt: 25개 목록 + 새 계산기 2종 URL")

    legacy = [f for f in sorted(os.listdir(ROOT)) if f.endswith("-calculator.html") and f not in (P1, P2)]
    bad = [f for f in legacy if "./sports-betting-tax-calculator.html" not in open(os.path.join(ROOT, f), encoding="utf-8").read()
           or "./adoption-tax-credit-calculator.html" not in open(os.path.join(ROOT, f), encoding="utf-8").read()
           or "25 free tools" not in open(os.path.join(ROOT, f), encoding="utf-8").read()]
    log(len(legacy) == 23 and not bad, "레거시 23계산기: 푸터에 새 2종 링크 + '25 free tools' 표기", str(bad[:3]))

    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        txt = lambda sel: page.inner_text(sel).strip()

        # ============================================== PAGE 1 — sports betting / §1256
        page.goto(base + P1, wait_until="networkidle")
        page.wait_for_timeout(400)
        log(len(errors) == 0, f"{P1}: 콘솔 에러 0", str(errors[:2]))
        check_meta(page, P1, 7)
        check_utm_and_links(page, P1, "calc_sports_betting_tax")
        no_overlap(page, P1)

        log(txt("#totalBig") == "$1,230" and "you lost $1,400" in txt("#totalLab"),
            "24호 기본값(워크북): taxable $1,230 · $1,400 손실 해", txt("#totalLab"))
        log(txt("#dedAmt") == "$23,670" and txt("#dedSub").startswith("lesser of the $23,670 cap (90% of $26,300)")
            and txt("#taxAmt") == "$270.60" and txt("#balAmt") == "\u2212$1,169.40",
            "24호 기본값: deductible $23,670 · tax $270.60 · W-2G 후 −$1,169.40")
        log(txt("#bCap") == "$23,670.00" and txt("#bDed") == "$23,670.00" and txt("#bDisallowed") == "$2,630.00"
            and txt("#bTaxable") == "$1,230.00" and txt("#bTax") == "$270.60" and txt("#bBalance") == "\u2212$1,169.40",
            "24호 원장: cap $23,670 · disallowed $2,630 · taxable $1,230 · tax $270.60 · balance −$1,169.40")
        log(txt("#bPreDed") == "$24,900.00" and txt("#bPreTax") == "$0.00" and txt("#bExtraTax") == "$270.60"
            and txt("#bStdTax") == "$5,478.00" and txt("#bOtherItem") == "$14,420.00" and txt("#bItemized") == "$38,090.00"
            and txt("#bExtraDed") == "$21,990.00" and txt("#bItemizeSaving") == "$5,207.40",
            "24호 비교표: pre-2026 $0 · extra $270.60 · standard $5,478 · itemize $38,090 vs $16,100 · 절세 $5,207.40")
        log(txt("#capCostAmt") == "$270.60" and txt("#itemizeAmt") == "$5,207.40" and "ITEMIZE" in txt("#itemizeSub"),
            "24호 callout: cap cost $270.60 · itemize 절세 $5,207.40")
        log(txt("#kTotAmt") == "$766" and txt("#kTaxAmt") == "$136.35" and txt("#kSaveAmt") == "$29.97"
            and txt("#kRealized") == "$580.00" and txt("#kTotal") == "$766.00" and txt("#kLong") == "$459.60"
            and txt("#kShort") == "$306.40" and txt("#kTax") == "$136.35" and txt("#kLongSub") == "$459.60 \u00d7 15.0% = $68.94"
            and txt("#kShortSub") == "$306.40 \u00d7 22.0% = $67.41",
            "24호 Kalshi §1256: realized $580 + MTM $186 = $766 · 60/40 → $136.35 · saving $29.97")
        log(txt("#kGambTaxable") == "$756.00" and txt("#kGambTax") == "$166.32" and txt("#kSaving") == "$29.97"
            and txt("#kInt") == "$318.00" and txt("#kIntSub") == "$318.00 \u00d7 22.0% = $69.96" and txt("#kBalance") == "\u2212$1,033.05",
            "24호 Kalshi 비교: gambling이면 $756→$166.32 · 1099-INT $69.96 · 총 잔액 −$1,033.05")
        log("You ended the year $1,400 down" in txt("#warn") and "red" in page.get_attribute("#warn", "class"),
            "24호 경고: $1,400 손실 해인데 $1,230 과세 (빨간 경고)", txt("#warn")[:90])

        # presets
        page.click('.presets button[data-preset="breakeven"]')
        page.wait_for_timeout(120)
        log(txt("#totalBig") == "$5,000" and txt("#bCap") == "$45,000.00" and txt("#bTax") == "$1,100.00"
            and txt("#bExtraTax") == "$1,100.00" and txt("#bItemizeSaving") == "$9,900.00" and "broke even" in txt("#warn"),
            "24호 프리셋 break-even $50k: $45,000 상한 → taxable $5,000 · tax $1,100", txt("#warn")[:80])
        page.click('.presets button[data-preset="winning"]')
        page.wait_for_timeout(120)
        log(txt("#totalBig") == "$31,000" and txt("#dedAmt") == "$9,000" and txt("#taxAmt") == "$7,440.00"
            and txt("#bItemized") == "$23,420.00" and page.is_hidden("#warn"),
            "24호 프리셋 winning: winnings $40,000 − 90%×$10,000 → $31,000 · tax $7,440 · 경고 없음")
        page.click('.presets button[data-preset="lossyear"]')
        page.wait_for_timeout(120)
        log(txt("#totalBig") == "$0" and txt("#dedAmt") == "$12,000" and txt("#bDisallowed") == "$18,000.00"
            and "Only $12,000 of the $27,000" in txt("#warn"),
            "24호 프리셋 big loss year: 상한 $27,000이어도 winnings $12,000까지만 · $18,000 불가", txt("#warn")[:90])
        page.click('.presets button[data-preset="kalshi"]')
        page.wait_for_timeout(120)
        log(txt("#totalBig") == "$3,600" and txt("#kTotAmt") == "$2,740" and txt("#kTaxAmt") == "$509.64"
            and txt("#kSaveAmt") == "$68.76" and txt("#kBalance") == "$1,373.64",
            "24호 프리셋 kalshi heavy: §1256 $2,740 → $509.64 · gambling 대비 $68.76 절세")
        page.click('.presets button[data-preset="sample"]')
        page.wait_for_timeout(120)

        # JS↔Python parity
        ok_all, detail = True, ""
        for c in SPORTS_CASES:
            ref = sports_ref(c)
            got = page.evaluate("(i) => window.KoraKitSports.calculateSports(i)", c)
            for k in ("cap90", "deductible", "disallowed", "taxable", "tax", "preDeductible", "preTaxable", "preTax",
                      "extraTax", "stdTax", "otherItemized", "totalItemized", "extraDeduction", "itemizeSaving",
                      "balance", "kRealized", "kTotal", "kLong", "kShort", "kLongTax", "kShortTax", "kTax",
                      "kGamblingTaxable", "kGamblingTax", "kSaving", "intTax", "totalBalance"):
                if not close(got.get(k), ref[k]):
                    ok_all = False
                    detail = f"{k}: js={got.get(k)} py={ref[k]} case={c}"
                    break
            if not ok_all:
                break
        log(ok_all, f"24호 JS↔Python {len(SPORTS_CASES)}케이스 대조 (90% cap·pre-2026·itemize·§1256·W-2G·음수 MTM)", detail)
        page.screenshot(path=os.path.join(SHOTS, "calc_sports_betting_desktop.png"), full_page=False)

        # ============================================== PAGE 2 — adoption tax credit (Form 8839)
        errors.clear()
        page.goto(base + P2, wait_until="networkidle")
        page.wait_for_timeout(400)
        log(len(errors) == 0, f"{P2}: 콘솔 에러 0", str(errors[:2]))
        check_meta(page, P2, 7)
        check_utm_and_links(page, P2, "calc_adoption_tax_credit")
        no_overlap(page, P2)

        log(txt("#creditBig") == "$29,261.52" and "52.1%" in txt("#creditLab"),
            "25호 기본값(워크북): 총 크레딧 $29,261.52 · eligible $56,150의 52.1%", txt("#creditLab"))
        log(txt("#bCap") == "$53,010.00" and txt("#bQae") == "$56,150.00" and txt("#bLine6") == "$53,010.00"
            and txt("#bMagi") == "$283,000.00" and txt("#bExcess") == "$17,920.00" and txt("#bFactor") == "0.448"
            and txt("#bReduction") == "$23,748.48",
            "25호 line 4–10: $53,010 · QAE $56,150 · MAGI $283,000 · excess $17,920 · factor 0.448 · 감소 $23,748.48")
        log(txt("#bCredit") == "$29,261.52" and txt("#bRefund") == "$15,360.00" and txt("#bNonref") == "$13,901.52"
            and txt("#bAvail") == "$13,901.52" and txt("#bUsed") == "$9,400.00" and txt("#bCarry") == "$4,501.52"
            and txt("#bOverCap") == "$18,960.00" and txt("#bRate") == "52.1%",
            "25호 line 12–18b: $29,261.52 · 환급 $15,360 · 비환급 $13,901.52 → $9,400 사용 · 이월 $4,501.52 · cap초과 $18,960")
        log(txt("#refAmt") == "$15,360.00" and txt("#nrAmt") == "$9,400.00" and txt("#cfAmt") == "$4,501.52",
            "25호 stat: 환급 $15,360 · 비환급 사용 $9,400 · 이월 $4,501.52")
        log(txt("#lostAmt") == "$23,748.48" and txt("#unitAmt") == "$1,325.25" and "$22,080" in txt("#unitSub"),
            "25호 callout: 상실 $23,748.48 · MAGI $1,000당 $1,325.25 · 여유 $22,080")
        rows = page.evaluate("Array.from(document.querySelectorAll('#childBody tr')).map(tr => Array.from(tr.querySelectorAll('td')).map(td => td.textContent.trim()))")
        log(len(rows) == 4 and rows[0][1] == "$22,400.00" and rows[1][1] == "$31,900.00" and rows[2][1] == "$1,850.00"
            and rows[3][1] == "$56,150.00" and rows[3][4] == "$29,261.52" and rows[3][5] == "$15,360.00"
            and rows[2][0].startswith("Child 3") and "special needs" in rows[2][0],
            "25호 아동별 표 4행: Child 1·2·3(special needs) + Total $56,150 → $29,261.52 / $15,360", str(rows[-1]))
        warn_txt = txt("#warn")
        log("17,920 over $265,080" in warn_txt and "0.448" in warn_txt and "$18,960.00" in warn_txt
            and "Child 3" in warn_txt and "special needs" in warn_txt and "$6,000" in warn_txt and "$4,501.52" in warn_txt,
            "25호 경고: phase-out · cap 초과 · 특수아동 · §137 · 이월 안내")

        # presets
        page.click('.presets button[data-preset="below"]')
        page.wait_for_timeout(150)
        log(txt("#creditBig") == "$53,010.00" and txt("#bFactor") == "0.000" and txt("#refAmt") == "$15,360.00"
            and txt("#nrAmt") == "$9,400.00" and txt("#cfAmt") == "$28,250.00" and "below $265,080" in txt("#warn"),
            "25호 프리셋 below: phase-out 0 → $53,010 · 이월 $28,250", txt("#warn")[:70])
        page.click('.presets button[data-preset="single"]')
        page.wait_for_timeout(150)
        log(txt("#creditBig") == "$17,670.00" and txt("#bOverCap") == "$4,730.00" and txt("#bRefund") == "$5,120.00"
            and txt("#cfAmt") == "$3,150.00" and page.evaluate("getComputedStyle(document.getElementById('c2')).display") == "none"
            and page.evaluate("getComputedStyle(document.getElementById('c3')).display") == "none",
            "25호 프리셋 single(1 child): $17,670 · 환급 $5,120 · 이월 $3,150 · c2·c3 숨김")
        page.click('.presets button[data-preset="special"]')
        page.wait_for_timeout(150)
        log(txt("#creditBig") == "$2,244.09" and txt("#bFactor") == "0.873" and txt("#bReduction") == "$15,425.91"
            and txt("#bRefund") == "$2,244.09" and txt("#bUsed") == "$0.00" and txt("#bRate") == "121.3%"
            and "special needs" in txt("#warn"),
            "25호 프리셋 special needs: $1,850 지출 → line 6 $17,670 · factor 0.873 → $2,244.09")
        page.click('.presets button[data-preset="cliff"]')
        page.wait_for_timeout(150)
        log(txt("#creditBig") == "$0.00" and txt("#bFactor") == "1.000" and txt("#bReduction") == "$53,010.00"
            and "fully phased out" in txt("#warn") and "red" in page.get_attribute("#warn", "class"),
            "25호 프리셋 cliff($305,080): factor 1.000 → 크레딧 $0 · 빨간 경고")
        page.click('.presets button[data-preset="sample"]')
        page.wait_for_timeout(150)

        # JS↔Python parity
        ok_all, detail = True, ""
        for c in ADOPTION_CASES:
            ref = adoption_ref(c)
            got = page.evaluate("(i) => window.KoraKitAdoption.calculateAdoption(i)", c)
            for k in ("excess", "factor", "credit", "refundable", "nonrefAvailable", "line16", "usedThisYear", "carryForward", "lostPer1000"):
                if not close(got.get(k), ref[k]):
                    ok_all = False
                    detail = f"{k}: js={got.get(k)} py={ref[k]} case={c}"
                    break
            if ok_all:
                for k in ("line5", "line6", "line10", "line11a", "line11b", "overCap"):
                    if not close(got["tot"].get(k), ref["tot"][k]):
                        ok_all = False
                        detail = f"tot.{k}: js={got['tot'].get(k)} py={ref['tot'][k]}"
                        break
            if ok_all:
                for a, b in zip(got["rows"], ref["rows"]):
                    for k in ("line5", "line6", "line10", "line11a", "line11b", "overCap"):
                        if not close(a.get(k), b[k]):
                            ok_all = False
                            detail = f"row {k}: js={a.get(k)} py={b[k]}"
                            break
                    if not ok_all:
                        break
            if not ok_all:
                break
        log(ok_all, f"25호 JS↔Python {len(ADOPTION_CASES)}케이스 대조 (line 4–18b·특수아동·phase-out·carryforward)", detail)
        page.screenshot(path=os.path.join(SHOTS, "calc_adoption_tax_credit_desktop.png"), full_page=False)

        # ============================================== kit CTA live URLs (regular price)
        for label, kit, payhip, etsy, gum in (
            (P1, "64", "https://payhip.com/b/ziJZt", "https://korakitlab.etsy.com/listing/4645496143",
             "https://poloist28.gumroad.com/l/sports-betting-prediction-market-tax-tracker-2026-90-loss-cap"),
            (P2, "65", "https://payhip.com/b/rTmjQ", "https://korakitlab.etsy.com/listing/4645490328",
             "https://poloist28.gumroad.com/l/adoption-tax-credit-command-center-2026-form-8839")):
            page2 = ctx.new_page()
            page2.set_content(open(os.path.join(ROOT, label), encoding="utf-8").read(), wait_until="domcontentloaded")
            page2.wait_for_timeout(200)
            href = page2.evaluate(f"document.querySelector('a.rc-btn[data-kit=\"{kit}\"]').getAttribute('href')")
            cfg = page2.evaluate("window.KORAKIT_KIT_CTA")
            ehref = page2.evaluate(f"document.querySelector('#resCta a[data-store=\"etsy\"]').getAttribute('href')")
            ghref = page2.evaluate(f"document.querySelector('#resCta a[data-store=\"gumroad\"]').getAttribute('href')")
            ok = (href.startswith(payhip + "?utm_source=korakit_calc") and "utm_content=result_cta" in href
                  and ehref.startswith(etsy) and ghref.startswith(gum) and "/FIRST10" not in ghref
                  and cfg.get("live") is True and cfg.get("payhip") == payhip and cfg.get("etsy") == etsy and cfg.get("gumroad") == gum)
            log(ok, f"{label}: 정가 KIT CTA 라이브 URL + UTM 유지 (Payhip · Etsy · Gumroad 정가)", href[:120])
            page2.close()

        # ============================================== 390 / 1440 overflow + console errors
        for w in (390, 1440):
            c2 = browser.new_context(viewport={"width": w, "height": 900})
            pg = c2.new_page()
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            bad = []
            for f in (P1, P2):
                pg.goto(base + f, wait_until="load")
                pg.wait_for_timeout(150)
                ov = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                if ov > 0:
                    bad.append((f, ov))
            log(not bad and not errs, f"{w}px 신규 계산기 2종: 가로 오버플로 0 · 콘솔 에러 0", str((bad[:2], errs[:2])))
            c2.close()

        browser.close()
    srv.shutdown()

    passed = sum(1 for ok, _, _ in results if ok)
    print(f"\n{passed}/{len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
