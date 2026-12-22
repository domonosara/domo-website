#!/usr/bin/env python3
"""Builds the Domo Hotel Boutique website into ./dist.

    python3 build.py            # production build (clean URLs, for Cloudflare Pages)
    python3 build.py --preview  # links point at index.html files, for local/preview viewing

Edit page text in this file (search for the page name). Shared pieces live in
head(), header() and footer(). Styles: src/styles.css. Behaviour: src/main.js.
"""
import json, os, shutil, sys, html
from pathlib import Path

ROOT = Path(__file__).parent
SRC, DIST = ROOT / 'src', ROOT / 'dist'
PREVIEW = '--preview' in sys.argv
STAGING = '--staging' in sys.argv
V2 = '--v2' in sys.argv
V3 = '--v3' in sys.argv              # image-led homepage + contrast fixes (experiment)              # live availability panel via the domo-booking Worker
BOOKING_API = os.environ.get('BOOKING_API', 'https://domo-booking.bricoh.workers.dev')
BODY_ATTR = f' data-booking-api="{BOOKING_API}"' if V2 else ''   # real URLs, but no tracking and hidden from search engines
if V3:
    BODY_ATTR += ' data-variant="v3"'
SITE = 'https://domonosara.com'

# ---- Hotel facts (used across pages and in the structured data) ------------
TR = 'https://secure.thinkreservations.com/domonosara/reservations'
WA_NUM = '50688449777'
WA = f'https://wa.me/{WA_NUM}?text=' + 'Hi%20Domo!%20I%E2%80%99m%20looking%20at%20dates%20for%20a%20stay.'
WA_DISPLAY = '+506 8844 9777'
US_TEL, US_DISPLAY = '+16012653991', '+1 (601) 265-3991'
EMAIL = 'reservations@domonosara.com'
IG = 'https://www.instagram.com/domo.nosara/'
GOOGLE_REVIEWS = 'https://maps.google.com/?cid=7391384416538039264'
GOOGLE_WRITE = GOOGLE_REVIEWS
REVIEW_COUNT = 105          # exact count (used for structured data)
REVIEWS = '100+'            # what the site says
TRIP_SCORE, TRIP_COUNT = '4.9', 91
GEO = (9.9574058, -85.6717369)
import hashlib as _h, pathlib as _pl
# Changes whenever styles or script change, so browsers fetch the new file at once
ASSET_V = _h.md5((_pl.Path(__file__).parent/'src/styles.css').read_bytes() + (_pl.Path(__file__).parent/'src/main.js').read_bytes()).hexdigest()[:8]

# ---- Tracking: same IDs as the current Squarespace site ---------------------
GTM = 'GTM-W8SRXSRP'          # fires Google Ads (AW-16796161106) + Microsoft Clarity
GA4 = 'G-SRS6F8MFW5'          # was loaded directly on Squarespace
META_PIXEL = '2074866286635984'

TAGLINE_LEAD = 'A Costa Rican boutique hotel built around a simple belief:'
TAGLINE = 'true luxury is not measured by excess, but by the way a place makes you feel.'

IMG_DIR = SRC / 'assets' / 'img'

# ---- Promotions (drive /promotions/). Add a dict per offer; expired ones drop off automatically. ----
# offer=None means "not confirmed yet": the staging preview shows a placeholder and a production build stops.
import datetime as _dt
PROMOS = [
    {
        'id': 'contiempo',
        'name': 'Contiempo: Plan Ahead for April',
        'offer': '15% off your stay',
        'intro': '<em>Con tiempo</em> means “with time to spare” in Spanish. Plan your April getaway now, take 15% off, and relax knowing you can cancel free up to 14 days before arrival.',
        'book_from': '2026-12-22', 'book_to': '2027-01-31',
        'stays': [('2027-04-01', '2027-04-30')],   # last night Apr 30, checkout by May 1
        'stays_text': 'April 1 to 30, 2027',
        'min_nights': None,
        'suites': 'All suites',
        'code': 'CONTIEMPO',
        'cancellation': 'Free up to 14 days before arrival',
        'fine': 'Valid only for new bookings. Cannot be combined with other offers.',
        'terms': [
            ('Offer', '15% off the nightly room rate at Domo Hotel Boutique.'),
            ('Booking period', 'Reservations must be made by January 31, 2027, at 11:59 pm Costa Rica time.'),
            ('Stay period', 'Valid for stays from April 1 to 30, 2027, with checkout by May 1. The offer does not apply to stays that continue into May.'),
            ('How to book', 'Enter the code CONTIEMPO when you book. Valid only for new reservations made directly on domonosara.com. Not valid on Booking.com, Expedia, Airbnb or other third-party sites.'),
            ('Cancellation', 'Cancel at least 14 days before arrival for a full refund. Cancellations made less than 14 days before arrival, no-shows and early departures are non-refundable.'),
            ('Changes', 'Date changes are subject to availability. If the new dates fall outside the stay period, the discount no longer applies and the current rate will be charged.'),
            ('Other offers', 'Cannot be combined with any other promotion, discount or code, or applied to existing reservations.'),
            ('Discount', 'Applies to the room rate only, not to taxes, fees or extra services.'),
            ('Availability', 'Subject to availability. The discount has no cash value.'),
        ],
        'faq': [
            ('What if my plans change?', 'Cancel at least 14 days before arrival and you’ll get a full refund.'),
            ('Can I combine this with the Green Season Promotion?', 'No, only one offer applies per booking. If your dates qualify for both, you can choose either one at checkout.'),
        ],
        # Corner pop-up card (main.js shows it once per visit, after 15 s or half-way down the page).
        'card_title': 'April, with time to spare',
        'card': 'Plan ahead and take 15% off April stays with code CONTIEMPO. Book by January 31, and cancel free up to 14 days before arrival.',
        # Site-wide top bar (the first active promo with a bar is shown).
        'bar': '<strong>April, with time to spare.</strong> Book by January 31 with code CONTIEMPO for 15% off and free cancellation up to 14 days before arrival.',
    },
    {
        'id': 'book-early-2027',
        'name': 'Green Season Promotion',
        'offer': '10% off stays of 3 or more nights',
        'book_from': '2026-12-09', 'book_to': '2027-04-30',
        'stays': [('2027-04-12', '2027-09-19')],
        'min_nights': 3,
        'suites': 'All suites (Loft, King, Two-Bedroom Queen and Two-Bedroom Corner)',
        'code': None,                      # None = applied automatically, no code
        'fine': 'Valid on stays of 3 or more nights between April 12 and September 19, 2027, booked by April 30, 2027.',
    },
]


def _d(iso):
    return _dt.date.fromisoformat(iso)


def _fmt(iso):
    d = _d(iso)
    return f'{d:%b} {d.day}, {d.year}'


def active_promos(today=None):
    today = today or _dt.date.today()
    out = []
    for p in PROMOS:
        if _d(p['book_to']) < today:
            continue
        stays = [w for w in p['stays'] if _d(w[1]) >= today]
        if stays:
            out.append({**p, 'stays': stays})
    return out



def esc(s):
    return html.escape(s, quote=True)


def promo_card(pg):
    # Small corner card for the first active promo that has one (not on /promotions/ itself).
    ps = [p for p in active_promos() if p.get('card')]
    if not ps or pg.path == 'promotions':
        return ''
    p = ps[0]
    return (f'<aside class="promo-card" id="promo-card" hidden aria-label="Current offer" data-promo-id="{p["id"]}" data-promo-until="{p["book_to"]}">'
            f'<button type="button" class="promo-x" aria-label="Close">×</button>'
            f'<p class="promo-kicker">Current offer</p><p class="promo-title">{esc(p.get("card_title") or p["name"])}</p><p class="promo-text">{esc(p["card"])}</p>'
            f'<a class="btn btn-blue" href="{pg.link("promotions")}#{p["id"]}" data-promo="card">See the offer</a></aside>')


def promo_bar(pg):
    # Site-wide announcement bar for the first active promo that has one (not on /promotions/ itself).
    ps = [p for p in active_promos() if p.get('bar')]
    if not ps or pg.path == 'promotions':
        return ''
    p = ps[0]
    return (f'<div class="promo-bar" id="promo-bar" data-promo-id="{p["id"]}" data-promo-until="{p["book_to"]}">'
            f'<a href="{pg.link("promotions")}#{p["id"]}" data-promo="bar">{p["bar"]} <span class="promo-more">See the offer&nbsp;→</span></a>'
            f'<button type="button" class="promo-x" aria-label="Hide this offer">×</button></div>')


class Page:
    def __init__(self, path):
        self.path = path            # '' for home, 'king-suite', 'journal/how-to-get-to-nosara'
        depth = 0 if path == '' else path.count('/') + 1
        self.p = '../' * depth      # prefix back to site root

    def link(self, target):
        """Relative link to another page ('' = home)."""
        if target.startswith('#'):
            return target
        anchor = ''
        if '#' in target:
            target, anchor = target.split('#', 1)
            anchor = '#' + anchor
        if target == '':
            href = self.p + ('index.html' if PREVIEW else '') or './'
        else:
            href = self.p + target + ('/index.html' if PREVIEW else '/')
        return (href or './') + anchor

    def a(self, rel):
        return f'{self.p}assets/{rel}'

    def pic(self, n, alt, sizes='100vw', eager=False, cls='', ratio=None):
        widths = [w for w in ((1000, 1600) if PREVIEW else (1000, 1600, 2400)) if (IMG_DIR / f'{n}-{w}.jpg').exists()]
        srcset = ', '.join(f'{self.a(f"img/{n}-{w}.jpg")} {w}w' for w in widths)
        default = 1600 if 1600 in widths else widths[-1]
        from PIL import Image
        w, h = Image.open(IMG_DIR / f'{n}-{default}.jpg').size
        load = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
        c = f' class="{cls}"' if cls else ''
        return (f'<img{c} src="{self.a(f"img/{n}-{default}.jpg")}" srcset="{srcset}" sizes="{sizes}" '
                f'width="{w}" height="{h}" alt="{esc(alt)}" {load}>')

    def full(self, n):
        w = 2400 if (not PREVIEW and (IMG_DIR / f'{n}-2400.jpg').exists()) else 1600
        return self.a(f'img/{n}-{w}.jpg')


GATE_HASH = 'f1fbae285b66fdf73f081d9ac2d50bee74a10b20141652616735fa53416a4360'  # staging only: sha256('domo-' + code)


def gate_head():
    return """<style>html.locked body > *:not(#gate){visibility:hidden}#gate{position:fixed;inset:0;z-index:9999;background:#F9EFE1;display:grid;place-items:center;font:300 17px/1.5 Lufga,system-ui,sans-serif;color:#171918}#gate form{text-align:center;padding:24px}#gate input{font:400 32px/1 Lufga,system-ui,sans-serif;letter-spacing:.5em;text-align:center;width:220px;padding:14px 0 14px .5em;border:1px solid rgba(23,25,24,.25);border-radius:10px;background:#fff;margin:18px 0}#gate button{display:block;margin:0 auto;border:0;border-radius:999px;background:#428697;color:#fff;font:500 15px/1 Lufga,system-ui,sans-serif;padding:16px 34px;cursor:pointer}#gate .err{color:#a33;min-height:1.5em;margin:10px 0 0}html:not(.locked) #gate{display:none}</style>
<script>try{if(localStorage.getItem('domo-ok')!=='1')document.documentElement.classList.add('locked')}catch(e){document.documentElement.classList.add('locked')}</script>"""


def gate_body():
    return f"""<div id="gate"><form><p style="letter-spacing:.18em;font-size:13px;font-weight:500;margin:0">DOMO HOTEL BOUTIQUE</p><p style="margin:8px 0 0">Private preview. Enter the 4-digit code.</p><input inputmode="numeric" maxlength="4" autocomplete="off" aria-label="Access code" autofocus><button type="submit">Enter</button><p class="err" aria-live="polite"></p></form></div>
<script>(function(){{var f=document.querySelector('#gate form');if(!f)return;f.addEventListener('submit',async function(e){{e.preventDefault();var v=f.querySelector('input').value.trim();var b=await crypto.subtle.digest('SHA-256',new TextEncoder().encode('domo-'+v));var h=Array.from(new Uint8Array(b)).map(function(x){{return x.toString(16).padStart(2,'0')}}).join('');if(h==='{GATE_HASH}'){{try{{localStorage.setItem('domo-ok','1')}}catch(e){{}}document.documentElement.classList.remove('locked')}}else{{f.querySelector('.err').textContent='That code isn’t right.';f.querySelector('input').value=''}}}})}})();</script>"""


# ---- Icons ------------------------------------------------------------------
I_WA = '<svg viewBox="0 0 32 32" aria-hidden="true" fill="currentColor"><path d="M16.04 3C8.86 3 3.03 8.82 3.03 16c0 2.3.6 4.53 1.74 6.5L3 29l6.68-1.74A12.94 12.94 0 0 0 16.04 29C23.2 29 29 23.18 29 16S23.2 3 16.04 3Zm0 23.63c-1.98 0-3.92-.53-5.61-1.53l-.4-.24-3.97 1.03 1.06-3.86-.26-.4A10.6 10.6 0 0 1 5.4 16c0-5.86 4.78-10.63 10.65-10.63 5.86 0 10.62 4.77 10.62 10.63 0 5.87-4.77 10.63-10.63 10.63Zm5.83-7.96c-.32-.16-1.89-.93-2.18-1.04-.3-.1-.5-.16-.72.16-.21.32-.82 1.04-1 1.25-.19.21-.37.24-.69.08-.32-.16-1.35-.5-2.57-1.59-.95-.85-1.59-1.9-1.78-2.21-.18-.32-.02-.5.14-.65.15-.15.32-.37.48-.56.16-.19.21-.32.32-.53.1-.21.05-.4-.03-.56-.08-.16-.72-1.73-.98-2.37-.26-.62-.52-.54-.72-.55h-.61c-.21 0-.56.08-.85.4-.29.32-1.11 1.09-1.11 2.65 0 1.57 1.14 3.08 1.3 3.3.16.2 2.24 3.42 5.43 4.8.76.33 1.35.52 1.81.67.76.24 1.45.2 2 .13.61-.1 1.89-.78 2.15-1.52.27-.75.27-1.38.19-1.52-.08-.13-.29-.21-.61-.37Z"/></svg>'
I_PHONE = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/></svg>'
I_MAIL = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>'
I_IG = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg>'
I_PIN = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/></svg>'
# Footer "Talk to us" icons reuse the 24px line set above (same family as Nido's footer icons).
I_CAL = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>'
I_CHAT = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M4 5h16v11H9l-5 4z"/></svg>'
I_PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>'
STARS = '<span class="stars" aria-hidden="true">★★★★★</span>'

LOGO = (SRC / 'assets' / 'logo-inline.svg').read_text()
LOGO = LOGO.replace('<svg ', '<svg role="img" aria-label="Domo Hotel Boutique" ', 1)

