#!/usr/bin/env python3
"""
KoraKit Lab free-calculator site — SEO meta repair / completion pass (2026-12-21).

1. Trims <meta name="description"> to <= 160 visible characters (sentence boundary first,
   otherwise word boundary with an ellipsis and balanced parentheses).
2. Fixes the garbled <meta name="twitter:description"> on the 51 states/* LLC-vs-S-Corp
   pages (template bug: desc[:160] concatenated with the twitter tail) — sets it to the
   clean trimmed description.
3. Adds og:image:width (1200), og:image:height (630), og:image:alt and twitter:image:alt
   to every page that has og:image but is missing them.
4. Gives privacy.html the metadata it was missing: description, robots, canonical, icon,
   Open Graph, Twitter card, JSON-LD (WebPage).
5. Refreshes <lastmod> in sitemap.xml to 2026-12-21.

Idempotent. Run from repo root:  python3 tools/fix_seo_meta.py [--dry]
"""
import os, re, sys, html, json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
DRY = '--dry' in sys.argv
SITE = 'https://lewis4800.github.io/feedgrid-mvp/'
LASTMOD = '2026-12-21'

PRIVACY_DESC = ('KoraKit Lab Chrome extension privacy policy: no data collection or sale, '
                'local-only storage, and license checks through Gumroad. Contact polo4800@gmail.com.')
PRIVACY_OG_TITLE = 'Privacy Policy — KoraKit Lab Chrome Extensions'


def sitemap_files():
    sm = open('sitemap.xml', encoding='utf-8').read()
    out = []
    for loc in re.findall(r'<loc>(.*?)</loc>', sm):
        rel = loc[len(SITE):]
        out.append('index.html' if rel == '' else rel)
    return out


def trim_desc(raw, maxlen=160):
    """Return a shortened HTML-escaped meta description, or None if already short enough."""
    vis = html.unescape(raw)
    if len(vis) <= maxlen:
        return None
    prot = re.sub(r'\b(vs|U\.S|e\.g|i\.e|Inc|No|Mr|Mrs|Dr|St|approx)\.',
                  lambda m: m.group(0).replace('.', '\u2024'), vis)
    parts = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9$“(])', prot)
    acc = ''
    for p in parts:
        p = p.replace('\u2024', '.')
        cand = (acc + ' ' + p).strip() if acc else p
        if len(cand) <= maxlen:
            acc = cand
        else:
            break
    if len(acc) >= 110:
        return html.escape(acc, quote=True)
    cut = vis[:maxlen - 3]
    cut = cut[:cut.rfind(' ')].rstrip(' ,;:—–-&·')
    # balance parentheses: if an unclosed '(' remains, cut back to just before it
    while cut.count('(') > cut.count(')'):
        i = cut.rfind('(')
        if i < 40:
            break
        cut = cut[:i].rstrip(' ,;:—–-&·(')
    cut = cut.rstrip('.,;:—–-&·')
    return html.escape(cut + '…', quote=True)


def fix_meta(f, s):
    stats = {'desc_trim': 0, 'tw_fix': 0, 'og_ext': 0}

    # 1. meta description trim + 2. states twitter:description
    m = re.search(r'(<meta name="description" content=")([^"]*)(" />)', s)
    new_desc = None
    if m:
        trimmed = trim_desc(m.group(2))
        if trimmed is not None:
            s = s[:m.start(2)] + trimmed + s[m.end(2):]
            new_desc = trimmed
            stats['desc_trim'] += 1
        else:
            new_desc = m.group(2)
    if f.startswith('states/') and not f.endswith('index.html') and new_desc is not None:
        tm = re.search(r'<meta name="twitter:description" content="([^"]*)" />', s)
        if tm and (tm.group(1) != new_desc):
            s = s[:tm.start(1)] + new_desc + s[tm.end(1):]
            stats['tw_fix'] += 1

    # 3. og:image extras
    if 'og:image:width' not in s:
        om = re.search(r'(<meta property="og:image" content="[^"]+" />\n)', s)
        if om:
            tt = re.search(r'<title>(.*?)</title>', s, re.S)
            alt = html.escape(html.unescape(tt.group(1).strip()), quote=True) if tt else 'KoraKit Lab'
            add = (om.group(1)
                   + '<meta property="og:image:width" content="1200" />\n'
                   + '<meta property="og:image:height" content="630" />\n'
                   + '<meta property="og:image:alt" content="%s" />\n' % alt)
            s = s[:om.start(1)] + add + s[om.end(1):]
            stats['og_ext'] += 1
    if 'twitter:image:alt' not in s:
        tm = re.search(r'(<meta name="twitter:image" content="[^"]+" />\n)', s)
        if tm:
            tt = re.search(r'<title>(.*?)</title>', s, re.S)
            alt = html.escape(html.unescape(tt.group(1).strip()), quote=True) if tt else 'KoraKit Lab'
            add = tm.group(1) + '<meta name="twitter:image:alt" content="%s" />\n' % alt
            s = s[:tm.start(1)] + add + s[tm.end(1):]
            stats['og_ext'] += 1
    return s, stats


