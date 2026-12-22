#!/usr/bin/env python3
"""Final pass: kits 60-65 cards, counts, FAQ, JSON-LD for kits.html (2026-12-22)."""
import re
import json

P = 'kits.html'
s = open(P, encoding='utf-8').read()
orig_len = len(s)

# ---------- 1. head meta ----------
s = s.replace('<title>KoraKit Lab — 55 Digital Kits, 3 Chrome Extensions, 23 Tools</title>',
              '<title>KoraKit Lab — 62 Digital Kits, 3 Extensions, 23 Tools</title>')
s = s.replace('content="All 55 KoraKit Lab digital kits and 3 Chrome extensions (58 products) plus 23 free calculators: Etsy and Airbnb profit spreadsheets, tax, bookkeeping and more."',
              'content="All 62 KoraKit Lab digital kits and 3 live Chrome extensions (65 products) plus 23 free calculators: Etsy and Airbnb profit spreadsheets, tax, bookkeeping and more."')
s = s.replace('content="KoraKit Lab, 55 digital kits, free calculators,', 'content="KoraKit Lab, 62 digital kits, free calculators,')
s = s.replace('content="KoraKit Lab Shop — 55 Digital Kits, 3 Chrome Extensions &amp; 23 Free Calculators"',
              'content="KoraKit Lab Shop — 62 Digital Kits, 3 Chrome Extensions &amp; 23 Free Calculators"')
s = s.replace('content="55 digital kits and 3 Chrome extensions (58 products) plus 23 free calculators. Etsy and Airbnb profit spreadsheets, browser tools, K-beauty guides, creator hook vaults. Instant download from $7.90."',
              'content="62 digital kits and 3 live Chrome extensions (65 products) plus 23 free calculators. Launch Sale through Dec 27: 70% off top kits from $2.90. Excel &amp; Google Sheets, instant download."')
s = s.replace('content="KoraKit Lab — 55 practical digital kits and Chrome extensions, instant download from $7.90 to $29"',
              'content="KoraKit Lab — 62 practical digital kits and Chrome extensions, Launch Sale 70% off from $2.90 through Dec 27"')
s = s.replace('content="Every KoraKit Lab product in one place: 55 digital kits, 3 Chrome extensions (58 products) and 23 free interactive calculators. Instant download, $7.90–$29."',
              'content="Every KoraKit Lab product in one place: 62 digital kits, 3 live Chrome extensions (65 products) and 23 free interactive calculators. 70% launch sale from $2.90 through Dec 27."')
s = s.replace('content="KoraKit Lab product hub — 55 digital kits, 3 Chrome extensions and 23 free calculators"',
              'content="KoraKit Lab product hub — 62 digital kits, 3 Chrome extensions and 23 free calculators"')