# ---- Suites -----------------------------------------------------------------
SUITES = {
    'king-suite': dict(
        name='King Suite', h1='King Suite', kind='1 bedroom', beds='King bed', sleeps='Sleeps up to 3', sqft=550,
        floor='Second floor', occ=3, bed_type='King', n_beds=1,
        short='Our largest one-bedroom: high ceilings, tall arched windows, an L-shaped sofa and a king bedroom with a built-in desk.',
        hero='054', card='055',
        title='King Suite in Nosara, Costa Rica | Domo Hotel Boutique',
        desc='550 sq ft one-bedroom King Suite at Domo Hotel Boutique in Nosara, Costa Rica: high ceilings, kitchenette, living room and king bedroom. Sleeps up to 3. Rated 5.0 on Google from 100+ reviews.',
        body=[
            'Up on the second floor, the King Suites are the most spacious of our one-bedroom suites. High ceilings and tall arched windows bring in the light and the treetops; Moroccan lanterns, hand-laid tile and warm wood bring it back down to earth.',
            'Come in through the archway to a living room with an L-shaped sofa and a fully equipped kitchenette for smoothies, coffee or a quiet dinner in. The king bedroom has a built-in desk, blackout curtains and premium linens, and the bathroom is finished in Domo’s signature tile.',
        ],
        amen=['550 sq ft', 'King bed', 'L-shaped sofa', 'Deluxe inflatable queen bed for a third guest', 'Built-in desk', 'Blackout curtains', 'Premium linens',
              'Kitchenette: small fridge, stove, toaster, blender and coffee maker', 'Individually controlled A/C', 'Local organic bath products', 'In-room safe',
              'Internet with three providers', 'Six-stage water filtration', 'Whole-hotel generator'],
        gallery=['054', '062', '068', '073', '053', '143', '063', '066', '071', '074', '065', '140'],
        note='Priced for two guests. A third guest can stay on a deluxe inflatable queen bed for $50 per night plus tax.',
    ),
    'loft-suite': dict(
        name='Loft Suite', h1='Loft Suite', kind='1 bedroom', beds='Queen bed', sleeps='Sleeps 2', sqft=350,
        floor='Inside the dome', occ=2, bed_type='Queen', n_beds=1,
        short='One of a kind, tucked inside the dome behind an antique Balinese door, with a queen bed in the loft above.',
        hero='111', card='111',
        title='Loft Suite inside the Dome | Domo Hotel Boutique, Nosara',
        desc='The Loft Suite at Domo Hotel Boutique sits inside the hotel’s landmark dome: antique Balinese door, living room, kitchenette and a queen loft bedroom with a bird’s-eye view of Nosara.',
        body=[
            'The Loft lives “in the dome,” between the first and second floors of the building that gave Domo its name. Open the antique Balinese door to a living room, a fully equipped kitchenette and a beautifully tiled bathroom.',
            'A floating hardwood staircase climbs to the loft, where a queen bed looks out over the treetops of Nosara. It is the most romantic room in the house, and the one guests ask for by name.',
        ],
        amen=['350 sq ft', 'Queen bed in the loft', 'Antique Balinese door', 'Premium linens',
              'Kitchenette: small fridge, stove, toaster, blender and coffee maker', 'Individually controlled A/C', 'Local organic bath products', 'In-room safe',
              'Internet with three providers', 'Six-stage water filtration', 'Whole-hotel generator'],
        gallery=['111', '107', '109', '181', '110', '180', '137', '174', '179', '177'],
        note='The Loft’s open staircase means it isn’t recommended for children under five.',
    ),
    'queen-suites': dict(
        name='Queen Suite', h1='Two-Bedroom Queen Suites', kind='2 bedrooms', beds='Two queen beds', sleeps='Sleeps up to 4', sqft=550,
        floor='Ground floor, private patio', occ=4, bed_type='Queen', n_beds=2,
        short='Two queen bedrooms, a living room and kitchenette, and your own patio on the garden level.',
        hero='040', card='040',
        title='Two-Bedroom Queen Suites in Nosara | Domo Hotel Boutique',
        desc='Two-bedroom Queen Suites at Domo Hotel Boutique in Nosara, Costa Rica: two queen bedrooms, living room, kitchenette and a private outdoor patio. Sleeps 4. Walk to the beach.',
        body=[
            'On the ground floor, the Queen Suites pair two queen bedrooms with a shared living room, a fully equipped kitchenette and a private outdoor area: a natural fit for families, two couples or friends travelling together.',
            'Arched doorways, built-in niches and lantern light set the tone inside; outside, the garden and the pool are a few steps away.',
        ],
        amen=['550 sq ft', 'Two bedrooms, each with a queen bed', 'Private outdoor patio', 'Blackout curtains', 'Premium linens',
              'Kitchenette: small fridge, stove, toaster, blender and coffee maker', 'Individually controlled A/C', 'Local organic bath products', 'In-room safe',
              'Internet with three providers', 'Six-stage water filtration', 'Whole-hotel generator'],
        gallery=['040', '036', '037', '042', '046', '034', '048', '043', '173', 'q1174', 'q1139'],
        note='Priced for two guests and sleeps up to four. Each guest beyond two is $50 per night plus tax.',
    ),
    'corner-suite': dict(
        name='Corner Suite', h1='Two-Bedroom Corner Suites', kind='2 bedrooms, 2 baths', beds='Queen or king beds', sleeps='Sleeps up to 4', sqft=500,
        floor='Ground-floor patio or second-floor view', occ=4, bed_type='Queen', n_beds=2,
        short='Two bedrooms, each with its own en-suite bathroom, plus an L-shaped sofa and kitchenette. Choose patio or view.',
        hero='027', card='027',
        title='Two-Bedroom Corner Suites, 2 Baths | Domo Hotel Boutique, Nosara',
        desc='Two-bedroom, two-bath Corner Suites at Domo Hotel Boutique in Nosara, Costa Rica: en-suite bathrooms, L-shaped sofa, kitchenette. Ground floor with patio or second floor with view. Sleeps 4.',
        body=[
            'The Corner Suites give each bedroom its own en-suite bathroom, so two couples or a family can spread out in comfort. Both share a living room with an L-shaped sofa and a fully equipped kitchenette.',
        ],
        variants=[
            ('Corner Suite with Patio', 'Ground floor, in the corner of the garden, with a private outdoor area. Two bedrooms with queen beds, each with an en-suite bathroom.'),
            ('Corner Suite with View', 'Second floor: high ceilings, tall windows and treetop views. Two bedrooms with king beds, each with an en-suite bathroom.'),
        ],
        amen=['500 sq ft', 'Two bedrooms, two en-suite bathrooms', 'L-shaped sofa', 'Blackout curtains', 'Premium linens',
              'Kitchenette: small fridge, stove, toaster, blender and coffee maker', 'Individually controlled A/C', 'Local organic bath products', 'In-room safe',
              'Internet with three providers', 'Six-stage water filtration', 'Whole-hotel generator'],
        gallery=['027', '011', '024', '014', '017', '022', '009', '006', '012', '008', '005', '025'],
        note='Priced for two guests and sleeps up to four. Each guest beyond two is $50 per night plus tax.',
    ),
}
SUITE_ORDER = ['king-suite', 'loft-suite', 'queen-suites', 'corner-suite']

# ---- Suite-page extras: who it suits, FAQs and photo descriptions ----------
NEAR = 'The beach is about a five-minute walk down our road and Playa Guiones is about six minutes by car.'
SUITE_EXTRA = {
    'king-suite': dict(
        who='Who it suits: couples who want room to spread out, solo travellers, and anyone working remotely, thanks to the built-in desk and internet from three providers.',
        faqs=[
            ('Can three people stay in the King Suite?', 'Yes. A third guest sleeps on a deluxe inflatable queen bed for $50 per night plus tax. The suite is priced for two.'),
            ('Is the King Suite good for working remotely?', 'Yes. The bedroom has a built-in desk, the hotel runs internet from three providers, and a whole-hotel generator keeps the Wi-Fi on during outages.'),
            ('Does the King Suite have a kitchen?', 'It has a fully equipped kitchenette with a small fridge, stove, toaster, blender and coffee maker, plus a living room with an L-shaped sofa.'),
            ('How far is the King Suite from the beach?', 'Domo is about a five-minute walk from the beach and about six minutes by car from Playa Guiones. Our concierge arranges surf lessons, boards and rides.'),
        ],
        alts={'054': 'King Suite bedroom looking through an arch to the living room with an L-shaped sofa and Moroccan lanterns',
              '062': 'King Suite kitchenette with striped stools, open shelves and an arched black door',
              '068': 'King bed with a rust throw beside tall black-framed windows',
              '073': 'King Suite living room with an L-shaped sofa, wooden coffee table and arched windows',
              '053': 'Arched wooden wardrobe and built-in desk beside a window onto the treetops',
              '143': 'Guest asleep in the king bed under white linens, checkerboard headboard behind',
              '063': 'Moroccan lanterns hanging over the king bed and patterned cushions',
              '066': 'Lanterns glowing in the King Suite with the living room beyond',
              '071': 'King Suite bathroom vanity with stone basin and black-and-white checkerboard tile',
              '074': 'Striped towels hanging on a terracotta wall',
              '065': 'Glass bedside table against black-and-white tile',
              '140': 'Guest sitting on the floor of the King Suite beside a surfboard, seen through an arch'},
    ),
    'loft-suite': dict(
        who='Who it suits: couples, honeymooners and anyone who wants the most unusual room in the house. Because of the open staircase, it isn’t recommended for children under five.',
        faqs=[
            ('How many people does the Loft Suite sleep?', 'Two, in a queen bed in the loft above the living room.'),
            ('What makes the Loft Suite different?', 'It sits inside the dome that gave Domo its name, behind an antique Balinese door, with a floating hardwood staircase up to the bedroom and a round window in the bathroom.'),
            ('Is the Loft Suite suitable for children?', 'Children are welcome at Domo, but the Loft’s open staircase means it isn’t recommended for children under five. The two-bedroom Queen and Corner suites suit families better.'),
            ('How far is the Loft Suite from the beach?', 'Domo is about a five-minute walk from the beach and about six minutes by car from Playa Guiones.'),
        ],
        alts={'111': 'Carved teal Balinese door opening onto the Loft Suite living room and floating wooden stairs',
              '107': 'Arched mirrors and a black fringe hanging beside the Loft Suite staircase',
              '109': 'Floating live-edge hardwood stairs climbing to the loft',
              '181': 'Queen bed in the loft under a half-moon window and two Moroccan lanterns',
              '110': 'Queen bed with textured cushions and a lantern in the loft',
              '180': 'Loft Suite kitchenette with stone backsplash, cooktop, sink and open shelves',
              '137': 'Guest opening the carved teal door of the Loft Suite',
              '174': 'Walk-in shower in the Loft Suite with a large round window',
              '179': 'Loft Suite bathroom with a round window onto the trees',
              '177': 'Sculptural mirrors and brass sconces over the Loft Suite basin'},
    ),
    'queen-suites': dict(
        who='Who it suits: families, two couples or friends travelling together who want two bedrooms, a shared living room and outdoor space a few steps from the pool.',
        faqs=[
            ('How many guests can stay in a Queen Suite?', 'Up to four. The rate covers two guests, and each guest beyond two is $50 per night plus tax.'),
            ('Are the Queen Suites good for families?', 'Yes. Two queen bedrooms, a living room, a kitchenette and a private patio on the garden level make them an easy fit for families. Domo has no kids’ club, so it suits families who want beach and nature days.'),
            ('Do the Queen Suites have outdoor space?', 'Each has a private outdoor patio on the ground floor, a few steps from the garden and the saltwater pool.'),
            ('How far are the Queen Suites from the beach?', 'Domo is about a five-minute walk from the beach and about six minutes by car from Playa Guiones.'),
        ],
        alts={'040': 'Queen Suite living room with a grey sofa, arched window and built-in niches',
              '036': 'Queen bedroom with a rust throw beside black-framed windows onto the garden',
              '037': 'Queen bed by floor-to-ceiling windows and a lantern',
              '042': 'Queen Suite living room under a pierced-brass lantern and ceiling fan',
              '046': 'Lantern glowing above a queen bed with an embroidered cushion',
              '034': 'Queen Suite kitchenette with a round table and striped stools',
              '048': 'Sofa and clay vase beneath an arched window in a Queen Suite',
              '043': 'Tropical flowers in a white vase on the Queen Suite sofa',
              '173': 'Black-tiled shower under an arched window in a Queen Suite bathroom',
              'q1174': 'Glossy black tile and arched window in the Queen Suite shower',
              'q1139': 'Domo bath products in a black-tiled shower niche'},
    ),
    'corner-suite': dict(
        who='Who it suits: two couples, or parents and older children, who each want their own bathroom. Choose the ground-floor suite for a patio or the second floor for the view.',
        faqs=[
            ('What is the difference between the Corner Suite with Patio and with View?', 'The Patio suite is on the ground floor with a private outdoor area and two queen beds. The View suite is on the second floor with high ceilings, treetop views and two king beds.'),
            ('Does each bedroom have its own bathroom?', 'Yes. Both bedrooms in a Corner Suite have an en-suite bathroom.'),
            ('How many guests can stay in a Corner Suite?', 'Up to four. The rate covers two guests, and each guest beyond two is $50 per night plus tax.'),
            ('How far are the Corner Suites from the beach?', 'Domo is about a five-minute walk from the beach and about six minutes by car from Playa Guiones.'),
        ],
        alts={'027': 'Corner Suite living room with an L-shaped sofa and kitchenette under a Moroccan lantern',
              '011': 'L-shaped sofa and plant on a wooden stool in the Corner Suite',
              '024': 'Breakfast bar with two stools by the Corner Suite’s arched door',
              '014': 'View through an arched doorway into the Corner Suite kitchenette',
              '017': 'Corner Suite kitchenette with bar stools and checkered tile backsplash',
              '022': 'Kitchenette with cooktop, sink and open shelves',
              '009': 'Corner Suite bedroom with a window onto the garden',
              '006': 'Bed under a tiled arch between two lanterns',
              '012': 'En-suite bathroom with pink tile, stone basin and round window',
              '008': 'Pink-tiled shower with a round window',
              '005': 'Second en-suite bathroom with stone basin and cane door',
              '025': 'Hand-cut stone basin on a wooden vanity'},
    ),
}

# ---- Hospitality: ONLY list services that are running on launch day. --------
HOSPITALITY = [
    ('Before you land', 'Grocery delivery for your arrival, a private ride to the hotel and your first days planned, all arranged before you get here.'),
    ('Your guest experience manager', 'A dedicated host from your first message: arrival plans, surf, tables and the details you didn’t think to ask for.'),
    ('Housekeeping on your schedule', 'Thorough and quiet, and timed around your surf, your siesta and your plans.'),
    ('The Rancho', 'Cards, Jenga and a hand-thatched roof for afternoons that run long.'),
]

# ---- Real guest reviews (Google), quoted word for word. ---------------------
# 'short' is used on the home page and suite pages; 'full' on the Reviews page.
QUOTES = [
    dict(name='Bryanna', context='Honeymoon · one week', featured=True,
         short='I have never experienced this level of hospitality before.',
         full=['Wow, just wow! This place exceeded our expectations! We spent a week at Domo for the start of our honeymoon. Before we even arrived, the hotel reached out to us to help coordinate our grocery delivery and a private ride to the hotel.',
               '… Once we arrived, we were met by […] Xochitl, so personable. Later in the trip, we met Jeffrey, incredible customer service. All staff members provided great suggestions on local places to experience, assisted with getting set up with transportation, ordered us delivery food and tuk tuk rides.',
               '… Housekeeping was thorough and accommodated our schedule. I have never experienced this level of hospitality before. If you are considering staying at Domo, just do it. You will not be disappointed!'],
         lead='Before we even arrived, the hotel reached out to us to help coordinate our grocery delivery and a private ride to the hotel… All staff members provided great suggestions on local places to experience, assisted with getting set up with transportation, ordered us delivery food and tuk tuk rides.'),
    dict(name='Katie', context='One week with her partner',
         short='My partner and I have both traveled a good amount around the world and we both agreed the service here was some of the best we’ve ever seen.',
         full=['We had an AMAZING time staying here. The room was so spacious and comfortable and the kitchen was so handy, we used it for breakfasts and to make dinner one night when I wasn’t feeling well. The pool was immaculate and we loved just chilling in the cabana beds when we wanted to relax.',
               'The staff here are incredible and so kind. If I could rate them 100/10 I would. They answered every question my partner sent and helped us set up tons of activities. The cleaners were also very kind and ensured our room stayed spotless for our week there.',
               'My partner and I have both traveled a good amount around the world and we both agreed the service here was some of the best we’ve ever seen.',
               'The hotel is close to all that Pelada has to offer and a short ride from guiones and tons of other activities.']),
    dict(name='Jennifer', context='',
         short='The staff was warm and welcoming, making us feel like family… Every need we had was taken care of.',
         full=['This hotel met all of my expectations and then some. The staff was warm and welcoming, making us feel like family. The rooms were beautiful with huge floor to ceiling windows that greeted us with stunning views. Every need we had was taken care of. Book this hotel. You will not be disappointed!']),
    dict(name='jnoodleman', context='',
         short='This is a wonderful place. Very nice and quiet vibe at the hotel, rooms were spacious and comfortable, owners and employees all super friendly.',
         full=['This is a wonderful place. Very nice and quiet vibe at the hotel, rooms were spacious and comfortable, owners and employees all super friendly.']),
    dict(name='395jadj', context='',
         short='Great place, great location, very designed, comfortable and great staff.',
         full=['Great place, great location, very designed, comfortable and great staff.']),
]


