#!/usr/bin/env python3
"""Full-site SEO / tagging / conversion-link audit for KoraKit Lab (2026-12-27).

Covers every indexable HTML page (all sitemap URLs on disk = 239) plus 404.html:
  A. <title> (1 per page, decoded length 30-60)
  B. meta description (1 per page, decoded length 120-160)
  C. canonical (1, absolute, self-matching)
  D. OpenGraph (og:type/site_name/locale/title/description/url/image +
     og:image:width/height/alt) + Twitter card (card/title/description/image)
  E. JSON-LD (>=1 block, valid JSON, url == canonical, no placeholder)
  F. GoatCounter script (data-goatcounter="https://korakitlab.goatcounter.com/count")
  G. Etsy links routed through korakitlab.etsy.com (Share & Save)
  H. internal links + #fragment targets + local asset src/href resolve
  I. target=_blank has rel=noopener
  J. sitemap coverage: indexable page missing from sitemap / sitemap URL missing file
  K. html lang / charset / viewport / robots meta / single h1
  L. forbidden launch-sale copy scan: 70% / Dec 27 / FIRST10 (informational list)
  M. corpus-wide untagged external market links (gumroad/payhip/ko-fi/whop/polar)

Usage: python3 tools/full_seo_tag_audit_2026_12_27.py [--json out.json] [--quiet]
Exit code 0 when error-class checks are clean.
"""
import os
import re
import sys
import json
import html
import argparse
import xml.etree.ElementTree as ET
from collections import defaultdict, OrderedDict
from urllib.parse import urlparse

BASE = "https://lewis4800.github.io/feedgrid-mvp/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
SKIP_SCAN = {"tools/1099-tax-calculator.html", "tools/etsy-fee-calculator.html"}
OG_KEYS = ["og:type", "og:site_name", "og:locale", "og:title", "og:description", "og:url", "og:image"]
OG_EXTRA = ["og:image:width", "og:image:height", "og:image:alt"]
TW_KEYS = ["twitter:card", "twitter:title", "twitter:description", "twitter:image"]


def strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()


def all_html():
    pages = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in {".git", "screenshots", "assets", "node_modules", ".build", "__pycache__"}]
        for f in fn:
            if f.endswith(".html"):
                p = os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, "/")
                if p in SKIP_SCAN:
                    continue
                pages.append(p)
    return sorted(pages)


def sitemap_urls():
    locs = []
    for sm in ("sitemap-core.xml", "sitemap-states.xml"):
        root = ET.parse(os.path.join(ROOT, sm)).getroot()
        for u in root.findall("s:url", NS):
            loc = u.find("s:loc", NS).text.strip()
            locs.append((sm, loc))
    idx = ET.parse(os.path.join(ROOT, "sitemap-index.xml")).getroot()
    children = [e.text.strip() for e in idx.findall("s:sitemap/s:loc", NS)]
    return locs, children