# ---------- 2. ItemList JSON-LD: append 6 products, numberOfItems 66 ----------
new_products = [
    {"name": "Cleaning Business — Clients, Jobs, Quotes, Team & Profit OS (2026)", "description": "9-tab workbook (3,440 formulas): 12-card profit dashboard, client & recurring plan, job and time log, quotes, team hours & pay, invoice aging, 5 alerts and the What-If Scenario Studio.", "category": "Small Business & Agencies", "price": 3.87, "url": "https://payhip.com/b/VXxJY"},
    {"name": "Amazon KDP Royalty, Ads ACOS & Book Profit OS (2026)", "description": "9-tab workbook (1,849 formulas): royalty and KENP dashboard, book catalog, Amazon Ads ACOS, expenses and book profit, launch checklist and the What-If Scenario Studio.", "category": "Small Business & Agencies", "price": 2.97, "url": "https://payhip.com/b/HqjF4"},
    {"name": "2026 W-2 Tips & Overtime Deduction Tracker (Schedule 1-A)", "description": "9-tab workbook (2,439 formulas): shift and tip log, overtime and FLSA log, W-2 and paystub reconciliation, Schedule 1-A calculator, MAGI phase-out and the What-If Scenario Studio.", "category": "Home & Family", "price": 2.97, "url": "https://payhip.com/b/W1ywp"},
    {"name": "Education Freedom Tax Credit 2027 Planner (IRC §25F)", "description": "9-tab workbook (797 formulas): SGO directory and watchlist, 2027 contribution log, credit calculator and cap, FIFO carryforward ledger, Form 8525 prep and a 2027-2032 tax plan.", "category": "Home & Family", "price": 3.87, "url": "https://payhip.com/b/kSX2i"},
    {"name": "Sports Betting & Prediction Market Tax Tracker 2026 (90% Loss Cap)", "description": "9-tab workbook (2,347 formulas): session log, W-2G and 1099 reconciliation, wagering loss cap calculator, Kalshi and §1256, schedule and tax summary with the What-If Scenario Studio.", "category": "Home & Family", "price": 3.87, "url": "https://payhip.com/b/ziJZt"},
    {"name": "Adoption Tax Credit Command Center 2026 (Form 8839)", "description": "9-tab workbook (859 formulas): child ledger, expense log, credit calculator, FIFO carryforward ledger, Form 8839 prep and MAGI phase-out with the What-If Scenario Studio.", "category": "Home & Family", "price": 4.47, "url": "https://payhip.com/b/rTmjQ"},
]
blocks = list(re.finditer(r'<script type="application/ld\+json">\n(.*?)\n</script>', s, re.S))
done = False
for m in blocks:
    d = json.loads(m.group(1))
    if d.get('@type') == 'ItemList':
        d['numberOfItems'] = len(d['itemListElement']) + 6
        pos = max(x['position'] for x in d['itemListElement'])
        for i, p in enumerate(new_products):
            d['itemListElement'].append({
                "@type": "ListItem", "position": pos + 1 + i,
                "item": {"@type": "Product", "name": p['name'], "description": p['description'],
                         "category": p['category'], "brand": {"@type": "Brand", "name": "KoraKit Lab"},
                         "offers": {"@type": "Offer", "price": p['price'], "priceCurrency": "USD",
                                    "availability": "https://schema.org/InStock", "url": p['url'],
                                    "seller": {"@type": "Organization", "name": "KoraKit Lab"}},
                         "url": p['url']}})
        newblock = '<script type="application/ld+json">\n' + json.dumps(d, ensure_ascii=False, indent=2) + '\n</script>'
        s = s[:m.start()] + newblock + s[m.end():]
        done = True
        break
assert done, 'ItemList not found'

blocks = list(re.finditer(r'<script type="application/ld\+json">\n(.*?)\n</script>', s, re.S))
for m in blocks:
    d = json.loads(m.group(1))
    if d.get('@type') == 'FAQPage':
        names = [q['name'] for q in d['mainEntity']]
        if 'What if a file does not open or a formula breaks?' not in names:
            d['mainEntity'].append({"@type": "Question", "name": "What if a file does not open or a formula breaks?",
                                    "acceptedAnswer": {"@type": "Answer", "text": "Email polo4800@gmail.com with your order number within 30 days and we will fix the file or send a corrected replacement free of charge. Digital downloads are otherwise non-refundable because the files cannot be returned, and every check on this site is free to use before you buy."}})
        newblock = '<script type="application/ld+json">\n' + json.dumps(d, ensure_ascii=False, indent=2) + '\n</script>'
        s = s[:m.start()] + newblock + s[m.end():]
        break

# ---------- 3. CSS for card preview ----------
css_anchor = '    .card-top { display: flex; flex-direction: column; gap: 8px; }'
assert css_anchor in s
s = s.replace(css_anchor, css_anchor + '\n    .card-prev { display: block; width: 100%; height: auto; border-radius: 10px; border: 1px solid var(--border); }', 1)

# ---------- 4. counts / hero ----------
s = s.replace('<a href="#products">All 55 kits</a>', '<a href="#products">All 62 kits</a>')
s = s.replace('        55 practical digital kits plus 3 Chrome extensions &mdash; 58 products built to save hours &mdash; and 23 free',
              '        62 practical digital kits plus 3 live Chrome extensions &mdash; 65 products built to save hours &mdash; and 23 free')
s = s.replace('''        <span class="stat"><b>55</b> digital kits</span>
        <span class="stat"><b>3</b> Chrome extensions</span>
        <span class="stat"><b>58</b> total products</span>''',
              '''        <span class="stat"><b>62</b> digital kits</span>
        <span class="stat"><b>3</b> Chrome extensions</span>
        <span class="stat"><b>65</b> live products</span>''')
