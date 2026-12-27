#!/usr/bin/env python3
"""
KoraKit Lab conversion triggers — 2026-12-25 (idempotent).

HISTORICAL — one-off 2026-12-20~27 launch-sale wave script. The sale ended 2026-12-27;
the static sale copy was retired on 2026-12-28 by tools/retire_launch_sale_2026_12_28.py.
Do not rerun: its offer tables still hold the sale-era prices.

Brings yesterday's Etsy + Payhip printable bonus workbooks, the two high-ticket
bundles ($49 / $149) and the Dec 27 launch-sale deadline onto the free hub, right
under the calculator result:

  1) every one of the 23 root calculators (#resCta)
       - sale clock chip: "70% Launch Sale ends Dec 27 · N days left · FIRST10 ..."
         (N is computed in the browser in KST calendar days; chip retires with .sale-only)
       - bundle upsell row -> Bundle A $49 (Etsy / Whop) + Bundle B $149 (Etsy / Whop);
         the lead line flips to "This kit is in Bundle A" when the page's kit is one
         of Bundle A's 26 workbooks.
  2) the 6 calculators whose kit ships a Printable Bonus Workbook
     (kit-55 -> 401k / debt / mortgage, kit-57 -> wedding, kit-58 -> renovation,
      kit-42 -> airbnb STR tax):
       - "BONUS INCLUDED — 17-page Printable Companion Workbook (PDF) ..." block in
         #resCta and in the guide CTA card, with Etsy + Payhip links (the two stores
         where the PDF is attached, verified 2026-12-24).
  3) the top launch bar on those pages + kits.html + index.html: (… ends Dec 27 · [N days left])
  4) kits.html: #bonus-pdfs strip + "Bonus" line on the kit-55/57/58/42 cards
  5) index.html: hero bonus line
  6) llms.txt: bonus workbooks note

Every new marketplace anchor carries the repo's 5-part UTM
(utm_source · utm_medium · utm_campaign · utm_content · utm_term).

Run from the repo root:   python3 tools/apply_conversion_triggers_2026_12_25.py [--dry]
"""
import os
import re
import sys
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
DRY = '--dry' in sys.argv

SOURCE = 'korakit_calc'
SALE_END = '2026-12-27'
MARK = 'conv triggers 2026-12-25'

# ---------------------------------------------------------------- bundles
ETSY_A = 'https://korakitlab.etsy.com/listing/4646692331'
ETSY_B = 'https://korakitlab.etsy.com/listing/4646689910'
WHOP_A = 'https://whop.com/korakit-lab/ultimate-all-in-one-small-business-tax-os-2026-2027/'
WHOP_B = 'https://whop.com/korakit-lab/agency-bookkeeper-accountant-white-label-client-vault/'

# Bundle A — 26 workbooks (deliverables/korakit-lab-high-ticket-2026-12-23/LISTINGS_PACK.md)
BUNDLE_A_KITS = {'56', '20', '40', '46', '42', '22', '62', '63', '64', '65',
                 '04', '33', '41', '44', '48', '47', '49', '50',
                 '43', '51', '59', '60', '61', '52', '53', '54'}

# ---------------------------------------------------------------- bonus workbooks (2026-12-24)
# verified: deliverables/etsy-printable-bonuses-2026-12-24/VERIFICATION.md
BONUS = {
    '55': dict(pages=17, worksheets=12, checklists=3,
               etsy='https://korakitlab.etsy.com/listing/4644030847', payhip='https://payhip.com/b/bHxUR'),
    '57': dict(pages=20, worksheets=12, checklists=6,
               etsy='https://korakitlab.etsy.com/listing/4644141598', payhip='https://payhip.com/b/V4C9I'),
    '58': dict(pages=16, worksheets=10, checklists=4,
               etsy='https://korakitlab.etsy.com/listing/4644142674', payhip='https://payhip.com/b/GnwaR'),
    '42': dict(pages=15, worksheets=10, checklists=3,
               etsy='https://korakitlab.etsy.com/listing/4643172770', payhip='https://payhip.com/b/0I467'),
}

