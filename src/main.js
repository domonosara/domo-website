// Domo Hotel Boutique — site behaviour. No frameworks, no third-party widgets.

// ---- Settings you may need to change ------------------------------------
const CONFIG = {
  // ThinkReservations shortname (also hard-coded in the "Check availability" links).
  tr: 'domonosara',
  // Klaviyo: public site key + the List ID to add newsletter sign-ups to.
  // Find the List ID in Klaviyo → Audience → Lists & segments → (your list) → Settings.
  // While it is empty, the newsletter form stays hidden.
  klaviyoCompany: 'TMGEQx',
  klaviyoList: 'QP3snp',
  // Contact form: free access key from web3forms.com (sends form messages to your inbox).
  // While it is empty, the form opens the guest's email app instead.
  web3formsKey: '830b4fde-2471-4b55-bfd5-156ded9aff06',
  email: 'reservations@domonosara.com',
  // V2: live availability through the domo-booking Cloudflare Worker. Empty = classic hand-off.
  bookingApi: document.body.dataset.bookingApi || '',
};
// --------------------------------------------------------------------------

const TR_BASE = `https://secure.thinkreservations.com/${CONFIG.tr}/reservations`;
// Never name an event parameter source, medium or campaign: GA4 reads them as the
// session's traffic source and overwrites where the guest really came from.
const track = (event, data = {}) => {
  (window.dataLayer = window.dataLayer || []).push({ event, ...data });
  if (typeof window.gtag === 'function') window.gtag('event', event, data);
};

const iso = (d) => {
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
};
const addDays = (s, n) => {
  const [y, m, d] = s.split('-').map(Number);
  return iso(new Date(y, m - 1, d + n));
};
const today = iso(new Date());

// Current promo (from PROMOS in build.py) for the one-line offer in the date picker and suite booking box.
const PROMO = (() => {
  try { const p = JSON.parse(document.getElementById('promo-data')?.textContent || 'null'); return p && today <= p.until ? p : null; } catch { return null; }
})();
function promoLine(el, st, en, place) {
  if (!el) return;
  if (!PROMO) { el.hidden = true; return; }
  const box = place === 'suite-box';     // the calendar line is plain text: a link there would leave mid-pick
  let text = PROMO.short, ok = false, add = 0;
  if (st && en) {
    const nights = Math.round((Date.parse(en) - Date.parse(st)) / 864e5);
    // Every night of the stay inside one promo window (last night = day before check-out).
    const inside = PROMO.stays.some(([a, b]) => st >= a && addDays(en, -1) <= b);
    if (inside && nights >= PROMO.min) { ok = true; text = `Your dates qualify for the ${PROMO.name}${PROMO.perk ? `: ${PROMO.perk}` : ''}`; }
    else if ((add = promoShort(st, en))) text = promoAddText(add);
  }
  const key = [st, en, place].join('|');
  el.dataset.key = key;
  el.hidden = false;
  el.classList.toggle('is-ok', ok);
  const draw = (t) => {
    if (add && box) el.innerHTML = `<button type="button" class="promo-add" data-promo="suite-box-add">${t}&nbsp;›</button>`;
    else if (box) el.innerHTML = `<a href="${PROMO.url}" data-promo="${place}${ok ? '-qualifies' : ''}">${ok ? '✓ ' : ''}${t}&nbsp;›</a>`;
    else el.textContent = (ok ? '✓ ' : '') + t;
  };
  draw(text);
  if (add) promoExtra(st, en, add).then((x) => {
    if (x && el.dataset.key === key) draw(promoAddText(add, x));
  });
  // On the container: draw() replaces the button once the price arrives.
  el.onclick = !(add && box) ? null : (ev) => {
    if (!ev.target.closest('.promo-add')) return;
    setDates(st, addDays(en, add));
    track('promo_add_night', { placement: place, nights_added: add });
    document.querySelectorAll('[data-promo-line]').forEach((l) => promoLine(l, st, addDays(en, add), 'suite-box'));
  };
}
// Live price difference (from the domo-booking Worker) between the stay as picked and the stay with the
// extra night(s), so we can say "only $X more". On a suite page: that suite. Elsewhere: the smallest
// difference across suites, shown as "from $X". Prices come from Think and already include the promo.
// Resolves to { x, from } or null; any failure just means no price is shown.
const promoQuotes = {};
function promoExtra(st, en, add) {
  const suite = document.body.dataset.suite || '';
  const adults = (current && current.adults) || 2;
  if (!PROMO.api) return Promise.resolve(null);
  const key = [st, en, add, suite, adults].join('|');
  if (!(key in promoQuotes)) {
    const best = async (e) => {
      const q = new URLSearchParams({ start: st, end: e, adults });
      const r = await fetch(`${PROMO.api}/availability?${q}`);
      if (!r.ok) return {};
      const j = await r.json();
      const out = {};
      (j.units || []).forEach((u) => {
        const k = (suiteFor(u.name) || {}).key || u.name;
        if (suite && k !== suite) return;
        u.rates.filter((x) => minNightsNeeded(x) <= j.nights && typeof x.total === 'number')
          .forEach((x) => { out[k] = Math.min(out[k] ?? Infinity, x.total); });
      });
      return out;
    };
    promoQuotes[key] = Promise.all([best(en), best(addDays(en, add))]).then(([a, b]) => {
      const diffs = Object.keys(a).filter((k) => b[k] > a[k]).map((k) => b[k] - a[k]);
      return diffs.length ? { x: Math.min(...diffs), from: !suite && diffs.length > 1 } : null;
    }).catch(() => null);
  }
  return promoQuotes[key];
}
const promoAddText = (add, q) => `Add ${add} more night${add > 1 ? 's' : ''}${q ? ` for ${q.from ? 'as little as' : 'only'} $${Math.round(q.x).toLocaleString('en-US')} more` : ''} and get ${PROMO.perk || 'the ' + PROMO.name} your whole stay`;
// How many nights short of the promo a stay is (0 = qualifies or not eligible).
function promoShort(st, en) {
  if (!PROMO || !st || !en) return 0;
  const nights = Math.round((Date.parse(en) - Date.parse(st)) / 864e5);
  if (nights >= PROMO.min) return 0;
  const add = PROMO.min - nights;
  return PROMO.stays.some(([a, b]) => st >= a && addDays(addDays(en, add), -1) <= b) ? add : 0;
}
// Before handing off to Think: if the stay is a night or two short of the promo, offer to add them.
// Shown once per set of dates; resolves when the guest has chosen (or right away if no offer applies).
const promoAsked = new Set();
function promoNudge(placement) {
  const st = current && current.start, en = current && current.end;
  const add = promoShort(st, en);
  if (!add || promoAsked.has(st + en)) return Promise.resolve();
  promoAsked.add(st + en);
  return new Promise((resolve) => {
    const d = document.createElement('dialog');
    d.className = 'promo-nudge';
    d.innerHTML = `<button type="button" class="promo-x" aria-label="Close">×</button>
      <p class="promo-kicker">${PROMO.name}</p>
      <p class="promo-title">Stay ${add} more night${add > 1 ? 's' : ''}, save on all of them</p>
      <p class="promo-text">${promoAddText(add)}.</p>
      <div class="promo-actions"><button type="button" class="btn btn-blue" data-add>Add ${add} night${add > 1 ? 's' : ''} and continue</button>
      <button type="button" class="text-link" data-keep>Keep ${Math.round((Date.parse(en) - Date.parse(st)) / 864e5)} nights</button></div>`;
    document.body.append(d);
    d.showModal();
    track('promo_view', { placement: 'nudge-' + placement });
    promoExtra(st, en, add).then((q) => { if (q && d.open) d.querySelector('.promo-text').textContent = promoAddText(add, q) + '.'; });
    const done = (added) => {
      if (added) {
        setDates(st, addDays(en, add));
        document.querySelectorAll('[data-promo-line]').forEach((l) => promoLine(l, st, addDays(en, add), 'suite-box'));
      }
      track(added ? 'promo_add_night' : 'promo_dismiss', { placement: 'nudge-' + placement, nights_added: added ? add : 0 });
      d.close(); d.remove(); resolve();
    };
    d.querySelector('[data-add]').onclick = () => done(true);
    d.querySelector('[data-keep]').onclick = () => done(false);
    d.querySelector('.promo-x').onclick = () => { d.close(); d.remove(); track('promo_dismiss', { placement: 'nudge-' + placement }); };
    d.addEventListener('cancel', () => { d.remove(); });
  });
}

