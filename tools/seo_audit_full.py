#!/usr/bin/env python3
"""Full technical SEO audit for the KoraKit Lab GitHub Pages hub.

Checks every URL in sitemap.xml (and the split sitemaps) plus every HTML page:
- sitemap XML validity, BOM/CRLF, URL prefix, count, lastmod format, file existence
- robots.txt Allow rule + Sitemap directive(s)
- meta robots noindex
- canonical presence / absolute / self-matching
- title & meta description missing / duplicate / length
- h1 count and duplicates
- internal link graph: orphan pages, inbound link counts, crawler depth from index
- JSON-LD presence

Exit code 0 when there are no errors (warnings allowed), 1 otherwise.
Usage: python3 tools/seo_audit_full.py [--json path]
"""
import os
import re
import sys
import json
import argparse
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict, deque
from html.parser import HTMLParser

BASE = "https://lewis4800.github.io/feedgrid-mvp/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.titles = []
        self.metas = []
        self.links = []
        self.h1_count = 0
        self.h1_text = []
        self.ld_json = 0
        self._in_title = False
        self._in_h1 = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
            self.titles.append("")
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)
        elif tag == "h1":
            self.h1_count += 1
            self._in_h1 += 1
            self.h1_text.append("")
        elif tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self.ld_json += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "h1" and self._in_h1:
            self._in_h1 -= 1

    def handle_data(self, data):
        if self._in_title and self.titles:
            self.titles[-1] += data
        if self._in_h1 and self.h1_text:
            self.h1_text[-1] += data


def norm_target(href, page):
    h = href.strip()
    if h.startswith(BASE):
        tgt = h[len(BASE):]
    elif h.startswith("/feedgrid-mvp/"):
        tgt = h[len("/feedgrid-mvp/"):]
    elif h.startswith(("http://", "https://", "//", "#", "mailto:", "javascript:", "tel:")):
        return None
    else:
        tgt = os.path.normpath(os.path.join(os.path.dirname(page), h))
        if tgt == ".":
            tgt = ""
    tgt = tgt.split("#")[0].split("?")[0]
    if tgt in ("", "."):
        tgt = "index.html"
    if tgt.endswith("/"):
        tgt += "index.html"
    return tgt.replace(os.sep, "/")


def load_sitemap(path):
    raw = open(path, "rb").read()
    res = {"file": os.path.basename(path), "bytes": len(raw), "bom": raw.startswith(b"\xef\xbb\xbf"),
           "crlf": b"\r\n" in raw, "ends_newline": raw.endswith(b"\n"), "valid": True, "errors": []}
    try:
        root = ET.fromstring(raw)
    except Exception as e:  # noqa: BLE001
        res["valid"] = False
        res["errors"].append(f"XML parse error: {e}")
        return res
    tag = root.tag.split("}")[-1]
    res["root_tag"] = tag
    locs = []
    if tag == "sitemapindex":
        locs = [e.text.strip() for e in root.findall("s:sitemap/s:loc", NS) if e.text]
        res["kind"] = "sitemapindex"
        res["children"] = locs
    else:
        res["kind"] = "urlset"
        urls = root.findall("s:url", NS)
        for u in urls:
            loc = u.find("s:loc", NS)
            lm = u.find("s:lastmod", NS)
            locs.append(loc.text.strip() if loc is not None and loc.text else None)
            if loc is None or not loc.text:
                res["errors"].append("url without loc")
            if lm is None or not lm.text:
                res["errors"].append(f"missing lastmod: {loc.text if loc is not None else '?'}")
            elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", lm.text.strip()):
                res["errors"].append(f"bad lastmod {lm.text!r}: {loc.text}")
        bad = [l for l in locs if l and not l.startswith(BASE)]
        if bad:
            res["errors"].append(f"non-prefixed locs: {bad[:5]}")
        res["url_count"] = len(locs)
        res["unique_count"] = len(set(locs))
        if len(locs) != len(set(locs)):
            res["errors"].append("duplicate locs")
        res["locs"] = locs
    return res