CSS = """
  /* """ + MARK + """ */
  .res-cta .rc-clock{display:block;width:fit-content;max-width:100%;margin:0 0 8px;padding:4px 10px;border-radius:999px;background:#2B1A05;color:#FFD666;font-size:11px;font-weight:800;line-height:1.4;letter-spacing:.01em}
  .res-cta .rc-clock b{font-family:var(--mono);font-weight:800;color:#FFF3C4}
  .res-cta .rc-bonus{display:block;margin:10px 0 0;padding:9px 11px;border-radius:8px;background:#FFF7DB;border:1px solid #E9C46A;font-size:12.5px;line-height:1.42;color:var(--ink)}
  .res-cta .rc-bonus b{font-weight:800}
  .res-cta .rc-bonus a{color:var(--accent2);font-weight:700}
  .res-cta .rc-bundle{display:flex;flex-wrap:wrap;align-items:center;gap:6px 7px;margin:10px 0 0;padding:8px 10px;border-radius:8px;background:#EEF3F5;border:1px dashed #93A3A8;font-size:12.5px;line-height:1.35;color:var(--ink)}
  .res-cta .rc-bundle .rcb-t{font-weight:800}
  .res-cta .rc-bundle a{display:inline-block;background:#fff;border:1px solid var(--rule);border-radius:999px;padding:3px 9px;text-decoration:none;color:var(--accent2);font-weight:700}
  .res-cta .rc-bundle a b{font-family:var(--mono);font-weight:800;color:var(--ink)}
  .res-cta .rc-bundle .rcb-w{flex-basis:100%;font-size:11px;color:var(--muted)}
  .res-cta .rc-bundle .rcb-w a{display:inline;padding:0;border:0;background:none;text-decoration:underline}
  .cta-main .cta-bonus{display:block;margin:2px 0 0;padding:7px 10px;border-radius:8px;background:#FFF7DB;border:1px solid #E9C46A;font-size:12.5px;line-height:1.42;color:var(--ink)}
  .cta-main .cta-bonus b{font-weight:800}
  .cta-main .cta-bonus a{color:var(--accent2);font-weight:700}
  @media (max-width:560px){ .res-cta .rc-clock{font-size:10.5px} }
"""

CLOCK_JS = """<script>
/* """ + MARK + """ — launch-sale urgency clock: KST calendar days to Dec 27, 2026 */
(function(){var els=document.querySelectorAll('[data-sale-days]');if(!els.length)return;var end=Date.parse('2026-12-27T23:59:59+09:00'),now=Date.now();if(now>end){Array.prototype.forEach.call(els,function(e){e.textContent='sale ended';});return;}var k=new Date(now+9*3600000),today=Date.UTC(k.getUTCFullYear(),k.getUTCMonth(),k.getUTCDate()),d=Math.round((Date.UTC(2026,11,27)-today)/86400000),t=d<=0?'last day':(d===1?'1 day left':d+' days left');Array.prototype.forEach.call(els,function(e){e.textContent=t;});})();
</script>
"""


# ---------------------------------------------------------------- helpers
def utm(url, campaign, content, term, source=SOURCE, medium='web'):
    p = urlsplit(url)
    q = dict(parse_qsl(p.query, keep_blank_values=True))
    q['utm_source'] = source
    q['utm_medium'] = medium
    q['utm_campaign'] = campaign
    q['utm_content'] = content
    q['utm_term'] = term
    return urlunsplit((p.scheme, p.netloc, p.path or '/', urlencode(list(q.items())), p.fragment))


def esc(u):
    return u.replace('&', '&amp;')


def A(url, campaign, content, term, label, source=SOURCE):
    return ('<a href="%s" target="_blank" rel="noopener">%s</a>'
            % (esc(utm(url, campaign, content, term, source=source)), label))


def clock_html():
    return ('<p class="rc-clock sale-only">&#9203; 70% Launch Sale ends <b>Dec 27</b> &middot; '
            '<b data-sale-days>2 days left</b> &mdash; FIRST10 code on Payhip, Gumroad &amp; Ko-fi '
            '&middot; Etsy sale auto-applied</p>')