# ---- FAQ (shared by /faq and the home page) ---------------------------------
def faq_data(pg):
    L = pg.link
    return [
        ('Booking & policies', [
            ('What are check-in and check-out times?', f'Check-in is from 3:00 pm and check-out is at 11:00 am. Arriving late or need something special? <a href="{WA}">Message us on WhatsApp</a> and we’ll plan around you.'),
            ('What is the cancellation policy?', '<p><strong>High and holiday season (November 1 – April 30):</strong> 50% is charged at booking and the balance 60 days before arrival. Cancellations or changes within 60 days of arrival are non-refundable.</p><p><strong>Green season (May 1 – October 31):</strong> a 50% deposit is charged at booking and the balance 30 days before arrival. Cancellations or changes within 30 days of arrival are charged in full.</p><p>If you cancel before these deadlines, your deposit is refunded minus a $120 cancellation fee. No-shows are charged 100%, and unused nights after an early departure can’t be refunded.</p>'),
            ('What taxes and fees are added to the rate?', 'Costa Rica’s 13% VAT, plus a $10 per night donation that goes to the Nosara non-profits that depend on local support: the Bomberos, Kitson Library, the Wildlife Conservation Association, the Nosara Civic Association, Nosara Animal Care and Dreamcatchers.'),
            ('Is there a minimum stay?', 'Minimum stays may apply in high and holiday season. The booking calendar shows the minimum for your dates.'),
            ('Why book directly with Domo?', f'You deal with our team from your first message: we can hold the right suite for you, plan your arrival and start arranging surf lessons, tables and transfers before you land. Questions before you book? <a href="{WA}">WhatsApp us</a>.'),
        ]),
        ('The suites', [
            ('Do the suites have kitchens?', 'Every suite has a living room and a fully equipped kitchenette with a small refrigerator, stove, toaster, blender and coffee maker.'),
            ('How many guests can stay in each suite?', f'One-bedroom suites are designed for two guests. The <a href="{L("king-suite")}">King Suite</a> can take a third guest on a deluxe inflatable queen bed for $50 per night plus tax. Two-bedroom suites (<a href="{L("queen-suites")}">Queen</a> and <a href="{L("corner-suite")}">Corner</a>) sleep up to four; each guest beyond two is $50 per night plus tax.'),
            ('Do the rooms have air-conditioning?', 'Yes. Every suite has its own individually controlled, energy-efficient A/C unit.'),
            ('Is the Wi-Fi reliable enough to work?', 'Yes. We run internet from three providers, so if one goes down we switch to another, and a whole-hotel generator keeps the lights and the Wi-Fi on during outages.'),
            ('Can I drink the water?', 'Our water runs through a six-stage filtration system.'),
        ]),
        ('Families, pets & house rules', [
            ('Is Domo kid-friendly?', 'Children are welcome. Domo is a small boutique hotel designed for a relaxed, adult pace, so we don’t offer a kids’ club or family activity program. We’re a great fit for families who want beach and nature days. The Loft Suite isn’t recommended for children under five.'),
            ('Are pets allowed?', 'No pets, including service animals, are permitted on the property.'),
            ('Is Domo non-smoking?', 'Domo is 100% smoke-, vape- and candle-free. A $200 cleaning fee applies to any room where this policy is broken. Smoking is also forbidden in public areas under Costa Rican law; reception can point you to designated areas.'),
            ('Is there parking?', 'Parking is complimentary for guests but limited, so please park mindfully and lock your vehicle.'),
        ]),
        ('Getting here & around', [
            ('Where is Domo Hotel Boutique?', f'{"Our boutique hotel is" if pg.path == "" else "<a href=" + chr(34) + L("") + chr(34) + ">Our boutique hotel in Nosara</a> is"} in Nosara, on the Pacific coast of Guanacaste, Costa Rica, 400 metres west of the Playa Pelada intersection. The beach at Playa Pelada is about a five-minute walk down our road, with Sunrise Café, a small bodega and a couple of great restaurants along the way. Playa Guiones is about a six-minute drive. <a href="{L("journal/playa-pelada-vs-playa-guiones")}">Pelada or Guiones?</a>'),
            ('What is the closest airport?', f'Liberia International Airport (LIR) is about 2 to 2½ hours away by road. From Liberia or San José you can also take a short domestic flight to Nosara’s airstrip (NOB). <a href="{L("journal/how-to-get-to-nosara")}">Our full guide to getting here</a>.'),
            ('Do I need a car in Nosara?', 'Not necessarily. Nosara’s roads are unpaved and can be tricky. Our team arranges airport transfers, car and quad rentals, and local rides, and the beach and restaurants nearby are walkable from the hotel.'),
            ('What can the concierge arrange?', f'Surf lessons and board rentals, yoga and wellness class schedules, spa, sauna and cold plunge appointments, ziplining, horseback riding and other jungle adventures, fishing and boat trips, sunset catamarans, restaurant reservations and every kind of transport. <a href="{L("discover-nosara")}">See what’s possible</a>.'),
        ]),
    ]


# ---- Layout -------------------------------------------------------------------
def tracking_head():
    return f'''<!-- Google Tag Manager (fires Google Ads + Microsoft Clarity) -->
<script>(function(w,d,s,l,i){{w[l]=w[l]||[];w[l].push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);}})(window,document,'script','dataLayer','{GTM}');</script>
<!-- Google Analytics 4 -->
<script async src="https://www.googletagmanager.com/gtag/js?id={GA4}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA4}');</script>
<!-- Meta Pixel -->
<script>!function(f,b,e,v,n,t,s){{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)}};if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');fbq('init','{META_PIXEL}');fbq('track','PageView');</script>'''


def hotel_ld(pg):
    return {
        '@type': 'Hotel', '@id': f'{SITE}/#hotel', 'name': 'Domo Hotel Boutique', 'alternateName': ['Domo Nosara', 'Domo Hotel'],
        'url': f'{SITE}/', 'logo': f'{SITE}/assets/logo-black.svg',
        'description': f'{TAGLINE_LEAD} {TAGLINE} Domo is a 13-suite boutique hotel in Nosara, Costa Rica, in a renovated landmark with Mediterranean arches and a dome, a short walk from the beach.',
        'slogan': f'{TAGLINE_LEAD} {TAGLINE}',
        'image': [f'{SITE}/assets/img/101-2400.jpg', f'{SITE}/assets/img/094-2400.jpg', f'{SITE}/assets/img/054-2400.jpg'],
        'telephone': US_TEL, 'email': EMAIL,
        'address': {'@type': 'PostalAddress', 'streetAddress': '400 m west of the Playa Pelada intersection', 'addressLocality': 'Nosara', 'addressRegion': 'Guanacaste', 'postalCode': '50206', 'addressCountry': 'CR'},
        'geo': {'@type': 'GeoCoordinates', 'latitude': GEO[0], 'longitude': GEO[1]},
        'hasMap': GOOGLE_REVIEWS, 'numberOfRooms': 13, 'checkinTime': '15:00', 'checkoutTime': '11:00',
        'petsAllowed': False, 'smokingAllowed': False, 'currenciesAccepted': 'USD',
        'sameAs': [IG],
        'amenityFeature': [{'@type': 'LocationFeatureSpecification', 'name': n, 'value': True} for n in
                           ['Outdoor saltwater pool', 'Poolside cabanas', 'Rancho lounge', 'Air conditioning', 'Kitchenette in every suite', 'Free parking',
                            'Internet with three providers', 'Backup generator', 'Concierge', 'Airport transfers arranged', 'Non-smoking property']],
        'potentialAction': {'@type': 'ReserveAction', 'target': {'@type': 'EntryPoint', 'urlTemplate': TR}, 'result': {'@type': 'LodgingReservation', 'name': 'Suite at Domo Hotel Boutique'}},
    }


def head(pg, title, desc, og_img='101', ld=None, extra=''):
    canon = SITE + '/' + (pg.path + '/' if pg.path else '')
    graph = [{'@type': 'WebSite', '@id': f'{SITE}/#website', 'url': f'{SITE}/', 'name': 'Domo Hotel Boutique', 'inLanguage': 'en'}]
    graph += ld or []
    ldjson = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, indent=1)
    og = f'{SITE}/assets/img/{og_img}-1600.jpg'
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canon}">
<meta name="robots" content="{'noindex, nofollow' if (STAGING or PREVIEW) else 'index, follow, max-image-preview:large'}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Domo Hotel Boutique">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{og}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#F9EFE1">
<link rel="icon" href="{pg.a('dome-black.svg')}" type="image/svg+xml">
<link rel="apple-touch-icon" href="{pg.a('apple-touch-icon.png')}">
<link rel="preload" href="{pg.a('fonts/lufga-300.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{pg.a('fonts/arinoe.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{pg.p}styles.css?v={ASSET_V}">
{extra}
<script type="application/ld+json">
{ldjson}
</script>
{'' if (PREVIEW or STAGING) else tracking_head()}
{gate_head() if STAGING else ''}
</head>'''


def booking_bar(pg):
    return f'''<form class="booking" id="booking" data-booking="header" action="{TR}/availability" method="get" aria-label="Check availability">
        <label class="field"><span>Check-in</span><input type="date" name="start_date" required></label>
        <label class="field"><span>Check-out</span><input type="date" name="end_date" required></label>
        <label class="field"><span>Guests</span>
          <select name="number_of_adults"><option value="1">1</option><option value="2" selected>2</option><option value="3">3</option><option value="4">4</option></select>
        </label>
        <button class="btn btn-blue" type="submit"><span class="long">Check availability</span><span class="short">Search</span></button>
      </form>'''


def header(pg, active=''):
    def cur(k):
        return ' aria-current="page"' if k == active else ''
    subs = ''.join(f'<a href="{pg.link(k)}">{SUITES[k]["h1"]}<small>{SUITES[k]["kind"]} · {SUITES[k]["sleeps"].lower()}</small></a>' for k in SUITE_ORDER)
    return f'''<a class="skip" href="#main">Skip to content</a>
{promo_bar(pg)}
<header class="site-header" id="header">
  <div class="wrap header-row">
    <a class="logo" href="{pg.link('')}" aria-label="Domo Hotel Boutique, home">{LOGO}</a>
    <nav class="nav" aria-label="Main">
      <div class="has-sub"><a href="{pg.link('stay')}"{cur('stay')}>Suites</a><div class="sub">{subs}<a href="{pg.link('stay')}"><strong>Compare all suites</strong></a></div></div>
      <a href="{pg.link('discover-nosara')}"{cur('discover-nosara')}>Discover Nosara</a>
      <a href="{pg.link('reviews')}"{cur('reviews')}>Reviews</a>
      <a href="{pg.link('about-us')}"{cur('about-us')}>About</a>
      <a href="{pg.link('faq')}"{cur('faq')}>FAQ</a>
    </nav>
    {booking_bar(pg)}
    <button class="menu-btn" type="button" aria-expanded="false" aria-controls="header"><i></i>Menu</button>
  </div>
</header>'''


def footer(pg):
    suites = ''.join(f'<li><a href="{pg.link(k)}">{SUITES[k]["h1"]}</a></li>' for k in SUITE_ORDER)
    return f'''
<footer class="site-footer" id="contact-footer">
  <div class="wrap">
    <div class="footer-grid">
      <div>
        <a class="footer-logo" href="{pg.link('')}" aria-label="Domo Hotel Boutique, home">{LOGO}</a>
        <p>{TAGLINE_LEAD[0].upper()}{TAGLINE_LEAD[1:]} {TAGLINE}</p>
        <p class="muted" style="color:rgba(249,239,225,.65)">400 m west of the Playa Pelada intersection<br>Nosara, Guanacaste, Costa Rica</p>
      </div>
      <div><h3>Suites</h3><ul>{suites}<li><a href="{pg.link('stay')}">Compare suites</a></li></ul></div>
      <div><h3>Explore</h3><ul>
        <li><a href="{pg.link('discover-nosara')}">Discover Nosara</a></li>
        <li><a href="{pg.link('reviews')}">Guest reviews</a></li>
        <li><a href="{pg.link('about-us')}">Our story</a></li>
        <li><a href="{pg.link('journal')}">Journal</a></li>
        <li><a href="{pg.link('faq')}">FAQ</a></li>
        <li><a href="{pg.link('promotions')}">Promotions</a></li>
        <li><a href="{pg.link('policies')}">Policies</a></li>
      </ul></div>
      <div><h3>Talk to us</h3><ul>
        <li><a class="ico-link" href="{TR}" data-book="footer">{I_CAL}Book a suite</a></li>
        <li><a class="ico-link" href="{WA}">{I_WA}WhatsApp {WA_DISPLAY}</a></li>
        <li><a class="ico-link" href="tel:{US_TEL}">{I_PHONE}US {US_DISPLAY}</a></li>
        <li><a class="ico-link" href="mailto:{EMAIL}">{I_MAIL}{EMAIL}</a></li>
        <li><a class="ico-link" href="{IG}">{I_IG}Instagram @domo.nosara</a></li>
        <li><a class="ico-link" href="{pg.link('contact')}">{I_CHAT}Contact page</a></li>
      </ul></div>
    </div>
    <div class="footer-news" data-newsletter-wrap>
      <p>Letters from Nosara: openings, swell season and the occasional secret. A few times a year.</p>
      <form class="news" data-newsletter>
        <label class="visually-hidden" for="news-email">Email address</label>
        <input id="news-email" name="email" type="email" placeholder="Your email" required autocomplete="email">
        <button class="btn btn-light" type="submit">Sign up</button>
        <p class="form-status" aria-live="polite"></p>
      </form>
    </div>
    <div class="fine"><span>© <span class="year">2026</span> Domo Hotel Boutique · Nosara, Costa Rica</span><span><a href="{pg.link('policies')}">Policies &amp; terms</a></span></div>
  </div>
</footer>
<a class="wa-float" href="{WA}" aria-label="Chat with Domo on WhatsApp">{I_WA}</a>
{promo_card(pg)}
{gate_body() if STAGING else ''}
{results_panel(pg) if V2 else ''}
<script src="{pg.p}main.js?v={ASSET_V}" defer></script>
</body>
</html>
'''


def results_panel(pg):
    data = {k: {'name': SUITES[k]['h1'], 'url': pg.link(k), 'img': pg.a(f"img/{SUITES[k]['card']}-1000.jpg"),
                'meta': f"{SUITES[k]['kind']} · {SUITES[k]['sleeps']} · {SUITES[k]['sqft']} sq ft"} for k in SUITE_ORDER}
    return f'''<dialog class="results" id="results" aria-label="Available suites">
  <div class="results-head"><div><h2>Your stay</h2><p></p></div><button class="results-close" type="button" aria-label="Close">×</button></div>
  <div class="results-body"></div>