s = s.replace('<a class="btn btn-primary" href="#products">Browse all 55 kits</a>', '<a class="btn btn-primary" href="#products">Browse all 62 kits</a>')
s = s.replace('<span>58 live &middot; 1 coming soon</span>', '<span>65 live &middot; 1 coming soon</span>')
s = s.replace('All products <span>60</span>', 'All products <span>66</span>')
s = s.replace('Home &amp; Family <span>10</span>', 'Home &amp; Family <span>14</span>')
s = s.replace('Creators &amp; Content <span>7</span>', 'Creators &amp; Content <span>8</span>')
s = s.replace('Small Business &amp; Agencies <span>13</span>', 'Small Business &amp; Agencies <span>14</span>')
s = s.replace('<span class="count" id="count">59 products shown</span>', '<span class="count" id="count">66 products shown</span>')
s = s.replace('All 55 digital kits and 3 Chrome extensions are live now', 'All 62 digital kits and 3 live Chrome extensions (65 products) are live now')

# ---------- 5. FAQ details: add support question ----------
anchor = '''      <details>
        <summary>Is there anything free to try first?</summary>'''
newfaq = '''      <details>
        <summary>What if a file does not open or a formula breaks?</summary>
        <p>Email <a href="mailto:polo4800@gmail.com">polo4800@gmail.com</a> with your order number within 30 days and we will fix the file or send a corrected replacement free of charge. Every workbook is checked for 0 formula errors before release, and every calculator on this site is free to use before you buy. Because files cannot be returned, digital downloads are otherwise non-refundable; Etsy, Gumroad, Payhip and Ko-fi each process payment securely and handle sales tax or VAT at checkout.</p>
      </details>
''' + anchor
assert anchor in s
s = s.replace(anchor, newfaq, 1)

