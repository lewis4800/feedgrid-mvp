#!/usr/bin/env python3
"""Build split sitemaps + sitemap index from sitemap.xml (single source of truth).

Outputs (all at the repo root):
  sitemap-core.xml   - hub + root calculators (homepage, kits.html, 23 calculators, privacy)
  sitemap-states.xml - 4 x 52 US-state pSEO calculator pages (208 URLs)
  sitemap-index.xml  - sitemap index referencing sitemap-core.xml and sitemap-states.xml

sitemap.xml itself is left untouched (234 URLs) so any consumer of the old URL keeps working.
Each split sitemap keeps the <url> blocks exactly as they appear in sitemap.xml.

Usage: python3 tools/build_sitemaps.py
"""
import os
import re
import datetime
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://lewis4800.github.io/feedgrid-mvp/"
URL_BLOCK_RE = re.compile(r"[ \t]*<url>.*?</url>\n?", re.S)


def main():
    src = os.path.join(ROOT, "sitemap.xml")
    raw = open(src, encoding="utf-8").read()
    root = ET.fromstring(raw)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [u.find("s:loc", ns).text.strip() for u in root.findall("s:url", ns)]

    blocks = URL_BLOCK_RE.findall(raw)
    if len(blocks) != len(locs):
        raise SystemExit(f"url block count {len(blocks)} != loc count {len(locs)}")
    pairs = list(zip(locs, blocks))

    core = [(l, b) for l, b in pairs if not l.startswith(BASE + "states")]
    states = [(l, b) for l, b in pairs if l.startswith(BASE + "states")]
    if len(core) + len(states) != len(pairs):
        raise SystemExit("split mismatch")

    header = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    footer = "</urlset>\n"

    def write_urlset(name, items):
        out = header + "".join(b if b.endswith("\n") else b + "\n" for _, b in items) + footer
        with open(os.path.join(ROOT, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
        r = ET.fromstring(out)
        n = len(r.findall("s:url", ns))
        assert n == len(items), (name, n, len(items))
        print(f"{name}: {n} urls, {len(out.encode())} bytes")

    write_urlset("sitemap-core.xml", core)
    write_urlset("sitemap-states.xml", states)

    lastmods = [u.find("s:lastmod", ns).text.strip() for u in root.findall("s:url", ns) if u.find("s:lastmod", ns) is not None]
    lastmod = max(lastmods) if lastmods else datetime.date.today().isoformat()

    index = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for name in ("sitemap-core.xml", "sitemap-states.xml"):
        index += ["  <sitemap>", f"    <loc>{BASE}{name}</loc>", f"    <lastmod>{lastmod}</lastmod>", "  </sitemap>"]
    index.append("</sitemapindex>")
    out = "\n".join(index) + "\n"
    with open(os.path.join(ROOT, "sitemap-index.xml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    r = ET.fromstring(out)
    print(f"sitemap-index.xml: {len(r.findall('s:sitemap', ns))} children, lastmod {lastmod}")
    print(f"total urls covered: {len(core) + len(states)} (core {len(core)} + states {len(states)})")


if __name__ == "__main__":
    main()