</dialog>
<script>window.DOMO_SUITES = {json.dumps(data)};</script>'''


def page_hero(pg, img, alt, h1, sub='', crumbs=None):
    cr = ''
    if crumbs:
        cr = '<p class="crumbs">' + ' / '.join(f'<a href="{pg.link(l)}">{t}</a>' for t, l in crumbs) + '</p>'
    below = f'<section class="hero-sub"><div class="wrap"><p class="lede">{sub}</p></div></section>' if sub else ''
    return f'''<section class="page-hero">
    {pg.pic(img, alt, eager=True)}
    <div class="wrap">{cr}<h1>{h1}</h1></div>
  </section>{below}'''


def quotes_html(n=3, full=False, feature=False):
    out = []
    for q in QUOTES[:n]:
        if full:
            body = ''.join(f'<p>“{esc(t)}”</p>' if i == 0 and len(q['full']) == 1 else f'<p>{"“" if i == 0 else ""}{esc(t)}{"”" if i == len(q["full"]) - 1 else ""}</p>' for i, t in enumerate(q['full']))
            out.append(f'<blockquote class="quote quote-full">{STARS}{body}<footer>{esc(q["name"])}{" · " + esc(q["context"]) if q["context"] else ""} · Google review</footer></blockquote>')
        elif feature and q.get('featured'):
            out.append(f'<blockquote class="quote quote-feature">{STARS}<p class="big-q">“{esc(q["short"])}”</p><p class="lead-q">“{esc(q["lead"])}”</p><footer>{esc(q["name"])} · {esc(q["context"])} · Google review</footer></blockquote>')
        else:
            out.append(f'<blockquote class="quote">{STARS}<p>“{esc(q["short"])}”</p><footer>{esc(q["name"])} · Google review</footer></blockquote>')
    return '\n'.join(out)


def suite_card(pg, k, sizes='(max-width: 680px) 100vw, 50vw'):
    s = SUITES[k]
    return f'''<a class="suite-card" href="{pg.link(k)}">
        <div class="img">{pg.pic(s["card"], s["h1"] + " at Domo Hotel Boutique", sizes)}</div>
        <h3>{s["h1"]}</h3>
        <ul class="facts"><li>{s["kind"]}</li><li>{s["sleeps"]}</li><li>{s["sqft"]} sq ft</li></ul>
        <p>{s["short"]}</p>
        <span class="more">View the suite</span>
      </a>'''


def breadcrumbs_ld(items):
    return {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE + '/' + (u + '/' if u else '')} for i, (n, u) in enumerate(items)]}


def faq_ld(groups):
    import re
    qs = []
    for _, items in groups:
        for q, a in items:
            qs.append({'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': re.sub(r'<[^>]+>', '', a)}})
    return {'@type': 'FAQPage', '@id': f'{SITE}/faq/#faq', 'mainEntity': qs}


def faq_html(items):
    out = []
    for q, a in items:
        body = a if a.startswith('<p>') else f'<p>{a}</p>'
        out.append(f'<details><summary>{q}</summary><div>{body}</div></details>')
    return '\n'.join(out)


def ig_grid(pg):
    pics = ['069', '157', '178', '094', '154' if (IMG_DIR / '154-1000.jpg').exists() else '113', '181']
    cells = ''.join(f'<a href="{IG}" aria-label="Domo on Instagram">{pg.pic(n, "Domo Hotel Boutique on Instagram", "(max-width: 1060px) 33vw, 17vw")}</a>' for n in pics)
    return cells


# =============================== PAGES =========================================
pages = {}


def home():
    if V3:
        return home_v3()
    pg = Page('')
    L = pg.link
    groups = faq_data(pg)
    top_faq = [groups[0][1][0], groups[1][1][0], groups[1][1][1], groups[3][1][1], groups[0][1][1]]
    ld = [hotel_ld(pg)]
    out = head(pg, 'Domo Hotel Boutique | Luxury Boutique Hotel in Nosara, Costa Rica',
               f'13-suite boutique hotel in Nosara, Costa Rica. Rated 5.0 on Google from {REVIEWS} reviews. Suites with kitchens, pool, rancho and concierge. Book direct.', ld=ld)
    out += f'''
<body class="home"{BODY_ATTR}>
{header(pg)}
<main id="main">
  <section class="hero">
    {pg.pic('101', 'Domo’s arched poolside cabana with striped cushions, framed by tropical gardens', eager=True)}
    <h1 class="hero-place">Boutique hotel in Nosara <span>·</span> Costa Rica</h1>
    <div class="wrap hero-copy">
      <p class="belief">{TAGLINE_LEAD} {TAGLINE}</p>
      <div class="hero-actions">
        <a class="btn btn-blue" href="{TR}" data-book="hero">Check availability</a>
        <a class="hero-proof" href="{L('reviews')}">{STARS} 5.0 from {REVIEWS} Google reviews</a>
      </div>
    </div>
  </section>

  <section class="proof" aria-label="Domo at a glance">
    <div class="wrap proof-row">
      <div class="proof-item"><strong>5.0 ★</strong><span>on Google from {REVIEWS} reviews</span></div>
      <div class="proof-item"><strong>13 suites</strong><span>One and two bedrooms, each with a kitchenette</span></div>
      <div class="proof-item"><strong>A landmark</strong><span>Restored and designed down to the tile</span></div>
      <div class="proof-item"><strong>Your host</strong><span>A guest experience manager and a concierge who says yes</span></div>
    </div>
  </section>

  <section class="section">
    <div class="wrap split">
      <div>
        <p class="eyebrow">Small by design</p>
        <h2>A landmark of Nosara, made new</h2>
        <p class="lede">Domo Hotel Boutique is a 13-suite boutique hotel in Nosara, on Costa Rica’s Pacific coast. The beach is about a five-minute walk down our road, Playa Guiones and its surf are about six minutes by car, and the cafés, yoga studios and surf schools that make Nosara special are all close by.</p>
        <p>Domo gives new life to one of Nosara’s best-known buildings. Grand arches, a white dome and black-and-white tile meet the green of the Nosara jungle, and just thirteen suites share it.</p>
        <p>Every suite is designed from the ground up: Moroccan lanterns, hand-laid tile, local hardwoods and arched windows onto the jungle, with a living room and kitchen through a breezy archway and one or two bedrooms beyond. There is nothing else in Nosara quite like it.</p>
        <p><a class="text-link" href="{L('about-us')}">Our story</a></p>
      </div>
      <div class="arch">{pg.pic('184', 'Arched white corridor at Domo with black-and-white tile and round mirrors', '(max-width: 1060px) 100vw, 45vw')}</div>
    </div>
  </section>

  <section class="section-tight bg-blue" id="hospitality">
    <div class="wrap">
      <div class="section-head">
        <div><p class="eyebrow">The Domo way</p><h2>Hospitality, beyond reason</h2></div>
        <p class="lede">Our guests rarely write about the tile. They write about Xochitl, “so personable,” and Jeffry, who “genuinely made everything perfect.” We came from Charleston, where you offer a cold drink before anyone asks, and we’ve built a whole team around that instinct.</p>
      </div>
      <div class="svc four" style="background:rgba(255,255,255,.25);border-color:rgba(255,255,255,.25)">
        {''.join(f'<div style="background:var(--blue)"><h3>{t}</h3><p style="color:rgba(255,255,255,.85)">{d}</p></div>' for t, d in HOSPITALITY)}
      </div>
    </div>
  </section>

  <section class="section bg-white" id="suites">
    <div class="wrap">
      <div class="section-head">
        <h2>The suites</h2>
        <p class="lede">Four ways to stay, all with a living room, kitchenette, A/C, premium linens and our three-provider internet. <a class="text-link" href="{L('stay')}">Compare suites</a></p>
      </div>
      <div class="suite-grid">
        {''.join(suite_card(pg, k) for k in SUITE_ORDER)}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="wrap">
      <div class="section-head">
        <h2>Slow days, well spent</h2>
        <p class="lede">A custom-tiled saltwater pool in the courtyard, two arched cabanas, loungers in the sun and the thatched Domo Rancho, all wrapped in native gardens that bring the hummingbirds, butterflies and howler monkeys.</p>
      </div>
      <div class="spaces">
        <figure>{pg.pic('094', 'The thatched Domo Rancho lounge surrounded by jungle', '(max-width: 1060px) 100vw, 46vw')}<figcaption><strong>The Rancho</strong><span>Long lunches, card games, Jenga and new friends under a hand-thatched roof.</span></figcaption></figure>
        <figure>{pg.pic('155', 'Guests swimming in Domo’s green-tiled pool beneath the arched cabanas', '(max-width: 1060px) 50vw, 27vw')}<figcaption><strong>The pool</strong><span>Hand-laid green tile in the courtyard.</span></figcaption></figure>
        <figure>{pg.pic('105', 'Striped cushions in a whitewashed arched cabana by the pool', '(max-width: 1060px) 50vw, 27vw')}<figcaption><strong>The cabanas</strong><span>Read, nap, repeat.</span></figcaption></figure>
        <figure>{pg.pic('112', 'A howler monkey in the trees above Domo', '(max-width: 1060px) 50vw, 27vw')}<figcaption><strong>The neighbours</strong><span>Howler monkeys at breakfast.</span></figcaption></figure>
        <figure>{pg.pic('200', 'A guest relaxing on a lounger by the pool among palms', '(max-width: 1060px) 50vw, 27vw')}<figcaption><strong>The gardens</strong><span>Native plants, all around.</span></figcaption></figure>
      </div>
    </div>
  </section>

  <section class="section bg-dark" id="reviews">
    <div class="wrap">
      <div class="reviews-head">
        <div>
          <p class="eyebrow">5.0 ★ on Google from {REVIEWS} reviews</p>
          <h2>Guests come for the design.<br>They write about the people.</h2>
        </div>
        <div class="score"><span class="big">5.0</span><span>{STARS}<span style="display:block">{REVIEWS} reviews on Google<br>{TRIP_SCORE} on Tripadvisor ({TRIP_COUNT} reviews)</span></span></div>
      </div>
      <div class="quotes featured">
        {quotes_html(3, feature=True)}
      </div>
      <p style="margin-top:36px;display:flex;gap:12px;flex-wrap:wrap"><a class="btn btn-light" href="{L('reviews')}">More guest stories</a><a class="btn btn-line" href="{GOOGLE_REVIEWS}" rel="noopener" style="color:var(--cream)">Read them all on Google</a></p>
    </div>
  </section>

  <section class="section" id="film">
    <div class="wrap">
      <div class="section-head">
        <h2>See Domo</h2>
        <p class="lede">A minute in Nosara: the coastline, the morning ride to the waves, the pool and the suites.</p>
      </div>
      <div class="film-player">
        <video playsinline preload="none" poster="{pg.a('img/film-poster.jpg')}"><source src="{pg.a('video/domo-film.mp4')}" type="video/mp4"></video>
        <button class="film-play" type="button" aria-label="Play the Domo film"><span>{I_PLAY}Play the film · 1 min</span></button>
      </div>
    </div>
  </section>

  <section class="section bg-white">
    <div class="wrap">
      <div class="section-head">
        <div><p class="eyebrow">Concierge</p><h2>Tell us the trip. We’ll plan the days.</h2></div>
        <p class="lede">Send us your wish list before you arrive and we’ll build your stay around it. <a class="text-link" href="{L('discover-nosara')}">Discover Nosara</a></p>
      </div>
      <div class="svc">
        <div><h3>Surf</h3><p>First lessons to dawn patrol: we match you with the right local surf school, board and break.</p></div>
        <div><h3>Wellness</h3><p>Yoga, pilates, breathwork and more. We share the schedules and book your spot.</p></div>
        <div><h3>Spa &amp; recovery</h3><p>Massage, sauna and cold-plunge appointments, coordinated around your days.</p></div>
        <div><h3>Jungle &amp; sea</h3><p>Ziplining, horseback riding, paddle boarding, fishing and sunset catamarans.</p></div>
        <div><h3>The right tables</h3><p>Recommendations and reservations at Nosara’s best spots, which matters in high season.</p></div>
        <div><h3>Getting around</h3><p>Airport transfers, car and quad rentals, and local rides, all handled.</p></div>
      </div>
    </div>
  </section>

  <section class="section">
    <div class="wrap split rev">
      <div>
        <p class="eyebrow">Our story</p>
        <h2>From the land of “y’all” to Nosara</h2>
        <p class="lede">We’re a family from Charleston, South Carolina, where we make eye contact, say please and thank you, and offer a cold drink on a hot day.</p>
        <p>We found Nosara in 2016, when we discovered surfing. In 2021 we came for a year of travel, and we never left. Domo is our way of sharing this place, and that hospitality, with you.</p>
        <p><a class="text-link" href="{L('about-us')}">Read our story</a></p>
      </div>
      <div class="arch">{pg.pic('157', 'Two guests on a motorbike with a surfboard outside the Domo sign', '(max-width: 1060px) 100vw, 45vw')}</div>
    </div>
  </section>

  <section class="section-tight bg-white">
    <div class="narrow">
      <h2 class="center">Good to know</h2>
      <div class="faq-list">{faq_html(top_faq)}</div>
      <p class="center" style="margin-top:28px"><a class="text-link" href="{L('faq')}">All questions</a> &nbsp;·&nbsp; <a class="text-link" href="{WA}">Ask us on WhatsApp</a></p>
    </div>
  </section>

  <section class="section-tight">
    <div class="wrap">
      <div class="reviews-head" style="margin-bottom:24px"><h2 style="margin:0">@domo.nosara</h2><a class="text-link" href="{IG}">Follow on Instagram</a></div>
      <div class="ig-grid">{ig_grid(pg)}</div>
    </div>
  </section>

  <section class="cta-band">
    {pg.pic('158', 'Domo’s pool and arched cabanas in late-afternoon light')}
    <div class="wrap">
      <h2>Your suite is waiting</h2>
      <p class="lede">Book directly with our team: we’ll start planning your Nosara days the moment you do.</p>
      <p style="margin-top:28px"><a class="btn btn-light" href="{TR}" data-book="footer-cta">Check availability</a></p>
    </div>
  </section>
</main>'''
    out += footer(pg)
    pages[''] = out



# ---- V3: image-led homepage (experiment) --------------------------------------
GALLERY = [
    ('054', 'The King Suite', 'King Suite: living room under Moroccan lanterns, arched windows and a black-and-white tiled wall'),
    ('094', 'The Rancho', 'The thatched Domo Rancho lounge surrounded by jungle'),
    ('155', 'The saltwater pool', 'Guests swimming in Domo’s green-tiled saltwater pool beneath the arched cabanas'),
    ('184', 'The arches', 'Arched white corridor at Domo with black-and-white tile and round mirrors'),
    ('111', 'The Loft Suite', 'Loft Suite through its carved teal door: living room, arched doorway and floating wooden stairs'),
    ('105', 'The cabanas', 'Striped cushions in a whitewashed arched cabana by the pool'),
    ('168', 'The outdoor shower', 'Copper rain shower over green herringbone tile, framed by palms'),
    ('157', 'Surf mornings', 'Two guests on a motorbike with a surfboard outside the Domo sign'),
    ('112', 'The neighbours', 'A howler monkey in the trees above Domo'),
]
HOSPITALITY_V3 = [
    ('137', 'Before you land', 'Groceries, your ride and first days, arranged.', 'A guest opening the teal door of her suite'),
    ('114', 'Your guest experience manager', 'One host from your first message.', 'Guests relaxing together at the Domo Rancho'),
    ('039', 'Housekeeping on your schedule', 'Thorough, quiet, and timed around your day.', 'A freshly made king bed with jungle views through tall black-framed windows'),
    ('085', 'The Rancho', 'Cards, Jenga and afternoons that run long.', 'A guest walking through the thatched Domo Rancho lounge'),
]
# Word-for-word fragments of real Google reviews (full text on /reviews).
GLANCE_QUOTES = [
    ('I have never experienced this level of hospitality before.', 'Bryanna', 'Honeymoon'),
    ('…the service here was some of the best we’ve ever seen.', 'Katie', 'One week with her partner'),
    ('The staff was warm and welcoming, making us feel like family.', 'Jennifer', 'Google review'),
]


def home_v3():
    pg = Page('')
    L = pg.link
    groups = faq_data(pg)
    top_faq = [groups[0][1][0], groups[1][1][0], groups[1][1][1], groups[3][1][1], groups[0][1][1]]
    ld = [hotel_ld(pg)]
    out = head(pg, 'Domo Hotel Boutique | Luxury Boutique Hotel in Nosara, Costa Rica',
               f'13-suite boutique hotel in Nosara, Costa Rica. Rated 5.0 on Google from {REVIEWS} reviews. Suites with kitchens, pool, rancho and concierge. Book direct.', ld=ld)
    slides = ''.join(f'<figure class="slide">{pg.pic(n, alt, "(max-width: 680px) 86vw, 44vw")}<figcaption>{cap}</figcaption></figure>' for n, cap, alt in GALLERY)
    svc = ''.join(f'<figure class="svc-card">{pg.pic(n, alt, "(max-width: 680px) 86vw, (max-width: 1060px) 46vw, 23vw")}<figcaption><h3>{t}</h3><p>{d}</p></figcaption></figure>' for n, t, d, alt in HOSPITALITY_V3)
    quotes = ''.join(f'<blockquote class="glance-q">{STARS}<p>“{esc(q)}”</p><footer>{who} · {ctx}</footer></blockquote>' for q, who, ctx in GLANCE_QUOTES)
    cards = ''.join(f'<a class="suite-card" href="{pg.link(k)}"><div class="img">{pg.pic(SUITES[k]["card"], SUITES[k]["h1"] + " at Domo Hotel Boutique", "(max-width: 680px) 100vw, 50vw")}</div><h3>{SUITES[k]["h1"]}</h3><ul class="facts"><li>{SUITES[k]["kind"]}</li><li>{SUITES[k]["sleeps"]}</li><li>{SUITES[k]["sqft"]} sq ft</li></ul><span class="more">View the suite</span></a>' for k in SUITE_ORDER)
    chips = ''.join(f'<li>{c}</li>' for c in ['Surf lessons', 'Yoga &amp; wellness', 'Spa &amp; massage', 'Ziplining &amp; horseback', 'The right tables', 'Airport transfers'])
    out += f'''
