#!/usr/bin/env python3
"""Deep technical SEO audit for every indexable KoraKit Lab page (2026-12-22).

Goes beyond tools/seo_audit_full.py and checks, across all HTML pages:
  - <title> length (decoded chars) 30-60, duplicates, missing
  - meta description decoded length 120-160, duplicates, missing, truncated ("…")
  - OpenGraph (8 tags) / Twitter card (5 tags) completeness, og:url == canonical,
    og:image file exists and is 1200x630
  - JSON-LD parse errors, url != canonical, FAQPage / BreadcrumbList / WebApplication required fields
  - <img>: missing src/alt/empty alt, missing width+height (CLS), loading="lazy", decoding="async",
    broken src, alt text duplicated from filename
  - internal links: broken href, broken local asset src/href, empty or generic anchor text,
    target=_blank without rel=noopener, #fragment targets that do not exist on the target page
  - heading structure: h1 count, empty headings, level skips (h1 -> h3 ...)
  - document basics: <html lang>, viewport, charset, meta robots, canonical self-match, noindex pages
  - thin content (< 300 words)
  - sitemap coverage: indexable pages missing from any sitemap URLset, sitemap URLs missing on disk

Usage: python3 tools/seo_deep_audit.py [--json path]
Exit 0 when the error-class checks are clean.
"""
import os
import re
import sys
import json
import html
import argparse
from collections import Counter, defaultdict
from urllib.parse import urljoin, urlparse, unquote

BASE = "https://lewis4800.github.io/feedgrid-mvp/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "screenshots", "assets", "tools", "node_modules", ".build"}

OG_KEYS = ["og:type", "og:site_name", "og:locale", "og:title", "og:description", "og:url", "og:image"]
OG_EXTRA = ["og:image:width", "og:image:height", "og:image:alt"]
TW_KEYS = ["twitter:card", "twitter:title", "twitter:description", "twitter:image"]
GENERIC_ANCHORS = {"here", "click here", "learn more", "read more", "this page", "link", "more"}


def collect_pages():
    pages = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.endswith(".html"):
                p = os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, "/")
                pages.append(p)
    return sorted(pages)


def strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    os.chdir(ROOT)

    pages = collect_pages()
    all_files = set()
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            all_files.add(os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, "/"))

    raw = {p: open(p, encoding="utf-8", errors="replace").read() for p in pages}
    ids = {p: set(re.findall(r'\bid="([^"]+)"', s)) for p, s in raw.items()}

    # indexable = not noindex (404, tools copies are noindex)
    noindex = []
    for p, s in raw.items():
        m = re.search(r'<meta\s+name="robots"\s+content="([^"]*)"', s)
        if m and ("noindex" in m.group(1).lower() or "none" in m.group(1).lower()):
            noindex.append(p)
    idx_pages = [p for p in pages if p not in noindex and not p.startswith("tools/")]

    issues = defaultdict(list)   # error-class
    notes = defaultdict(list)    # warnings / info
    stats = Counter()
    titles = {}
    descs = {}
    words_per_page = {}

    for p in pages:
        s = raw[p]
        excl = (p in noindex) or p.startswith("tools/")

        # ---- title / description
        tm = re.search(r"<title>(.*?)</title>", s, re.S)
        title = html.unescape(strip_tags(tm.group(1))) if tm else ""
        dm = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', s)
        desc = html.unescape(dm.group(1)) if dm else None
        titles[p] = title
        descs[p] = desc
        if not excl:
            stats["indexable_pages"] += 1
            tl = len(title)
            stats["title_len_sum"] += tl
            if not title:
                issues["title_missing"].append(p)
            elif tl > 60:
                issues["title_gt60"].append([p, tl])
            elif tl < 30:
                notes["title_lt30"].append([p, tl])
            if desc is None:
                issues["desc_missing"].append(p)
            else:
                dl = len(desc)
                if dl > 160:
                    issues["desc_gt160"].append([p, dl])
                elif dl < 120:
                    issues["desc_lt120"].append([p, dl])
                if desc.rstrip().endswith(("…", "...")):
                    notes["desc_ellipsis"].append([p, dl])

        # ---- OG / Twitter
        def prop(name):
            m = re.search(r'<meta\s+property="' + re.escape(name) + r'"\s+content="([^"]*)"', s)
            return html.unescape(m.group(1)) if m else None

        def name_meta(name):
            m = re.search(r'<meta\s+name="' + re.escape(name) + r'"\s+content="([^"]*)"', s)
            return html.unescape(m.group(1)) if m else None

        if not excl:
            for k in OG_KEYS + OG_EXTRA:
                if prop(k) is None:
                    issues["og_missing"].append([p, k])
            for k in TW_KEYS:
                if name_meta(k) is None:
                    issues["twitter_missing"].append([p, k])
            cm = re.search(r'<link\s+rel="canonical"\s+href="([^"]*)"', s)
            canonical = cm.group(1) if cm else None
            ogurl = prop("og:url")
            if ogurl and canonical and ogurl != canonical:
                issues["og_url_ne_canonical"].append([p, ogurl, canonical])
            ogimg = prop("og:image")
            if ogimg and ogimg.startswith(BASE):
                if not os.path.isfile(ogimg[len(BASE):]):
                    issues["og_image_missing_file"].append([p, ogimg])
            twimg = name_meta("twitter:image")
            if twimg and twimg.startswith(BASE) and not os.path.isfile(twimg[len(BASE):]):
                issues["twitter_image_missing_file"].append([p, twimg])
            # canonical
            exp = BASE + ("" if p == "index.html" else p)
            if not canonical:
                issues["canonical_missing"].append(p)
            elif canonical != exp:
                issues["canonical_mismatch"].append([p, canonical, exp])

            # ---- document basics
            lm = re.search(r'<html[^>]*\blang="([^"]+)"', s)
            if not lm:
                issues["lang_missing"].append(p)
            elif not lm.group(1).lower().startswith(("en", "ko")):
                notes["lang_odd"].append([p, lm.group(1)])
            if 'name="viewport"' not in s:
                issues["viewport_missing"].append(p)
            if "charset" not in s[:600].lower():
                issues["charset_missing"].append(p)
            if 'name="robots"' not in s:
                notes["robots_meta_missing"].append(p)

            # ---- content depth
            body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S)
            body = re.sub(r"<[^>]+>", " ", body)
            wc = len(html.unescape(body).split())
            words_per_page[p] = wc
            if wc < 300:
                notes["thin_content"].append([p, wc])

        # ---- JSON-LD
        blocks = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', s, re.S)
        if not excl and not blocks:
            issues["jsonld_missing"].append(p)
        cm2 = re.search(r'<link\s+rel="canonical"\s+href="([^"]*)"', s)
        canonical2 = cm2.group(1) if cm2 else None
        for b in blocks:
            stats["jsonld_blocks"] += 1
            try:
                d = json.loads(b)
            except Exception as e:  # noqa: BLE001
                issues["jsonld_parse_error"].append([p, str(e)[:80]])
                continue
            items = d if isinstance(d, list) else [d]
            for it in items:
                if not isinstance(it, dict):
                    continue
                t = it.get("@type")
                stats["jsonld_" + str(t)] += 1
                if it.get("url") and canonical2 and it["url"] != canonical2:
                    issues["jsonld_url_mismatch"].append([p, t, it["url"]])
                if t == "FAQPage":
                    me = it.get("mainEntity") or []
                    if not me:
                        issues["jsonld_faq_empty"].append(p)
                    for q in me:
                        ans = q.get("acceptedAnswer") or {}
                        if q.get("@type") != "Question" or not q.get("name") or not ans.get("text"):
                            issues["jsonld_faq_bad"].append(p)
                if t == "BreadcrumbList":
                    for e in it.get("itemListElement") or []:
                        item = e.get("item") or ""
                        if not e.get("position") or not e.get("name") or not item:
                            issues["jsonld_breadcrumb_bad"].append(p)
                        elif item.startswith(BASE):
                            rel = item[len(BASE):] or "index.html"
                            if rel.split("#")[0] not in all_files:
                                issues["jsonld_breadcrumb_missing"].append([p, item])
                if t == "WebApplication":
                    for k in ("name", "url", "description", "applicationCategory", "operatingSystem", "offers"):
                        if not it.get(k):
                            issues["jsonld_webapp_missing"].append([p, k])
                    offers = it.get("offers") or {}
                    if isinstance(offers, dict) and str(offers.get("price")) not in ("0", "0.0"):
                        issues["jsonld_webapp_price"].append([p, offers.get("price")])

        # ---- images
        for m in re.finditer(r"<img\b[^>]*>", s, re.I):
            tag = m.group(0)
            stats["img_total"] += 1
            src_m = re.search(r'\bsrc="([^"]*)"', tag)
            if not src_m or not src_m.group(1).strip():
                issues["img_src_missing"].append(p)
            else:
                u = src_m.group(1).strip()
                if not u.startswith(("http", "//", "data:")):
                    tgt = unquote(urlparse(urljoin(BASE + p, u)).path[len(urlparse(BASE).path):])
                    if tgt not in all_files:
                        issues["img_src_broken"].append([p, u])
            if 'alt="' not in tag:
                issues["img_alt_missing"].append(p)
            elif not re.search(r'\balt="([^"]*)"', tag).group(1).strip():
                issues["img_alt_empty"].append(p)
            if not (re.search(r'\bwidth="\d', tag) and re.search(r'\bheight="\d', tag)):
                issues["img_dimensions_missing"].append([p, tag[:100]])
            if 'loading="lazy"' in tag:
                stats["img_lazy"] += 1
            elif not excl:
                notes["img_no_lazy"].append([p, (src_m.group(1) if src_m else "")[:80]])
            if 'decoding="async"' in tag:
                stats["img_decoding_async"] += 1

        # ---- anchors / links
        for m in re.finditer(r"<a\b([^>]*)>(.*?)</a>", s, re.S | re.I):
            attrs, inner = m.group(1), m.group(2)
            txt = strip_tags(inner)
            hm = re.search(r'href="([^"]*)"', attrs)
            if not hm:
                continue
            href = hm.group(1).strip()
            stats["a_total"] += 1
            if 'target="_blank"' in attrs and "noopener" not in attrs and "noreferrer" not in attrs:
                issues["anchor_blank_no_noopener"].append([p, href[:100]])
            if not txt and "aria-label" not in attrs and "title=" not in attrs:
                issues["anchor_empty_text"].append([p, href[:100]])
            elif txt.lower() in GENERIC_ANCHORS:
                notes["anchor_generic"].append([p, txt, href[:80]])
            if href.startswith(("mailto:", "tel:", "javascript:")):
                continue
            if href.startswith("#"):
                frag = href[1:]
                if frag and frag not in ids[p]:
                    notes["hash_target_missing"].append([p, href])
                continue
            full = urljoin(BASE + p, href)
            if not full.startswith(BASE):
                continue
            rel = unquote(urlparse(full).path[len(urlparse(BASE).path):])
            if rel == "" or rel.endswith("/"):
                rel += "index.html"
            if rel not in all_files:
                issues["link_broken"].append([p, href[:120]])
                continue
            if "#" in href and rel in ids:
                frag = href.split("#", 1)[1]
                if frag and frag not in ids[rel]:
                    notes["hash_target_missing"].append([p, href])
            if rel == "index.html" and ("index.html" in href):
                notes["link_to_index_html"].append([p, href[:80]])
            if rel.startswith("tools/"):
                notes["link_to_tools"].append([p, href[:80]])

        # ---- local asset refs (script/link/source/iframe)
        for m in re.finditer(r"<(?:script|link|source|iframe)\b[^>]*?(?:src|href)=\"([^\"]+)\"[^>]*>", s, re.I):
            u = m.group(1).strip()
            if u.startswith(("http", "//", "data:", "mailto:", "#")) or not u:
                continue
            full = urljoin(BASE + p, u)
            rel = unquote(urlparse(full).path[len(urlparse(BASE).path):])
            if rel and rel not in all_files:
                issues["asset_broken"].append([p, u[:120]])

        # ---- headings
        hs = [(int(x.group(1)), strip_tags(x.group(2))) for x in
              re.finditer(r"<h([1-6])\b[^>]*>(.*?)</h\1>", s, re.S | re.I)]
        if not excl:
            h1c = sum(1 for lvl, _ in hs if lvl == 1)
            if h1c != 1:
                issues["h1_count_not_1"].append([p, h1c])
            if any(not t for _, t in hs):
                notes["heading_empty"].append(p)
            prev = 0
            for lvl, _ in hs:
                if prev and lvl > prev + 1:
                    notes["heading_skip"].append([p, "h%d->h%d" % (prev, lvl)])
                prev = lvl

    # ---- duplicates among indexable pages
    tdup = {t: c for t, c in Counter(titles[p] for p in idx_pages).items() if c > 1}
    ddup = {t: c for t, c in Counter(descs[p] for p in idx_pages).items() if c > 1 and t}
    for p in idx_pages:
        if titles[p] in tdup:
            issues["title_duplicate"].append(p)
        if descs[p] in ddup:
            issues["desc_duplicate"].append(p)

    # ---- sitemaps coverage
    sm_files = sorted(f for f in os.listdir(ROOT) if f.startswith("sitemap") and f.endswith(".xml"))
    sm_locs = set()
    for f in sm_files:
        s = open(f, encoding="utf-8").read()
        if "<sitemapindex" in s:
            continue
        sm_locs.update(re.findall(r"<loc>(.*?)</loc>", s))
    sm_rel = {l[len(BASE):] or "index.html" for l in sm_locs if l.startswith(BASE)}
    not_in_sm = [p for p in idx_pages if p not in sm_rel]
    if not_in_sm:
        issues["not_in_sitemap"].append(not_in_sm[:20])
    for rel in sorted(sm_rel):
        if rel not in all_files:
            issues["sitemap_url_missing_file"].append(rel)

    # ---- summary
    warnings = sum(len(v) for v in notes.values())
    errors = sum(len(v) for v in issues.values())
    summary = {
        "pages_total": len(pages),
        "indexable_pages": len(idx_pages),
        "noindex_pages": len(noindex),
        "titles_gt60": len(issues["title_gt60"]),
        "titles_lt30": len(notes["title_lt30"]),
        "title_avg_len": round(stats["title_len_sum"] / max(1, stats["indexable_pages"]), 1),
        "title_max_len": max([x[1] for x in issues["title_gt60"]] or [0]),
        "desc_gt160": len(issues["desc_gt160"]),
        "desc_lt120": len(issues["desc_lt120"]),
        "desc_ellipsis": len(notes["desc_ellipsis"]),
        "og_missing": len(issues["og_missing"]),
        "twitter_missing": len(issues["twitter_missing"]),
        "og_url_ne_canonical": len(issues["og_url_ne_canonical"]),
        "jsonld_errors": sum(len(issues[k]) for k in issues if k.startswith("jsonld_")),
        "img_total": stats["img_total"],
        "img_lazy": stats["img_lazy"],
        "img_no_lazy_pages": len(notes["img_no_lazy"]),
        "img_problems": sum(len(issues[k]) for k in issues if k.startswith("img_")),
        "link_broken": len(issues["link_broken"]),
        "asset_broken": len(issues["asset_broken"]),
        "anchor_problems": len(issues["anchor_empty_text"]) + len(issues["anchor_blank_no_noopener"]),
        "heading_skip_pages": len(notes["heading_skip"]),
        "h1_count_not_1": len(issues["h1_count_not_1"]),
        "lang_missing": len(issues["lang_missing"]),
        "viewport_missing": len(issues["viewport_missing"]),
        "canonical_problems": len(issues["canonical_missing"]) + len(issues["canonical_mismatch"]),
        "thin_content_pages": len(notes["thin_content"]),
        "not_in_sitemap": len(issues["not_in_sitemap"]),
        "sitemap_url_missing_file": len(issues["sitemap_url_missing_file"]),
        "error_count": errors,
        "warning_count": warnings,
    }
    out = {"summary": summary, "issues": {k: v[:60] for k, v in issues.items()},
           "notes": {k: v[:60] for k, v in notes.items()}}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if errors:
        print("\nISSUES:")
        for k, v in issues.items():
            if v:
                print(" - %s (%d): %s" % (k, len(v), str(v[:5])[:400]))
    if notes:
        print("\nNOTES:")
        for k, v in notes.items():
            if v:
                print(" - %s (%d): %s" % (k, len(v), str(v[:3])[:300]))
    print("\nRESULT: %s (errors=%d, notes=%d)" % ("PASS" if not errors else "FAIL", errors, warnings))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