// Remember the guest's dates across pages, so every "Check availability" carries them.
const saved = (() => { try { return JSON.parse(sessionStorage.getItem('domo-dates') || 'null'); } catch { return null; } })();
const save = (v) => { try { sessionStorage.setItem('domo-dates', JSON.stringify(v)); } catch {} };
let current = saved && saved.start >= today ? saved : null;

function bookingUrl(state = current) {
  if (state && state.start && state.end) {
    // ThinkReservations' own parameter names: the snake_case form works but is redirected, and a redirect can drop _gl.
    const q = new URLSearchParams({ startDate: state.start, endDate: state.end, numberOfAdults: state.adults || 2 });
    return `${TR_BASE}/availability?${q}`;
  }
  return TR_BASE;
}

// Open the calendar on a click anywhere in a date field, not just on the small icon.
// Typing still works: the field keeps focus while the calendar is open.
document.querySelectorAll('input[type=date]').forEach((inp) => {
  inp.addEventListener('click', () => { try { inp.showPicker?.(); } catch {} });
});

// Christmas–New Year arrivals have a 3-night minimum in ThinkReservations (Dec 23 – Jan 1 arrivals).
// This only sets the default check-out; the live results panel reads the real rules from TR.
const HOLIDAY = { from: '12-23', to: '01-01', nights: 3 };
const defaultNights = (iso) => { const md = iso.slice(5); return (md >= HOLIDAY.from || md <= HOLIDAY.to) ? HOLIDAY.nights : 1; };
function setDates(start, end) {
  current = { ...(current || {}), start, end };
  save(current);
  document.querySelectorAll('form[data-booking]').forEach((f) => {
    f.querySelector('[name=start_date]').value = start;
    const e = f.querySelector('[name=end_date]'); e.min = addDays(start, 1); e.value = end;
  });
}