<body class="home"{BODY_ATTR}>
{header(pg)}
<main id="main">
  <section class="hero">
    {pg.pic('101', 'Domo’s arched poolside cabana with striped cushions, framed by tropical gardens', eager=True)}
    <h1 class="hero-place">Boutique hotel in Nosara <span>·</span> Costa Rica</h1>
    <div class="wrap hero-copy">
      <p class="belief">{TAGLINE_LEAD} {TAGLINE}</p>
      <div class="hero-actions">
        <a class="btn btn-blue" href="{TR}" data-book="hero">Check availability</a>
        <a class="hero-proof" href="{L('reviews')}">{STARS} 5.0 from {REVIEWS} Google reviews</a>
      </div>
    </div>
  </section>

  <section class="proof" aria-label="Domo at a glance">
    <div class="wrap proof-row">
      <div class="proof-item"><strong>5.0 ★</strong><span>on Google from {REVIEWS} reviews</span></div>
      <div class="proof-item"><strong>13 suites</strong><span>Each with a kitchenette</span></div>
      <div class="proof-item"><strong>A landmark</strong><span>Restored, down to the tile</span></div>
      <div class="proof-item"><strong>Your host</strong><span>Guest experience manager and concierge</span></div>
    </div>
  </section>

  <section class="section gallery-section" aria-labelledby="gallery-title">
    <div class="wrap gallery-head">
      <div><h2 id="gallery-title">A landmark of Nosara, made new</h2><p class="lede">Domo Hotel Boutique is a 13-suite boutique hotel in Nosara, on Costa Rica’s Pacific coast, in a restored landmark of grand arches and a white dome. The beach is about a five-minute walk down our road, and Playa Guiones and its surf are about six minutes by car.</p></div>
      <div class="gallery-nav"><span class="gallery-count" aria-live="polite"></span><button type="button" class="g-prev" aria-label="Previous photo">‹</button><button type="button" class="g-next" aria-label="Next photo">›</button></div>
    </div>
    <div class="v3-gallery" tabindex="0" aria-label="Photos of Domo, scroll sideways">{slides}</div>
  </section>

  <section class="section-tight" id="hospitality">
    <div class="wrap">
      <div class="section-head">
        <div><p class="eyebrow">The Domo way</p><h2>Hospitality, beyond reason</h2></div>
        <p class="lede">Our guests rarely write about the tile. They write about Xochitl, “so personable,” and Jeffry, who “genuinely made everything perfect.” We came from Charleston, where you offer a cold drink before anyone asks, and we’ve built a whole team around that instinct.</p>
      </div>
      <div class="svc-cards">{svc}</div>
    </div>
  </section>

  <section class="section bg-white" id="suites">
    <div class="wrap">
      <div class="section-head">
        <h2>The suites</h2>
        <p class="lede"><a class="text-link" href="{L('stay')}">Compare all four</a></p>
      </div>
      <div class="suite-grid">{cards}</div>
    </div>
  </section>

  <section class="section bg-dark" id="reviews">
    <div class="wrap">
      <div class="glance-score"><span class="big">5.0</span><span class="glance-meta">{STARS}<strong>{REVIEWS} Google reviews</strong><span>{TRIP_SCORE} on Tripadvisor ({TRIP_COUNT} reviews)</span></span></div>
      <div class="glance-quotes">{quotes}</div>
      <p class="glance-links"><a class="btn btn-light" href="{L('reviews')}">Guest stories</a><a class="btn btn-line" href="{GOOGLE_REVIEWS}" rel="noopener" style="color:var(--cream)">Read them on Google</a></p>
    </div>
  </section>

  <section class="section" id="film">
    <div class="wrap">
      <h2 style="margin-bottom:24px">See Domo</h2>
      <div class="film-player">
        <video playsinline preload="none" poster="{pg.a('img/film-poster.jpg')}"><source src="{pg.a('video/domo-film.mp4')}" type="video/mp4"></video>
        <button class="film-play" type="button" aria-label="Play the Domo film"><span>{I_PLAY}Play the film · 1 min</span></button>
      </div>
    </div>
  </section>

  <section class="section-tight bg-white">
    <div class="wrap concierge-v3">
      <div><p class="eyebrow">Concierge</p><h2>Tell us the trip. We’ll plan the days.</h2></div>
      <ul class="chips">{chips}</ul>
      <p class="concierge-actions"><a class="btn btn-blue" href="{WA}">Plan on WhatsApp</a><a class="text-link" href="{L('discover-nosara')}">Discover Nosara</a></p>
    </div>
  </section>

  <section class="section-tight">
    <div class="narrow">
      <h2 class="center">Good to know</h2>
      <div class="faq-list">{faq_html(top_faq)}</div>
      <p class="center" style="margin-top:28px"><a class="text-link" href="{L('faq')}">All questions</a> &nbsp;·&nbsp; <a class="text-link" href="{WA}">Ask us on WhatsApp</a></p>
    </div>
  </section>

  <section class="section-tight bg-white">
    <div class="wrap">
      <div class="reviews-head" style="margin-bottom:24px"><h2 style="margin:0">@domo.nosara</h2><a class="text-link" href="{IG}">Follow on Instagram</a></div>
      <div class="ig-grid">{ig_grid(pg)}</div>
    </div>
  </section>

  <section class="cta-band">
    {pg.pic('158', 'Domo’s pool and arched cabanas in late-afternoon light')}
    <div class="wrap">
      <h2>Your suite is waiting</h2>
      <p style="margin-top:28px"><a class="btn btn-light" href="{TR}" data-book="footer-cta">Check availability</a></p>
    </div>
  </section>
</main>'''
    out += footer(pg)
    pages[''] = out


def stay():
    pg = Page('stay')
    L = pg.link
    rows = ''.join(f'<tr><th scope="row"><a href="{L(k)}">{SUITES[k]["h1"]}</a></th><td>{SUITES[k]["kind"]}</td><td>{SUITES[k]["beds"]}</td><td>{SUITES[k]["sleeps"]}</td><td>{SUITES[k]["sqft"]} sq ft</td><td>{SUITES[k]["floor"]}</td></tr>' for k in SUITE_ORDER)
    ld = [hotel_ld(pg), breadcrumbs_ld([('Home', ''), ('Suites', 'stay')])]
    out = head(pg, 'Luxury Suites in Nosara, Costa Rica | Domo Hotel Boutique',
               'Compare Domo’s King, Loft, Queen and Corner Suites in Nosara, Costa Rica: one- and two-bedroom suites with kitchenettes, pool, cabanas and rancho. Book direct.', og_img='054', ld=ld)
    out += f'''
<body{BODY_ATTR}>
{header(pg, 'stay')}
<main id="main">
  {page_hero(pg, '069', 'King Suite bedroom with Moroccan lanterns and arched windows', 'Boutique suites in Nosara', 'Thirteen suites, four ways to stay. Every one with a living room, a kitchenette and the quiet you came for.', [('Home', ''), ('Suites', 'stay')])}
  <section class="section">
    <div class="wrap">
      <div class="section-head">
        <h2>Stay at Domo</h2>
        <div>
          <p class="lede">Mediterranean architecture, black-and-white detail and the green of the jungle, a short walk from the beach and restaurants of Nosara.</p>
          <p style="margin-top:18px"><a href="{L('')}">Domo Hotel Boutique</a> has thirteen suites in four styles, all in one restored landmark in Nosara, Costa Rica. Choose a one-bedroom <a href="{L('king-suite')}">King Suite</a> with a desk and an L-shaped sofa, the <a href="{L('loft-suite')}">Loft Suite</a> tucked inside the dome, or a two-bedroom <a href="{L('queen-suites')}">Queen</a> or <a href="{L('corner-suite')}">Corner Suite</a> that sleeps four.</p>
          <p style="margin-top:14px">Every suite has a living room and a kitchenette, so slow breakfasts and dinners in are easy, and every stay comes with a guest experience manager and a concierge who plans surf lessons, yoga, tables and transfers. The beach is about a five-minute walk away, and Playa Guiones about six minutes by car.</p>
        </div>
      </div>
      <div class="suite-grid">{''.join(suite_card(pg, k) for k in SUITE_ORDER)}</div>
    </div>
  </section>
  <section class="section-tight bg-white">
    <div class="wrap">
      <h2>Compare the suites</h2>
      <div style="overflow-x:auto"><table class="compare">
        <thead><tr><th>Suite</th><th>Bedrooms</th><th>Beds</th><th>Guests</th><th>Size</th><th>Setting</th></tr></thead>
        <tbody>{rows}</tbody>
      </table></div>
      <p class="muted">Every suite: kitchenette (small fridge, stove, toaster, blender, coffee maker), living room, individually controlled A/C, premium linens, local organic bath products, in-room safe, internet from three providers, six-stage water filtration and a whole-hotel generator.</p>
      <p style="margin-top:24px"><a class="btn btn-blue" href="{TR}" data-book="stay-compare">Check availability</a></p>
    </div>
  </section>
  <section class="section">
    <div class="wrap">
      <div class="section-head"><h2>The spaces</h2><p class="lede">Plunge into the saltwater pool, lounge in a Mediterranean-inspired cabana, or meet the other guests under the thatched roof of the Domo Rancho. Sunrise Café is right next door.</p></div>
      <div class="spaces">
        <figure>{pg.pic('094', 'The Domo Rancho', '(max-width: 1060px) 100vw, 46vw')}<figcaption><strong>The Rancho</strong><span>Rest under the custom thatched roof.</span></figcaption></figure>
        <figure>{pg.pic('158', 'The pool', '(max-width: 1060px) 50vw, 27vw')}<figcaption><strong>The pool</strong><span>Saltwater and custom-tiled, in the courtyard.</span></figcaption></figure>
        <figure>{pg.pic('103', 'The cabanas', '(max-width: 1060px) 50vw, 27vw')}<figcaption><strong>The cabanas</strong><span>Two of them, by the water.</span></figcaption></figure>
        <figure>{pg.pic('185', 'Arched hallway', '(max-width: 1060px) 50vw, 27vw')}<figcaption><strong>The arches</strong><span>A landmark, restored.</span></figcaption></figure>
        <figure>{pg.pic('089', 'Rancho lounge seating', '(max-width: 1060px) 50vw, 27vw')}<figcaption><strong>The gardens</strong><span>Hummingbirds included.</span></figcaption></figure>
      </div>
    </div>
  </section>
</main>'''
    out += footer(pg)
    pages['stay'] = out


def suite_page(k):
    s = SUITES[k]
    pg = Page(k)
    L = pg.link
    others = [o for o in SUITE_ORDER if o != k]
    x = SUITE_EXTRA[k]
    gal = ''.join(f'<button type="button" data-full="{pg.full(n)}">{pg.pic(n, x["alts"].get(n, s["h1"] + " at Domo Hotel Boutique, photo " + str(i + 1)), "(max-width: 1060px) 50vw, 25vw")}</button>' for i, n in enumerate(s['gallery']))
    where = f'<p>The {s["name"]} is one of thirteen suites at Domo Hotel Boutique, a <a href="{L("")}">boutique hotel in Nosara</a>, Costa Rica. {NEAR} {x["who"]}</p>'
    suite_faq_ld = faq_ld([('', x['faqs'])]); suite_faq_ld['@id'] = f'{SITE}/{k}/#faq'
    variants = ''
    if s.get('variants'):
        variants = ''.join(f'<div class="variant"><h3>{t}</h3><p style="margin:0">{d}</p></div>' for t, d in s['variants'])
    body = ''.join(f'<p>{b}</p>' for b in s['body']) + where
    amen = ''.join(f'<li>{a}</li>' for a in s['amen'])
    room_ld = {'@type': 'Suite', '@id': f'{SITE}/{k}/#suite', 'name': f'{s["h1"]} at Domo Hotel Boutique', 'description': s['desc'],
               'url': f'{SITE}/{k}/', 'image': [f'{SITE}/assets/img/{n}-1600.jpg' for n in s['gallery'][:4]],
               'floorSize': {'@type': 'QuantitativeValue', 'value': s['sqft'], 'unitCode': 'FTK'},
               'numberOfRooms': 2 if '2' in s['kind'] else 1,
               'bed': {'@type': 'BedDetails', 'typeOfBed': s['bed_type'], 'numberOfBeds': s['n_beds']},
               'occupancy': {'@type': 'QuantitativeValue', 'maxValue': s['occ']},
               'amenityFeature': [{'@type': 'LocationFeatureSpecification', 'name': a, 'value': True} for a in s['amen'][1:]],
               'containedInPlace': {'@id': f'{SITE}/#hotel'}}
    ld = [hotel_ld(pg), room_ld, suite_faq_ld, breadcrumbs_ld([('Home', ''), ('Suites', 'stay'), (s['h1'], k)])]
    out = head(pg, s['title'], s['desc'], og_img=s['hero'], ld=ld)
    out += f'''
<body data-suite="{k}"{BODY_ATTR}>
{header(pg, 'stay')}
<main id="main">
  {page_hero(pg, s['hero'], s['h1'] + ' at Domo Hotel Boutique', s['h1'], '', [('Home', ''), ('Suites', 'stay'), (s['name'], k)])}
  <section class="section">
    <div class="wrap suite-layout">
      <div>
        <ul class="suite-facts"><li>{s['kind']}</li><li>{s['beds']}</li><li>{s['sleeps']}</li><li>{s['sqft']} sq ft</li><li>{s['floor']}</li></ul>
        <div class="suite-copy">{body}</div>
        {variants}
        <h2 class="suite-sub">In the suite</h2>
        <ul class="amen">{amen}</ul>
        <p class="muted">{s['note']}</p>
      </div>
      <aside class="book-card" aria-label="Book the {s['name']}">
        <h2>{s['name']}</h2>
        <ul class="facts"><li>{s['kind']}</li><li>{s['sleeps']}</li></ul>
        <form data-booking="{k}" action="{TR}/availability" method="get">
          <label>Check-in<input type="date" name="start_date" required></label>
          <label>Check-out<input type="date" name="end_date" required></label>
          <label class="full">Guests<select name="number_of_adults">{''.join(f'<option value="{n}"{" selected" if n == 2 else ""}>{n} guest{"s" if n > 1 else ""}</option>' for n in range(1, s['occ'] + 1))}</select></label>
          <button class="btn btn-blue full" type="submit">Check availability</button>
        </form>
        <ul class="assure">
          <li>Rated 5.0 from {REVIEWS} Google reviews</li>
          <li>Your guest experience manager from the moment you book</li>
          <li>Housekeeping that works around your schedule</li>
        </ul>
        <p class="ask">Questions? <a href="{WA}">WhatsApp us</a> · <a href="tel:{US_TEL}">{US_DISPLAY}</a></p>
      </aside>
    </div>
  </section>
  <section class="section-tight bg-white">
    <div class="wrap">
      <h2>Photos</h2>
      <div class="gallery">{gal}</div>
    </div>
  </section>
  <section class="section-tight bg-dark">
    <div class="wrap">
      <div class="reviews-head"><h2 style="margin:0">5.0 from {REVIEWS} Google reviews</h2><a class="text-link" href="{GOOGLE_REVIEWS}" rel="noopener">Read them on Google</a></div>
      <div class="quotes">{quotes_html()}</div>
    </div>
  </section>
  <section class="section-tight">
    <div class="narrow">
      <h2>{s['name']} questions</h2>
      <div class="faq-list">{faq_html(x['faqs'])}</div>
      <p class="muted" style="margin-top:18px">More answers on our <a href="{L('faq')}">FAQ page</a>.</p>
    </div>
  </section>
  <section class="section-tight">
    <div class="wrap">
      <h2>Other suites</h2>
      <div class="others">{''.join(suite_card(pg, o, '(max-width: 1060px) 100vw, 33vw') for o in others)}</div>
    </div>
  </section>
