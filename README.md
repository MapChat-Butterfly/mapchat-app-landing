# mapchat.social

The marketing site for MapChat. Static files served by GitHub Pages from `main`; a push to `main` is live in about a minute.

## City pages

`/cities/`, the 12 city pages and `sitemap.xml` are generated. To add a city or refresh the numbers:

1. Edit `data/cities.json` (one entry per area; set `updated`, `window` and `total_venues` too).
2. Add the city to the list and the structured data in `index.html`, and to `llms.txt`. Update the "12 areas" and "41,000+" wording in `index.html`, `about.html` and `llms.txt` if it changed.
3. Run `python3 scripts/build_cities.py`. It fails if the home page or `llms.txt` is missing a city.

The same command builds the guides: `/trivia/`, `/karaoke/`, `/live-music/` and `/happy-hour/`, each with a page for every city that has 65 or more venues for it (`scripts/build_guides.py`), plus `/pool-tables` from each city's `pool` and `/bars/` with a page per feature (darts, rooftops, dog friendly and so on, the `FEATURES` list) from each city's `features`, which is `{feature: [venues tagged, top neighborhoods]}`. `data/picks.json` holds the few named venues shown on those pages, as `{feature: {city slug: [[name, neighborhood], ...]}}` with the date they were checked. Every name in it was checked by hand on the web (open now, has the feature, open five years or more). Don't add a name without doing the same, and the written pages in `content/` (`/games`, `/third-places`, `/press`, `/data` and the guides). The top-level `stats` in `data/cities.json` holds the totals the `/data` page shows (tags, tagged details, events, specials). A page in `content/` starts with a JSON header in an HTML comment (path, title, description, questions) and can use `[[total]]`, `[[areas]]`, `[[month]]` and the other numbers `written()` fills in. Never hand-edit the built `.html` files.

`detail` is, for trivia, karaoke and live music, the venue count for each day (Monday first) and the neighborhoods with the most venues, each as `[name, venues, biggest night or nights (null if too few), usual start (null if under 10 venues list a time)]`. For `hh` a neighborhood is `[name, venues, venues with a Saturday happy hour, usual start, usual end]`. `hh` is the same for happy hours, with the usual start and end.

What the numbers mean: `venues` is venues visible in the app. `nights` is `[venues with that kind of event in the next 30 days, busiest weekday (1 = Monday), or a list of days for a tie]`. `start` is the start time range covering the middle half of venues that list a time, left out under 20 venues. `spots` is the neighborhoods or towns with the most venues, and `pool` is `[venues tagged with a pool table, top spots]`. `happy_hour` is venues with an active happy hour. `styles` is a plain list, most common first; the counts by bar type are not published because that tagging is too loose. Only totals are published, not named weekly events, because static listings go stale.

## Venue pages

`/los-angeles`, `/los-angeles/sherman-oaks` and `/los-angeles/sherman-oaks/the-oaks-tavern` (and the same for every city) are not files. `netlify/functions/venues.mjs` renders them on request from Supabase and Netlify caches them for 30 minutes, so they follow the app instead of going stale. They need Netlify; GitHub Pages cannot serve them.

What is public is decided in the database, not in the page. The `web_venue_page`, `web_hood_page`, `web_city_page` and `web_sitemap` functions return only the teaser: the next two events, one special without its days or times, eight tags and a short excerpt. The full calendar, every special and the rest of the tags stay in the app. To show more or less, change those functions.

`web_venue_pages` holds each venue's URL and whether it is rich enough to index (a write-up, hours, and an event or a special). Slugs never change once assigned. `select web_refresh_venue_pages()` picks up new venues and recomputes the flag. A venue that falls short still has a page, marked noindex, and is left out of `/sitemap-venues.xml`.

Pages are indexable only on `mapchat.social`. On any other host, such as a Netlify preview address, every venue page is noindex.

Never commit venue data to this repo. It is public.

## Images

Pages use the `.webp` files in `assets/`. The `.jpg` and `.png` originals stay as the sources; re-export the `.webp` when one changes.

---

The rest of this file is the original May 2026 setup log for the email-verified page, kept for reference.

# app.mapchat.social — Email-Verified Landing Page (deployment kit)