def audited_pages(root):
    pages = []
    for dp, dn, fn in os.walk(root):
        if ".git" in dp.split(os.sep):
            continue
        for f in fn:
            if not f.endswith(".html"):
                continue
            p = os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/")
            if p.startswith((".build", "screenshots", "assets", "node_modules")):
                continue
            pages.append(p)
    return sorted(pages)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    os.chdir(ROOT)

    out = {"sitemaps": {}, "robots": {}, "errors": [], "warnings": []}

    sm_files = sorted(f for f in os.listdir(ROOT) if f.startswith("sitemap") and f.endswith(".xml"))
    all_locs = []
    for f in sm_files:
        r = load_sitemap(f)
        out["sitemaps"][f] = {k: v for k, v in r.items() if k not in ("locs", "children")}
        if r.get("kind") == "urlset":
            for e in r["errors"]:
                out["errors"].append(f"{f}: {e}")
            all_locs.extend(r.get("locs") or [])
        else:
            for child in r.get("children", []):
                if not child.startswith(BASE):
                    out["errors"].append(f"{f}: child sitemap outside prefix {child}")
                cf = child[len(BASE):]
                if not os.path.isfile(cf):
                    out["errors"].append(f"{f}: child sitemap missing on disk {cf}")

    rb = open("robots.txt", encoding="utf-8").read() if os.path.isfile("robots.txt") else ""
    disallows = [l.strip() for l in rb.splitlines() if l.strip().lower().startswith("disallow:")]
    sitemap_dirs = [l.split(":", 1)[1].strip() for l in rb.splitlines() if l.strip().lower().startswith("sitemap:")]
    out["robots"] = {"raw": rb.strip(), "disallow_lines": disallows, "sitemap_directives": sitemap_dirs}
    if any(d.split(":", 1)[-1].strip() == "/" for d in disallows):
        out["errors"].append("robots.txt disallows /")
    for sd in sitemap_dirs:
        if not sd.startswith(BASE):
            out["errors"].append(f"robots.txt sitemap outside prefix: {sd}")
        elif not os.path.isfile(sd[len(BASE):]):
            out["errors"].append(f"robots.txt sitemap missing on disk: {sd}")
        elif isinstance(out["sitemaps"].get(sd[len(BASE):]), dict) and out["sitemaps"][sd[len(BASE):]].get("errors"):
            out["errors"].append(f"robots.txt sitemap has XML errors: {sd}")
    if not sitemap_dirs:
        out["errors"].append("robots.txt has no Sitemap directive")

    pages = audited_pages(ROOT)
    info = {}
    parser_map = {}
    for p in pages:
        html = open(p, encoding="utf-8", errors="replace").read()
        pr = PageParser()
        pr.feed(html)
        parser_map[p] = html
        title = pr.titles[0].strip() if pr.titles else ""
        desc = next((m.get("content", "").strip() for m in pr.metas if (m.get("name") or "").lower() == "description"), None)
        robots = next((m.get("content", "") for m in pr.metas if (m.get("name") or "").lower() == "robots"), None)
        canon = next((l.get("href") for l in pr.links if (l.get("rel") or "").lower() == "canonical"), None)
        og_title = next((m.get("content") for m in pr.metas if (m.get("property") or "").lower() == "og:title"), None)
        info[p] = {
            "title": title, "title_len": len(title), "desc": desc, "desc_len": len(desc) if desc is not None else None,
            "robots": robots, "canonical": canon, "h1_count": pr.h1_count,
            "h1": pr.h1_text[0].strip() if pr.h1_text else "", "jsonld": pr.ld_json, "og_title": bool(og_title),
            "in_sitemap": (BASE + ("" if p == "index.html" else p)) in all_locs,
        }

    link_pages = [p for p in pages if p != "404.html" and not p.startswith("tools/")]
    outlinks = defaultdict(set)
    dangling = defaultdict(set)
    for p in link_pages:
        html = parser_map[p]
        for m in re.finditer(r'href=["\']([^"\']+)["\']', html):
            tgt = norm_target(m.group(1), p)
            if tgt is None:
                continue
            if tgt in info:
                if tgt != p:
                    outlinks[p].add(tgt)
            elif tgt.endswith(".html"):
                if not tgt.startswith(("assets/", "downloads/")):
                    dangling[p].add(tgt)
    inbound = defaultdict(set)
    for p, tgts in outlinks.items():
        for t in tgts:
            inbound[t].add(p)

    depth = {"index.html": 0}
    q = deque(["index.html"])
    while q:
        cur = q.popleft()
        for t in outlinks.get(cur, ()):
            if t not in depth:
                depth[t] = depth[cur] + 1
                q.append(t)

    issues = defaultdict(list)
    for p, v in info.items():
        excl = p == "404.html" or p.startswith("tools/")
        if excl:
            continue
        if v["robots"] and ("noindex" in v["robots"].lower() or "none" in v["robots"].lower()):
            issues[p].append(f"meta robots={v['robots']!r}")
        exp = BASE + ("" if p == "index.html" else p)
        if not v["canonical"]:
            issues[p].append("canonical missing")
        elif v["canonical"] != exp:
            issues[p].append(f"canonical {v['canonical']} != {exp}")
        if not v["title"]:
            issues[p].append("title missing")
        if not v["desc"]:
            issues[p].append("description missing")
        if v["h1_count"] != 1:
            issues[p].append(f"h1 count {v['h1_count']}")
        if not v["jsonld"]:
            issues[p].append("json-ld missing")
        if not v["og_title"]:
            issues[p].append("og:title missing")

    idx_pages = [p for p in link_pages if not (info[p]["robots"] and "noindex" in info[p]["robots"].lower())]
    tdup = {t: c for t, c in Counter(info[p]["title"] for p in idx_pages).items() if c > 1}
    ddup = {t: c for t, c in Counter(info[p]["desc"] for p in idx_pages).items() if c > 1 and t}
    h1dup = {t: c for t, c in Counter(info[p]["h1"] for p in idx_pages).items() if c > 1 and t}
    for p in idx_pages:
        if info[p]["title"] in tdup:
            issues[p].append("duplicate title")
        if info[p]["desc"] in ddup:
            issues[p].append("duplicate description")
        if info[p]["h1"] in h1dup:
            issues[p].append("duplicate h1")

    orphans = [p for p in link_pages if p != "index.html" and not inbound.get(p)]
    unreachable = [p for p in link_pages if p not in depth]
    for p in orphans:
        issues[p].append("orphan (0 internal inbound links)")
    for p in unreachable:
        issues[p].append("unreachable from index.html by HTML links")

    for p, lst in issues.items():
        for msg in lst:
            out["errors"].append(f"{p}: {msg}")
    for p, ds in dangling.items():
        for t in sorted(ds):
            out["warnings"].append(f"{p}: link to unknown file {t}")
    sm_rels = set(l[len(BASE):] or "index.html" for l in all_locs)
    not_in_sm = [p for p in link_pages if p not in sm_rels]
    if not_in_sm:
        out["warnings"].append(f"pages not in any sitemap: {not_in_sm[:20]} (total {len(not_in_sm)})")

    long_titles = [p for p in idx_pages if info[p]["title_len"] > 60]
    if long_titles:
        out["warnings"].append(f"titles longer than 60 chars: {len(long_titles)}/{len(idx_pages)}")

    out["summary"] = {
        "sitemap_files": {k: {"count": v.get("url_count"), "kind": v.get("kind"), "valid": v.get("valid")} for k, v in out["sitemaps"].items()},
        "urls_in_urlsets": len(all_locs), "unique_urls_in_urlsets": len(set(all_locs)),
        "html_pages": len(pages), "indexable_pages": len(idx_pages),
        "error_count": len(out["errors"]), "warning_count": len(out["warnings"]),
        "orphans": orphans, "unreachable": unreachable,
        "max_depth": max(depth.values()) if depth else 0,
        "inbound_one_pages": sum(1 for p in link_pages if len(inbound.get(p, ())) == 1),
        "duplicate_titles": len(tdup), "duplicate_descriptions": len(ddup), "duplicate_h1": len(h1dup),
        "title_len_gt60": len(long_titles), "title_len_avg": round(sum(info[p]["title_len"] for p in idx_pages) / len(idx_pages), 1),
        "missing_desc": sum(1 for p in idx_pages if not info[p]["desc"]),
        "noindex_pages": [p for p in pages if info[p]["robots"] and "noindex" in info[p]["robots"].lower()],
    }
    out["pages"] = {p: {k: v for k, v in info[p].items() if k not in ("desc",)} | {"inbound": len(inbound.get(p, ())), "depth": depth.get(p)} for p in pages}
    out["inbound_counts"] = {p: len(inbound.get(p, ())) for p in link_pages}
    out["orphans"] = orphans

    print(json.dumps(out["summary"], ensure_ascii=False, indent=1))
    if out["errors"]:
        print("\nERRORS:")
        for e in out["errors"][:80]:
            print(" -", e)
    if out["warnings"]:
        print("\nWARNINGS:")
        for w in out["warnings"][:30]:
            print(" -", w)
    print(f"\nRESULT: {'PASS' if not out['errors'] else 'FAIL'} (errors={len(out['errors'])}, warnings={len(out['warnings'])})")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    return 0 if not out["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
