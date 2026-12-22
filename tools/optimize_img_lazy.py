#!/usr/bin/env python3
"""Add loading="lazy" to below-the-fold CTA preview images (2026-12-22 SEO/perf pass).

All 231 <img> tags on the site are the 640x480 kit preview inside the CTA block
(below the calculator results), already carrying width/height + decoding="async"
(no CLS). None had loading="lazy", so the browser fetched them eagerly on every
page view. This adds loading="lazy" without touching anything else.

Idempotent. Run from repo root:  python3 tools/optimize_img_lazy.py [--dry]
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
DRY = "--dry" in sys.argv
SKIP_DIRS = {".git", "screenshots", "assets", "tools", "node_modules"}


def main():
    pages = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.endswith(".html"):
                pages.append(os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, "/"))
    pages.sort()
    changed_pages = 0
    changed_imgs = 0
    for p in pages:
        s = open(p, encoding="utf-8").read()

        def repl(m):
            nonlocal_cnt[0] += 1
            tag = m.group(0)
            if "loading=" in tag:
                return tag
            if 'decoding="async"' in tag:
                return tag.replace('decoding="async"', 'loading="lazy" decoding="async"', 1)
            return tag[:-2].rstrip() + ' loading="lazy" />' if tag.endswith("/>") else tag[:-1] + ' loading="lazy">'

        nonlocal_cnt = [0]
        new = re.sub(r"<img\b[^>]*>", repl, s)
        if nonlocal_cnt[0]:
            changed_pages += 1
            changed_imgs += nonlocal_cnt[0]
            if DRY:
                print("~ %s (+%d img)" % (p, nonlocal_cnt[0]))
            else:
                with open(p, "w", encoding="utf-8", newline="\n") as f:
                    f.write(new)
    print("img lazy: pages=%d imgs=%d" % (changed_pages, changed_imgs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