</main>
<dialog class="lightbox" id="lightbox" aria-label="Photo viewer"><div class="lb-inner"><img alt=""><button class="lb-btn lb-close" type="button" aria-label="Close">×</button><button class="lb-btn lb-prev" type="button" aria-label="Previous photo">‹</button><button class="lb-btn lb-next" type="button" aria-label="Next photo">›</button><p class="lb-count"></p></div></dialog>'''
    out += footer(pg)
    pages[k] = out


# ---- Discover Nosara: places near Domo. Times are approximate, from Domo's door. ----
NEARBY = [
    ('Eat and drink', [
        ('Sunrise Coffee', '30-second walk', 'Breakfast, brunch and serious coffee, right beside the hotel.'),
        ('Pulpo', '1 min walk', 'Asian fusion with a cult following: crispy-rice tuna tartare, wings and tropical cocktails. Dinner, Tuesday to Saturday.'),
        ('El Chivo Cantina', '1 min walk', 'Tacos, margaritas and live music on Taco Tuesdays and Fridays. Happy hour daily from 4 to 6.'),
        ('La Bodega', '1 min walk', 'A well-stocked little grocery and deli: bread, sandwiches, coffee, beer and wine.'),
        ('Olga’s Beach Bar', '5 min walk', 'Great local bar right on the beach: super cold beers and bar food.'),
        ('Restaurante La Luna', '6 min walk', 'Mediterranean plates on the rocks above the beach. Book ahead for sunset.'),
        ('Rosi’s', '3 min by car', 'A local favourite for Costa Rican breakfasts and lunches.'),
    ]),
    ('Surf', [
        ('Playa Pelada, our beach', '5 min walk', 'Two waves: a right point break directly in front as you walk down our road, and a long left at the south end. Tide pools at low tide, and Nosara’s favourite sunset.'),
        ('Playa Guiones', '6 min by car', 'Nosara’s long, consistent beach break, with waves for every level.'),
        ('Agua Tibia Surf School', '9 min by car', 'Where we send most of our guests for lessons, from first-timers up. We book it for you.'),
    ]),
    ('Yoga and wellness', [
        ('Bodhi Tree Yoga Resort', '7 min by car', 'Drop-in yoga and pilates classes in open-air shalas.'),
        ('Aleo Studio', '8 min by car', 'Pilates, barre and strength classes in a studio that looks out on the jungle.'),
        ('Harmony Healing Center', '7 min by car', 'Yoga classes in an open-air studio in the jungle, plus spa, sauna and cold plunge.'),
        ('Nosara Blue', '30-second walk', 'Yoga, meditation and sound healing classes, just across the street.'),
    ]),
    ('Nature and day trips', [
        ('Ostional Wildlife Refuge', '15–20 min by car', 'Mass nestings (arribadas) of olive ridley turtles. Visits go with a certified local guide, which we arrange.'),
        ('Playa Garza', '15 min by car', 'A quiet fishing cove and the starting point for fishing and boat trips.'),
        ('Nosara airstrip (NOB)', '10 min by car', 'Domestic flights from San José and Liberia. We arrange the ride.'),
    ]),
]


def discover():
    pg = Page('discover-nosara')
    L = pg.link
    items = [
        ('164', 'Surf', 'Nosara has one of the most consistent waves in Costa Rica, and we love sharing it. Whether it’s your first lesson or your hundredth session, our team matches you with the right local surf shop, board and break.',
         ['Lessons for every level, from first-timers to advanced', 'Board rentals delivered to the hotel', 'Tide and swell timing for the best sessions']),
        ('118', 'Wellness', 'Nosara is the centre of wellness in Guanacaste. Local studios offer yoga, pilates, breathwork, martial arts, dance and every kind of fitness class.',
         ['Daily class schedules from Nosara’s studios', 'Help choosing classes for your level', 'Private sessions on request']),
        ('105', 'Spa & recovery', 'Vacation should be restful. For guests who want massage, sauna or cold-plunge time, we coordinate appointments around your surf and your schedule.',
         ['Massage and spa appointments', 'Sauna and cold plunge', 'Booked around your plans']),
        ('112', 'Jungle adventures', 'The beaches are breathtaking, but every visitor should explore the jungle too. Howler monkeys may well wake you at Domo.',
         ['Ziplining and horseback riding', 'Quad tours and mountain biking', 'Stand-up paddle boarding']),
    ]
    text_items = [
        ('Fishing & boating', 'Once-in-a-lifetime days start at Playa Garza: off-shore fishing, a boat trip to Playa Rosada (the treasured pink-sand beach) or a sunset catamaran cruise.'),
        ('Local cuisine', 'Nosara is proud of its restaurants. We share our favourites and make reservations, which is especially worth doing in high season.'),
        ('Getting around', 'Nosara’s roads aren’t easy driving. We arrange airport transfers, car and quad rentals, and local rides around town.'),
    ]
    cards = ''.join(f'<article class="exp">{pg.pic(n, t + " in Nosara", "(max-width: 680px) 100vw, 50vw")}<h2>{t}</h2><p>{d}</p><ul>{"".join(f"<li>{x}</li>" for x in li)}</ul></article>' for n, t, d, li in items)
    txt = ''.join(f'<div><h3>{t}</h3><p>{d}</p></div>' for t, d in text_items)
    near = ''.join(f'<h3>{g}</h3><div style="overflow-x:auto"><table class="compare"><thead><tr><th>Place</th><th>From Domo</th><th>Why go</th></tr></thead><tbody>' +
                   ''.join(f'<tr><th scope="row">{n}</th><td>{t}</td><td>{d}</td></tr>' for n, t, d in rows) + '</tbody></table></div>' for g, rows in NEARBY)
    ld = [hotel_ld(pg), breadcrumbs_ld([('Home', ''), ('Discover Nosara', 'discover-nosara')])]
    out = head(pg, 'Things to Do in Nosara: Surf, Wellness & Adventure | Domo Hotel Boutique',
               'Surf lessons, yoga, spa, jungle adventures, fishing, boat trips and the best tables in Nosara, Costa Rica, all arranged by the concierge team at Domo Hotel Boutique.', og_img='164', ld=ld)
    out += f'''
<body{BODY_ATTR}>
{header(pg, 'discover-nosara')}
<main id="main">
  {page_hero(pg, '161', 'Guests riding to the beach with a surfboard in Nosara', 'Discover Nosara', 'Nosara is playful. Nosara is restorative. Nosara is kind. Let us curate your days.', [('Home', ''), ('Discover Nosara', 'discover-nosara')])}
  <section class="section">
    <div class="narrow center">
      <p class="lede">Surrounded by the untamed Pacific coastline, Nosara is small-town jungle living with world-class waves and wellness. The whole community gathers on the beach to watch the sun go down, and that’s where you feel the magic of this place. Tell us what you love, and our concierge will build your stay around it.</p>
      <p style="margin-top:24px"><a class="btn btn-dark" href="{WA}">Plan with us on WhatsApp</a></p>
    </div>
  </section>
  <section class="section-tight">
    <div class="wrap exp-grid">{cards}</div>
  </section>
  <section class="section-tight bg-white">
    <div class="wrap"><div class="svc">{txt}</div></div>
  </section>
  <section class="section-tight" id="nearby">
    <div class="narrow">
      <h2>Nosara from our door</h2>
      <p class="lede">Where we send guests, and how long it takes to get there from Domo, a <a href="{L('')}">Nosara boutique hotel</a> a short walk from the beach. Times are approximate and depend on the road and the season.</p>
      {near}
    </div>
  </section>
  <section class="section-tight">
    <div class="wrap">
      <h2>From the journal</h2>
      <div class="journal-grid">
        <a class="suite-card" href="{L('journal/playa-pelada-vs-playa-guiones')}"><div class="img">{pg.pic('155', 'Playa Pelada', '(max-width: 680px) 100vw, 50vw')}</div><h3>Playa Pelada vs. Playa Guiones</h3><p>Two beaches, two moods. Which suits your trip?</p><span class="more">Read the guide</span></a>
        <a class="suite-card" href="{L('journal/how-to-get-to-nosara')}"><div class="img">{pg.pic('162' if (IMG_DIR / '162-1000.jpg').exists() else '164', 'Arriving in Nosara', '(max-width: 680px) 100vw, 50vw')}</div><h3>How to get to Nosara</h3><p>Flights, drives and transfers, made simple.</p><span class="more">Read the guide</span></a>
      </div>
    </div>
  </section>
</main>'''
    out += footer(pg)
    pages['discover-nosara'] = out


def reviews():
    pg = Page('reviews')
    ld = [hotel_ld(pg), breadcrumbs_ld([('Home', ''), ('Reviews', 'reviews')])]
    out = head(pg, f'Guest Reviews: 5.0 from {REVIEWS} Google Reviews | Domo Hotel Boutique, Nosara',
               f'Domo Hotel Boutique in Nosara, Costa Rica is rated 5.0 on Google from {REVIEWS} reviews and {TRIP_SCORE}/5 on Tripadvisor. Read what guests say.', og_img='094', ld=ld)
    out += f'''
<body{BODY_ATTR}>
{header(pg, 'reviews')}
<main id="main">
  <section class="section bg-dark">
    <div class="wrap">
      <p class="crumbs"><a href="{pg.link('')}">Home</a> / Reviews</p>
      <div class="reviews-head">
        <div><h1>5.0 ★ on Google.<br>{REVIEWS} reviews.</h1>
        <p class="lede" style="max-width:680px">Honeymoons, family trips, surf weeks and quiet escapes. We read every review, and the same thing comes up again and again: not the pool or the arches, but the people who looked after our guests. A 5.0 rating across more than a hundred Google reviews isn’t luck. It’s a team that cares how every guest feels.</p></div>
        <div class="score"><span class="big">5.0</span><span>{STARS}<span style="display:block">{REVIEWS} reviews on Google<br>{TRIP_SCORE} on Tripadvisor ({TRIP_COUNT})</span></span></div>
      </div>
      <div class="quotes stories">{quotes_html(len(QUOTES), full=True)}</div>
      <p style="margin-top:40px;display:flex;gap:12px;flex-wrap:wrap">
        <a class="btn btn-light" href="{GOOGLE_REVIEWS}" rel="noopener">Read them all on Google</a>
        <a class="btn btn-line" href="{GOOGLE_WRITE}" rel="noopener">Stayed with us? Leave a review</a>
      </p>
    </div>
  </section>
  <section class="cta-band">
    {pg.pic('104', 'The pool and cabanas at Domo')}
    <div class="wrap"><h2>Come see for yourself</h2><p style="margin-top:28px"><a class="btn btn-light" href="{TR}" data-book="reviews">Check availability</a></p></div>
  </section>
</main>'''
    out += footer(pg)
    pages['reviews'] = out


def about():
    pg = Page('about-us')
    ld = [hotel_ld(pg), breadcrumbs_ld([('Home', ''), ('About', 'about-us')])]
    out = head(pg, 'About Domo: A Restored Landmark in Nosara | Domo Hotel Boutique',
               'The story behind Domo Hotel Boutique: a 2024 renovation of a Nosara landmark, built responsibly with local designers and materials, by a family from Charleston who found Nosara through surfing.', og_img='184', ld=ld)
    out += f'''
<body{BODY_ATTR}>
{header(pg, 'about-us')}
<main id="main">
  {page_hero(pg, '185', 'Domo’s arched white corridor', 'Our story', TAGLINE_LEAD + ' ' + TAGLINE, [('Home', ''), ('About', 'about-us')])}
  <section class="section">
    <div class="wrap split">
      <div>
        <p class="eyebrow">The building</p>
        <h2>New life for a landmark</h2>
        <p>Domo gives new life to one of the best-known landmarks of Nosara. Our renovation, completed in 2024, honoured the original architecture while bringing comfortable, high-end finishes to a new boutique hotel.</p>
        <p>With grand arches and its signature dome, Domo has a Mediterranean spirit in the jungle of Costa Rica. We designed it responsibly, staying within the original footprint rather than building out. The renovation supported local designers, architects and trades, and most of the materials and furnishings you’ll find here come from Costa Rica. Every detail was chosen to make your time in Nosara better.</p>
      </div>
      <div class="arch">{pg.pic('069', 'King Suite with lanterns and arched windows', '(max-width: 1060px) 100vw, 45vw')}</div>
    </div>
  </section>
  <section class="section bg-white">
    <div class="wrap split rev">
      <div>
        <p class="eyebrow">The family</p>
        <h2>We come from the land of “y’all”</h2>
        <p>In Charleston, South Carolina, we make eye contact, say please and thank you, and create community by offering a cold drink on a hot day.</p>
        <p>Our family started vacationing in Nosara in 2016, when we discovered surfing. We loved the undeveloped beaches, the beautiful ocean, the vibrant nature and the generous people. For years we dreamed of spending real time here. In the fall of 2021 we left the US for a year of travel, starting in Nosara, and we never left.</p>
        <p>Nosara is a unique blend of Nosareños, Ticos and expats who share a love for this place and its people. We surf, eat well, strengthen our bodies, practise languages, try new things, laugh, and raise our children together. Domo is our invitation to share it with you, with a little southern hospitality, minutes from the beaches of Nosara.</p>
      </div>
      <div class="arch">{pg.pic('157', 'Guests with a surfboard on a motorbike by the Domo sign', '(max-width: 1060px) 100vw, 45vw')}</div>
    </div>
  </section>
  <section class="cta-band">
    {pg.pic('101', 'Domo’s poolside cabana')}
    <div class="wrap"><h2>Stay with us</h2><p style="margin-top:28px"><a class="btn btn-light" href="{TR}" data-book="about">Check availability</a></p></div>
  </section>
</main>'''
    out += footer(pg)
    pages['about-us'] = out


def faq():
    pg = Page('faq')
    groups = faq_data(pg)
    ld = [hotel_ld(pg), faq_ld(groups), breadcrumbs_ld([('Home', ''), ('FAQ', 'faq')])]
    out = head(pg, 'FAQ: Policies, Suites & Getting to Nosara | Domo Hotel Boutique',
               'Answers to common questions about Domo Hotel Boutique in Nosara, Costa Rica: check-in, cancellations, taxes, kitchens, Wi-Fi, kids, pets, parking, airports and concierge.', ld=ld)
    body = ''.join(f'<div class="faq-group"><h2>{g}</h2><div class="faq-list">{faq_html(items)}</div></div>' for g, items in groups)
    out += f'''