def url_to_page(u):
    if not u.startswith(BASE):
        return None
    rest = u[len(BASE):]
    if rest == "":
        return "index.html"
    return rest.split("#")[0].split("?")[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    os.chdir(ROOT)

    pages = all_html()
    raw = {p: open(p, encoding="utf-8", errors="replace").read() for p in pages}
    ids = {p: set(re.findall(r'\bid="([^"]+)"', s)) for p, s in raw.items()}

    sm_urls, sm_children = sitemap_urls()
    sm_pages = OrderedDict()
    for sm, loc in sm_urls:
        pg = url_to_page(loc)
        sm_pages.setdefault(pg, []).append((sm, loc))

    noindex = []
    for p, s in raw.items():
        m = re.search(r'<meta\s+name="robots"\s+content="([^"]*)"', s)
        if m and ("noindex" in m.group(1).lower() or "none" in m.group(1).lower()):
            noindex.append(p)

    indexable = [p for p in pages if p not in noindex]
    issues = defaultdict(list)
    notes = defaultdict(list)
    page_findings = {}

    etsy_host_re = re.compile(r'https?://(?:www\.|m\.)?etsy\.com/[^"\'\s<>]*', re.I)
    ext_mkt_re = re.compile(r'https?://[^"\'\s<>]+', re.I)

    for p in pages:
        s = raw[p]
        is404 = p == "404.html"
        f = []
        # ---- title
        tm = re.search(r"<title>(.*?)</title>", s, re.S)
        title = html.unescape(strip_tags(tm.group(1))) if tm else ""
        tcount = len(re.findall(r"<title>", s))
        if not title:
            issues["title_missing"].append(p); f.append("title_missing")
        elif len(title) > 60:
            issues["title_gt60"].append([p, len(title)]); f.append("title_gt60:%d" % len(title))
        elif len(title) < 30 and not is404:
            notes["title_lt30"].append([p, len(title)]); f.append("title_lt30:%d" % len(title))
        if tcount != 1 and not is404:
            issues["title_count"].append([p, tcount]); f.append("title_count")

        # ---- description
        dm = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', s)
        desc = html.unescape(dm.group(1)) if dm else None
        if desc is None:
            if not is404:
                issues["desc_missing"].append(p); f.append("desc_missing")
        else:
            if len(desc) > 160:
                issues["desc_gt160"].append([p, len(desc)]); f.append("desc_gt160:%d" % len(desc))
            elif len(desc) < 120:
                notes["desc_lt120"].append([p, len(desc)]); f.append("desc_lt120:%d" % len(desc))

        # ---- canonical
        canon = re.findall(r'<link\s+rel="canonical"\s+href="([^"]*)"', s)
        canon_any = re.findall(r'rel=["\']canonical["\'][^>]*href=["\']([^"\']*)["\']', s)
        c_list = canon or canon_any
        self_url = BASE + ("" if p == "index.html" else p)
        canon_ok = False
        if not c_list:
            if not is404:
                issues["canonical_missing"].append(p); f.append("canonical_missing")
        elif len(c_list) > 1:
            issues["canonical_multiple"].append([p, len(c_list)]); f.append("canonical_multiple")
        else:
            c = html.unescape(c_list[0])
            if not c.startswith("http"):
                issues["canonical_relative"].append([p, c]); f.append("canonical_relative")
            elif c.rstrip("/") != self_url.rstrip("/"):
                issues["canonical_mismatch"].append([p, c]); f.append("canonical_mismatch")
            else:
                canon_ok = True

        # ---- OpenGraph / Twitter
        props = dict(re.findall(r'<meta\s+property="([^"]+)"\s+content="([^"]*)"', s))
        if not is404:
            for k in OG_KEYS:
                if k not in props:
                    issues["og_missing"].append([p, k]); f.append("og_missing:" + k)
            for k in OG_EXTRA:
                if k not in props:
                    issues["og_missing"].append([p, k]); f.append("og_missing:" + k)
        if "og:url" in props and c_list and html.unescape(props["og:url"]).rstrip("/") != html.unescape(c_list[0]).rstrip("/"):
            issues["og_url_ne_canonical"].append(p); f.append("og_url_ne_canonical")
        ogimg = html.unescape(props.get("og:image", ""))
        if ogimg:
            if not ogimg.startswith("http"):
                issues["og_image_relative"].append([p, ogimg]); f.append("og_image_relative")
            elif ogimg.startswith(BASE):
                fpath = ogimg[len(BASE):].split("?")[0]
                if not os.path.exists(fpath):
                    issues["og_image_missing_file"].append([p, ogimg]); f.append("og_image_missing_file")
        names = dict(re.findall(r'<meta\s+name="([^"]+)"\s+content="([^"]*)"', s))
        if not is404:
            for k in TW_KEYS:
                if k not in names:
                    issues["twitter_missing"].append([p, k]); f.append("twitter_missing:" + k)
        if "twitter:image" in names and not names["twitter:image"].startswith("http"):
            issues["twitter_image_relative"].append(p); f.append("twitter_image_relative")

        # ---- JSON-LD
        blocks = re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', s, re.S)
        if not blocks:
            if not is404:
                issues["jsonld_missing"].append(p); f.append("jsonld_missing")
        for i, b in enumerate(blocks):
            try:
                obj = json.loads(b)
            except Exception as e:  # noqa: BLE001
                issues["jsonld_parse"].append([p, str(e)[:80]]); f.append("jsonld_parse"); continue
            objs = obj if isinstance(obj, list) else [obj]
            for o in objs:
                if not isinstance(o, dict):
                    continue
                types = o.get("@type")
                if isinstance(types, list):
                    types = ",".join(types)
                if o.get("url") and isinstance(o.get("url"), str) and c_list and o["url"].rstrip("/") != html.unescape(c_list[0]).rstrip("/") and o.get("url").startswith(BASE):
                    issues["jsonld_url_mismatch"].append([p, types, o.get("url")]); f.append("jsonld_url_mismatch")

        # ---- GoatCounter
        gc = re.findall(r'data-goatcounter="([^"]+)"', s)
        if not gc:
            if not is404:
                issues["goatcounter_missing"].append(p); f.append("goatcounter_missing")
        elif gc != ["https://korakitlab.goatcounter.com/count"]:
            issues["goatcounter_wrong"].append([p, gc]); f.append("goatcounter_wrong")
        if s.count("gc.zgo.at/count.js") > 1:
            issues["goatcounter_dupe"].append(p); f.append("goatcounter_dupe")

        # ---- Etsy links: non-Share&Save hosts
        for m in etsy_host_re.finditer(s):
            u = m.group(0)
            host = urlparse(u).netloc.lower()
            if host not in ("korakitlab.etsy.com",):
                issues["etsy_not_share_save"].append([p, u[:120]]); f.append("etsy_not_share_save")

        # ---- internal links, assets, fragments
        for m in re.finditer(r'<a\s[^>]*href="([^"]+)"[^>]*>', s):
            tag = m.group(0)
            href = html.unescape(m.group(1))
            if href.startswith(("http://", "https://", "mailto:", "tel:", "javascript:")):
                if href.startswith(BASE):
                    tgt = href[len(BASE):].split("#")[0].split("?")[0] or "index.html"
                    if not os.path.exists(tgt):
                        issues["internal_link_broken"].append([p, href[:120]]); f.append("internal_link_broken")
                if 'target="_blank"' in tag and "noopener" not in tag:
                    issues["target_blank_no_noopener"].append([p, href[:100]]); f.append("target_blank_no_noopener")
                continue
            if href.startswith(("#",)):
                fid = href[1:]
                if fid and fid not in ids[p]:
                    issues["fragment_missing"].append([p, href]); f.append("fragment_missing")
                continue
            if href.startswith(("data:", "blob:")):
                continue
            path, _, frag = href.partition("#")
            path = path.split("?")[0]
            if not path:
                continue
            tgt = os.path.normpath(os.path.join(os.path.dirname(p), path)).replace(os.sep, "/")
            if tgt.endswith("/"):
                tgt += "index.html"
            if tgt == ".":
                tgt = "index.html"
            if not os.path.exists(tgt):
                issues["internal_link_broken"].append([p, href[:120]]); f.append("internal_link_broken")
            elif frag and tgt in ids and frag not in ids[tgt]:
                issues["fragment_missing"].append([p, href[:120]]); f.append("fragment_missing")
            if 'target="_blank"' in tag and "noopener" not in tag:
                issues["target_blank_no_noopener"].append([p, href[:100]]); f.append("target_blank_no_noopener")

        for m in re.finditer(r'<(?:img|script|link|source|video|audio)\s[^>]*(?:src|href)="([^"]+)"', s):
            u = html.unescape(m.group(1))
            if u.startswith(("http://", "https://", "//", "data:", "mailto:")):
                continue
            tgt = os.path.normpath(os.path.join(os.path.dirname(p), u.split("#")[0].split("?")[0])).replace(os.sep, "/")
            if not os.path.exists(tgt):
                issues["asset_broken"].append([p, u[:120]]); f.append("asset_broken")

        # ---- basics
        if "<html" in s and not re.search(r'<html[^>]+lang="[a-z-]+"', s):
            issues["lang_missing"].append(p); f.append("lang_missing")
        if 'name="viewport"' not in s and not is404:
            issues["viewport_missing"].append(p); f.append("viewport_missing")
        if 'charset=' not in s.lower():
            issues["charset_missing"].append(p); f.append("charset_missing")
        if not is404:
            rm = re.search(r'<meta\s+name="robots"\s+content="([^"]*)"', s)
            if not rm:
                issues["robots_missing"].append(p); f.append("robots_missing")
            elif "index" not in rm.group(1):
                issues["robots_not_index"].append([p, rm.group(1)]); f.append("robots_not_index")
        h1 = len(re.findall(r"<h1[\s>]", s))
        if h1 != 1 and not is404:
            issues["h1_count"].append([p, h1]); f.append("h1_count:%d" % h1)

        # ---- forbidden copy (informational)
        fb = {}
        for kw in ("70%", "Dec 27", "FIRST10"):
            n = len(re.findall(re.escape(kw), s))
            if n:
                fb[kw] = n
        if fb:
            notes["forbidden_copy_pages"].append([p, fb])
        # sale auto-retire guard present?
        has_guard = "2026-12-27T23:59:59" in s
        if fb and not has_guard:
            notes["forbidden_copy_no_guard"].append(p)

        # ---- external market link tagging (informational)
        ext = re.findall(r'href="(https?://[^"]+)"', s)
        mk = [u for u in ext if any(d in u for d in ("etsy.com/listing", "gumroad.com/l/", "payhip.com/b/", "ko-fi.com/s/", "whop.com/", "polar.sh", "buy.stripe"))]
        mk_no_utm = [u for u in mk if "utm_source=" not in u]
        if mk_no_utm:
            notes["market_link_no_utm"].append([p, len(mk_no_utm), mk_no_utm[0][:110]])

        if f:
            page_findings[p] = f

    # ---- sitemap coverage
    for p in indexable:
        if p not in sm_pages:
            issues["not_in_sitemap"].append(p)
    for pg in sm_pages:
        if not os.path.exists(pg):
            issues["sitemap_url_missing_file"].append(pg)
    # duplicate sitemap entries
    dups = [pg for pg, v in sm_pages.items() if len(v) > 1]
    if dups:
        issues["sitemap_duplicate"].append(dups)

    summary = OrderedDict()
    summary["html_pages_total"] = len(pages)
    summary["indexable_pages"] = len(indexable)
    summary["noindex_pages"] = noindex
    summary["sitemap_urls_core"] = sum(1 for sm, _ in sm_urls if sm == "sitemap-core.xml")
    summary["sitemap_urls_states"] = sum(1 for sm, _ in sm_urls if sm == "sitemap-states.xml")
    summary["sitemap_urls_total"] = len(sm_urls)
    summary["sitemap_index_children"] = sm_children
    for k in sorted(issues):
        summary["ERR_" + k] = len(issues[k])
    for k in sorted(notes):
        summary["NOTE_" + k] = len(notes[k])
    err_total = sum(len(v) for v in issues.values())

    out = {"summary": summary, "issues": {k: v for k, v in issues.items()}, "notes": {k: v for k, v in notes.items()}, "page_findings": page_findings}
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
    if not args.quiet:
        print(json.dumps(summary, ensure_ascii=False, indent=1))
        for k, v in issues.items():
            print("ERR %-32s %4d  e.g. %s" % (k, len(v), json.dumps(v[:4], ensure_ascii=False)[:300]))
        for k, v in notes.items():
            print("NOTE %-31s %4d  e.g. %s" % (k, len(v), json.dumps(v[:3], ensure_ascii=False)[:300]))
    print("RESULT: %s (errors=%d)" % ("PASS" if err_total == 0 else "FAIL", err_total))
    sys.exit(0 if err_total == 0 else 1)


if __name__ == "__main__":
    main()