# ---------- 6. insert 6 cards ----------
cards_html = '''
      <article class="card" id="kit-60-cleaning" data-cat="agency" data-name="cleaning business, clients, jobs, quotes, team &amp; profit os (2026)">
        <div class="card-top">
          <img class="card-prev" src="assets/previews/kit-60.webp" width="640" height="480" loading="lazy" decoding="async" alt="Cleaning Business OS 2026 — profit dashboard preview (Excel &amp; Google Sheets)" />
          <div class="tag-row">
            <span class="cat"><i class="dot c-agency"></i>Small Business &amp; Agencies</span>
            <span class="price">$3.87 <s>$12.90</s></span>
          </div>
          <h3>Cleaning Business — Clients, Jobs, Quotes, Team &amp; Profit OS (2026)</h3>
          <p>9-tab workbook (3,440 formulas): a 12-card profit dashboard, client &amp; recurring plan, job and time log, quotes and leads, cleaner hours &amp; pay, invoice aging and the What-If Scenario Studio.</p>
          <p class="spec">9 tabs &middot; 3,440 live formulas &middot; Excel &amp; Google Sheets &middot; 14-page PDF &middot; instant download</p>
        </div>
        <div class="card-foot">
          <div class="meta"><span class="market">Payhip</span><span class="also">Launch Sale 70% off auto-applied &middot; also on Etsy, Gumroad, Ko-fi &amp; Whop</span></div>
          <a class="btn btn-primary" href="https://payhip.com/b/VXxJY?utm_source=korakit_hub&amp;utm_medium=web&amp;utm_campaign=hub_catalog&amp;utm_content=product_card_cta&amp;utm_term=kits" target="_blank" rel="noopener" data-kit="kit-60-cleaning">Buy &mdash; $3.87 <s>$12.90</s></a>
        </div>
      </article>
      <article class="card" id="kit-61-kdp" data-cat="creators" data-name="amazon kdp royalty, ads acos &amp; book profit os (2026)">
        <div class="card-top">
          <img class="card-prev" src="assets/previews/kit-61.webp" width="640" height="480" loading="lazy" decoding="async" alt="Amazon KDP Royalty, Ads ACOS &amp; Book Profit OS 2026 — dashboard preview (Excel &amp; Google Sheets)" />
          <div class="tag-row">
            <span class="cat"><i class="dot c-creators"></i>Creators &amp; Content</span>
            <span class="price">$2.97 <s>$9.90</s></span>
          </div>
          <h3>Amazon KDP Royalty, Ads ACOS &amp; Book Profit OS (2026)</h3>
          <p>9-tab workbook (1,849 formulas): royalty &amp; KENP dashboard, book catalog, Amazon Ads ACOS tracker, expenses &amp; book profit, launch checklist and the What-If Scenario Studio.</p>
          <p class="spec">9 tabs &middot; 1,849 live formulas &middot; Excel &amp; Google Sheets &middot; 14-page PDF &middot; instant download</p>
        </div>
        <div class="card-foot">
          <div class="meta"><span class="market">Payhip</span><span class="also">Launch Sale 70% off auto-applied &middot; also on Etsy, Gumroad, Ko-fi &amp; Whop</span></div>
          <a class="btn btn-primary" href="https://payhip.com/b/HqjF4?utm_source=korakit_hub&amp;utm_medium=web&amp;utm_campaign=hub_catalog&amp;utm_content=product_card_cta&amp;utm_term=kits" target="_blank" rel="noopener" data-kit="kit-61-kdp">Buy &mdash; $2.97 <s>$9.90</s></a>
        </div>
      </article>
      <article class="card" id="kit-62-w2" data-cat="home" data-name="2026 w-2 tips &amp; overtime deduction tracker (schedule 1-a)">
        <div class="card-top">
          <img class="card-prev" src="assets/previews/kit-62.webp" width="640" height="480" loading="lazy" decoding="async" alt="2026 W-2 Tips &amp; Overtime Deduction Tracker — dashboard preview (Excel &amp; Google Sheets)" />
          <div class="tag-row">
            <span class="cat"><i class="dot c-home"></i>Home &amp; Family</span>
            <span class="price">$2.97 <s>$9.90</s></span>
          </div>
          <h3>2026 W-2 Tips &amp; Overtime Deduction Tracker (Schedule 1-A)</h3>
          <p>9-tab workbook (2,439 formulas): shift &amp; tip log, overtime &amp; FLSA log, W-2 and paystub reconciliation, Schedule 1-A calculator, MAGI phase-out, monthly summary and the What-If Scenario Studio.</p>
          <p class="spec">9 tabs &middot; 2,439 live formulas &middot; Excel &amp; Google Sheets &middot; 14-page PDF &middot; instant download</p>
          <p class="calc-link">Free calculator: <a href="./w2-tips-overtime-deduction-calculator.html">W-2 Tips &amp; Overtime Deduction Calculator &rarr;</a></p>
        </div>
        <div class="card-foot">
          <div class="meta"><span class="market">Payhip</span><span class="also">Launch Sale 70% off auto-applied &middot; also on Etsy, Gumroad, Ko-fi &amp; Whop</span></div>
          <a class="btn btn-primary" href="https://payhip.com/b/W1ywp?utm_source=korakit_hub&amp;utm_medium=web&amp;utm_campaign=hub_catalog&amp;utm_content=product_card_cta&amp;utm_term=kits" target="_blank" rel="noopener" data-kit="kit-62-w2">Buy &mdash; $2.97 <s>$9.90</s></a>
        </div>
      </article>
      <article class="card" id="kit-63-education" data-cat="home" data-name="education freedom tax credit 2027 planner (irc §25f)">
        <div class="card-top">
          <img class="card-prev" src="assets/previews/kit-63.webp" width="640" height="480" loading="lazy" decoding="async" alt="Education Freedom Tax Credit 2027 Planner (IRC §25F) — dashboard preview (Excel &amp; Google Sheets)" />
          <div class="tag-row">
            <span class="cat"><i class="dot c-home"></i>Home &amp; Family</span>
            <span class="price">$3.87 <s>$12.90</s></span>
          </div>
          <h3>Education Freedom Tax Credit 2027 Planner (IRC §25F)</h3>
          <p>9-tab workbook (797 formulas): SGO directory &amp; watchlist, 2027 contribution log, credit calculator &amp; cap, FIFO carryforward ledger, Form 8525 prep, a 2027&ndash;2032 tax plan and the What-If Scenario Studio.</p>
          <p class="spec">9 tabs &middot; 797 live formulas &middot; Excel &amp; Google Sheets &middot; 14-page PDF &middot; instant download</p>
          <p class="calc-link">Free calculator: <a href="./education-freedom-tax-credit-calculator.html">Education Freedom Tax Credit Calculator (&sect;25F) &rarr;</a></p>
        </div>
        <div class="card-foot">
          <div class="meta"><span class="market">Payhip</span><span class="also">Launch Sale 70% off auto-applied &middot; also on Etsy, Gumroad, Ko-fi &amp; Whop</span></div>
          <a class="btn btn-primary" href="https://payhip.com/b/kSX2i?utm_source=korakit_hub&amp;utm_medium=web&amp;utm_campaign=hub_catalog&amp;utm_content=product_card_cta&amp;utm_term=kits" target="_blank" rel="noopener" data-kit="kit-63-education">Buy &mdash; $3.87 <s>$12.90</s></a>
        </div>
      </article>
      <article class="card" id="kit-64-sports" data-cat="home" data-name="sports betting &amp; prediction market tax tracker 2026 (90% loss cap)">
        <div class="card-top">
          <img class="card-prev" src="assets/previews/kit-64.webp" width="640" height="480" loading="lazy" decoding="async" alt="Sports Betting &amp; Prediction Market Tax Tracker 2026 — dashboard preview (Excel &amp; Google Sheets)" />
          <div class="tag-row">
            <span class="cat"><i class="dot c-home"></i>Home &amp; Family</span>
            <span class="price">$3.87 <s>$12.90</s></span>
          </div>
          <h3>Sports Betting &amp; Prediction Market Tax Tracker 2026 (90% Loss Cap)</h3>
          <p>9-tab workbook (2,347 formulas): session log, W-2G &amp; 1099 reconciliation, wagering loss cap calculator (90% cap), Kalshi &amp; &sect;1256, schedule &amp; tax summary and the What-If Scenario Studio.</p>
          <p class="spec">9 tabs &middot; 2,347 live formulas &middot; Excel &amp; Google Sheets &middot; 14-page PDF &middot; instant download</p>
        </div>
        <div class="card-foot">
          <div class="meta"><span class="market">Payhip</span><span class="also">Launch Sale 70% off auto-applied &middot; also on Etsy, Gumroad, Ko-fi &amp; Whop</span></div>
          <a class="btn btn-primary" href="https://payhip.com/b/ziJZt?utm_source=korakit_hub&amp;utm_medium=web&amp;utm_campaign=hub_catalog&amp;utm_content=product_card_cta&amp;utm_term=kits" target="_blank" rel="noopener" data-kit="kit-64-sports">Buy &mdash; $3.87 <s>$12.90</s></a>
        </div>
      </article>
      <article class="card" id="kit-65-adoption" data-cat="home" data-name="adoption tax credit command center 2026 (form 8839)">
        <div class="card-top">
          <img class="card-prev" src="assets/previews/kit-65.webp" width="640" height="480" loading="lazy" decoding="async" alt="Adoption Tax Credit Command Center 2026 (Form 8839) — dashboard preview (Excel &amp; Google Sheets)" />
          <div class="tag-row">
            <span class="cat"><i class="dot c-home"></i>Home &amp; Family</span>
            <span class="price">$4.47 <s>$14.90</s></span>
          </div>
          <h3>Adoption Tax Credit Command Center 2026 (Form 8839)</h3>
          <p>9-tab workbook (859 formulas): child ledger, expense log, credit calculator, FIFO carryforward ledger, Form 8839 prep, MAGI &amp; phase-out, monthly summary and the What-If Scenario Studio.</p>
          <p class="spec">9 tabs &middot; 859 live formulas &middot; Excel &amp; Google Sheets &middot; 14-page PDF &middot; instant download</p>
        </div>
        <div class="card-foot">
          <div class="meta"><span class="market">Payhip</span><span class="also">Launch Sale 70% off auto-applied &middot; also on Etsy, Gumroad, Ko-fi &amp; Whop</span></div>
          <a class="btn btn-primary" href="https://payhip.com/b/rTmjQ?utm_source=korakit_hub&amp;utm_medium=web&amp;utm_campaign=hub_catalog&amp;utm_content=product_card_cta&amp;utm_term=kits" target="_blank" rel="noopener" data-kit="kit-65-adoption">Buy &mdash; $4.47 <s>$14.90</s></a>
        </div>
      </article>
'''
grid_end = '''      </article>
      </div>
      <p class="section-note" id="empty" hidden>'''
assert s.count(grid_end) == 1
s = s.replace(grid_end, '      </article>\n' + cards_html + '      </div>\n      <p class="section-note" id="empty" hidden>')

open(P, 'w', encoding='utf-8').write(s)
print('kits.html updated, bytes', orig_len, '->', len(s))