def bonus_html(kit, campaign, term, where):
    b = BONUS[kit]
    lead = 'BONUS INCLUDED &mdash;' if where == 'result' else 'Bonus included:'
    links = ('Free with your spreadsheet on %s &amp; %s &mdash; attached to your download, no signup.'
             % (A(b['etsy'], campaign, 'result_bonus', term, 'Etsy'),
                A(b['payhip'], campaign, 'result_bonus', term, 'Payhip'))) if where == 'result' else \
            ('Free with your %s or %s download.' % (
                A(b['etsy'], campaign, 'guide_bonus', term, 'Etsy'),
                A(b['payhip'], campaign, 'guide_bonus', term, 'Payhip')))
    cls = 'rc-bonus' if where == 'result' else 'cta-bonus'
    return ('<p class="%s">&#127873; <b>%s %d-page Printable Companion Workbook (PDF)</b> &mdash; '
            '%d fill-in worksheets + %d checklists, US Letter, print at 100%%. %s</p>'
            % (cls, lead, b['pages'], b['worksheets'], b['checklists'], links))


def bundle_html(kit, campaign, term):
    in_a = kit in BUNDLE_A_KITS
    lead = ('<span class="rcb-t">Get the whole stack &mdash; this kit is in Bundle A (26 workbooks, '
            '<b>$49</b> <s>$129</s>):</span>') if in_a else \
           ('<span class="rcb-t">Need the whole stack?</span>')
    a = (A(ETSY_A, campaign, 'result_bundle_a', term, 'Bundle A &middot; 26 workbooks &middot; $49 &rarr;')
         + ' ' + A(WHOP_A, campaign, 'result_bundle_a_whop', term, 'Whop'))
    b = (A(ETSY_B, campaign, 'result_bundle_b', term, 'Bundle B &middot; 62 workbooks &middot; $149 &rarr;')
         + ' ' + A(WHOP_B, campaign, 'result_bundle_b_whop', term, 'Whop'))
    note = ('<span class="rcb-w">launch prices (regular $129 / $349) &middot; '
            '<a href="./kits.html#high-ticket">compare both bundles &rarr;</a></span>')
    return '<div class="rc-bundle">%s %s %s %s</div>' % (lead, a, b, note)


# ---------------------------------------------------------------- calculators
def patch_calc(path):
    s = open(path, encoding='utf-8').read()
    orig = s
    if MARK in s:
        return ('skip (already patched)')
    m = re.search(r'utm_campaign=([a-z0-9_]+)', s)
    t = re.search(r'utm_term=([a-z0-9-]+)', s)
    kit_m = re.search(r'<div class="rc-k">.*?N&deg;(\w+)', s, re.S)
    assert m and t and kit_m, path
    campaign, term, kit = m.group(1), t.group(1), kit_m.group(1)
    assert kit in KITS, (path, kit)

    # 1) CSS
    assert '</style>' in s
    s = s.replace('</style>', CSS + '</style>', 1)

    # 2) #resCta: clock after rc-price, bonus + bundle after rc-trust
    i = s.find('id="resCta"')
    j = s.find('<div class="stat-row"', i)
    if j < 0:
        j = s.find('</section>', i)
    blk = s[i:j]
    pm = re.search(r'<p class="rc-price[^"]*"[^>]*>.*?</p>', blk, re.S)
    assert pm, path + ' rc-price'
    blk = blk[:pm.end()] + '\n          ' + clock_html() + blk[pm.end():]
    tm = re.search(r'<p class="rc-trust">.*?</p>', blk, re.S)
    assert tm, path + ' rc-trust'
    add = ''
    if kit in BONUS:
        add += '\n          ' + bonus_html(kit, campaign, term, 'result')
    add += '\n          ' + bundle_html(kit, campaign, term)
    blk = blk[:tm.end()] + add + blk[tm.end():]
    s = s[:i] + blk + s[j:]

    # 3) guide CTA card: bonus line after cta-trust
    if kit in BONUS:
        gi = s.find('<div class="cta cta-main">')
        gj = s.find('<div class="cta">', gi)
        gblk = s[gi:gj]
        gm = re.search(r'<p class="cta-trust">.*?</p>', gblk, re.S)
        assert gm, path + ' cta-trust'
        gblk = gblk[:gm.end()] + '\n          ' + bonus_html(kit, campaign, term, 'guide') + gblk[gm.end():]
        s = s[:gi] + gblk + s[gj:]

    # 4) top launch bar: days-left span after "ends Dec 27"
    bi = s.find('<div id="launch-special-bar"')
    bj = s.find('</div>', bi)
    bar = s[bi:bj]
    assert 'ends Dec 27):' in bar, path + ' bar'
    bar = bar.replace('ends Dec 27):', 'ends Dec 27 &middot; <span data-sale-days>2 days left</span>):', 1)
    s = s[:bi] + bar + s[bj:]

    # 5) clock script before </body>
    assert '</body>' in s
    s = s.replace('</body>', CLOCK_JS + '</body>', 1)

    assert s != orig
    if not DRY:
        open(path, 'w', encoding='utf-8').write(s)
    return 'patched kit N°%s (%s)' % (kit, 'bonus+bundle+clock' if kit in BONUS else 'bundle+clock')


