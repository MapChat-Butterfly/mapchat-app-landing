// Public venue pages for mapchat.social, rendered on request from Supabase.
//
//   /los-angeles                              a city's neighborhoods
//   /los-angeles/sherman-oaks                 the venues in a neighborhood
//   /los-angeles/sherman-oaks/the-oaks-tavern one venue (teaser tier)
//   /sitemap-venues.xml, /sitemap-venues/<city>.xml
//
// The database decides what is public: the web_* functions return only the teaser
// tier (next two events, one special, eight tags, a 420 character excerpt). The full
// calendar, every special and the rest of the tags stay in the app. Pages are cached
// on Netlify's CDN, so most visits never reach Supabase.
//
// Standard library only. No build step.

const SITE = 'https://mapchat.social';
const SUPABASE_URL = process.env.SUPABASE_URL || 'https://sfxhzmniyfvrmprjzmsj.supabase.co';
// The public publishable key the rest of the site already ships (assets/track-store-clicks.js).
const SUPABASE_KEY = process.env.SUPABASE_PUBLISHABLE_KEY || 'sb_publishable_A0eaeoNBE4Fqpd-ngVOPgg_RnUS770_';
const IOS = 'https://apps.apple.com/us/app/mapchat-social/id6761695226';
const ANDROID = 'https://play.google.com/store/apps/details?id=com.mapchat.mobile';
const CLAIM = 'https://mapchat.fun/portal/claim/';
const CITIES = ['los-angeles', 'new-york', 'dallas-fort-worth', 'san-francisco-bay-area', 'orlando', 'boston',
  'washington-dc', 'seattle', 'sarasota', 'hilton-head', 'savannah', 'monadnock'];
const DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];
const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

// Netlify reads this object without running the file, so the paths are written out. Keep them in step with CITIES.
export const config = {
  path: [
    '/los-angeles', '/los-angeles/:hood', '/los-angeles/:hood/:slug',
    '/new-york', '/new-york/:hood', '/new-york/:hood/:slug',
    '/dallas-fort-worth', '/dallas-fort-worth/:hood', '/dallas-fort-worth/:hood/:slug',
    '/san-francisco-bay-area', '/san-francisco-bay-area/:hood', '/san-francisco-bay-area/:hood/:slug',
    '/orlando', '/orlando/:hood', '/orlando/:hood/:slug',
    '/boston', '/boston/:hood', '/boston/:hood/:slug',
    '/washington-dc', '/washington-dc/:hood', '/washington-dc/:hood/:slug',
    '/seattle', '/seattle/:hood', '/seattle/:hood/:slug',
    '/sarasota', '/sarasota/:hood', '/sarasota/:hood/:slug',
    '/hilton-head', '/hilton-head/:hood', '/hilton-head/:hood/:slug',
    '/savannah', '/savannah/:hood', '/savannah/:hood/:slug',
    '/monadnock', '/monadnock/:hood', '/monadnock/:hood/:slug',
    '/sitemap-venues.xml', '/sitemap-venues/:city',
  ],
  preferStatic: true,
  // Slows bulk copying. Search engine crawlers spread over many addresses stay well under it.
  rateLimit: { windowLimit: 90, windowSize: 60, aggregateBy: ['ip', 'domain'] },
};

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const join = (a) => (a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]);
// House style: no em dashes in anything the site prints.
const tidy = (s) => String(s ?? '').replace(/\s*[\u2014\u2013]\s*/g, ', ').replace(/\s+/g, ' ').trim();

async function rpc(name, args) {
  const r = await fetch(`${SUPABASE_URL}/rest/v1/rpc/${name}`, {
    method: 'POST',
    headers: { apikey: SUPABASE_KEY, Authorization: `Bearer ${SUPABASE_KEY}`, 'Content-Type': 'application/json' },
    body: JSON.stringify(args),
  });
  if (!r.ok) throw new Error(`${name} ${r.status}`);
  return r.json();
}

// ---------- time ----------