// ---- Date-range calendar ------------------------------------------------
// One calendar for check-in and check-out, like the big booking sites: pick check-in and it moves
// straight on to check-out, showing the stay as a range. Browsers only let a page open their own
// date picker right after a direct tap, so the native one can't hop to check-out by itself.
// The date fields stay real <input>s (hidden), so the rest of the code and the no-script fallback
// work unchanged.
const Cal = (() => {
  const MAX_NIGHTS = 60;
  const valueProp = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  const parse = (s) => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); };
  const label = (s) => parse(s).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
  const long = (s) => parse(s).toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' });
  const monthKey = (s) => s.slice(0, 7);
  const addMonths = (ym, n) => { const [y, m] = ym.split('-').map(Number); const d = new Date(y, m - 1 + n, 1); return iso(d).slice(0, 7); };
  const nightsBetween = (a, b) => Math.round((parse(b) - parse(a)) / 864e5);
  const narrow = () => window.matchMedia('(max-width: 680px)').matches;

  const el = document.createElement('div');
  el.className = 'cal';
  el.hidden = true;
  el.setAttribute('role', 'dialog');
  el.setAttribute('aria-label', 'Choose your dates');
  el.innerHTML = `
    <div class="cal-head"><p class="cal-step" aria-live="polite"></p><button type="button" class="cal-x" aria-label="Close">×</button></div>
    <div class="cal-body">
      <button type="button" class="cal-nav cal-prev" aria-label="Previous month">‹</button>
      <button type="button" class="cal-nav cal-next" aria-label="Next month">›</button>
      <div class="cal-months"></div>
    </div>
    <div class="cal-foot"><button type="button" class="cal-clear">Clear dates</button><p class="cal-promo" hidden></p><span class="cal-sum"></span><button type="button" class="btn btn-blue cal-done">Done</button></div>`;
  const shade = document.createElement('div');
  shade.className = 'cal-shade';
  shade.hidden = true;
  document.body.append(shade, el);
  const $ = (q) => el.querySelector(q);

  let ctx = null;          // the form being edited: { s, e, sync, anchor, onDone }
  let phase = 'start';     // which date the next click sets
  let view = '';           // first month shown, YYYY-MM
  let hover = '';

  const minNights = (start) => defaultNights(start);
  function blocked(d) {
    if (d < today) return true;
    if (phase === 'end' && ctx.s.value) {
      const st = ctx.s.value;
      if (d <= st) return false; // clicking on or before check-in restarts the stay
      return d < addDays(st, minNights(st)) || d > addDays(st, MAX_NIGHTS);
    }
    return false;
  }

  function month(ym) {
    const [y, m] = ym.split('-').map(Number);
    const first = new Date(y, m - 1, 1);
    const days = new Date(y, m, 0).getDate();
    const st = ctx.s.value, en = ctx.e.value || (phase === 'end' && hover > st ? hover : '');
    let cells = '<span class="cal-pad"></span>'.repeat(first.getDay());
    for (let d = 1; d <= days; d++) {
      const v = iso(new Date(y, m - 1, d));
      const cls = ['cal-day'];
      if (v === today) cls.push('is-today');
      if (v === st) cls.push('is-start');
      if (en && v === en) cls.push('is-end');
      if (st && en && v > st && v < en) cls.push('in-range');
      if (st && en && v === st) cls.push('has-range');
      const off = blocked(v);
      cells += `<button type="button" class="${cls.join(' ')}" data-d="${v}" aria-label="${long(v)}"${off ? ' disabled' : ''}${v === st || v === ctx.e.value ? ' aria-pressed="true"' : ''}>${d}</button>`;
    }
    const name = first.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
    return `<div class="cal-month"><p class="cal-title">${name}</p><div class="cal-grid">${['S','M','T','W','T','F','S'].map((w) => `<span class="cal-dow">${w}</span>`).join('')}${cells}</div></div>`;
  }

  function render() {
    const count = narrow() ? 1 : 2;
    const months = [];
    for (let i = 0; i < count; i++) months.push(month(addMonths(view, i)));
    $('.cal-months').innerHTML = months.join('');
    $('.cal-prev').disabled = view <= monthKey(today);
    const st = ctx.s.value, en = ctx.e.value;
    const min = st ? minNights(st) : 1;
    $('.cal-step').textContent = phase === 'start'
      ? 'Select your check-in date'
      : `Select your check-out date${min > 1 ? ` · ${min}-night minimum over the holidays` : ''}`;
    $('.cal-sum').textContent = st && en ? `${label(st)} – ${label(en)} · ${nightsBetween(st, en)} night${nightsBetween(st, en) > 1 ? 's' : ''}` : st ? `${label(st)} – …` : '';
    $('.cal-clear').hidden = !st;
    promoLine($('.cal-promo'), st, en, 'calendar');
    if (ctx.single) ctx.btns.start.classList.add('is-active');
    else { ctx.btns.start.classList.toggle('is-active', phase === 'start'); ctx.btns.end.classList.toggle('is-active', phase === 'end'); }
  }

  function place() {
    if (narrow()) { el.style.cssText = ''; return; }
    const r = ctx.anchor.getBoundingClientRect();
    const w = el.offsetWidth || 660;
    const left = Math.min(Math.max(12, r.left), window.innerWidth - w - 12);
    let top = r.bottom + 10;
    const h = el.offsetHeight || 420;
    if (top + h > window.innerHeight - 12) top = r.top - h - 10 > 12 ? r.top - h - 10 : Math.max(12, window.innerHeight - h - 12);
    el.style.left = left + 'px';
    el.style.top = top + 'px';
  }

  function open(c, which) {
    ctx = c;
    phase = which === 'end' && c.s.value ? 'end' : 'start';
    const base = (phase === 'end' ? c.e.value || c.s.value : c.s.value) || today;
    view = monthKey(base < today ? today : base);
    hover = '';
    el.hidden = false;
    shade.hidden = !narrow();
    document.documentElement.classList.toggle('cal-open', narrow());
    render();
    place();
    const focus = el.querySelector('.cal-day[aria-pressed="true"]:not(:disabled)') || el.querySelector('.cal-day:not(:disabled)');
    if (!narrow()) focus?.focus({ preventScroll: true });
  }

  function close(done) {
    if (!ctx || el.hidden) return;
    const c = ctx;
    if (done && c.s.value && !c.e.value) c.e.value = addDays(c.s.value, minNights(c.s.value));
    el.hidden = true;
    shade.hidden = true;
    c.btns.start.classList.remove('is-active'); c.btns.end.classList.remove('is-active');
    document.documentElement.classList.remove('cal-open');
    c.sync();
    if (done && c.s.value && c.e.value) c.onDone?.();
    ctx = null;
  }

  function pick(d) {
    const st = ctx.s.value;
    if (phase === 'start' || !st || d <= st) {
      ctx.s.value = d;
      // A new check-in always asks for a new check-out (the next tap), so an old one never lingers.
      ctx.e.value = '';
      phase = 'end';
      ctx.sync();
      track('select_dates', { step: 'check_in' });
      render();
      return;
    }
    ctx.e.value = d;
    ctx.sync();
    track('select_dates', { step: 'check_out', nights: nightsBetween(st, d) });
    render();
    setTimeout(() => close(true), 180);
  }

  el.addEventListener('click', (ev) => {
    const day = ev.target.closest('.cal-day');
    if (day && !day.disabled) return pick(day.dataset.d);
    if (ev.target.closest('.cal-prev')) { view = addMonths(view, -1); return render(); }
    if (ev.target.closest('.cal-next')) { view = addMonths(view, 1); return render(); }
    if (ev.target.closest('.cal-clear')) { ctx.s.value = ''; ctx.e.value = ''; phase = 'start'; ctx.sync(); return render(); }
    if (ev.target.closest('.cal-done')) return close(true);
    if (ev.target.closest('.cal-x')) return close(false);
  });
  // Preview the stay only for a real mouse. On a phone, a tap also fires a hover event first; if
  // the hover redraws the calendar, iOS drops the tap, so the check-out date never got set.
  el.addEventListener('pointerover', (ev) => {
    if (ev.pointerType !== 'mouse') return;
    const day = ev.target.closest('.cal-day');
    if (phase !== 'end' || !day || day.disabled || ctx.e.value) return;
    if (day.dataset.d !== hover) { hover = day.dataset.d; render(); }
  });
  el.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { close(false); ctx?.anchor.focus(); return; }
    const day = ev.target.closest('.cal-day');
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[ev.key];
    if (!day || !step) return;
    ev.preventDefault();
    const target = addDays(day.dataset.d, step);
    if (target < today) return;
    if (!el.querySelector(`[data-d="${target}"]`)) { view = addMonths(view, step > 0 ? 1 : -1); render(); }
    el.querySelector(`[data-d="${target}"]`)?.focus();
  });
  shade.addEventListener('click', () => close(true));
  document.addEventListener('pointerdown', (ev) => {
    if (!ctx || el.hidden || narrow()) return;
    if (el.contains(ev.target) || ctx.form.contains(ev.target)) return;
    close(true);
  });
  window.addEventListener('resize', () => { if (ctx && !el.hidden) { shade.hidden = !narrow(); render(); place(); } });
  window.addEventListener('scroll', () => { if (ctx && !el.hidden) place(); }, { passive: true });

  // Turn a form's two <input type="date"> into the calendar's trigger. Inside a .field-dates field
  // they become one "Dates" button (Feb 8 – 11 · 3 nights); otherwise one button per date.
  function attach(form, s, e, sync, onDone) {
    const single = !!s.closest('.field-dates');
    const ctxFor = { form, s, e, sync, onDone, single, anchor: s.closest('label') || s, btns: {} };
    const mkBtn = () => { const b = document.createElement('button'); b.type = 'button'; b.className = 'date-btn'; b.setAttribute('aria-haspopup', 'dialog'); return b; };
    const get = (inp) => valueProp.get.call(inp);
    const refresh = () => { if (ctx === ctxFor && !el.hidden) render(); };
    const watch = (inp, paint) => {
      Object.defineProperty(inp, 'value', { configurable: true, get() { return get(inp); }, set(v) { valueProp.set.call(inp, v); paint(); } });
      inp.type = 'hidden';
      inp.required = false;
    };
    if (single) {
      const btn = mkBtn();
      const paint = () => {
        const st = get(s), en = get(e);
        if (st && en) {
          const n = nightsBetween(st, en);
          const a = parse(st), b = parse(en);
          const sameMonth = a.getMonth() === b.getMonth() && a.getFullYear() === b.getFullYear();
          const range = `${a.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })} – ${sameMonth ? b.getDate() : b.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}`;
          btn.innerHTML = `${range}<span class="date-nights"> · ${n} night${n > 1 ? 's' : ''}</span>`;
          btn.setAttribute('aria-label', `Dates: ${long(st)} to ${long(en)}, ${n} night${n > 1 ? 's' : ''}. Change dates`);
        } else if (st) {
          btn.textContent = `${parse(st).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })} – check-out?`;
          btn.setAttribute('aria-label', `Check-in ${long(st)}. Choose check-out`);
        } else {
          btn.textContent = 'Add dates';
          btn.setAttribute('aria-label', 'Add dates');
        }
        btn.classList.toggle('is-empty', !(st && en));
        refresh();
      };
      watch(s, paint); watch(e, paint);
      e.after(btn);
      ctxFor.btns = { start: btn, end: btn };
      paint();
      btn.addEventListener('click', (ev) => {
        ev.preventDefault();
        if (ctx === ctxFor && !el.hidden) return close(false);
        open(ctxFor, get(s) && !get(e) ? 'end' : 'start');
      });
    } else {
      const make = (inp, which) => {
        const btn = mkBtn();
        const paint = () => {
          const v = get(inp);
          btn.textContent = v ? label(v) : 'Add date';
          btn.classList.toggle('is-empty', !v);
          btn.setAttribute('aria-label', `${which === 'start' ? 'Check-in' : 'Check-out'}: ${v ? long(v) : 'choose a date'}`);
          refresh();
        };
        watch(inp, paint);
        inp.after(btn);
        ctxFor.btns[which] = btn;
        paint();
        btn.addEventListener('click', (ev) => { ev.preventDefault(); if (ctx === ctxFor && !el.hidden && phase === which) return close(false); open(ctxFor, which); });
      };
      make(s, 'start');
      make(e, 'end');
    }
    return (which) => open(ctxFor, which);
  }
  return { attach, close };
})();