<body{BODY_ATTR}>
{header(pg, 'faq')}
<main id="main">
  <section class="plain-hero"><div class="narrow"><p class="crumbs"><a href="{pg.link('')}">Home</a> / FAQ</p><h1>Questions, answered</h1><p class="lede">Can’t find it here? <a href="{WA}">WhatsApp us</a> or call <a href="tel:{US_TEL}">{US_DISPLAY}</a>; a real person will answer.</p></div></section>
  <section class="section-tight" style="padding-top:0"><div class="narrow">{body}</div></section>
  <section class="cta-band">
    {pg.pic('158', 'Domo’s pool')}
    <div class="wrap"><h2>Ready when you are</h2><p style="margin-top:28px"><a class="btn btn-light" href="{TR}" data-book="faq">Check availability</a></p></div>
  </section>
</main>'''
    out += footer(pg)
    pages['faq'] = out


def contact():
    pg = Page('contact')
    ld = [hotel_ld(pg), breadcrumbs_ld([('Home', ''), ('Contact', 'contact')])]
    out = head(pg, 'Contact Domo Hotel Boutique | Nosara, Costa Rica',
               'Contact Domo Hotel Boutique in Nosara, Costa Rica: WhatsApp +506 8844 9777, US phone +1 (601) 265-3991, or send us a message. We reply quickly.', ld=ld)
    out += f'''
<body{BODY_ATTR}>
{header(pg)}
<main id="main">
  <section class="plain-hero"><div class="wrap"><p class="crumbs"><a href="{pg.link('')}">Home</a> / Contact</p><h1>Talk to us</h1><p class="lede" style="max-width:640px">Planning a stay, a celebration or a surf trip? The fastest way to reach us is WhatsApp.</p></div></section>
  <section class="section-tight" style="padding-top:0">
    <div class="wrap split" style="align-items:start">
      <div class="contact-cards">
        <a class="contact-card" href="{WA}">{I_WA}<div><strong>WhatsApp</strong><span>{WA_DISPLAY} · usually the fastest</span></div></a>
        <a class="contact-card" href="tel:{US_TEL}">{I_PHONE}<div><strong>Call from the US</strong><span>{US_DISPLAY}</span></div></a>
        <a class="contact-card" href="mailto:{EMAIL}">{I_MAIL}<div><strong>Email</strong><span>{EMAIL}</span></div></a>
        <a class="contact-card" href="{IG}">{I_IG}<div><strong>Instagram</strong><span>@domo.nosara</span></div></a>
        <a class="contact-card" href="{GOOGLE_REVIEWS}">{I_PIN}<div><strong>Find us</strong><span>400 m west of the Playa Pelada intersection, Nosara, Guanacaste</span></div></a>
      </div>
      <form class="form" id="contact-form">
        <label>Name<input name="name" required autocomplete="name"></label>
        <label>Email<input name="email" type="email" required autocomplete="email"></label>
        <label>Dates (if you know them)<input name="dates" placeholder="e.g. 12–19 March"></label>
        <label>Guests<select name="guests"><option>1</option><option selected>2</option><option>3</option><option>4</option><option>5+ (more than one suite)</option></select></label>
        <label class="full">Message<textarea name="message" required placeholder="Tell us about your trip"></textarea></label>
        <input type="checkbox" name="botcheck" class="visually-hidden" tabindex="-1" autocomplete="off">
        <div class="full"><button class="btn btn-dark" type="submit">Send message</button></div>
        <p class="form-status" aria-live="polite"></p>
      </form>
    </div>
  </section>
</main>'''
    out += footer(pg)
    pages['contact'] = out


def policies():
    pg = Page('policies')
    ld = [hotel_ld(pg), breadcrumbs_ld([('Home', ''), ('Policies', 'policies')])]
    out = head(pg, 'Policies, Terms & Conditions | Domo Hotel Boutique',
               'Payment, cancellation, check-in, occupancy, children, pets, smoking, fees and parking policies at Domo Hotel Boutique, Nosara, Costa Rica.', ld=ld)
    out += f'''
<body{BODY_ATTR}>
{header(pg)}
<main id="main">
  <section class="plain-hero"><div class="narrow"><p class="crumbs"><a href="{pg.link('')}">Home</a> / Policies</p><h1>Terms &amp; conditions</h1></div></section>
  <section class="section-tight" style="padding-top:0"><div class="narrow prose">
    <h2>Payment and cancellation</h2>
    <p><strong>High season and holiday season: November 1 – April 30.</strong> 50% payment is required at the time of booking. The remaining 50% will be charged 60 days in advance of arrival. Cancellations or modifications made within 60 days of the arrival date are non-refundable; 100% of the reservation will be charged.</p>
    <p><strong>Green season: May 1 – October 31.</strong> A 50% deposit is charged at the time of booking. The remaining 50% will be charged 30 days in advance of arrival. If the reservation is cancelled or modified within 30 days of the arrival date, the full reservation will be charged.</p>
    <p>If your plans change after your reservation is confirmed, cancellation notice is required in advance per the schedules above. If you cancel before these deadlines, your deposit is refunded minus a $120 cancellation fee.</p>
    <p>In all seasons, 100% of the reservation will be charged in the case of a no-show. Should you depart earlier than your scheduled check-out date, the unused nights on your original reservation cannot be refunded.</p>
    <p><strong>Promotions:</strong> some promotions have their own cancellation terms, which apply in place of the standard policy above. Please see the promotion details on our <a href="{pg.link('promotions')}">promotions page</a>.</p>
    <h2>Check-in and check-out</h2>
    <ul><li>Check-in is available from 3 pm.</li><li>Check-out is at 11 am.</li><li>For late arrivals or special accommodations, please contact the reservations team.</li></ul>
    <h2>Minimum stay</h2>
    <p>Minimum stay requirements for high and holiday season may apply to maintain availability and avoid one-night gaps.</p>
    <h2>Children</h2>
    <p>Domo Hotel is a small boutique hotel designed for an adult experience. While the hotel is kid-friendly, it may not provide the range of amenities or activities typically found at family hotels. We recommend Domo for families who prefer a relaxed setting focused on beach and nature experiences.</p>
    <h2>Room occupancy and additional guests</h2>
    <p>Our one-bedroom units are designed for 2 guests. The King Suite can accommodate a third guest on a deluxe inflatable queen bed for $50 per night plus taxes; the Loft Suite sleeps 2. The Loft Suite is not recommended for children under the age of 5. Our two-bedroom units have a maximum occupancy of 4 guests; each guest beyond the first two is $50 per night plus taxes.</p>
    <h2>Pets and service animals</h2>
    <p>No pets, including service animals, are permitted on Domo property.</p>
    <h2>Non-smoking hotel</h2>
    <p>Domo Hotel is a 100% smoke-, vape- and candle-free property. A $200 cleaning fee will be charged to any room in violation of this policy. In accordance with Costa Rican law, smoking is forbidden in all public areas. Please consult reception for information about designated smoking areas.</p>
    <h2>Nightly fees</h2>
    <p>In addition to the nightly room rate, you will pay the 13% Costa Rican VAT per night, plus a $10 per night donation towards local Nosara non-profits that depend on our support (Bomberos, Kitson Library, Wildlife Conservation Association, Nosara Civic Association, Nosara Animal Care and Dreamcatchers).</p>
    <h2>Guest responsibility</h2>
    <p>Life happens, even on vacation. But if Domo property is damaged due to gross negligence, guests will be held financially responsible.</p>
    <p>Domo Hotel is not responsible for the loss of valuables in guest rooms or vehicles. Please use the safe provided in your suite and remember to lock your car.</p>
    <h2>Parking</h2>
    <p>Parking is complimentary for our guests, but it is limited. Please park mindfully to share with other guests, and lock your vehicle.</p>
  </div></section>
</main>'''
    out += footer(pg)
    pages['policies'] = out


def promotions():
    pg = Page('promotions')
    promos = active_promos()
    if not STAGING and any(p['offer'] is None or p['name'] is None for p in promos):
        raise SystemExit('promotions: fill in name and offer for every active promo before a production build')
    pending = '<mark class="pending">[waiting for Brian]</mark>'
    cards, offers_ld = [], []
    for p in promos:
        name = esc(p['name']) if p['name'] else pending
        offer = esc(p['offer']) if p['offer'] else pending
        stays = p.get('stays_text') or ' and '.join(f'{_fmt(a)} – {_fmt(b)}' for a, b in p['stays'])
        min_stay = f'{p["min_nights"]} nights' if p.get('min_nights') else 'None'
        cancel = f'<li><strong>Cancellation</strong> <span>{esc(p["cancellation"])}</span></li>' if p.get('cancellation') else ''
        intro = f'<p>{p["intro"]}</p>' if p.get('intro') else ''
        # With a code, link straight to Think with the code filled in (a plain link, so main.js doesn't rewrite it).
        book_btn = (f'<a class="btn btn-blue" href="{TR}/availability?coupon_code={p["code"]}" data-promo="promo-{p["id"]}">Check availability with code {esc(p["code"])}</a>'
                    if p.get('code') else f'<a class="btn btn-blue" href="{TR}" data-book="promo-{p["id"]}">Check availability</a>')
        terms = ''
        if p.get('terms'):
            terms = ('<details class="promo-tc"><summary>Terms and conditions</summary><ol>'
                     + ''.join(f'<li><strong>{esc(k)}:</strong> {esc(v)}</li>' for k, v in p['terms'])
                     + '</ol><p>All other Domo booking policies apply.</p></details>')
        code = (f'Use code <strong>{esc(p["code"])}</strong> when you book.' if p['code']
                else 'No promo code needed: the offer is applied automatically when your dates qualify.')
        cards.append(f'''<article class="promo" id="{p["id"]}">
      <p class="promo-kicker">Current offer</p>
      <h2>{name}</h2>
      <p class="promo-offer">{offer}</p>
      {intro}
      <ul class="promo-terms">
        <li><strong>Book by</strong> <span>{_fmt(p["book_to"])}</span></li>
        <li><strong>Stay dates</strong> <span>{stays}</span></li>
        <li><strong>Minimum stay</strong> <span>{min_stay}</span></li>
        <li><strong>Suites</strong> <span>{esc(p["suites"])}</span></li>
        <li><strong>Promo code</strong> <span>{code}</span></li>
        {cancel}
      </ul>
      <p>{book_btn}</p>
      <p class="promo-fine">{esc(p["fine"])} Subject to availability. Offer applies to bookings made directly on domonosara.com. See our <a href="{pg.link('policies')}">policies</a> for payment and cancellation terms.</p>
      {terms}
    </article>''')
        if p['name'] and p['offer']:
            offers_ld.append({'@type': 'Offer', '@id': f'{SITE}/promotions/#{p["id"]}', 'name': p['name'], 'description': p['offer'],
                              'url': f'{SITE}/promotions/#{p["id"]}', 'validFrom': p['book_from'], 'validThrough': p['book_to'],
                              'offeredBy': {'@id': f'{SITE}/#hotel'}})
            if p.get('min_nights'):
                offers_ld[-1]['eligibleDuration'] = {'@type': 'QuantitativeValue', 'minValue': p['min_nights'], 'unitCode': 'DAY'}
    if not cards:
        cards.append('<p class="lede">There are no special offers running right now. Join Letters from Nosara at the bottom of this page and we’ll tell you when the next one opens.</p>')
    faq = [
        ('Do I need a Domo promo code?', 'Only for offers that say so. Each offer on this page shows its promo code, or says it’s applied automatically when your dates qualify. Enter the code in “Special Rates &amp; Codes” when you search on our booking page.'),
        ('Where can I find Domo Hotel Boutique promotions?', 'Right here. This page lists every current Domo promotion and special offer, and we update it whenever a new one launches. Subscribers to our newsletter, Letters from Nosara, hear about new offers first.'),
        ('Do the promotions apply on Booking.com, Expedia or Airbnb?', 'Our promotions are for bookings made directly with Domo on domonosara.com.'),
    ] + [qa for p in promos for qa in p.get('faq', [])] + [
        ('How do I book a promotion?', f'Tap Check availability and choose stay dates that fit the offer; the discount shows in your total before you pay. Questions? <a href="{WA}">WhatsApp us</a>, call <a href="tel:{US_TEL}">{US_DISPLAY}</a> or email <a href="mailto:{EMAIL}">{EMAIL}</a>.'),
    ]
    import re as _re
    faq_schema = {'@type': 'FAQPage', '@id': f'{SITE}/promotions/#faq', 'mainEntity': [
        {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': _re.sub(r'<[^>]+>', '', a)}} for q, a in faq]}
    ld = [hotel_ld(pg), faq_schema, breadcrumbs_ld([('Home', ''), ('Promotions', 'promotions')])] + offers_ld
    out = head(pg, 'Domo Hotel Promotions & Promo Codes | Special Offers in Nosara',
               'Current Domo Hotel Boutique promotions, special offers and promo codes in Nosara, Costa Rica. Book direct on domonosara.com to get every offer on this page.', og_img='158', ld=ld)
    out += f'''
<body{BODY_ATTR}>
{header(pg)}
<main id="main">
  <section class="plain-hero"><div class="narrow"><p class="crumbs"><a href="{pg.link('')}">Home</a> / Promotions</p><h1>Promotions &amp; special offers</h1><p class="lede">Every current Domo Hotel Boutique offer, in one place. Book direct on our website to get them, and if an offer needs a promo code, you’ll find it right here with the offer.</p></div></section>
  <section class="section-tight" style="padding-top:0"><div class="narrow">{''.join(cards)}</div></section>
  <section class="section-tight"><div class="narrow"><h2>Promotions FAQ</h2><div class="faq-list">{faq_html(faq)}</div></div></section>
</main>'''
    out += footer(pg)
    pages['promotions'] = out


def article(path, title, desc, h1, sub, hero, hero_alt, body_html, date='2026-11-20'):
    pg = Page(path)
    art = {'@type': 'Article', 'headline': h1, 'description': desc, 'datePublished': date, 'dateModified': date,
           'image': f'{SITE}/assets/img/{hero}-1600.jpg', 'author': {'@type': 'Organization', 'name': 'Domo Hotel Boutique'},
           'publisher': {'@id': f'{SITE}/#hotel'}, 'mainEntityOfPage': f'{SITE}/{path}/', 'about': {'@type': 'Place', 'name': 'Nosara, Costa Rica'}}
    ld = [hotel_ld(pg), art, breadcrumbs_ld([('Home', ''), ('Journal', 'journal'), (h1, path)])]
    out = head(pg, title, desc, og_img=hero, ld=ld)
    out += f'''
<body{BODY_ATTR}>
{header(pg)}
<main id="main">
  {page_hero(pg, hero, hero_alt, h1, sub, [('Home', ''), ('Journal', 'journal')])}
  <article class="section-tight"><div class="narrow article">{body_html(pg)}</div></article>
  <section class="cta-band">
    {pg.pic('158', 'Domo’s pool')}
    <div class="wrap"><h2>Stay steps from the beach in Nosara</h2><p class="lede">Thirteen suites, a saltwater pool, a rancho and a concierge who knows every beach.</p><p style="margin-top:28px"><a class="btn btn-light" href="{TR}" data-book="journal">Check availability</a></p></div>
  </section>
</main>'''
    out += footer(pg)
    pages[path] = out


def pelada_vs_guiones(pg):
    L = pg.link
    return f'''
