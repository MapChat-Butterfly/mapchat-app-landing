#!/usr/bin/env python3
"""Build the city pages, the /cities/ hub, the guides and sitemap.xml from data/cities.json.

    python3 scripts/build_cities.py

Also checks that every city is linked from index.html, listed in llms.txt and
named in the structured data, so the site cannot say two different things about
where MapChat is. Standard library only.
"""
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://mapchat.social"
IOS = "https://apps.apple.com/us/app/mapchat-social/id6761695226"
ANDROID = "https://play.google.com/store/apps/details?id=com.mapchat.mobile"
DAYS = [None, "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MIN_NIGHTS = 8  # below this a count says more about our listings than the city

esc = html.escape


def rough(n):
    """Round down so the page stays true between refreshes: 9,552 -> 9,500+."""
    step = 500 if n >= 5000 else 100 if n >= 1000 else 50 if n >= 200 else 10
    return f"{n // step * step:,}+"


def catalog(data):
    """Every venue in the catalog, on the map or not, rounded down to the hundred: 51,956 -> 51,900+."""
    return f"{data.get('catalog_venues', data['total_venues']) // 100 * 100:,}+"


def join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def day(d, short=False):
    """1 -> Monday; a tie like [5, 6] -> Friday and Saturday."""
    names = [DAYS[x][:3] if short else DAYS[x] for x in (d if isinstance(d, list) else [d])]
    return "/".join(names) if short else join(names)


def month(data):
    names = "January February March April May June July August September October November December".split()
    y, m, _ = data["updated"].split("-")
    return f"{names[int(m) - 1]} {y}"


def start_at(c, spots):
    """The 'Good places to start' sentence. Left out where it would send you to the city you asked about."""
    return f"Good places to start are {join(spots)}. " if len(spots) > 1 and c["short"] not in spots else ""


def faqs(c, data):
    nights = {k: v for k, v in c["nights"].items() if v[0] >= MIN_NIGHTS}
    places = [p for _, ps in c["areas"] for p in ps]
    out = [(
        f"Is MapChat in {c['in_short']}?",
        f"Yes. MapChat is live in {c['in']} on iPhone and Android, with {rough(c['venues'])} bars, "
        f"restaurants and other venues on the map as of {month(data)}. The app is free.",
    )]
    if "Trivia" in nights:
        n, d = nights["Trivia"]
        out.append((
            f"What night is trivia in {c['in_short']}?",
            f"{day(d)} {'are the biggest trivia nights' if isinstance(d, list) else 'is the biggest trivia night'}. MapChat lists trivia at {n} venues in {c['in']}. "
            + (f"The usual start is {c['start']['Trivia']}. " if "Trivia" in c["start"] else "")
            + "The app shows which ones are on tonight.",
        ))
    if "Karaoke" in nights:
        n, d = nights["Karaoke"]
        out.append((
            f"Where can I find karaoke in {c['in_short']}?",
            f"MapChat lists karaoke at {n} venues in {c['in']}, and {day(d)} {'have' if isinstance(d, list) else 'has'} the most to pick from. "
            + start_at(c, c["spots"].get("Karaoke", []))
            + "The map shows the ones closest to you.",
        ))
    if "pool" in c:
        n, spots = c["pool"]
        out.append((
            f"Where can I play pool in {c['in_short']}?",
            f"MapChat lists {rough(n)} places with a pool table in {c['in']}. "
            + start_at(c, spots)
            + "Filter the map for pool tables to see the ones near you.",
        ))
    if c["slug"] == "boston":
        out.append((
            "Does Boston have happy hour?",
            f"Not the discounted-drinks kind. As of December 2026, Massachusetts does not allow happy hour drink specials. Plenty of "
            "bars run food deals instead, and MapChat lists those with the hours they run.",
        ))
    elif c["happy_hour"] >= 20:
        out.append((
            f"How do I find happy hour in {c['in_short']}?",
            f"MapChat lists happy hours at {rough(c['happy_hour'])} venues in {c['in']}, with the days and "
            f"times they run, so you can see what is on near you right now.",
        ))
    if "Trivia" in nights and not isinstance(nights["Trivia"][1], list):
        d = nights["Trivia"][1]
        out.append((
            f"What's a good night to go out alone in {c['in_short']}?",
            f"A weeknight with something on. {DAYS[d]} is the biggest trivia night in {c['in']}, with "
            f"{max(c['detail']['Trivia']['days']):,} venues hosting. Tell the host you came solo and most will put you "
            f"with a team that has room. Every upcoming event on MapChat also has an open party you can join in one tap.",
        ))
    out.append((
        f"Which parts of {c['in_short']} does MapChat cover?",
        f"MapChat covers {join(places[:14])}" + (", among others." if len(places) > 14 else "."),
    ))
    return out


HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="apple-itunes-app" content="app-id=6761695226">
  <!-- Generated by scripts/build_cities.py from data/cities.json. Edit those, not this file. -->
  <title>{title}</title>
  <meta name="description" content="{desc}">
  <link rel="canonical" href="{url}">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <meta name="theme-color" content="#0a0a0a">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="MapChat">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{desc}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="https://mapchat.social/assets/og-image.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:locale" content="en_US">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" type="image/png" sizes="192x192" href="/assets/icon-192.png">
  <link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <script type="application/ld+json">
{ld}
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/assets/cities.css">
  <script defer src="/assets/analytics.js"></script>
  <script defer src="/assets/track-store-clicks.js"></script>
  <script defer src="/assets/today.js"></script>
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header class="nav">
    <a class="brand" href="/"><img src="/assets/icon-96.png" width="32" height="32" alt="">MapChat</a>
    <nav aria-label="Main">
      <a href="/cities/">Cities</a>
      <a href="/about">About</a>
      <a class="nav-cta" href="/#get">Get the app</a>
    </nav>
  </header>
  <main id="main">
"""

STORES = f"""<div class="page-cta">
        <a class="btn primary" href="{IOS}" target="_blank" rel="noopener noreferrer">Get it for iPhone</a>
        <a class="btn" href="{ANDROID}" target="_blank" rel="noopener noreferrer">Get it for Android</a>
      </div>"""

FOOT = """  </main>
  <footer>
    <div class="wrap">
      <p>MapChat® is a free app for finding what's happening nearby and meeting the people there. Made for adults 21 and up. Come out and play. MapChat is a registered U.S. trademark.</p>
      <nav aria-label="Footer">
        <a href="/">Home</a><a href="/cities/">Cities</a><a href="/trivia/">Trivia</a><a href="/karaoke/">Karaoke</a><a href="/live-music/">Live music</a><a href="/happy-hour/">Happy hour</a><a href="/bars/">Bars by feature</a><a href="/pool-tables">Pool tables</a><a href="/games">Games</a><a href="/meet-people">Meeting people</a><a href="/going-out-alone">Going out alone</a><a href="/bar-etiquette">Bar etiquette</a><a href="/make-friends">Making friends</a><a href="/safety">Safety</a><a href="/third-places">Third places</a><a href="/about">About</a><a href="/data">Data</a><a href="/press">Press</a><a href="/privacy-policy">Privacy</a><a href="/tos">Terms</a><a href="mailto:hello@mapchat.social">Contact</a>
      </nav>
    </div>
  </footer>
</body>
</html>
"""


def graph(*nodes):
    text = json.dumps({"@context": "https://schema.org", "@graph": list(nodes)}, indent=2, ensure_ascii=False)
    return text.replace("</", "<\\/")


def crumbs(*pairs):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(pairs, 1)]}


def biggest(c):
    """'Tuesday is the biggest night for trivia in Austin, Wednesday for karaoke and Saturday for live music.'
    None when a night is tied between two days, or there are too few listings to call."""
    by = {}
    if c.get("note"):  # listings still being added, so the order isn't settled
        return None
    for k in ("Trivia", "Karaoke", "Live music"):
        n, d = c["nights"].get(k, (0, None))[:2]
        if n < MIN_NIGHTS or isinstance(d, list):
            return None
        days = sorted(c["detail"][k]["days"], reverse=True)
        if days[0] - days[1] <= 2:  # too close to call
            return None
        by.setdefault(d, []).append(k.lower())
    (d0, k0), rest = list(by.items())[0], list(by.items())[1:]
    if not rest:
        return f"{DAYS[d0]} is the biggest night for {join(k0)} in {c['in_short']}."
    tail = [f"{DAYS[d]} for {' and '.join(ks)}" for d, ks in rest]
    return (f"{DAYS[d0]} is the biggest night for {' and '.join(k0)} in {c['in_short']}, "
            + ("and " if len(tail) == 1 else "") + " and ".join(tail) + ".")


def city_page(c, data):
    url = f"{SITE}/cities/{c['slug']}"
    title = f"{c['short']} Trivia, Karaoke and Live Music Nights | MapChat"
    top = biggest(c)
    desc = (f"The biggest nights for trivia, karaoke and live music in {c['in_short']}, from the "
            f"{rough(c['venues'])} bars, restaurants and venues on MapChat. Free app.")
    if top and len(f"{top} From the {rough(c['venues'])} venues on MapChat. Free app.") <= 160:
        desc = f"{top} From the {rough(c['venues'])} venues on MapChat. Free app."
    lede = (f"MapChat is a free app that shows you what's happening near you, who's checked in, and an easy way to "
            f"join in. It's live in {c['in']}, with {rough(c['venues'])} bars, restaurants and venues on the map.")
    if top:
        lede = (f"{top} MapChat is a free app that shows what's on tonight at {rough(c['venues'])} bars, restaurants "
                f"and venues in {c['in']}, and who's checked in.")
    qa = faqs(c, data)
    ld = graph(
        {"@type": "WebPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"},
         "about": [{"@id": f"{SITE}/#app"}, {"@type": "Place", "name": c["name"]}]},
        crumbs(("Home", f"{SITE}/"), ("Cities", f"{SITE}/cities/"), (c["short"], url)),
        {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]},
    )
    nights = [(k, *v) for k, v in c["nights"].items() if v[0] >= MIN_NIGHTS]
    import build_guides as g
    deeper = {g.KINDS[k][0]: f"/{k}/{c['slug']}" for k in g.KINDS if g.has_page(c, k)}
    name = lambda k: f"<a href=\"{deeper[k]}\">{esc(k)}</a>" if k in deeper else esc(k)
    more = [(f"{g.LABELS[k]} in {c['in_short']}", f"/{k}/{c['slug']}") for k in g.LABELS if g.has_page(c, k)]
    more_html = "" if not more else f"""      <h3 class="sub">More on {esc(c['in_short'])}</h3>
      <ul class="links">
{g.links(more)}
      </ul>
"""
    rows = "\n".join(f"          <tr><th scope=\"row\">{name(k)}</th><td>{n:,}</td><td>{day(d)}</td>"
                     f"<td>{c['start'].get(k, 'Varies')}</td></tr>"
                     for k, n, d in nights)
    areas = "\n".join(
        f"        <div><h3>{esc(a)}</h3>" + (f"<p>{esc(', '.join(ps))}</p>" if ps else "") + "</div>"
        for a, ps in c["areas"])
    styles = "\n".join(f"        <li>{esc(k[0].upper() + k[1:])}</li>" for k in c["styles"])
    same = len({tuple(sorted(v)) for v in c["spots"].values()}) == 1  # one line beats the same towns three times
    spots = "\n".join(f"        <div><h3>{esc(k)}</h3><p>{esc(', '.join(v))}</p></div>"
                      for k, v in ([("Most of it is in", next(iter(c["spots"].values()), []))] if same else c["spots"].items())
                      if v)
    cols = [k for k in ("Trivia", "Karaoke", "Live music") if c["nights"].get(k, [0])[0] >= MIN_NIGHTS]
    per = {k: c["detail"][k]["days"] for k in cols}
    if c.get("hh"):
        per["Happy hour"] = c["hh"]["days"]
    week = "" if not per else f"""    <section class="wrap">
      <h2>Things to do in {esc(c['in_short'])}, night by night</h2>
      <p>How many venues have each thing on, night by night. Weeknights are the easy ones to walk into: trivia and karaoke give you something to do, so nobody minds if you come alone. <a href="/going-out-alone">Here is how.</a></p>
      <table class="nights week">
          <thead><tr><th scope="col">Night</th>{''.join(f'<th scope="col">{esc(k)}</th>' for k in per)}</tr></thead>
          <tbody>
""" + "\n".join(
        f"          <tr data-day=\"{i + 1}\"><th scope=\"row\">{DAYS[i + 1][:3]}</th>"
        + "".join(f"<td>{v[i]:,}</td>" for v in per.values()) + "</tr>" for i in range(7)) + f"""
          </tbody>
      </table>
      <p class="source">Venues with at least one listing that night on MapChat from {data['window']}. {"Happy hour counts venues that run one that day." if "Happy hour" in per else ""}</p>
      {g.NAMES}
    </section>
"""
    has = [(f["label"], g.feat_path(f), g.feat(c, f["key"])[0]) for f in g.FEATURES]
    if "pool" in c:
        has.append(("Pool tables", "/pool-tables", c["pool"][0]))
    has = sorted((h for h in has if h[2] >= g.MIN_ROW), key=lambda h: -h[2])
    find = "" if len(has) < 3 else f"""    <section class="wrap">
      <h2>Find a bar in {esc(c['in_short'])} by what it has</h2>
      <p>Every venue on MapChat is tagged with what it has. Here's how many places in {esc(c['in'])} have each.</p>
      <ul class="styles hoods">
""" + "\n".join(f"        <li><a href=\"{u}\">{esc(l)}</a> <b>{rough(n)}</b></li>" for l, u, n in has) + f"""
      </ul>
      <p class="source">Venues tagged for each on MapChat as of {month(data)}.</p>
    </section>
"""
    questions = "\n".join(f"      <h3>{esc(q)}</h3>\n      <p>{esc(a)}</p>" for q, a in qa)
    others = "\n".join(f"        <li><a href=\"/cities/{o['slug']}\">{esc(o['short'])}</a></li>"
                       for o in data["cities"] if o is not c)
    others += """
        <li><a href="/meet-people">How to meet people</a></li>
        <li><a href="/going-out-alone">Going out alone</a></li>
        <li><a href="/bar-etiquette">Bar etiquette</a></li>
        <li><a href="/make-friends">Making friends as an adult</a></li>
        <li><a href="/safety">Safety and privacy</a></li>"""
    note = f"\n      <p class=\"note\">{esc(c['note'])}</p>" if c.get("note") else ""
    return HEAD.format(title=esc(title), desc=esc(desc), url=url, ld=ld) + f"""    <section class="wrap hero">
      <p class="crumbs"><a href="/">MapChat</a> / <a href="/cities/">Cities</a> / {esc(c['short'])}</p>
      <h1>The biggest nights out in {esc(c['in_short'] if c['slug'] in ('san-francisco-bay-area', 'monadnock') else c['name'])}</h1>
      <p class="lede">{esc(lede)}</p>
      <p>{esc(c['intro'])}</p>{note}
      {STORES}
    </section>
    <section class="wrap">
      <h2>What people go out for, and when</h2>
      <table class="nights">
          <thead><tr><th scope="col">What's on</th><th scope="col">Venues</th><th scope="col">Biggest night</th><th scope="col">Usual start</th></tr></thead>
          <tbody>
{rows}
          </tbody>
      </table>
      <p class="source">Venues with at least one listing on MapChat from {data['window']}. Biggest night is the day with the most venues hosting. Usual start covers at least half of the venues that list a time.</p>
      <h3 class="sub">Good places to look</h3>
      <div class="areas">
{spots}
      </div>
{more_html}    </section>
{week}{find}    <section class="wrap">
      <h2>Where to go in {esc(c['in_short'])}</h2>
      <div class="areas">
{areas}
      </div>
      <h3 class="sub">Pick your kind of room</h3>
      <ul class="styles">
{styles}
      </ul>
    </section>
    <section class="wrap qa">
      <h2>Good questions</h2>
{questions}
    </section>
    <section class="wrap">
      <h2>More cities and guides</h2>
      <ul class="links">
{others}
      </ul>
      <p class="source">Page updated {month(data)}.</p>
    </section>
""" + FOOT


def hub(data):
    url = f"{SITE}/cities/"
    n = len(data["cities"])
    title = f"MapChat Cities: {n} US Areas and Their Biggest Nights"
    desc = (f"MapChat is live in {n} US areas, from New York and LA to Savannah, "
            f"with {catalog(data)} venues cataloged. See each city's biggest trivia, karaoke and music nights.")
    ld = graph(
        {"@type": "CollectionPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"}, "about": {"@id": f"{SITE}/#app"},
         "mainEntity": {"@type": "ItemList", "numberOfItems": n, "itemListElement": [
             {"@type": "ListItem", "position": i, "name": c["name"], "url": f"{SITE}/cities/{c['slug']}"}
             for i, c in enumerate(data["cities"], 1)]}},
        crumbs(("Home", f"{SITE}/"), ("Cities", url)),
    )
    cards = "\n".join(
        f"        <li><a href=\"/cities/{c['slug']}\"><b>{esc(c['name'])}</b><span>{rough(c['venues'])} venues</span></a></li>"
        for c in data["cities"])
    def cell(c, kind):
        n, d = c["nights"].get(kind, (0, None))
        return f"{day(d, short=True)} ({max(c['detail'][kind]['days']):,})" if n >= MIN_NIGHTS else "Too few to call"

    kinds = ("Trivia", "Karaoke", "Live music")
    rows = "\n".join(
        f"          <tr><th scope=\"row\"><a href=\"/cities/{c['slug']}\">{esc(c['short'])}</a></th>"
        + "".join(f"<td>{cell(c, k)}</td>" for k in kinds) + "</tr>"
        for c in data["cities"])
    return HEAD.format(title=esc(title), desc=esc(desc), url=url, ld=ld) + f"""    <section class="wrap hero">
      <p class="crumbs"><a href="/">MapChat</a> / Cities</p>
      <h1>Where MapChat is live</h1>
      <p class="lede">MapChat is live in {n} areas across the US. We've cataloged {catalog(data)} bars, restaurants and venues, and {rough(data['total_venues'])} are on the map as of {month(data)}. Pick yours to see what people go out for and which nights are biggest.</p>
      <ul class="cards">
{cards}
      </ul>
      <p>Don't see your city? <a href="/#get">Tell us where to land next.</a> Until then, <a href="/going-out-alone">how to go to a bar alone</a> and <a href="/meet-people">how to meet people in real life</a> work anywhere.</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>The biggest night for trivia, karaoke and live music</h2>
      <table class="compare">
          <thead><tr><th scope="col">City</th><th scope="col">Trivia</th><th scope="col">Karaoke</th><th scope="col">Live music</th></tr></thead>
          <tbody>
{rows}
          </tbody>
      </table>
      <p class="source">The day with the most venues hosting, and how many host that night, from listings on MapChat from {data['window']}. The Bay Area is still filling in.</p>
    </section>
""" + FOOT


def changed(name):
    """The day a hand-written page last changed, from git. None outside a checkout."""
    import subprocess
    try:
        return subprocess.run(["git", "log", "-1", "--format=%cs", "--", name], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def sitemap(data, more=()):
    day = data["updated"]
    pages = [("/", day), ("/cities/", day)] + [(f"/cities/{c['slug']}", day) for c in data["cities"]]
    pages += [(p, day) for p in more]
    pages += [("/about", day), ("/privacy-policy", changed("privacy-policy.html")), ("/tos", changed("tos.html"))]
    body = "".join(f"  <url>\n    <loc>{SITE}{p}</loc>\n" + (f"    <lastmod>{d}</lastmod>\n" if d else "") + "  </url>\n"
                   for p, d in pages)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n")


def check(data):
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
    bad = []
    for c in data["cities"]:
        if f'href="/cities/{c["slug"]}"' not in home:
            bad.append(f"index.html has no link to {c['slug']}")
        if f'"name": "{c["name"]}"' not in home:
            bad.append(f"index.html structured data does not name {c['name']}")
        if f"/cities/{c['slug']})" not in llms:
            bad.append(f"llms.txt does not list {c['slug']}")
    for folder in ("cities", "trivia", "karaoke", "live-music", "happy-hour", "bars", "content"):
        for f in (ROOT / folder).glob("*.html"):
            if "\u2014" in f.read_text(encoding="utf-8"):
                bad.append(f"{f.relative_to(ROOT)} has an em dash")
    return bad


def main():
    data = json.loads((ROOT / "data/cities.json").read_text(encoding="utf-8"))
    for c in data["cities"]:
        c.setdefault("in", c["name"])  # how the place reads mid-sentence
        c.setdefault("in_short", c["short"])
    out = ROOT / "cities"
    out.mkdir(exist_ok=True)
    for c in data["cities"]:
        (out / f"{c['slug']}.html").write_text(city_page(c, data), encoding="utf-8")
    (out / "index.html").write_text(hub(data), encoding="utf-8")
    import build_guides
    more = build_guides.build(data)
    (ROOT / "sitemap.xml").write_text(sitemap(data, more), encoding="utf-8")
    print(f"Built {len(data['cities'])} city pages, the hub, {len(more)} guide pages and sitemap.xml")
    problems = check(data)
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