def fix_privacy(s):
    if 'name="description"' in s:
        return s, False
    esc = html.escape(PRIVACY_DESC, quote=True)
    ld = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": PRIVACY_OG_TITLE,
        "url": SITE + 'privacy.html',
        "description": PRIVACY_DESC,
        "inLanguage": "en",
        "dateModified": LASTMOD,
        "isPartOf": {"@type": "WebSite", "name": "KoraKit Lab", "url": SITE + 'kits.html'},
        "publisher": {"@type": "Organization", "name": "KoraKit Lab", "url": SITE + 'kits.html'},
    }
    block = (
        '  <meta name="description" content="%s" />\n'
        '  <meta name="keywords" content="KoraKit Lab privacy policy, Chrome extension privacy, no data collection, local storage, Gumroad license verification" />\n'
        '  <meta name="author" content="KoraKit Lab" />\n'
        '  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1" />\n'
        '  <meta name="theme-color" content="#F7F3E9" />\n'
        '  <link rel="canonical" href="%sprivacy.html" />\n'
        '  <link rel="icon" href="assets/favicon.svg" type="image/svg+xml" />\n'
        '  <meta property="og:type" content="website" />\n'
        '  <meta property="og:site_name" content="KoraKit Lab" />\n'
        '  <meta property="og:locale" content="en_US" />\n'
        '  <meta property="og:title" content="%s" />\n'
        '  <meta property="og:description" content="%s" />\n'
        '  <meta property="og:url" content="%sprivacy.html" />\n'
        '  <meta property="og:image" content="%sassets/korakit-og.png" />\n'
        '  <meta property="og:image:width" content="1200" />\n'
        '  <meta property="og:image:height" content="630" />\n'
        '  <meta property="og:image:alt" content="%s" />\n'
        '  <meta name="twitter:card" content="summary_large_image" />\n'
        '  <meta name="twitter:title" content="%s" />\n'
        '  <meta name="twitter:description" content="%s" />\n'
        '  <meta name="twitter:image" content="%sassets/korakit-og.png" />\n'
        '  <meta name="twitter:image:alt" content="%s" />\n'
        '  <script type="application/ld+json">\n%s\n  </script>\n'
    ) % (esc, SITE, PRIVACY_OG_TITLE, esc, SITE, SITE, PRIVACY_OG_TITLE,
         PRIVACY_OG_TITLE, esc, SITE, PRIVACY_OG_TITLE,
         json.dumps(ld, ensure_ascii=False))
    anchor = '  <title>Privacy Policy — KoraKit Lab Chrome Extensions</title>\n'
    if anchor not in s:
        raise SystemExit('privacy title anchor not found')
    s = s.replace(anchor, anchor + block, 1)
    return s, True


def main():
    files = sitemap_files()
    tot = {'desc_trim': 0, 'tw_fix': 0, 'og_ext': 0, 'privacy': 0, 'touched': 0}
    for f in files:
        if not os.path.exists(f):
            print('MISSING', f); continue
        s = open(f, encoding='utf-8').read()
        orig = s
        if f == 'privacy.html':
            s, done = fix_privacy(s)
            tot['privacy'] += int(done)
        s, st = fix_meta(f, s)
        for k, v in st.items():
            tot[k] += v
        if s != orig:
            tot['touched'] += 1
            if not DRY:
                open(f, 'w', encoding='utf-8').write(s)
    # 5. sitemap lastmod
    sm = open('sitemap.xml', encoding='utf-8').read()
    sm2 = re.sub(r'<lastmod>[^<]+</lastmod>', '<lastmod>%s</lastmod>' % LASTMOD, sm)
    if sm2 != sm and not DRY:
        open('sitemap.xml', 'w', encoding='utf-8').write(sm2)
    print('pages:', len(files), 'touched:', tot['touched'], tot)
    if DRY:
        print('(dry run — nothing written)')


if __name__ == '__main__':
    main()