<p class="lede">Nosara’s two most-loved beaches sit side by side on the Pacific, separated by a rocky point, and they have completely different personalities. Here’s how to choose, and why many guests end up spending time on both.</p>
<div class="callout"><p><strong>The short answer:</strong> Playa Guiones is the long, open surf beach at the centre of Nosara’s surf and wellness scene. Playa Pelada is the quieter half-moon cove to the north, with tide pools, beachfront restaurants and Nosara’s favourite sunset. Domo is in Playa Pelada, within walking distance of the beach, and a short ride from Guiones.</p></div>
<h2>Playa Guiones: the surf beach</h2>
<p>Guiones is a long, uninterrupted stretch of sand and one of the most consistent surf breaks in Costa Rica. The beach-break waves suit everyone from first-timers to advanced surfers, which is why most of Nosara’s surf schools, yoga studios and cafés cluster around it. Expect an active, social morning scene and plenty of room to walk at low tide.</p>
<h2>Playa Pelada: the quiet cove</h2>
<p>Just north of Guiones, Pelada is a smaller crescent of white sand framed by rocky formations. At low tide its rock shelves reveal tide pools worth exploring, and its calmer corners are popular for a swim. Pelada keeps a fishing-village intimacy: a few beachfront restaurants, local families on weekends, and a north-end break favoured by local surfers. When the sun goes down, much of Nosara gathers here to watch it.</p>
<h2>Side by side</h2>
<div style="overflow-x:auto"><table class="compare">
<thead><tr><th></th><th>Playa Pelada</th><th>Playa Guiones</th></tr></thead>
<tbody>
<tr><th scope="row">Feel</th><td>Quiet, intimate cove</td><td>Long, open and lively</td></tr>
<tr><th scope="row">Surf</td><td>North-end break, more for experienced and local surfers</td><td>Consistent beach break for all levels; most surf schools</td></tr>
<tr><th scope="row">Swimming</th><td>Calmer corners and tide pools</td><td>Open surf beach; mind the currents</td></tr>
<tr><th scope="row">Sunset</th><td>Nosara’s favourite sunset spot, with beachfront dining</td><td>Long beach walks at golden hour</td></tr>
<tr><th scope="row">Nearby</th><td>Beachfront restaurants, Sunrise Café, Domo</td><td>Surf shops, yoga studios, cafés</td></tr>
</tbody></table></div>
<h2>Which should you choose?</h2>
<ul>
<li><strong>Learning to surf, or surfing every day?</strong> You’ll spend your mornings at Guiones. Staying in Pelada puts you a short ride away, with quieter evenings.</li>
<li><strong>Here to rest, read and swim?</strong> Pelada’s calmer pace is made for you.</li>
<li><strong>Want both?</strong> That’s the case for Pelada: easy access to Guiones for sessions and classes, and a peaceful cove for sunset.</li>
</ul>
<figure>{pg.pic('155', 'The pool at Domo Hotel Boutique in Playa Pelada', '(max-width: 760px) 100vw, 760px')}<figcaption>Between sessions: the pool at Domo, in Playa Pelada.</figcaption></figure>
<h2>Staying in Playa Pelada at Domo</h2>
<p>Domo is a 13-suite <a href="{L('')}">boutique hotel in Nosara</a>, 400 metres west of the Playa Pelada intersection: about a five-minute walk to the beach, and about six minutes by car to Guiones. Our concierge books surf lessons and boards at Guiones, shares the yoga schedules and arranges rides, so you can choose your beach every morning. <a href="{L('stay')}">Explore the suites</a> or <a href="{L('discover-nosara')}">see what we can plan</a>.</p>
'''


def how_to_get(pg):
    L = pg.link
    return f'''
<p class="lede">Nosara sits on the Pacific coast of the Nicoya Peninsula in Guanacaste. Getting here is part of the adventure, and it’s simpler than it looks. Here are your options, and how we can help.</p>
<div class="callout"><p><strong>The short answer:</strong> fly into Liberia (LIR), the closest international airport, then drive or take a private transfer for about 2 to 2½ hours, or hop on a roughly 30-minute domestic flight to Nosara’s airstrip (NOB). Our team can arrange your transfer from either airport.</p></div>
<h2>1. Fly into Liberia (LIR): the closest option</h2>
<p>Daniel Oduber Quirós International Airport in Liberia is the main gateway to Guanacaste, with direct flights from many US and Canadian cities. From Liberia you can:</p>
<ul>
<li><strong>Take a private transfer</strong> (about 2 to 2½ hours). Easiest after a long flight: your driver meets you at arrivals and brings you to Domo’s door. We’re happy to book it for you.</li>
<li><strong>Rent a car.</strong> The last stretch into Nosara is unpaved, and some roads are unlit, so a 4x4 is the sensible choice, especially in green season. Try to arrive before dark on your first drive.</li>
<li><strong>Fly to Nosara.</strong> Domestic carriers, including Sansa and Costa Rica Green Airways, fly small planes between Liberia and Nosara’s airstrip (NOB) in about 30 minutes.</li>
</ul>
<h2>2. Fly into San José (SJO)</h2>
<p>Juan Santamaría International Airport in San José has the most international routes, but it’s a much longer drive to Nosara. If you land in San José, the simplest option is a domestic flight to Nosara (NOB), or an overnight in the Central Valley before driving on.</p>
<h2>3. Arriving at Nosara’s airstrip (NOB)</h2>
<p>The airstrip is a short drive from <a href="{L('')}">Domo Hotel Boutique</a>. Let us know your flight and we’ll arrange a ride to Domo.</p>
<h2>Getting around once you’re here</h2>
<p>Nosara’s roads aren’t easy driving. Many guests skip the car entirely: the beach and restaurants nearby are walkable from Domo, and our team books local rides, quads and car rentals for the days you want to explore.</p>
<figure>{pg.pic('161', 'Riding to the beach in Nosara with a surfboard', '(max-width: 760px) 100vw, 760px')}<figcaption>The best way to arrive at the beach.</figcaption></figure>
<h2>Tips for a smooth arrival</h2>
<ul>
<li><strong>Book your transfer in advance</strong>, especially in high season (November to April).</li>
<li><strong>Check-in is from 3 pm.</strong> Arriving late? <a href="{WA}">WhatsApp us</a> and we’ll be ready.</li>
<li><strong>Allow extra time in green season</strong> (May to October), when rain can slow the roads.</li>
</ul>
<p>Questions about your route? <a href="{L('contact')}">Contact us</a> and we’ll help you plan the easiest way in.</p>
'''


def journal_index():
    pg = Page('journal')
    L = pg.link
    ld = [hotel_ld(pg), breadcrumbs_ld([('Home', ''), ('Journal', 'journal')])]
    out = head(pg, 'Nosara Travel Journal | Domo Hotel Boutique',
               'Local guides to Nosara, Costa Rica from the team at Domo Hotel Boutique: beaches, surf, getting here and more.', og_img='155', ld=ld)
    out += f'''
<body{BODY_ATTR}>
{header(pg)}
<main id="main">
  <section class="plain-hero"><div class="wrap"><p class="crumbs"><a href="{L('')}">Home</a> / Journal</p><h1>Journal</h1><p class="lede" style="max-width:640px">Local knowledge from our team in Nosara.</p></div></section>
  <section class="section-tight" style="padding-top:0"><div class="wrap journal-grid">
    <a class="suite-card" href="{L('journal/playa-pelada-vs-playa-guiones')}"><div class="img">{pg.pic('155', 'Playa Pelada', '(max-width: 680px) 100vw, 50vw')}</div><h3>Playa Pelada vs. Playa Guiones</h3><p>Two beaches, two moods. Which suits your trip?</p><span class="more">Read the guide</span></a>
    <a class="suite-card" href="{L('journal/how-to-get-to-nosara')}"><div class="img">{pg.pic('161', 'Arriving in Nosara', '(max-width: 680px) 100vw, 50vw')}</div><h3>How to get to Nosara</h3><p>Flights, drives and transfers, made simple.</p><span class="more">Read the guide</span></a>
  </div></section>
</main>'''
    out += footer(pg)
    pages['journal'] = out


def not_found():
    pg = Page('')  # served at any depth by Cloudflare; uses absolute paths below
    out = head(pg, 'Page not found | Domo Hotel Boutique', 'This page has moved.').replace('href="assets/', 'href="/assets/').replace('href="styles.css?', 'href="/styles.css?')
    out += f'''
<body{BODY_ATTR}>
<main id="main" class="section center"><div class="narrow">
<a class="logo" href="/" style="margin:0 auto 40px;width:150px">{LOGO}</a>
<h1>Lost in the jungle</h1><p class="lede">That page has moved. Let’s get you back to the beach.</p>
<p style="display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin-top:28px"><a class="btn btn-dark" href="/">Home</a><a class="btn btn-line" href="/stay/">The suites</a><a class="btn btn-blue" href="{TR}">Check availability</a></p>
</div></main></body></html>'''
    return out


# =============================== BUILD =========================================
def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(SRC, DIST)
    home(); stay()
    for k in SUITE_ORDER:
        suite_page(k)
    discover(); reviews(); about(); faq(); contact(); policies(); promotions(); journal_index()
    article('journal/playa-pelada-vs-playa-guiones',
            'Playa Pelada vs. Playa Guiones: Which Nosara Beach Is Right for You? | Domo',
            'Playa Guiones is Nosara’s long surf beach; Playa Pelada is the quiet cove with tide pools and the best sunset. A local guide to choosing, from Domo Hotel Boutique in Playa Pelada.',
            'Playa Pelada vs. Playa Guiones', 'Two beaches, two moods: a local’s guide to choosing.', '158', 'The pool at Domo in Playa Pelada', pelada_vs_guiones)
    article('journal/how-to-get-to-nosara',
            'How to Get to Nosara, Costa Rica: Flights, Drives & Transfers | Domo',
            'How to get to Nosara, Costa Rica: fly into Liberia (LIR) and drive about 2 to 2.5 hours, or take a 30-minute domestic flight to Nosara (NOB). Transfers, driving tips and more.',
            'How to get to Nosara', 'Flights, drives and transfers, made simple.', '164', 'Guests riding to the beach in Nosara', how_to_get)

    for path, htmltext in pages.items():
        out = DIST / path / 'index.html' if path else DIST / 'index.html'
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(htmltext)
    (DIST / '404.html').write_text(not_found())

    # Sitemap, robots, redirects, headers, llms.txt
    urls = [''] + [p for p in pages if p]
    (DIST / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
                                      ''.join(f'  <url><loc>{SITE}/{u + "/" if u else ""}</loc></url>\n' for u in urls) + '</urlset>\n')
    (DIST / 'robots.txt').write_text('User-agent: *\nDisallow: /\n' if STAGING else f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
    (DIST / '_redirects').write_text('\n'.join([
        '# Old Squarespace paths → new pages (the main suite URLs are unchanged)',
        '/home / 301', '/stay-1 /stay/ 301', '/Stay-1 /stay/ 301', '/booking /stay/ 301', '/rooms /stay/ 301', '/suites /stay/ 301',
        '/queen-suite /queen-suites/ 301', '/corner-suites /corner-suite/ 301', '/king-suites /king-suite/ 301',
        '/about /about-us/ 301', '/contact-us /contact/ 301', '/terms /policies/ 301', '/terms-of-use /policies/ 301',
        '/blog /journal/ 301\n/groups /contact/ 301\n/king-loft /stay/ 301\n/gallery /stay/ 301\n/gallery/* /stay/ 301', '/book ' + TR + ' 302', '/book-now ' + TR + ' 302', '']))
    (DIST / '_headers').write_text('/*.md\n  Content-Type: text/markdown; charset=utf-8\n  X-Robots-Tag: noindex\n/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n/assets/fonts/*\n  Access-Control-Allow-Origin: *\n/*.css\n  Cache-Control: public, max-age=3600\n/*.js\n  Cache-Control: public, max-age=3600\n/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n' + ('  X-Robots-Tag: noindex, nofollow\n' if STAGING else ''))
    llms = f'''# Domo Hotel Boutique, Nosara, Costa Rica

> {TAGLINE_LEAD} {TAGLINE}

Domo Hotel Boutique is a 13-suite boutique hotel in Nosara, Guanacaste, Costa Rica (in the Playa Pelada neighbourhood), in a restored landmark building with Mediterranean arches and a dome (renovated 2024). It is rated 5.0 from {REVIEWS} Google reviews and {TRIP_SCORE}/5 on Tripadvisor ({TRIP_COUNT} reviews). Every suite has a living room and kitchenette. There is a courtyard saltwater pool, two poolside cabanas, a thatched rancho lounge, and a concierge who arranges surf lessons, yoga, spa, tours, restaurant reservations and airport transfers. The beach is within walking distance.

- Location: 400 m west of the Playa Pelada intersection, Nosara, Guanacaste 50206, Costa Rica ({GEO[0]}, {GEO[1]})
- Book direct: {TR}
- WhatsApp: {WA_DISPLAY} · US phone: {US_DISPLAY} · Email: {EMAIL}
- Check-in 3 pm, check-out 11 am. Non-smoking. No pets. Free parking (limited).

## Who Domo is for
- Couples who want a small, design-led hotel with a personal concierge rather than a large resort.
- Surfers: about a five-minute walk to Playa Pelada and about six minutes by car to Playa Guiones; the concierge books surf lessons and boards.
- Friends and small families: the two-bedroom Queen and Corner suites sleep up to four, each with a living room and kitchenette.
- Longer stays: every suite has a kitchenette and a living room; the King Suite has a built-in desk.
- Extra guests: the King Suite takes a third guest on a deluxe inflatable queen bed; Queen and Corner suites sleep up to four. Each guest beyond two is $50 per night plus tax. The Loft Suite sleeps two.

## Plain-text pages
Every page is also available as Markdown: add index.md to its URL (for example {SITE}/king-suite/index.md).

## Suites
''' + ''.join(f'- [{SUITES[k]["h1"]}]({SITE}/{k}/): {SUITES[k]["kind"]}, {SUITES[k]["beds"].lower()}, {SUITES[k]["sleeps"].lower()}, {SUITES[k]["sqft"]} sq ft. {SUITES[k]["short"]}\n' for k in SUITE_ORDER) + f'''
## Pages
- [Compare suites]({SITE}/stay/)
- [Discover Nosara: concierge and experiences]({SITE}/discover-nosara/)
- [Guest reviews]({SITE}/reviews/)
- [FAQ]({SITE}/faq/)
- [Policies]({SITE}/policies/)
- [Promotions and special offers]({SITE}/promotions/)
- [Playa Pelada vs. Playa Guiones]({SITE}/journal/playa-pelada-vs-playa-guiones/)
- [How to get to Nosara]({SITE}/journal/how-to-get-to-nosara/)
'''
    (DIST / 'llms.txt').write_text(llms)
    if not PREVIEW:
        make_markdown_pages()
    # drop source-only files
    for f in ['logo-inline.svg', 'dome-inline.svg']:
        (DIST / 'assets' / f).unlink(missing_ok=True)
    print('built', len(pages), 'pages', '(preview)' if PREVIEW else '(staging)' if STAGING else '')


def make_markdown_pages():
    """Write a Markdown copy of each page (same content as the HTML) at <page>/index.md for AI assistants."""
    import re as _re
    from bs4 import BeautifulSoup
    from markdownify import markdownify
    for html_path in sorted(DIST.rglob('index.html')):
        soup = BeautifulSoup(html_path.read_text(), 'html.parser')
        main = soup.find('main') or soup.body
        for t in main.select('script, style, noscript, form, svg, button, dialog, .cal'):
            t.decompose()
        rel = html_path.parent.relative_to(DIST).as_posix()
        url = SITE + '/' + (rel + '/' if rel != '.' else '')
        from urllib.parse import urljoin
        for a_tag in main.find_all('a', href=True):
            if not a_tag['href'].startswith(('http', 'mailto:', 'tel:', '#')):
                a_tag['href'] = urljoin(url, a_tag['href'])
        title = soup.title.get_text(strip=True) if soup.title else 'Domo Hotel Boutique'
        desc = soup.find('meta', attrs={'name': 'description'})
        body = markdownify(str(main), heading_style='ATX', strip=['img'])
        body = _re.sub(r'\n{3,}', '\n\n', body).strip()
        head = '# ' + title + '\n\nSource: ' + url + '\n'
        if desc and desc.get('content'):
            head += '\n> ' + desc['content'] + '\n'
        (html_path.parent / 'index.md').write_text(head + '\n' + body + '\n')
        h = html_path.read_text()
        if 'type="text/markdown"' not in h:
            h = h.replace('</head>', '<link rel="alternate" type="text/markdown" href="index.md">\n</head>', 1)
            html_path.write_text(h)


if __name__ == '__main__':
    build()