// Hand a guest to ThinkReservations by script while keeping Google's cross-domain link (_gl).
// GA4 adds _gl to links when they're pressed, never to a scripted page change, so we let it tag a
// temporary link first. Without this, bookings show up in Analytics as coming from ThinkReservations.
function goToBooking(url) {
  let out = url;
  try {
    const a = document.createElement('a');
    a.href = url;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }));
    out = a.href;
    a.remove();
  } catch {}
  window.location.href = out;
}

// Every booking form on the page (header bar + suite-page card) works the same way.
const forms = [...document.querySelectorAll('form[data-booking]')];
forms.forEach((form) => {
  const s = form.querySelector('[name=start_date]');
  const e = form.querySelector('[name=end_date]');
  const a = form.querySelector('[name=number_of_adults]');
  s.min = today; e.min = addDays(today, 1);
  // sync is defined below; the calendar calls it after each pick.
  const openCal = Cal.attach(form, s, e, () => sync(), () => form.querySelector('[type=submit]')?.focus({ preventScroll: true }));
  form.openCal = openCal;
  if (current) { s.value = current.start; e.value = current.end; if (a) a.value = current.adults || 2; }

  const sync = () => {
    current = { start: s.value, end: e.value, adults: a ? a.value : 2 };
    save(current);
    forms.forEach((f) => {
      if (f === form) return;
      f.querySelector('[name=start_date]').value = s.value;
      f.querySelector('[name=end_date]').value = e.value;
      const fa = f.querySelector('[name=number_of_adults]');
      if (fa && a) fa.value = a.value;
    });
    document.querySelectorAll('[data-promo-line]').forEach((el) => promoLine(el, s.value, e.value, 'suite-box'));
  };
  s.addEventListener('change', () => {
    if (!s.value) return;
    const minOut = addDays(s.value, 1);
    e.min = minOut;
    // Holiday arrivals default to the holiday minimum; the live panel enforces the real rules either way.
    const want = addDays(s.value, defaultNights(s.value));
    if (!e.value || e.value < want) e.value = want;
    sync();
    try { e.showPicker?.(); } catch {}
  });
  e.addEventListener('change', sync);
  a?.addEventListener('change', sync);

  form.addEventListener('submit', (ev) => {
    ev.preventDefault();
    if (!s.value || !e.value) {
      openCal(s.value ? 'end' : 'start');
      return;
    }
    sync();
    track('search', { check_in: s.value, check_out: e.value, guests: Number(a ? a.value : 2), placement: form.dataset.booking });
    if (CONFIG.bookingApi) { showResults(form.dataset.booking); return; }
    promoNudge(form.dataset.booking).then(() => {
      track('booking_handoff', { placement: form.dataset.booking });
      goToBooking(bookingUrl());
    });
  });
});