function clock(hhmm) {
  const [h, m] = hhmm.split(':').map(Number);
  if (h === 23 && m === 59) return 'midnight';
  if (h === 0 && m === 0) return 'midnight';
  if (h === 12 && m === 0) return 'noon';
  return `${h % 12 || 12}${m ? ':' + String(m).padStart(2, '0') : ''} ${h < 12 ? 'AM' : 'PM'}`;
}

function local(iso, tz) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', {
    timeZone: tz, weekday: 'short', month: 'short', day: 'numeric', year: 'numeric',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date(iso)).map((x) => [x.type, x.value]));
  return { key: `${p.year}-${p.month}-${p.day}`, label: `${p.weekday} ${p.month} ${p.day}`, hhmm: `${p.hour}:${p.minute}`, hour: Number(p.hour) };
}

function offsetIso(iso, tz) {
  const d = new Date(iso);
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', {
    timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
    hourCycle: 'h23', timeZoneName: 'longOffset',
  }).formatToParts(d).map((x) => [x.type, x.value]));
  const off = (p.timeZoneName || 'GMT').replace('GMT', '') || '+00:00';
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}:00${off}`;
}

/** One line per day. Drops the after-midnight spill rows some venues carry as a second session. */
function week(hours) {
  const out = {};
  for (const d of DAYS) {
    let rows = (hours || []).filter((h) => h.d === d);
    if (!rows.length) continue;
    if (rows.every((h) => h.x)) { out[d] = { text: 'Closed', open: null }; continue; }
    rows = rows.filter((h) => !h.x && h.o && h.c);
    if (rows.length > 1) rows = rows.filter((h) => !(h.o.startsWith('00:00') && h.c <= '05:00:00'));
    rows.sort((a, b) => a.o.localeCompare(b.o));
    if (!rows.length) continue;
    out[d] = { text: rows.map((h) => `${clock(h.o)} to ${clock(h.c)}`).join(', '), open: rows[0].o.slice(0, 5), close: rows[rows.length - 1].c.slice(0, 5) };
  }
  return out;
}

// ---------- teaser copy ----------

/** Whole sentences only, from the 420 characters the database hands over. */
function excerpt(text, max = 330) {
  const s = tidy(text);
  const parts = s.match(/[^.!?]+[.!?]+(?=\s|$)/g) || [];
  let out = '';
  for (const p of parts) {
    if ((out + p).length > max && out) break;
    out += p;
  }
  return (out || s.slice(0, max)).trim();
}

const SPECIAL = { happy_hour: 'Happy hour', brunch: 'Brunch', late_night: 'Late night', lunch: 'Lunch', dinner: 'Dinner',
  cocktail_hour: 'Cocktail hour', wine_hour: 'Wine hour', daily: 'Daily special', all_day: 'All day', other: 'Special' };

/** What the deal is, with the days and times taken out. Those are the reason to open the app. */
function deal(sp) {
  const T = '\\d{1,2}(?::\\d{2})?\\s*(?:AM|PM|am|pm|a\\.m\\.|p\\.m\\.)?';
  const DAY = '(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)(?:day|sday|nesday|rsday|urday)?s?';
  const lines = String(sp.description || '').split(/\n+/).map((l) => l.trim()).filter(Boolean);
  let s = lines.find((l) => /\$|%|free|half/i.test(l)) || lines[0] || sp.title || '';
  s = s
    .replace(new RegExp(`\\b(?:from|between)?\\s*${T}\\s*(?:-|to|until|till|and|\\u2013|\\u2014)\\s*${T}\\b\\.?`, 'gi'), ' ')
    .replace(new RegExp(`\\b(?:on|every|each)?\\s*${DAY}(?:\\s*(?:,|-|&|and|to|through|thru|\\u2013)\\s*${DAY})*\\b(?:\\s+(?:afternoons?|nights?|evenings?|mornings?))?`, 'gi'), ' ')
    .replace(/\b(?:every day|daily|all day|all night|weekdays|weekends)\b/gi, ' ')
    .replace(/\bhappy hour\b\s*[·:|-]?/gi, ' ')
    .replace(/\b(?:at|in|from|on|and)\s*(?=[.,;]|$)/gi, ' ')
    .replace(/\s+([.,;])/g, '$1').replace(/[.,;:·|\s-]+$/g, '').replace(/^[.,;:·|\s-]+/g, '').replace(/\s+/g, ' ');
  s = tidy(s);
  return s.length >= 10 && s.length <= 120 ? cap(s) : null;
}

function addressParts(a) {
  const p = String(a || '').split(',').map((x) => x.trim()).filter(Boolean);
  if (p.length < 3) return { street: a || '', line: a || '' };
  const m = /^([A-Z]{2})\s+(\d{5})/.exec(p[2]) || [];
  return { street: p[0], locality: p[1], region: m[1], zip: m[2], line: p.slice(0, 3).join(', ') };
}

const SCHEMA = { Bar: 'BarOrPub', 'Sports Bar': 'BarOrPub', 'Cocktail Bar': 'BarOrPub', Lounge: 'BarOrPub', 'Wine Bar': 'BarOrPub',
  'Beer Garden': 'BarOrPub', Rooftop: 'BarOrPub', Brewery: 'Brewery', Distillery: 'Distillery', Winery: 'Winery', Club: 'NightClub',
  Restaurant: 'Restaurant', 'Food Hall': 'Restaurant', 'Coffee Shop': 'CafeOrCoffeeShop', Cafe: 'CafeOrCoffeeShop',
  'Performance Venue': 'EventVenue', 'Activity Venue': 'EntertainmentBusiness' };

// ---------- shell ----------

function page({ title, desc, path, index, ld, body, argument, host }) {
  const url = SITE + path;
  const live = index && host === 'mapchat.social';
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="apple-itunes-app" content="app-id=6761695226${argument ? ', app-argument=' + esc(argument) : ''}">
<title>${esc(title)}</title>
<meta name="description" content="${esc(desc)}">
<link rel="canonical" href="${esc(url)}">
<meta name="robots" content="${live ? 'index, follow, max-snippet:160, max-image-preview:large' : 'noindex, follow'}">
<meta name="theme-color" content="#141414">
<meta property="og:type" content="website">
<meta property="og:site_name" content="MapChat">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(desc)}">
<meta property="og:url" content="${esc(url)}">
<meta property="og:image" content="${SITE}/assets/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="192x192" href="/assets/icon-192.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<script type="application/ld+json">${JSON.stringify({ '@context': 'https://schema.org', '@graph': ld }).replace(/</g, '\\u003c')}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@500&family=Instrument+Serif&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/venue.css">
<script defer src="/assets/analytics.js"></script>
<script defer src="/assets/track-store-clicks.js"></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="mast"><div class="wrap">
  <a class="brand" href="/">MapChat</a>
  <nav aria-label="Main"><a href="/cities/">Cities</a><a href="/bars/">Bars</a><a href="/about">About</a><a class="get" href="/#get">Get the app</a></nav>
</div></header>
${body}
<footer><div class="wrap">
  <p>MapChat® is a free app for finding what's happening nearby and meeting the people there. Made for adults 21 and up. Listings are checked by MapChat and can change, so confirm with the venue before you go.</p>
  <nav aria-label="Footer"><a href="/">Home</a><a href="/cities/">Cities</a><a href="/trivia/">Trivia</a><a href="/karaoke/">Karaoke</a><a href="/live-music/">Live music</a><a href="/happy-hour/">Happy hour</a><a href="/bars/">Bars by feature</a><a href="/safety">Safety</a><a href="/about">About</a><a href="/privacy-policy">Privacy</a><a href="/tos">Terms</a></nav>
</div></footer>
<div class="bar"><a href="/#get">Get MapChat, free</a></div>
</body>
</html>
`;
}