This directory is the **staging copy** of files served at `app.mapchat.social` from the standalone repo `mapchat-butterfly/mapchat-app-landing` ([github.com/MapChat-Butterfly/mapchat-app-landing](https://github.com/MapChat-Butterfly/mapchat-app-landing)). They are NOT part of the MapChat mobile app build.

## What's here

| File | Purpose |
|---|---|
| `auth/verified/index.html` | Email-verified success page. Tries `mapchatmobile://auth/verified` deep link on mobile after 1.5s; provides a manual "Return to App" button as fallback. |
| `index.html` | Root of `app.mapchat.social` — a `meta refresh` redirect to `https://mapchat.social` so the bare subdomain doesn't 404 if anyone hits it directly. |
| `CNAME` | GitHub Pages custom-domain marker. Contents: `app.mapchat.social`. |

## Deployment status (2026-05-08)

| Step | Status | Owner |
|---|---|---|
| 1. Repo created — `mapchat-butterfly/mapchat-app-landing` | ✅ Done | Claude |
| 2. Files committed to `main` | ✅ Done | Claude |
| 3. GitHub Pages enabled (source = `main` / `/`, custom domain auto-read from CNAME file) | ✅ Done via API | Claude |
| 4. Cloudflare DNS CNAME `app → mapchat-butterfly.github.io` | ⏳ Pending | Mayur |
| 5. Let's Encrypt SSL provisions (auto, after DNS resolves) | ⏳ Pending DNS | Auto |
| 6. Enforce HTTPS toggle in Pages settings | ⏳ Pending SSL | Mayur |
| 7. Add `https://app.mapchat.social/auth/verified` to Supabase Auth → URL Configuration → Redirect URLs | ⏳ Pending | Mayur |
| 8. End-to-end smoke test | ⏳ Pending | Mayur |

## Remaining steps (Mayur)

### Step 4 — Configure DNS at Cloudflare

Mapchat.social DNS is currently at Cloudflare (per `nslookup` 2026-05-08). Add ONE record:

| Type | Name | Target | Proxy status |
|---|---|---|---|
| `CNAME` | `app` | `mapchat-butterfly.github.io` | DNS only (gray cloud, NOT proxied — GitHub serves its own SSL cert) |

**Important:** Set proxy status to "DNS only" (gray cloud). Proxying through Cloudflare's orange cloud will conflict with GitHub Pages' Let's Encrypt SSL certificate provisioning.

After ~5-15 min for DNS propagation:
- `nslookup app.mapchat.social 8.8.8.8` should resolve to a GitHub Pages IP (185.199.108.153 or similar).

### Step 6 — Enforce HTTPS

After DNS resolves and Let's Encrypt provisions the cert (~5-15 min after Step 4 lands):

1. Open `https://github.com/MapChat-Butterfly/mapchat-app-landing/settings/pages`.
2. Once the "Your site is live at https://app.mapchat.social/" banner appears with no warnings, tick **Enforce HTTPS**.

### Step 7 — Add the redirect URL to Supabase

1. Supabase Dashboard → Project (`sfxhzmniyfvrmprjzmsj`) → Authentication → URL Configuration.
2. Under **Redirect URLs**, add: `https://app.mapchat.social/auth/verified`.
3. Save.

### Step 8 — Smoke-test

1. Open `https://app.mapchat.social/auth/verified` in a desktop browser — should show "Email Verified!" with the "Continue" button hidden and the desktop copy.
2. Open the same URL on your phone — should show "Returning you to MapChat…" and after 1.5s prompt to open MapChat (assuming the dev client is installed).
3. Sign up a new test account in the app, click the email link → should land on `app.mapchat.social/auth/verified` and route back to the app.

## What's NOT included (deferred)

These are universal-link polish items — the static page works without them, the user just sees an extra OS prompt ("Open in MapChat?"). Pre-soft-launch this is acceptable.

| Item | When to do |
|---|---|
| Move `apple-app-site-association` + `assetlinks.json` to `app.mapchat.social/.well-known/` | When we want the email-link click to skip the browser entirely on iOS/Android |
| Update `app.config.js` `associatedDomains: ["applinks:app.mapchat.social"]` + Android `intentFilters.host` | Same time as above; requires fresh EAS build |
| Update `app.config.js` `experiments.baseUrl` | Only if we ever move the Expo web build off `mapchat-butterfly.github.io/mapchat` |

Logged in `LAUNCH_READINESS.md` §4 / BACKLOG when the time comes.

## Iteration

To change the page later, just edit `auth/verified/index.html` in the deployed repo and push to `main`. GitHub Pages redeploys in ~1 min. No build step.

## Data attribution

The city type-ahead on the waitlist form is powered by city data from
[GeoNames](https://www.geonames.org/) (geonames.org), licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The data lives
in the MapChat Supabase `city_directory` table (migrations 210/211).
