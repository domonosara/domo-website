// Domo booking API: a small Cloudflare Worker that sits between domonosara.com and ThinkReservations.
// It keeps the ThinkReservations API key secret (the browser never sees it) and only exposes
// what the website needs: live availability and prices for a stay.
//
// Settings (Cloudflare → Workers → domo-booking → Settings → Variables and secrets):
//   TR_API_KEY  (Secret)  a ThinkReservations Restricted API Key with read:availability, read:rate, read:room
//   HOTEL_ID    (Text)    the hotel ID shown next to that key at manage.thinkreservations.com/settings/api-keys
//
// Endpoint:  GET /availability?start=YYYY-MM-DD&end=YYYY-MM-DD&adults=2
// Health:    GET /health   (says whether the settings are in place, never shows the key)

const ALLOWED_ORIGINS = [
  'https://domonosara.com',
  'https://www.domonosara.com',
  'https://domo-staging-v2.pages.dev',
  'http://localhost:8767',
];
const TR_API = 'https://api.thinkreservations.com';
const ISO = /^\d{4}-\d{2}-\d{2}$/;

function cors(origin) {
  const ok = ALLOWED_ORIGINS.includes(origin) || /^https:\/\/[a-z0-9-]+\.domo-staging-v2\.pages\.dev$/.test(origin || '');
  return {
    'Access-Control-Allow-Origin': ok ? origin : ALLOWED_ORIGINS[0],
    'Access-Control-Allow-Methods': 'GET, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Vary': 'Origin',
  };
}

function json(body, status, origin, extra = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', ...cors(origin), ...extra },
  });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const origin = request.headers.get('Origin') || '';

    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors(origin) });
    if (request.method !== 'GET') return json({ error: 'Method not allowed' }, 405, origin);

    if (url.pathname === '/health') {
      return json({ ok: Boolean(env.TR_API_KEY && env.HOTEL_ID), hasKey: Boolean(env.TR_API_KEY), hasHotelId: Boolean(env.HOTEL_ID) }, 200, origin);
    }
    if (url.pathname !== '/availability') return json({ error: 'Not found' }, 404, origin);
    if (!env.TR_API_KEY || !env.HOTEL_ID) return json({ error: 'Booking API is not configured yet.' }, 503, origin);

    const start = url.searchParams.get('start') || '';
    const end = url.searchParams.get('end') || '';
    const adults = Math.min(Math.max(parseInt(url.searchParams.get('adults') || '2', 10) || 2, 1), 8);
    if (!ISO.test(start) || !ISO.test(end) || end <= start) return json({ error: 'Choose a check-in and a later check-out date.' }, 400, origin);
    const today = new Date().toISOString().slice(0, 10);
    if (start < today) return json({ error: 'Check-in can’t be in the past.' }, 400, origin);
    const nights = (Date.parse(end) - Date.parse(start)) / 86400000;
    if (nights > 60) return json({ error: 'For stays over 60 nights, please contact us.' }, 400, origin);

    // Short cache so a burst of searches for the same dates hits ThinkReservations once.
    const cacheKey = new Request(`https://cache.domo/availability/${start}/${end}/${adults}`);
    const cache = caches.default;
    const hit = await cache.match(cacheKey);
    if (hit) {
      const body = await hit.text();
      return new Response(body, { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8', ...cors(origin), 'X-Cache': 'HIT' } });
    }

    const q = new URLSearchParams({ start_date: start, end_date: end, number_of_adults: String(adults), number_of_children: '0' });
    const trUrl = `${TR_API}/v1/hotels/${encodeURIComponent(env.HOTEL_ID)}/availabilities?${q}`;

    let r;
    try {
      r = await fetch(trUrl, { headers: { Authorization: `Bearer ${env.TR_API_KEY}`, Accept: 'application/json' } });
    } catch (e) {
      return json({ error: 'Couldn’t reach the reservation system. Please try again.' }, 502, origin);
    }
    if (!r.ok) {
      const detail = (await r.text()).slice(0, 300);
      return json({ error: 'The reservation system returned an error.', status: r.status, detail }, 502, origin);
    }
    const data = await r.json();

    // Trim to what the website shows. Never pass through anything about other guests.
    const units = (Array.isArray(data) ? data : []).map((a) => {
      const rates = (a.rateTypeAvailabilities || [])
        .filter((x) => typeof x.total === 'number')
        .map((x) => ({
          rateTypeId: x.rateType && x.rateType.id,
          rateName: (x.rateType && x.rateType.name) || x.booking?.rateTypeName || 'Rate',
          perNight: x.averagePricePerDay,
          perNightBefore: x.averagePricePerDayBeforePromotion,
          price: x.price, fees: x.fees, taxes: x.taxes, total: x.total, deposit: x.deposit,
          promotion: x.appliedPromotion ? (x.appliedPromotion.name || 'Special offer') : null,
          restrictions: (x.rateTypeRestrictions || []).map((z) => [z.name, z.value].filter((v) => v !== undefined && v !== null).join(': ')).filter(Boolean),
          minNights: x.rateType && x.rateType.minimumNights,
        }))
        .sort((p, q2) => p.total - q2.total);
      return {
        unitId: a.unit && a.unit.id,
        name: (a.unit && (a.unit.name || a.unit.shortName)) || 'Suite',
        bedrooms: a.unit && a.unit.numberOfBedrooms,
        baths: a.unit && a.unit.numberOfFullBaths,
        image: a.unit && a.unit.images && a.unit.images[0] ? a.unit.images[0].bigImageUrl || a.unit.images[0].imageUrl : null,
        available: a.numberOfUnits,
        rates,
      };
    }).filter((u) => u.unitId && u.rates.length);

    const body = JSON.stringify({ start, end, nights, adults, currency: 'USD', fetchedAt: new Date().toISOString(), units });
    const resp = new Response(body, { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'max-age=60' } });
    ctx.waitUntil(cache.put(cacheKey, resp.clone()));
    return new Response(body, { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8', ...cors(origin), 'X-Cache': 'MISS' } });
  },
};