const crumbs = (pairs) => ({ '@type': 'BreadcrumbList', itemListElement: pairs.map(([name, path], i) => ({ '@type': 'ListItem', position: i + 1, name, item: SITE + path })) });

const stores = (deep) => `<div class="stack">
          <a class="btn blue" href="${IOS}" target="_blank" rel="noopener noreferrer">Get it for iPhone</a>
          <a class="btn" href="${ANDROID}" target="_blank" rel="noopener noreferrer">Get it for Android</a>${deep ? `
          <a class="btn" href="${esc(deep)}">Open in MapChat</a>` : ''}
        </div>`;

// ---------- venue ----------

function venuePage(v, host, now = new Date()) {
  const path = `/${v.city.slug}/${v.hood.slug}/${v.slug}`;
  const url = SITE + path;
  const deep = `https://app.mapchat.social/venue/${v.id}`;
  const tz = v.tz || 'America/Los_Angeles';
  const today = local(now.toISOString(), tz);
  const tomorrow = local(new Date(now.getTime() + 864e5).toISOString(), tz);
  const dow = DAYS[(new Date(now.toLocaleString('en-US', { timeZone: tz })).getDay() + 6) % 7];
  const hrs = week(v.hours);
  const addr = addressParts(v.address);
  const open = v.status === 'Operational';
  const name = v.name;

  // Two listings for one slot would waste a teaser row.
  const next = (v.next || []).filter((e, i, a) => !a.slice(0, i).some((p) => p.start === e.start)).map((e) => {
    const l = local(e.start, tz);
    const when = l.key === today.key ? (l.hour >= 17 ? 'Tonight' : 'Today') : l.key === tomorrow.key ? 'Tomorrow' : l.label;
    return { ...e, title: tidy(e.title), when, time: e.timed ? clock(l.hhmm) : '', iso: offsetIso(e.start, tz), isoEnd: e.end ? offsetIso(e.end, tz) : null };
  });
  const more = Math.max(0, (v.n_events || 0) - next.length);
  const kinds = (v.kinds || []).filter((k) => k.n >= 1).slice(0, 4);
  const special = v.special ? { label: SPECIAL[v.special.t] || 'Special', text: deal(v.special) } : null;
  const moreSpecials = Math.max(0, (v.n_specials || 0) - 1);
  const tags = (v.tags || []).slice(0, 8);
  const moreTags = Math.max(0, (v.n_tags || 0) - tags.length);
  const about = excerpt(v.excerpt);

  const does = kinds.map((k) => k.k);
  const title = `${name}, ${v.hood.name}: ${join([...does.slice(0, 2).map(cap), special ? 'Specials' : null, 'Hours'].filter(Boolean))} | MapChat`;
  const desc = tidy(`${name} is a ${(v.type || 'venue').toLowerCase()} in ${v.hood.name}${does.length ? ` with ${join(does.slice(0, 3))}` : ''}. Hours, what's on next and more on MapChat, the free app for going out.`).slice(0, 158);

  // Quick answers: written to be quoted. Each one is true for a month, not just tonight.
  const qa = [];
  for (const k of kinds) {
    const often = k.n >= 26 ? 'nearly every night' : k.n >= 2 ? `on ${k.n} nights in the next 30 days` : 'in the next 30 days';
    qa.push([`Does ${name} have ${k.k}?`,
      `Yes. ${name} in ${v.hood.name} has ${k.k} ${often}${k.t ? `, usually starting at ${clock(k.t)}` : ''}. The free MapChat app shows the next one.`]);
  }
  if (special && v.special.t === 'happy_hour') {
    qa.push([`Does ${name} have a happy hour?`,
      `Yes.${special.text ? ` It includes ${special.text.charAt(0).toLowerCase() + special.text.slice(1)}.` : ''} The days and times are in the free MapChat app.`]);
  }
  const opens = Object.values(hrs).map((h) => h.open).filter(Boolean);
  if (opens.length >= 4) {
    const usual = [...opens].sort((a, b) => opens.filter((x) => x === b).length - opens.filter((x) => x === a).length)[0];
    qa.push([`What time does ${name} open?`, `${name} opens at ${clock(usual)} most days. The hours for each day are listed on this page.`]);
  }
  if (addr.line) qa.push([`Where is ${name}?`, `${name} is at ${addr.line}, in ${v.hood.name}.`]);

  const place = {
    '@type': SCHEMA[v.type] || 'LocalBusiness', '@id': url + '#venue', name, url,
    description: about || undefined,
    priceRange: v.price || undefined,
    sameAs: [v.website, v.instagram && `https://www.instagram.com/${v.instagram}`].filter(Boolean),
    address: addr.locality ? { '@type': 'PostalAddress', streetAddress: addr.street, addressLocality: addr.locality, addressRegion: addr.region, postalCode: addr.zip, addressCountry: 'US' } : addr.line || undefined,
    geo: v.lat && v.lng ? { '@type': 'GeoCoordinates', latitude: v.lat, longitude: v.lng } : undefined,
    openingHoursSpecification: DAYS.filter((d) => hrs[d] && hrs[d].open).map((d) => ({
      '@type': 'OpeningHoursSpecification', dayOfWeek: cap(d), opens: hrs[d].open, closes: hrs[d].close })),
  };
  const ld = [place,
    ...next.map((e) => ({ '@type': 'Event', name: `${e.title} at ${name}`, startDate: e.iso, endDate: e.isoEnd || undefined,
      eventAttendanceMode: 'https://schema.org/OfflineEventAttendanceMode', eventStatus: 'https://schema.org/EventScheduled',
      location: { '@id': url + '#venue' } })),
    crumbs([['Home', '/'], [v.city.name, `/${v.city.slug}`], [v.hood.name, `/${v.city.slug}/${v.hood.slug}`], [name, path]]),
    ...(qa.length ? [{ '@type': 'FAQPage', mainEntity: qa.map(([q, a]) => ({ '@type': 'Question', name: q, acceptedAnswer: { '@type': 'Answer', text: a } })) }] : []),
  ];

  const kicker = [v.type, v.hood.name, v.price, v.age && v.age !== 'None' ? v.age : null].filter(Boolean)
    .map((x) => `<span>${esc(x)}</span>`).join('<i>/</i>');
  const first = next[0];
  const nowBox = `<dl class="now">
      <div><dt>Today</dt><dd>${!open ? esc(v.status) : hrs[dow] ? (hrs[dow].open ? '<span class="dot"></span>' : '') + esc(hrs[dow].text) : 'See hours'}</dd></div>
      <div><dt>${first ? (first.when === 'Tonight' || first.when === 'Today' ? 'On ' + first.when.toLowerCase() : 'Next up') : 'What\'s on'}</dt><dd>${first ? esc(first.title) + (first.when === 'Tonight' || first.when === 'Today' ? (first.time ? ', ' + first.time : '') : ', ' + esc(first.when)) : 'See the app for events'}</dd></div>
      <div><dt>Where</dt><dd>${esc(addr.street || v.hood.name)}</dd></div>
    </dl>`;

  const onSection = next.length ? `
      <section aria-labelledby="on">
        <h2 id="on">What's on <small>next up</small></h2>
        <ul class="rows">
${next.map((e) => `          <li><time datetime="${e.iso}">${esc(e.when)}</time><b>${esc(e.title)}</b><span>${esc(e.time)}</span></li>`).join('\n')}
        </ul>${more ? `
        <div class="locked">
          <ul class="rows" aria-hidden="true">
            <li><time>Soon</time><b>Something good</b><span>8:00 PM</span></li>
            <li><time>Soon</time><b>Another night out</b><span>7:00 PM</span></li>
            <li><time>Soon</time><b>And one more</b><span>9:00 PM</span></li>
          </ul>
          <div class="gate">
            <strong>${more} more in the next 30 days</strong>
            <a class="btn blue" href="#get">See the full calendar in MapChat</a>
          </div>
        </div>` : ''}
      </section>` : '';

  const specialSection = special ? `
      <section aria-labelledby="deals">
        <h2 id="deals">Specials</h2>
        <div class="special">
          <em>${esc(special.label)}</em>
          <b>${esc(special.text || `${special.label} specials`)}</b>
          <span>Days and times are in the app${moreSpecials ? `, along with ${plural(moreSpecials, 'more special', 'more specials')} here` : ''}.</span>
        </div>
      </section>` : '';

  const tagSection = tags.length ? `
      <section aria-labelledby="known">
        <h2 id="known">Known for</h2>
        <ul class="tags">
          ${tags.map((t) => `<li>${esc(t)}</li>`).join('')}${moreTags ? `
          <li class="plus"><a href="#get">+${moreTags} more details in the app</a></li>` : ''}
        </ul>
      </section>` : '';

  const qaSection = qa.length ? `
      <section class="qa" aria-labelledby="qa">
        <h2 id="qa">Quick answers</h2>
${qa.map(([q, a]) => `        <h3>${esc(q)}</h3>\n        <p>${esc(a)}</p>`).join('\n')}
      </section>` : '';

  const perks = [
    v.n_events > next.length ? '<li><b>Every night on the calendar</b>, not just the next ' + (next.length === 1 ? 'one' : 'two') + '</li>' : '',
    v.n_specials > 1 ? `<li><b>All ${v.n_specials} specials</b> with days and times</li>` : v.n_specials === 1 ? '<li><b>The special</b> with its days and times</li>' : '',
    '<li><b>Who\'s checked in</b>, and an open party for each event</li>',
    '<li><b>Wave</b> at someone before you walk over</li>',
  ].join('\n          ');

  const body = `<div class="edition"><div class="wrap">
  <span><a href="/${v.city.slug}">${esc(v.city.name)}</a> / <a href="/${v.city.slug}/${v.hood.slug}">${esc(v.hood.name)}</a></span>
  <span>Checked ${esc(local(v.updated || now.toISOString(), tz).label)}</span>
</div></div>
<main id="main" class="wrap">
  <div class="hero">
    <p class="kicker">${kicker}</p>
    <h1>${esc(name)}</h1>${v.tagline ? `
    <p class="tagline">${esc(tidy(v.tagline).replace(/[.]?$/, '.'))}</p>` : ''}
    ${nowBox}
  </div>
  <div class="cols">
    <div>${about ? `
      <section aria-labelledby="about">
        <h2 id="about">The short version</h2>
        <p class="lede">${esc(about)}</p>
        <p class="more">The full write-up and the best time to go are <a href="#get">in the app</a>.</p>
      </section>` : ''}${onSection}${specialSection}${tagSection}${qaSection}
    </div>
    <aside>
      <section class="app" id="get" aria-labelledby="geth">
        <h2 id="geth">Going? See who else is.</h2>
        <ul>
          ${perks}
        </ul>
        ${stores(deep)}
        <p class="more">Free. Made for adults 21 and up.</p>
      </section>${Object.keys(hrs).length ? `
      <section aria-labelledby="hours">
        <h2 id="hours">Hours</h2>
        <table>
${DAYS.filter((d) => hrs[d]).map((d) => `          <tr${d === dow ? ' class="today"' : ''}><th scope="row">${cap(d)}</th><td>${esc(hrs[d].text)}</td></tr>`).join('\n')}
        </table>
      </section>` : ''}
      <section aria-labelledby="find">
        <h2 id="find">Find it</h2>
        <ul class="facts">
          <li><small>Address</small>${esc(addr.line)}</li>${v.website ? `
          <li><small>Website</small><a href="${esc(v.website)}" rel="noopener nofollow">${esc(String(v.website).replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, ''))}</a></li>` : ''}${v.instagram ? `
          <li><small>Instagram</small><a href="https://www.instagram.com/${esc(v.instagram)}" rel="noopener nofollow">@${esc(v.instagram)}</a></li>` : ''}
        </ul>
      </section>
      <section aria-labelledby="nearby">
        <h2 id="nearby">Keep looking</h2>
        <ul class="links">
          <li><a href="/${v.city.slug}/${v.hood.slug}">More in ${esc(v.hood.name)}</a></li>
          <li><a href="/cities/${v.city.slug}">${esc(v.city.name)} by the numbers</a></li>
          <li><a href="/bars/">Bars by feature</a></li>
        </ul>
      </section>
      <section>
        <p class="owner">Run ${esc(name)}? <a href="${CLAIM}${encodeURIComponent(v.loc_id || '')}" rel="nofollow">Claim this page</a> to fix anything or add your events. It's free.</p>
      </section>
    </aside>
  </div>
</main>`;

  return page({ title, desc, path, index: v.indexable && open, ld, body, argument: deep, host });
}