// Plain "Check availability" links: carry dates if the guest already picked them.
document.querySelectorAll('[data-book]').forEach((link) => {
  link.addEventListener('click', (ev) => {
    track('booking_handoff', { placement: link.dataset.book || 'link' });
    if (!(current && current.start && current.end)) {
      // No dates yet: open the calendar in the header search rather than an empty booking page.
      const f = document.querySelector('#booking');
      if (f?.openCal) { ev.preventDefault(); f.openCal('start'); }
      return;
    }
    ev.preventDefault();
    if (CONFIG.bookingApi) { showResults(link.dataset.book || 'link'); return; }
    promoNudge(link.dataset.book || 'link').then(() => goToBooking(bookingUrl()));
  });
});

// WhatsApp / phone / email clicks count as leads in Analytics.
document.querySelectorAll('a[href^="https://wa.me"]').forEach((l) => l.addEventListener('click', () => track('contact_whatsapp')));
document.querySelectorAll('a[href^="tel:"]').forEach((l) => l.addEventListener('click', () => track('contact_phone')));
document.querySelectorAll('a[href^="mailto:"]').forEach((l) => l.addEventListener('click', () => track('contact_email')));

// ---- Promo bar + offer notes (built from PROMOS in build.py) ----
// Hide anything whose booking window has ended, even if the site wasn't rebuilt since.
document.querySelectorAll('[data-promo-until]').forEach((el) => { if (today > el.dataset.promoUntil) el.remove(); });
const promoBar = document.getElementById('promo-bar');
const promoKey = 'domo-promo-hidden';
try { if (promoBar && sessionStorage.getItem(promoKey) === promoBar.dataset.promoId) promoBar.remove(); } catch {}
const promoOffset = () => {
  const bar = document.getElementById('promo-bar');
  const h = bar ? bar.offsetHeight : 0;
  document.documentElement.style.setProperty('--promo-offset', `${Math.max(0, h - window.scrollY)}px`);
};
promoOffset();
window.addEventListener('scroll', promoOffset, { passive: true });
window.addEventListener('resize', promoOffset);
promoBar?.querySelector('.promo-x')?.addEventListener('click', () => {
  try { sessionStorage.setItem(promoKey, promoBar.dataset.promoId); } catch {}
  track('promo_dismiss', { placement: 'bar', promo_id: promoBar.dataset.promoId });
  promoBar.remove();
  promoOffset();
});
// Delegated: promo links in the date picker and booking box are redrawn as dates change.
document.addEventListener('click', (ev) => { const l = ev.target.closest('[data-promo]'); if (l) track('promo_click', { placement: l.dataset.promo }); });
document.querySelectorAll('[data-promo-line]').forEach((el) => promoLine(el, current?.start, current?.end, 'suite-box'));
// ---- Promo corner card (built from PROMOS in build.py): once per visit, after 15 s or half-way down. ----
(() => {
  const card = document.getElementById('promo-card');
  if (!card) return;
  if (today > card.dataset.promoUntil) { card.remove(); return; }
  const key = 'domo-promo-card';
  // Once per visit, and not at all for a guest who already closed the top bar.
  try { if (sessionStorage.getItem(key) || sessionStorage.getItem('domo-promo-hidden')) { card.remove(); return; } } catch {}
  let shown = false;
  // Never on top of booking: skip while the calendar, results, mobile menu or booking sheet is open.
  const busy = () => document.querySelector('.cal-shade:not([hidden]), dialog[open]') || document.body.classList.contains('booking-open')
    || document.getElementById('header')?.classList.contains('menu-open');
  const show = () => {
    if (shown) return;
    if (busy()) { setTimeout(show, 5000); return; }
    shown = true;
    try { sessionStorage.setItem(key, '1'); } catch {}
    card.hidden = false;
    requestAnimationFrame(() => card.classList.add('in'));
    track('promo_view', { placement: 'card', promo_id: card.dataset.promoId });
    window.removeEventListener('scroll', onScrollCard);
  };
  const onScrollCard = () => {
    const max = document.documentElement.scrollHeight - window.innerHeight;
    if (max > 0 && window.scrollY / max >= 0.5) show();
  };
  setTimeout(show, 15000);
  window.addEventListener('scroll', onScrollCard, { passive: true });
  const close = () => { card.classList.remove('in'); setTimeout(() => card.remove(), 250); };
  card.querySelector('.promo-x').addEventListener('click', () => { track('promo_dismiss', { placement: 'card', promo_id: card.dataset.promoId }); close(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !card.hidden) close(); });
})();