KITS = None  # loaded lazily from tools/apply_funnel_boost.py


def load_kits():
    global KITS
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import importlib.util
    spec = importlib.util.spec_from_file_location('fb', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'apply_funnel_boost.py'))
    fb = importlib.util.module_from_spec(spec)
    # apply_funnel_boost runs main at import? No — guard with __name__ check: run module namespace only
    spec.loader.exec_module(fb)
    KITS = fb.KITS


# ---------------------------------------------------------------- kits.html
BONUS_CARDS = {
    'kit-55-finance': ('55', 17, 12, 3),
    'kit-57-wedding': ('57', 20, 12, 6),
    'kit-58-renovation': ('58', 16, 10, 4),
    'kit-42': ('42', 15, 10, 3),
}


def patch_kits():
    path = 'kits.html'
    s = open(path, encoding='utf-8').read()
    if MARK in s:
        return 'skip (already patched)'
    orig = s
    c, term, src = 'hub_catalog', 'kits', 'korakit_hub'

    def hu(url, content, label):
        return A(url, c, content, term, label, source=src)

    # CSS
    css_add = ("""
    /* """ + MARK + """ */
    .card .bonus-link { font-size: 11.5px; font-weight: 800; color: #8A4A12; background: #FFF7DB; border: 1px solid #E9C46A; border-radius: 8px; padding: 5px 8px; }
    .card .bonus-link a { color: var(--accent); text-decoration: none; border-bottom: 1px dotted rgba(56, 189, 248, .55); }
""")
    anchor = "    .card .calc-link a:hover { border-bottom-style: solid; }\n"
    assert anchor in s
    s = s.replace(anchor, anchor + css_add, 1)

    # sale bar clock
    old_bar = '<b>70% OFF &mdash; first 10 buyers only, ends Dec 27:</b>'
    assert old_bar in s
    s = s.replace(old_bar, '<b>70% OFF &mdash; first 10 buyers only, ends Dec 27 (<span data-sale-days>2 days left</span>):</b>', 1)

    # bonus strip right after the #high-ticket section
    hi = s.find('<section id="high-ticket"')
    he = s.find('</section>', hi)
    assert hi > 0 and he > hi
    strip = """
<section id="bonus-pdfs" aria-label="Printable bonus workbooks" style="margin:14px 0 0;padding:14px 18px;border-radius:14px;background:#FFF7DB;border:1px solid #E9C46A">
  <div style="font:800 11px Inter,system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#8A4A12">&#127873; NEW &middot; PRINTABLE BONUS WORKBOOKS &mdash; FREE WITH 4 KITS</div>
  <p style="margin:6px 0 0;font:600 14px/1.55 Inter,system-ui,sans-serif;color:#17191C">N&deg;55, N&deg;57, N&deg;58 and N&deg;42 now ship with a <b>15&ndash;20 page Printable Companion Workbook (PDF, US Letter)</b> &mdash; fill-in worksheets and checklists to print and write by hand. Attached to your download on """ + hu(BONUS['55']['etsy'], 'bonus_strip', 'Etsy') + """ and """ + hu(BONUS['55']['payhip'], 'bonus_strip', 'Payhip') + """ at no extra cost when you buy any of the four kits there.</p>
  <p style="margin:6px 0 0;font:700 13px/1.6 Inter,system-ui,sans-serif;color:#17191C">
    <a href="#kit-55-finance" style="color:#A8452A">N&deg;55 Personal Finance &mdash; 17 pages</a> &middot;
    <a href="#kit-57-wedding" style="color:#A8452A">N&deg;57 Wedding &amp; Event &mdash; 20 pages</a> &middot;
    <a href="#kit-58-renovation" style="color:#A8452A">N&deg;58 Home Renovation &mdash; 16 pages</a> &middot;
    <a href="#kit-42" style="color:#A8452A">N&deg;42 Short-Term Rental Tax &mdash; 15 pages</a>
  </p>
</section>"""
    s = s[:he + len('</section>')] + strip + s[he + len('</section>'):]

    # card bonus lines
    for cid, (kit, pages, ws, ck) in BONUS_CARDS.items():
        am = re.search(r'<article class="card" id="%s".*?</article>' % re.escape(cid), s, re.S)
        assert am, cid
        card = am.group(0)
        assert 'bonus-link' not in card
        sm = re.search(r'<p class="spec">.*?</p>', card, re.S)
        assert sm, cid + ' spec'
        line = ('\n          <p class="bonus-link">&#127873; Bonus: %d-page Printable Companion Workbook (PDF) '
                '&mdash; %d worksheets + %d checklists, free with your Etsy or Payhip download</p>'
                % (pages, ws, ck))
        newcard = card[:sm.end()] + line + card[sm.end():]
        s = s.replace(card, newcard, 1)

    # clock script before </body>
    assert '</body>' in s
    s = s.replace('</body>', CLOCK_JS + '</body>', 1)

    assert s != orig
    if not DRY:
        open(path, 'w', encoding='utf-8').write(s)
    return 'patched (bonus strip + 4 cards + clock)'