// ---------- neighborhood and city ----------

function hoodPage(d, host) {
  const { city, hood, venues } = d;
  const path = `/${city.slug}/${hood.slug}`;
  const title = `${hood.name} Bars and Venues: What's On | MapChat`;
  const desc = `${venues.length} bars, restaurants and venues in ${hood.name}, ${city.name}, each with hours and what's on next. See who's going in the free MapChat app.`;
  const ld = [
    { '@type': 'CollectionPage', '@id': SITE + path, url: SITE + path, name: title, description: desc },
    { '@type': 'ItemList', numberOfItems: venues.length, itemListElement: venues.slice(0, 100).map((v, i) => ({ '@type': 'ListItem', position: i + 1, name: v.name, url: `${SITE}${path}/${v.slug}` })) },
    crumbs([['Home', '/'], [city.name, `/${city.slug}`], [hood.name, path]]),
  ];
  const body = `<div class="edition"><div class="wrap"><span><a href="/${city.slug}">${esc(city.name)}</a></span><span>${venues.length} places</span></div></div>
<main id="main" class="wrap">
  <div class="hero">
    <p class="kicker"><span>Neighborhood</span><i>/</i><span>${esc(city.name)}</span></p>
    <h1>${esc(hood.name)}</h1>
    <p class="tagline">${venues.length} places with something going on.</p>
  </div>
  <ul class="cards">
${venues.map((v) => `    <li><a href="${path}/${v.slug}"><small>${esc(v.type || 'Venue')}${v.ev ? ' / events' : ''}</small><b>${esc(v.name)}</b>${v.tagline ? `<span>${esc(tidy(v.tagline))}</span>` : ''}</a></li>`).join('\n')}
  </ul>
  <section class="app" id="get" aria-labelledby="geth">
    <h2 id="geth">See ${esc(hood.name)} on the map.</h2>
    <ul><li><b>What's on tonight</b> at every place here</li><li><b>Who's checked in</b>, and an open party for each event</li></ul>
    ${stores()}
  </section>
</main>`;
  return page({ title, desc, path, index: venues.length >= 3, ld, body, host });
}