// ---- Header: solid on scroll (home), mobile menu, mobile booking sheet ----
const header = document.getElementById('header');
const onScroll = () => header.classList.toggle('scrolled', window.scrollY > 40);
onScroll();
window.addEventListener('scroll', onScroll, { passive: true });

const menuBtn = document.querySelector('.menu-btn');
menuBtn?.addEventListener('click', () => {
  const open = header.classList.toggle('menu-open');
  document.body.classList.remove('booking-open');
  menuBtn.setAttribute('aria-expanded', open);
  document.body.style.overflow = open ? 'hidden' : '';
});
document.querySelectorAll('.book-toggle').forEach((b) => b.addEventListener('click', () => {
  const open = document.body.classList.toggle('booking-open');
  header.classList.remove('menu-open');
  document.body.style.overflow = '';
  if (open) document.querySelector('#booking [name=start_date]')?.focus();
}));
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { document.body.classList.remove('booking-open'); header.classList.remove('menu-open'); document.body.style.overflow = ''; }
});

// ---- Film: click to play with sound ----
document.querySelectorAll('.film-player').forEach((film) => {
  const v = film.querySelector('video');
  film.querySelector('.film-play').addEventListener('click', () => {
    film.classList.add('playing');
    v.controls = true;
    v.play().catch(() => {});
    track('video_play', { video: 'domo-film' });
  });
});

// ---- Gallery lightbox ----
const lb = document.getElementById('lightbox');
if (lb) {
  const img = lb.querySelector('img');
  const count = lb.querySelector('.lb-count');
  let list = []; let i = 0;
  const show = () => { img.src = list[i].dataset.full; img.alt = list[i].querySelector('img').alt; count.textContent = `${i + 1} / ${list.length}`; };
  document.querySelectorAll('.gallery').forEach((g) => {
    const items = [...g.querySelectorAll('button')];
    items.forEach((b, n) => b.addEventListener('click', () => { list = items; i = n; show(); lb.showModal(); }));
  });
  lb.querySelector('.lb-prev').addEventListener('click', () => { i = (i - 1 + list.length) % list.length; show(); });
  lb.querySelector('.lb-next').addEventListener('click', () => { i = (i + 1) % list.length; show(); });
  lb.querySelector('.lb-close').addEventListener('click', () => lb.close());
  lb.addEventListener('click', (e) => { if (e.target === lb || e.target.classList.contains('lb-inner')) lb.close(); });
  lb.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowLeft') lb.querySelector('.lb-prev').click();
    if (e.key === 'ArrowRight') lb.querySelector('.lb-next').click();
  });
}