# ---------------------------------------------------------------- index.html
def patch_index():
    path = 'index.html'
    s = open(path, encoding='utf-8').read()
    if MARK in s:
        return 'skip (already patched)'
    orig = s
    old_bar = '<b>70% OFF &mdash; ends Dec 27:</b>'
    assert old_bar in s
    s = s.replace(old_bar, '<b>70% OFF &mdash; ends Dec 27 (<span data-sale-days>2 days left</span>):</b>', 1)

    lede_anchor = 'Instant download, one-time payment, no subscription.</p>'
    assert lede_anchor in s
    bonus_lede = ('\n    <p class="lede" style="margin-top:10px">&#127873; <b>New bonus:</b> N&deg;55, N&deg;57, N&deg;58 and N&deg;42 '
                  'now include a free <b>15&ndash;20 page Printable Companion Workbook (PDF)</b> &mdash; fill-in worksheets and '
                  'checklists you can print and write on. <a href="kits.html#bonus-pdfs">See the 4 bonus kits &rarr;</a> &middot; '
                  'whole library: Bundle A <b>$49</b> / Bundle B <b>$149</b> <a href="kits.html#high-ticket">&rarr;</a></p>')
    s = s.replace(lede_anchor, lede_anchor + bonus_lede, 1)
    assert '</body>' in s
    s = s.replace('</body>', CLOCK_JS + '</body>', 1)
    assert s != orig
    if not DRY:
        open(path, 'w', encoding='utf-8').write(s)
    return 'patched (sale clock + hero bonus lede)'


# ---------------------------------------------------------------- llms.txt
def patch_llms():
    path = 'llms.txt'
    s = open(path, encoding='utf-8').read()
    if 'Printable Companion Workbook' in s:
        return 'skip (already patched)'
    anchor = '- Delivery: instant download after checkout. No account, no subscription.\n'
    assert anchor in s
    add = ('- Bonus (2026-12-24): N\u00b055, N\u00b057, N\u00b058 and N\u00b042 include a free 15\u201320-page Printable Companion '
           'Workbook (PDF, US Letter \u2014 fill-in worksheets and checklists), attached to the download on Etsy and Payhip.\n')
    s = s.replace(anchor, anchor + add, 1)
    if not DRY:
        open(path, 'w', encoding='utf-8').write(s)
    return 'patched'


def main():
    load_kits()
    calcs = sorted(f for f in os.listdir('.') if f.endswith('-calculator.html'))
    assert len(calcs) == 23, len(calcs)
    for f in calcs:
        print('%-52s %s' % (f, patch_calc(f)))
    print('%-52s %s' % ('kits.html', patch_kits()))
    print('%-52s %s' % ('index.html', patch_index()))
    print('%-52s %s' % ('llms.txt', patch_llms()))


if __name__ == '__main__':
    main()