function cityPage(d, host) {
  const { city, hoods } = d;
  const path = `/${city.slug}`;
  const total = hoods.reduce((n, h) => n + h.n, 0);
  const title = `${city.name} Neighborhoods: Bars and Venues | MapChat`;
  const desc = `Browse ${total.toLocaleString('en-US')} bars, restaurants and venues in ${city.name} by neighborhood, each with hours and what's on next. Free on MapChat.`;
  const ld = [
    { '@type': 'CollectionPage', '@id': SITE + path, url: SITE + path, name: title, description: desc },
    crumbs([['Home', '/'], [city.name, path]]),
  ];
  const body = `<div class="edition"><div class="wrap"><span><a href="/cities/${city.slug}">${esc(city.name)} by the numbers</a></span><span>${hoods.length} neighborhoods</span></div></div>
<main id="main" class="wrap">
  <div class="hero">
    <p class="kicker"><span>City</span></p>
    <h1>${esc(city.name)}</h1>
    <p class="tagline">Pick a neighborhood. See what's on.</p>
  </div>
  <ul class="cards small">
${hoods.map((h) => `    <li><a href="${path}/${h.slug}"><b>${esc(h.name)}</b><span>${plural(h.n, 'place', 'places')}</span></a></li>`).join('\n')}
  </ul>
  <section class="app" id="get" aria-labelledby="geth">
    <h2 id="geth">The whole city, live.</h2>
    <ul><li><b>Every event tonight</b>, on a map</li><li><b>Who's checked in</b> and an easy way to say hi</li></ul>
    ${stores()}
  </section>
</main>`;
  return page({ title, desc, path, index: true, ld, body, host });
}