// ---- Newsletter → Klaviyo (no Klaviyo script needed) ----
document.querySelectorAll('form[data-newsletter]').forEach((form) => {
  if (!CONFIG.klaviyoList) { form.closest('[data-newsletter-wrap]')?.setAttribute('hidden', ''); return; }
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const email = form.email.value.trim();
    const status = form.querySelector('.form-status');
    try {
      const r = await fetch(`https://a.klaviyo.com/client/subscriptions/?company_id=${CONFIG.klaviyoCompany}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', revision: '2024-10-15' },
        body: JSON.stringify({ data: { type: 'subscription', attributes: { profile: { data: { type: 'profile', attributes: { email } } }, custom_source: 'domonosara.com footer' }, relationships: { list: { data: { type: 'list', id: CONFIG.klaviyoList } } } } }),
      });
      if (!r.ok) throw new Error(r.status);
      form.reset();
      status.textContent = 'Thank you. Watch your inbox for a note from us.';
      track('generate_lead', { form: 'newsletter' });
    } catch {
      status.textContent = 'Something went wrong. Please try again, or write to us directly.';
    }
  });
});

// ---- Contact form → Web3Forms, or the guest's email app as a fallback ----
const contact = document.getElementById('contact-form');
if (contact) {
  contact.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const d = Object.fromEntries(new FormData(contact));
    const status = contact.querySelector('.form-status');
    if (!CONFIG.web3formsKey) {
      const body = `Name: ${d.name}\nEmail: ${d.email}\nDates: ${d.dates || '-'}\nGuests: ${d.guests || '-'}\n\n${d.message}`;
      window.location.href = `mailto:${CONFIG.email}?subject=${encodeURIComponent('Enquiry from domonosara.com')}&body=${encodeURIComponent(body)}`;
      track('generate_lead', { form: 'contact-mailto' });
      return;
    }
    status.textContent = 'Sending…';
    try {
      const r = await fetch('https://api.web3forms.com/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ access_key: CONFIG.web3formsKey, subject: `Website enquiry from ${d.name || 'a guest'}`, from_name: 'Domo website', replyto: d.email, ...d }),
      });
      const j = await r.json();
      if (!j.success) throw new Error();
      contact.reset();
      status.textContent = 'Thank you. We’ll reply within a few hours (Costa Rica time).';
      track('generate_lead', { form: 'contact' });
    } catch {
      status.textContent = 'Sorry, that didn’t send. Please WhatsApp or email us instead.';
    }
  });
}

// ---- V2: live availability and prices on our own site ----
const SUITES = window.DOMO_SUITES || {};
const money = (n) => (typeof n === 'number' ? '$' + Math.round(n).toLocaleString('en-US') : '');
const fmtDate = (iso) => new Date(iso + 'T12:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
function suiteFor(name) {
  const n = (name || '').toLowerCase();
  const key = n.includes('corner') ? 'corner-suite' : n.includes('loft') ? 'loft-suite' : n.includes('king') ? 'king-suite' : n.includes('queen') ? 'queen-suites' : null;
  return key ? { key, ...SUITES[key] } : null;
}
function unitUrl(unitId) {
  const q = new URLSearchParams({ startDate: current.start, endDate: current.end, numberOfAdults: current.adults || 2 });
  if (unitId) q.set('unitId', unitId);
  return `${TR_BASE}/availability?${q}`;
}
let lastResults = null;
async function fetchAvailability() {
  const q = new URLSearchParams({ start: current.start, end: current.end, adults: current.adults || 2 });
  const r = await fetch(`${CONFIG.bookingApi}/availability?${q}`);
  const j = await r.json();
  if (!r.ok) throw Object.assign(new Error(j.error || 'error'), { userMessage: j.error, status: r.status });
  lastResults = j;
  return j;
}
const panel = document.getElementById('results');
function renderUnit(u, compact) {
  const s = suiteFor(u.name);
  const best = u.rates[0];
  const img = s && s.img ? s.img : u.image;
  const others = u.rates.slice(1).map((r) => `<li>${r.rateName}: ${money(r.perNight)}/night · ${money(r.total)} total</li>`).join('');
  const few = typeof u.available === 'number' && u.available > 0 && u.available <= 2 ? `<span class="tag">Only ${u.available} left</span>` : '';
  return `<article class="result">
    ${img && !compact ? `<img src="${img}" alt="${u.name}" loading="lazy">` : ''}
    <div class="result-body">
      <div class="result-top"><h3>${s ? s.name : u.name}</h3>${few}</div>
      ${s && !compact ? `<p class="result-meta">${s.meta}</p>` : ''}
      <p class="price"><strong>${money(best.perNight)}</strong> / night${best.perNightBefore && best.perNightBefore > best.perNight ? ` <s>${money(best.perNightBefore)}</s>` : ''}</p>
      <p class="result-meta">${money(best.total)} total for ${lastResults.nights} night${lastResults.nights > 1 ? 's' : ''}, taxes and fees included${best.deposit ? ` · ${money(best.deposit)} deposit today` : ''}${best.promotion ? ` · ${best.promotion}` : ''}</p>
      ${others ? `<details class="rates"><summary>Other rates</summary><ul>${others}</ul></details>` : ''}
      <div class="result-actions">
        <a class="btn btn-blue" href="${unitUrl(u.unitId)}" data-reserve="${u.name}">Continue to secure checkout</a>
        ${s && !compact ? `<a class="text-link" href="${s.url}">View suite</a>` : ''}
        <p class="result-hint">You’ll confirm your suite on our secure booking page.</p>
      </div>
    </div>
  </article>`;
}
// TR returns prices even when a stay breaks a minimum-night rule, and lists the broken rule on the rate,
// e.g. "MINIMUM_NIGHTS_ON_ARRIVAL: 3". Those rates can't be booked, so we never show them.
const minNightsNeeded = (r) => Math.max(0, ...(r.restrictions || []).filter((x) => /MINIMUM_NIGHTS/.test(x)).map((x) => parseInt(x.split(':')[1], 10) || 0));
async function showResults(source, notice = '', retried = false) {
  if (!panel) { goToBooking(bookingUrl()); return; }
  const body = panel.querySelector('.results-body');
  const head = panel.querySelector('.results-head p');
  head.textContent = `${fmtDate(current.start)} – ${fmtDate(current.end)} · ${current.adults || 2} guest${(current.adults || 2) > 1 ? 's' : ''}`;
  body.innerHTML = '<p class="results-loading">Checking live availability…</p>';
  if (!panel.open) panel.showModal();
  document.body.classList.remove('booking-open');
  try {
    const j = await fetchAvailability();
    // On a suite page, show that suite first.
    const here = document.body.dataset.suite;
    let needed = 0;
    let units = j.units.map((u) => {
      const ok = u.rates.filter((r) => { const n = minNightsNeeded(r); if (n > j.nights) { needed = Math.max(needed, n); return false; } return true; });
      return { ...u, rates: ok };
    }).filter((u) => u.rates.length);
    if (!units.length && needed && !retried) {
      const end = addDays(current.start, needed);
      setDates(current.start, end);
      return showResults(source, `Stays over the holidays have a ${needed}-night minimum, so we’re showing ${fmtDate(current.start)} – ${fmtDate(end)}. You can change your dates anytime.`, true);
    }
    const partial = needed && units.length ? `<p class="results-notice">Some suites need a ${needed}-night minimum for these dates. Add nights to see them.</p>` : '';
    const top = notice ? `<p class="results-notice">${notice}</p>` : '';
    if (here) units.sort((a, b) => ((suiteFor(b.name) || {}).key === here) - ((suiteFor(a.name) || {}).key === here));
    track('view_live_rates', { results: units.length, placement: source });
    if (!units.length) {
      body.innerHTML = top + `<div class="results-empty"><p class="lede">We’re full for those dates.</p><p>Try moving your dates, or <a href="${document.querySelector('.wa-float')?.href || '#'}">WhatsApp us</a> and we’ll look for options, including the waitlist.</p></div>`;
      return;
    }
    body.innerHTML = top + partial + units.map((u) => renderUnit(u)).join('') + `<p class="results-note">Prices are live from our reservation system and include taxes and fees. Next, you’ll confirm your suite and pay on our secure booking page.</p>`;
    body.querySelectorAll('[data-reserve]').forEach((a) => a.addEventListener('click', () => track('booking_handoff', { item: a.dataset.reserve, placement: source })));
  } catch (err) {
    if (err.status === 400 && err.userMessage) { body.innerHTML = `<p class="results-empty">${err.userMessage}</p>`; return; }
    // Anything else: never strand the guest. Fall back to the full booking engine.
    body.innerHTML = '<p class="results-loading">Opening our booking page…</p>';
    goToBooking(bookingUrl());
  }
}
panel?.querySelector('.results-close')?.addEventListener('click', () => panel.close());
panel?.addEventListener('click', (e) => { if (e.target === panel) panel.close(); });

// ---- Photo gallery (V3): swipe on phones, arrows on desktop; never moves by itself ----
document.querySelectorAll('.gallery-section').forEach((sec) => {
  const track = sec.querySelector('.v3-gallery');
  const slides = [...track.children];
  const prev = sec.querySelector('.g-prev'), next = sec.querySelector('.g-next'), count = sec.querySelector('.gallery-count');
  const step = () => (slides.at(1)?.offsetLeft ?? 0) - (slides.at(0)?.offsetLeft ?? 0) || track.clientWidth;
  const update = () => {
    const i = Math.round(track.scrollLeft / step());
    if (count) count.textContent = `${Math.min(i + 1, slides.length)} / ${slides.length}`;
    if (prev) prev.disabled = track.scrollLeft < 4;
    if (next) next.disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 4;
  };
  prev?.addEventListener('click', () => track.scrollBy({ left: -step(), behavior: 'smooth' }));
  next?.addEventListener('click', () => track.scrollBy({ left: step(), behavior: 'smooth' }));
  track.addEventListener('keydown', (e) => { if (e.key === 'ArrowRight') { e.preventDefault(); next?.click(); } if (e.key === 'ArrowLeft') { e.preventDefault(); prev?.click(); } });
  track.addEventListener('scroll', () => requestAnimationFrame(update), { passive: true });
  window.addEventListener('resize', update);
  update();
});

document.querySelectorAll('.year').forEach((y) => { y.textContent = new Date().getFullYear(); });
