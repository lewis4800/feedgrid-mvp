#!/usr/bin/env python3
"""Add same-state cross links across the 4 pSEO calculator sets (idempotent).

Every state page currently gets exactly ONE internal inbound link (its own 50-state hub).
This adds a "More {State} calculators" block before </main> linking to the other 3 sets
for the same state + the sibling hubs, so each of the 208 pages gains 3 contextual inbound
links from sibling pages and crawlers reach every set from any state page.

Usage: python3 tools/add_state_crosslinks.py [--dry-run]
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETS = {
    "states": ("-llc-vs-scorp-tax-calculator.html", "states/index.html",
               "{name} LLC vs S-Corp tax calculator"),
    "states-mortgage": ("-mortgage-extra-payment-calculator.html", "states-mortgage/index.html",
                        "{name} mortgage extra payment &amp; property tax calculator"),
    "states-airbnb": ("-airbnb-str-tax-calculator.html", "states-airbnb/index.html",
                      "{name} Airbnb STR tax &amp; depreciation calculator"),
    "states-renovation": ("-home-renovation-cost-calculator.html", "states-renovation/index.html",
                          "{name} home renovation cost &amp; ROI calculator"),
}
HUB_LABEL = {
    "states": "LLC vs S-Corp",
    "states-mortgage": "Mortgage payoff",
    "states-airbnb": "Airbnb STR tax",
    "states-renovation": "Home renovation",
}
MARK_START = "<!-- state-crosslinks:start -->"
MARK_END = "<!-- state-crosslinks:end -->"
BLOCK_RE = re.compile(r"[ \t]*" + re.escape(MARK_START) + r".*?" + re.escape(MARK_END) + r"\n?", re.S)


def state_name(slug):
    if slug == "district-of-columbia":
        return "District of Columbia"
    return " ".join(w.capitalize() for w in slug.split("-"))


def build_block(set_key, slug):
    name = state_name(slug)
    links = []
    for other, (suffix, _hub, label) in SETS.items():
        if other == set_key:
            continue
        href = f"../{other}/{slug}{suffix}"
        links.append(f'<a href="{href}">{label.format(name=name)}</a>')
    hubs = " &middot; ".join(
        f'<a href="../{hub}">{HUB_LABEL[k]}</a>'
        for k, (_s, hub, _l) in SETS.items()
    )
    return (
        f"    {MARK_START}\n"
        f'    <section class="state-crosslinks" aria-label="More {name} calculators" style="margin:26px 0 8px;padding:18px 20px;border:1px solid var(--rule,#D6D1C9);border-radius:12px;background:var(--panel,#EBE8E0)">\n'
        f'      <h2 style="margin:0 0 8px;font-size:13.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--accent,#3B3A7A)">More {name} calculators</h2>\n'
        f'      <p style="margin:0;font-size:14.5px;line-height:1.7">{" &middot; ".join(links)}</p>\n'
        f'      <p style="margin:8px 0 0;font-size:13px;color:var(--muted,#5F6070)">All 50 states: {hubs}</p>\n'
        f"    </section>\n"
        f"    {MARK_END}\n"
    )


def main():
    dry = "--dry-run" in sys.argv
    slugs = sorted(
        f[: -len(SETS["states"][0])]
        for f in os.listdir(os.path.join(ROOT, "states"))
        if f.endswith(SETS["states"][0])
    )
    changed = 0
    total = 0
    for set_key, (suffix, _hub, _label) in SETS.items():
        folder = os.path.join(ROOT, set_key)
        for slug in slugs:
            path = os.path.join(folder, slug + suffix)
            if not os.path.isfile(path):
                raise SystemExit(f"missing {path}")
            html = open(path, encoding="utf-8").read()
            total += 1
            block = build_block(set_key, slug)
            if MARK_START in html:
                new = BLOCK_RE.sub(block, html, count=1)
                if new == html:
                    continue
            else:
                m = list(re.finditer(r"\n  </main>", html))
                if not m:
                    raise SystemExit(f"no </main> in {path}")
                pos = m[-1].start() + 1  # after the newline, before "  </main>"
                new = html[:pos] + block + "\n" + html[pos:]
            if new != html:
                changed += 1
                if not dry:
                    open(path, "w", encoding="utf-8").write(new)
    print(f"pages scanned: {total} | pages changed: {changed} | states: {len(slugs)} | dry_run={dry}")


if __name__ == "__main__":
    main()