function notFound(host) {
  const body = `<main id="main" class="wrap"><div class="hero"><p class="kicker"><span>Not found</span></p><h1>That place isn't here.</h1>
    <p class="tagline">It may have closed or moved. <a href="/cities/">Browse by city</a>.</p></div></main>`;
  return new Response(page({ title: 'Not found | MapChat', desc: 'This page is not on MapChat.', path: '/404', index: false, ld: [], body, host }),
    { status: 404, headers: { 'Content-Type': 'text/html; charset=utf-8', 'Netlify-CDN-Cache-Control': 'public, s-maxage=300' } });
}

const html = (text) => new Response(text, { headers: {
  'Content-Type': 'text/html; charset=utf-8',
  'Cache-Control': 'public, max-age=0, must-revalidate',
  // Fresh for 30 minutes, then served stale while it re-renders, so listings never lag far behind the app.
  'Netlify-CDN-Cache-Control': 'public, durable, s-maxage=1800, stale-while-revalidate=86400',
} });

const xml = (text) => new Response(text, { headers: {
  'Content-Type': 'application/xml; charset=utf-8',
  'Netlify-CDN-Cache-Control': 'public, durable, s-maxage=21600, stale-while-revalidate=86400',
} });

export { venuePage, hoodPage, cityPage, deal, excerpt, week };

export default async (req) => {
  const u = new URL(req.url);
  const host = u.hostname;
  const seg = u.pathname.replace(/\/+$/, '').split('/').filter(Boolean);
  try {
    if (seg[0] === 'sitemap-venues.xml') {
      return xml(`<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${CITIES.map((c) => `  <sitemap><loc>${SITE}/sitemap-venues/${c}.xml</loc></sitemap>`).join('\n')}\n</sitemapindex>\n`);
    }
    if (seg[0] === 'sitemap-venues') {
      const city = String(seg[1] || '').replace(/\.xml$/, '');
      if (!CITIES.includes(city)) return notFound(host);
      const rows = await rpc('web_sitemap', { p_city: city });
      const hoods = [...new Set(rows.map((r) => r[0]))];
      return xml(`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  <url><loc>${SITE}/${city}</loc></url>\n${hoods.map((h) => `  <url><loc>${SITE}/${city}/${h}</loc></url>`).join('\n')}\n${rows.map((r) => `  <url><loc>${SITE}/${city}/${r[0]}/${r[1]}</loc><lastmod>${r[2]}</lastmod></url>`).join('\n')}\n</urlset>\n`);
    }
    if (!CITIES.includes(seg[0]) || seg.length > 3 || seg.slice(1).some((s) => !SLUG.test(s))) return notFound(host);
    if (seg.length === 1) {
      const d = await rpc('web_city_page', { p_city: seg[0] });
      return d ? html(cityPage(d, host)) : notFound(host);
    }
    if (seg.length === 2) {
      const d = await rpc('web_hood_page', { p_city: seg[0], p_hood: seg[1] });
      return d ? html(hoodPage(d, host)) : notFound(host);
    }
    const v = await rpc('web_venue_page', { p_city: seg[0], p_hood: seg[1], p_slug: seg[2] });
    return v ? html(venuePage(v, host)) : notFound(host);
  } catch (e) {
    console.error(e);
    return new Response('MapChat is having a moment. Try again shortly.', { status: 503, headers: { 'Retry-After': '120' } });
  }
};
