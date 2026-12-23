"""The "by night" guides (/trivia/, /karaoke/, /live-music/, /happy-hour/ and their
city pages) and the written pages in content/. Run through build_cities.py.
"""
import json
import re

from build_cities import (DAYS, FOOT, HEAD, MIN_NIGHTS, ROOT, SITE, STORES, crumbs, day, esc, graph, join, month,
                          rough)

MIN_PAGE = 65  # a city gets its own page for a kind of night only with this many venues

# slug -> (key in cities.json, Title Case, lower case)
KINDS = {
    "trivia": ("Trivia", "Trivia Nights", "trivia"),
    "karaoke": ("Karaoke", "Karaoke Nights", "karaoke"),
    "live-music": ("Live music", "Live Music", "live music"),
}
HH = "happy-hour"
LABELS = {"trivia": "Trivia", "karaoke": "Karaoke", "live-music": "Live music", HH: "Happy hour"}
APP = ("MapChat is a free app for iPhone and Android that shows what's on near you tonight, "
       "who's checked in, and an easy way to join in.")
NAMES = f"""<p>The venue names, the exact times and who's checked in are in the app. It's free.</p>
      {STORES}"""


def has_page(c, kind):
    if kind == HH:
        return "hh" in c and c["happy_hour"] >= MIN_PAGE
    if c.get("note"):  # a city still filling in: its event counts would undersell it
        return False
    return c["nights"].get(KINDS[kind][0], [0])[0] >= MIN_PAGE


def stats(c, kind):
    """(venues, per-day counts, top neighborhoods) for one city and kind of night."""
    if kind == HH:
        return c["happy_hour"], c["hh"]["days"], c["hh"]["hoods"]
    key = KINDS[kind][0]
    return c["nights"][key][0], c["detail"][key]["days"], c["detail"][key]["hoods"]


def ranked(days):
    """Weekdays, busiest first: [(isodow, venues), ...]."""
    return sorted(((i + 1, n) for i, n in enumerate(days)), key=lambda x: (-x[1], x[0]))


def best_days(days):
    return [i + 1 for i, n in enumerate(days) if n == max(days)]


def are(d, one, many):
    return many if len(d) > 1 else one


def place(c):
    """The city as a heading names it."""
    return c["in_short"] if c["slug"] in ("san-francisco-bay-area", "monadnock") else c["name"]


def fit(make, c):
    """A title with the city's full name, or its short one when that runs long."""
    long = make(place(c))
    return long if len(long) <= 65 else make(c["short"])


def page(title, desc, url, ld, body):
    return HEAD.format(title=esc(title), desc=esc(desc), url=url, ld=ld) + body + FOOT


def faq_ld(qa):
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}


def faq_html(qa):
    return "\n".join(f"      <h3>{esc(q)}</h3>\n      <p>{esc(a)}</p>" for q, a in qa)


def links(pairs):
    return "\n".join(f"        <li><a href=\"{u}\">{esc(t)}</a></li>" for t, u in pairs)


def day_table(days, head, first="Night"):
    rows = "\n".join(f"          <tr data-day=\"{i + 1}\"><th scope=\"row\">{DAYS[i + 1]}</th><td>{n:,}</td></tr>" for i, n in enumerate(days))
    return f"""<table class="days">
          <thead><tr><th scope="col">{first}</th><th scope="col">{head}</th></tr></thead>
          <tbody>
{rows}
          </tbody>
      </table>"""


def hood_table(hoods, heads, cells):
    """One row per neighborhood. cells(row) gives the columns after the name."""
    rows = "\n".join(
        f"          <tr><th scope=\"row\">{esc(h[0])}</th>" + "".join(f"<td>{x}</td>" for x in cells(h)) + "</tr>"
        for h in hoods)
    head = "".join(f"<th scope=\"col\">{x}</th>" for x in ("Area",) + heads)
    return f"""<table class="nights">
          <thead><tr>{head}</tr></thead>
          <tbody>
{rows}
          </tbody>
      </table>"""


def city_links(c, data, kind):
    """This city's other pages, then the same kind of night elsewhere."""
    here = [(f"{LABELS[k]} in {c['short']}", f"/{k}/{c['slug']}") for k in LABELS if k != kind and has_page(c, k)]
    here.append((f"All of {c['in_short']}", f"/cities/{c['slug']}"))
    there = [(o["short"], f"/{kind}/{o['slug']}") for o in data["cities"] if o is not c and has_page(o, kind)]
    return here, there


def night_page(c, data, kind):
    key, big, noun = KINDS[kind]
    n, days, hoods = stats(c, kind)
    best = best_days(days)
    order = ranked(days)
    start = c["start"].get(key)
    url = f"{SITE}/{kind}/{c['slug']}"
    head = big[0] + big[1:].lower()
    title = fit(lambda x: f"{big} in {x}: Busiest Nights and Areas | MapChat", c)
    top = f"{day(best)} {are(best, 'is the biggest night', 'are the biggest nights')}"
    desc = (f"MapChat lists {noun} at {n:,} venues in {c['in_short']}. {top}"
            + (f" and the usual start is {start}." if start else ".") + " Counts by night and area.")
    lede = (f"MapChat lists {noun} at {n:,} bars, restaurants and venues in {c['in']}. "
            f"{top}, with {max(days):,} venues" + (f", and the usual start is {start}." if start else "."))
    runner = next((d, m) for d, m in order if d not in best)
    quiet = order[-1]
    qa = [(f"What night is {noun} in {c['in_short']}?",
           f"{top} for {noun} in {c['in']}, with {max(days):,} venues on MapChat. "
           f"{DAYS[runner[0]]} is next with {runner[1]:,}"
           + (f", and {DAYS[quiet[0]]} is the quietest with {quiet[1]:,}." if quiet[1] and order[-2][1] != quiet[1] else "."))]
    if start:
        qa.append((f"What time does {noun} start in {c['in_short']}?",
                   f"{LABELS[kind]} in {c['name']} usually starts "
                   + (f"between {start.replace(' to ', ' and ')}" if " to " in start else f"at {start}") + ". That covers at least half of the venues "
                   f"in {c['in']} that list a start time on MapChat."))
    if len(hoods) >= 3:
        qa.append((f"Where is the most {noun} in {c['in_short']}?",
                   f"{join(h[0] for h in hoods[:3])} have the most venues listing {noun} on MapChat. "
                   + " ".join(f"In {h[0]} it is {h[1]} venues, mostly on {day(h[2])}." for h in hoods[:1] if h[2])))
    qa.append((f"How do I find {noun} near me tonight?",
               f"Open MapChat and look at what's on tonight. It shows {noun} near you with the start time and who's "
               f"checked in. The app is free on iPhone and Android."))
    here, there = city_links(c, data, kind)
    late = ("" if not c.get("note") else f"\n      <p class=\"source\">MapChat added {esc(c['in_short'])} in December 2026 "
            "and event listings are still being added, so these counts run low.</p>")
    rooms = late + ("" if kind != "karaoke" else "\n      <p class=\"source\">This counts venues with karaoke nights on their "
             "calendar. Karaoke bars with private rooms that sing every night may not show up here. Search for "
             "karaoke in the app to see those too.</p>")
    where = "" if len(hoods) < 3 else f"""    <section class="wrap">
      <h2>{LABELS[kind]} in {esc(c['in_short'])} by neighborhood</h2>
      <p>The neighborhoods and towns with the most venues listing {noun}, the night most of them host it, and when it usually starts.</p>
      {hood_table(hoods, ("Venues", "Biggest night", "Usual start"),
                  lambda h: (h[1], day(h[2]) if h[2] else "Varies", h[3] or "Varies"))}
      {NAMES}
    </section>
"""
    ld = graph(
        {"@type": "WebPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"},
         "about": [{"@id": f"{SITE}/#app"}, {"@type": "Place", "name": c["name"]}]},
        crumbs(("Home", f"{SITE}/"), (LABELS[kind], f"{SITE}/{kind}/"), (c["short"], url)),
        faq_ld(qa))
    return page(title, desc, url, ld, f"""    <section class="wrap hero">
      <p class="crumbs"><a href="/">MapChat</a> / <a href="/{kind}/">{LABELS[kind]}</a> / {esc(c['short'])}</p>
      <h1>{head} in {esc(place(c))}</h1>
      <p class="lede">{esc(lede)}</p>
      <p>{APP}</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>{LABELS[kind]} by night of the week</h2>
      {day_table(days, "Venues")}
      <p class="source">Venues with at least one {noun} listing on MapChat from {data['window']}. A venue that hosts on two nights counts on both.</p>{rooms}
    </section>
{where}    <section class="wrap qa">
      <h2>Good questions</h2>
{faq_html(qa)}
    </section>
    <section class="wrap">
      <h2>More in {esc(c['in_short'])}</h2>
      <ul class="links">
{links(here)}
      </ul>
      <h3 class="sub">{LABELS[kind]} in other cities</h3>
      <ul class="links">
{links(there)}
      </ul>
      <p class="source">Page updated {month(data)}.</p>
    </section>
""")


def hours(c):
    h = c["hh"]
    return f"starts at {h['start']} and ends at {h['end']}" if h["start"] and h["end"] else None


def happy_page(c, data):
    n, days, hoods = stats(c, HH)
    h = c["hh"]
    sat, sun = days[5], days[6]
    best = best_days(days)
    url = f"{SITE}/{HH}/{c['slug']}"
    title = fit(lambda x: f"Happy Hour in {x}: Usual Times and Areas | MapChat", c)
    when = f"The usual start is {h['start']} and the usual end is {h['end']}."
    desc = f"MapChat lists happy hours at {n:,} bars and restaurants in {c['in_short']}. {when}"
    lede = f"MapChat lists happy hours at {n:,} bars and restaurants in {c['in']}. {when}"
    qa = [(f"What time is happy hour in {c['in_short']}?",
           f"{when} That covers at least half of the {n:,} venues in {c['in']} with a happy hour on MapChat."),
          (f"Is there happy hour on weekends in {c['in_short']}?",
           f"At some places. Of the {n:,} venues with a happy hour on MapChat, {sat:,} run one on Saturday and "
           f"{sun:,} on Sunday. {day(best)} {are(best, 'has', 'have')} the most, with {max(days):,}.")]
    if len(hoods) >= 3:
        qa.append((f"Where are the most happy hours in {c['in_short']}?",
                   f"{join(h[0] for h in hoods[:3])} have the most venues with a happy hour on MapChat. "
                   f"{hoods[0][0]} has {hoods[0][1]}, and {hoods[0][2]} of them run one on Saturday."))
    qa.append(("How do I find a happy hour near me right now?",
               "Open MapChat. It lists happy hours near you with the days and times they run, so you can see what is "
               "on right now. The app is free on iPhone and Android."))
    here, there = city_links(c, data, HH)
    where = "" if len(hoods) < 3 else f"""    <section class="wrap">
      <h2>Happy hour in {esc(c['in_short'])} by neighborhood</h2>
      <p>The neighborhoods and towns with the most venues running a happy hour, how many also run one on Saturday, and the usual hours.</p>
      {hood_table(hoods, ("Venues", "On Saturday", "Usual hours"),
                  lambda h: (h[1], h[2], f"{h[3]} until {h[4]}" if h[3] and h[4] else "Varies"))}
      {NAMES}
    </section>
"""
    ld = graph(
        {"@type": "WebPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"},
         "about": [{"@id": f"{SITE}/#app"}, {"@type": "Place", "name": c["name"]}]},
        crumbs(("Home", f"{SITE}/"), ("Happy hour", f"{SITE}/{HH}/"), (c["short"], url)),
        faq_ld(qa))
    return page(title, desc, url, ld, f"""    <section class="wrap hero">
      <p class="crumbs"><a href="/">MapChat</a> / <a href="/{HH}/">Happy hour</a> / {esc(c['short'])}</p>
      <h1>Happy hour in {esc(place(c))}</h1>
      <p class="lede">{esc(lede)}</p>
      <p>{APP}</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>Happy hour by day of the week</h2>
      {day_table(days, "Venues", "Day")}
      <p class="source">Venues with an active happy hour on MapChat as of {month(data)}, by the days it runs. Usual hours cover at least half of the venues that list a time.</p>
    </section>
{where}    <section class="wrap qa">
      <h2>Good questions</h2>
{faq_html(qa)}
    </section>
    <section class="wrap">
      <h2>More in {esc(c['in_short'])}</h2>
      <ul class="links">
{links(here)}
      </ul>
      <h3 class="sub">Happy hour in other cities</h3>
      <ul class="links">
{links(there)}
      </ul>
      <p class="source">Page updated {month(data)}.</p>
    </section>
""")


def groups(pairs):
    """[(value, city), ...] -> [(value, [cities])], most cities first."""
    out = {}
    for v, name in pairs:
        out.setdefault(v, []).append(name)
    return sorted(out.items(), key=lambda kv: -len(kv[1]))


def other_guides(kind):
    return links([(LABELS[k] + " by city", f"/{k}/") for k in LABELS if k != kind]
                 + ([("Bars with pool tables", "/pool-tables")] if kind else [])
                 + [("All cities", "/cities/"), ("Going out alone", "/going-out-alone"),
                    ("Safety and privacy", "/safety")])


def city_cell(c, kind):
    href = f"/{kind}/{c['slug']}" if has_page(c, kind) else f"/cities/{c['slug']}"
    return f"<th scope=\"row\"><a href=\"{href}\">{esc(c['short'])}</a></th>"


def night_hub(data, kind):
    key, big, noun = KINDS[kind]
    cities = [c for c in data["cities"] if c["nights"].get(key, [0])[0] >= MIN_NIGHTS]
    total = sum(c["nights"][key][0] for c in cities)
    lead = groups((d, c["in_short"]) for c in cities for d in [c["nights"][key][1]] if not isinstance(d, list))
    starts = groups((c["start"][key], c["in_short"]) for c in cities if key in c["start"])
    url = f"{SITE}/{kind}/"
    head = big[0] + big[1:].lower()
    title = f"{big} by City: Biggest Nights and Start Times | MapChat"
    (d1, c1), (d2, c2) = lead[0], lead[1]
    finding = (f"{DAYS[d1]} is the biggest night for {noun} in {len(c1)} of the {len(cities)} areas MapChat covers, "
               f"and {DAYS[d2]} in {len(c2)}.")
    desc = f"{finding} See each city's biggest night and usual start time."
    lede = f"{finding} Across all of them, MapChat lists {noun} at {total:,} bars, restaurants and venues."
    qa = [(f"What night is {noun} night?" if kind != "live-music" else "What night has the most live music?",
           f"It depends on the city. {DAYS[d1]} is the biggest night for {noun} in {join(c1)}. "
           f"{DAYS[d2]} is the biggest in {join(c2)}."),
          (f"What time does {noun} usually start?",
           f"The usual start is {starts[0][0]} in {join(starts[0][1])}"
           + (f", and {starts[1][0]} in {join(starts[1][1])}." if len(starts) > 1 else ".")),
          (f"How do I find {noun} near me tonight?",
           f"Open MapChat and look at what's on tonight. It shows {noun} near you with the start time and who's "
           f"checked in. The app is free on iPhone and Android.")]
    rows = "\n".join(
        f"          <tr>{city_cell(c, kind)}<td>{c['nights'][key][0]:,}</td><td>{day(c['nights'][key][1])}</td>"
        f"<td>{c['start'].get(key, 'Varies')}</td></tr>" for c in cities)
    ld = graph(
        {"@type": "CollectionPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"}, "about": {"@id": f"{SITE}/#app"}},
        crumbs(("Home", f"{SITE}/"), (LABELS[kind], url)),
        faq_ld(qa))
    return page(title, desc, url, ld, f"""    <section class="wrap hero">
      <p class="crumbs"><a href="/">MapChat</a> / {LABELS[kind]}</p>
      <h1>{head}, city by city</h1>
      <p class="lede">{esc(lede)}</p>
      <p>{APP}</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>The biggest night and usual start in each city</h2>
      <table class="nights">
          <thead><tr><th scope="col">City</th><th scope="col">Venues</th><th scope="col">Biggest night</th><th scope="col">Usual start</th></tr></thead>
          <tbody>
{rows}
          </tbody>
      </table>
      <p class="source">Venues with at least one {noun} listing on MapChat from {data['window']}. Biggest night is the day with the most venues hosting. Usual start covers at least half of the venues that list a time.</p>
    </section>
    <section class="wrap qa">
      <h2>Good questions</h2>
{faq_html(qa)}
    </section>
    <section class="wrap">
      <h2>More to go out for</h2>
      <ul class="links">
{other_guides(kind)}
      </ul>
      <p class="source">Page updated {month(data)}.</p>
    </section>
""")


def happy_hub(data):
    cities = [c for c in data["cities"] if "hh" in c and c["happy_hour"] >= 20 and hours(c)]
    total = sum(c["happy_hour"] for c in cities)
    sat = sum(c["hh"]["days"][5] for c in cities)
    sun = sum(c["hh"]["days"][6] for c in cities)
    when = groups((hours(c), c["in_short"]) for c in cities)
    start = groups((c["hh"]["start"], c["short"]) for c in cities)[0]
    url = f"{SITE}/{HH}/"
    title = "Happy Hour by City: Usual Start and End Times | MapChat"
    finding = f"MapChat lists happy hours at {rough(total)} bars and restaurants in {len(cities)} areas across the US."
    desc = f"{finding} See the usual happy hour times in each city."
    lede = (f"{finding} The usual start is {start[0]} in {len(start[1])} of them, and {sat:,} of those places "
            f"also run one on Saturday.")
    qa = [("What time is happy hour usually?",
           f"On MapChat the usual happy hour {when[0][0]} in {join(when[0][1])}"
           + (f", and {when[1][0]} in {join(when[1][1])}." if len(when) > 1 else ".")),
          ("Do bars have happy hour on weekends?",
           f"Some do. Of the {total:,} venues with a happy hour on MapChat in these areas, {sat:,} run one on "
           f"Saturday and {sun:,} on Sunday."),
          ("Does Boston have happy hour?",
           f"Not the discounted-drinks kind. As of {month(data)}, Massachusetts does not allow happy hour drink "
           "specials. Plenty of bars run food deals instead."),
          ("How do I find a happy hour near me right now?",
           "Open MapChat. It lists happy hours near you with the days and times they run, so you can see what is "
           "on right now. The app is free on iPhone and Android.")]
    rows = "\n".join(
        f"          <tr>{city_cell(c, HH)}<td>{c['happy_hour']:,}</td><td>{c['hh']['start']}</td>"
        f"<td>{c['hh']['end']}</td></tr>" for c in cities)
    ld = graph(
        {"@type": "CollectionPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"}, "about": {"@id": f"{SITE}/#app"}},
        crumbs(("Home", f"{SITE}/"), ("Happy hour", url)),
        faq_ld(qa))
    return page(title, desc, url, ld, f"""    <section class="wrap hero">
      <p class="crumbs"><a href="/">MapChat</a> / Happy hour</p>
      <h1>Happy hour, city by city</h1>
      <p class="lede">{esc(lede)}</p>
      <p>{APP}</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>Usual happy hour times in each city</h2>
      <table class="nights">
          <thead><tr><th scope="col">City</th><th scope="col">Venues</th><th scope="col">Usual start</th><th scope="col">Usual end</th></tr></thead>
          <tbody>
{rows}
          </tbody>
      </table>
      <p class="source">Venues with an active happy hour on MapChat as of {month(data)}. Usual hours cover at least half of the venues that list a time. Boston is left out because Massachusetts does not allow happy hour drink specials.</p>
    </section>
    <section class="wrap qa">
      <h2>Good questions</h2>
{faq_html(qa)}
    </section>
    <section class="wrap">
      <h2>More to go out for</h2>
      <ul class="links">
{other_guides(HH)}
      </ul>
      <p class="source">Page updated {month(data)}.</p>
    </section>
""")


def pool_hub(data):
    cities = [c for c in data["cities"] if "pool" in c]
    total = sum(c["pool"][0] for c in cities)
    url = f"{SITE}/pool-tables"
    title = "Bars With Pool Tables by City and Neighborhood | MapChat"
    lede = (f"MapChat lists {rough(total)} bars and venues with a pool table in {len(cities)} areas across the US. "
            f"In the app you can filter the map for pool tables and see the ones near you.")
    desc = (f"MapChat lists {rough(total)} bars and venues with a pool table in {len(cities)} US areas. "
            f"See how many are in each city and which neighborhoods have the most.")
    top = sorted(cities, key=lambda c: -c["pool"][0])[:4]
    qa = [("How do I find a bar with a pool table near me?",
           "Open MapChat and filter the map for pool tables. It shows the bars near you that have one, what's on "
           "there tonight and who's checked in. The app is free on iPhone and Android.")]
    qa += [(f"Where can I play pool in {c['in_short']}?",
            f"MapChat lists {rough(c['pool'][0])} places with a pool table in {c['in']}."
            + (f" Good places to start are {join(c['pool'][1])}." if len(c["pool"][1]) > 1 else ""))
           for c in top]
    rows = "\n".join(
        f"          <tr><th scope=\"row\"><a href=\"/cities/{c['slug']}\">{esc(c['short'])}</a></th>"
        f"<td>{rough(c['pool'][0])}</td><td>{esc(', '.join(c['pool'][1]))}</td></tr>" for c in cities)
    ld = graph(
        {"@type": "CollectionPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"}, "about": {"@id": f"{SITE}/#app"}},
        crumbs(("Home", f"{SITE}/"), ("Pool tables", url)),
        faq_ld(qa))
    return page(title, desc, url, ld, f"""    <section class="wrap hero">
      <p class="crumbs"><a href="/">MapChat</a> / Pool tables</p>
      <h1>Bars with pool tables, city by city</h1>
      <p class="lede">{esc(lede)}</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>How many, and where to look</h2>
      <table class="nights">
          <thead><tr><th scope="col">City</th><th scope="col">Places</th><th scope="col">Most are in</th></tr></thead>
          <tbody>
{rows}
          </tbody>
      </table>
      <p class="source">Venues tagged with a pool table on MapChat as of {month(data)}. Tables come and go, so call ahead if your night depends on it.</p>
      {NAMES}
    </section>
    <section class="wrap qa">
      <h2>Good questions</h2>
{faq_html(qa)}
    </section>
    <section class="wrap">
      <h2>More to go out for</h2>
      <ul class="links">
{other_guides("")}
        <li><a href="/games">Games to play at the bar</a></li>
      </ul>
      <p class="source">Page updated {month(data)}.</p>
    </section>
""")


def written(path, data):
    """A page from content/: a JSON header in an HTML comment, then the body. [[name]] fills in a number."""
    text = path.read_text(encoding="utf-8")
    meta, body = re.match(r"<!--\s*(\{.*?\})\s*-->\n(.*)", text, re.S).groups()
    key = {k: sum(c["nights"].get(k, [0])[0] for c in data["cities"]) for k in ("Trivia", "Karaoke", "Live music")}
    fill = {"total": rough(data["total_venues"]), "areas": str(len(data["cities"])), "month": month(data),
            "happy": rough(sum(c["happy_hour"] for c in data["cities"])), "trivia": rough(key["Trivia"]),
            "karaoke": rough(key["Karaoke"]), "music": rough(key["Live music"]), "stores": STORES}
    for name, k in (("trivia", "Trivia"), ("karaoke", "Karaoke"), ("music", "Live music")):  # busiest night overall
        days = [sum(c["detail"][k]["days"][i] for c in data["cities"]) for i in range(7)]
        fill[name + "_day"] = DAYS[days.index(max(days)) + 1]
        fill[name + "_day_n"] = rough(max(days))
    fill_in = lambda s: re.sub(r"\[\[(\w+)\]\]", lambda m: fill[m[1]], s)
    meta = json.loads(fill_in(meta))
    qa = [tuple(x) for x in meta.get("faq", [])]
    fill["faq"] = faq_html(qa)
    url = SITE + meta["path"]
    node = {"@type": meta.get("type", "WebPage"), "@id": url, "url": url, "name": meta["title"],
            "description": meta["desc"], "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"},
            "about": {"@id": f"{SITE}/#app"}}
    ORG = {"@type": "Organization", "@id": f"{SITE}/#org", "name": "MapChat", "url": f"{SITE}/"}
    if node["@type"] == "Article":
        node.update(headline=meta["title"].split(" | ")[0], datePublished=meta.get("published", data["updated"]),
                    author=dict(ORG), publisher=dict(ORG),
                    image=f"{SITE}/assets/og-image.png")
    nodes = [node,
             crumbs(("Home", f"{SITE}/"), (meta["crumb"], url))]
    if qa:
        nodes.append(faq_ld(qa))
    return meta["path"], page(meta["title"], meta["desc"], url, graph(*nodes), fill_in(body))


def build(data):
    """Write every guide and written page. Returns their paths for the sitemap."""
    paths = []

    def put(path, text):
        out = ROOT / (path.strip("/") + ("/index.html" if path.endswith("/") else ".html"))
        out.parent.mkdir(exist_ok=True)
        out.write_text(text, encoding="utf-8")
        paths.append(path)

    for kind in LABELS:  # a city that fell under MIN_PAGE should lose its page
        for old in (ROOT / kind).glob("*.html"):
            old.unlink()
    for kind in KINDS:
        put(f"/{kind}/", night_hub(data, kind))
        for c in data["cities"]:
            if has_page(c, kind):
                put(f"/{kind}/{c['slug']}", night_page(c, data, kind))
    put(f"/{HH}/", happy_hub(data))
    for c in data["cities"]:
        if has_page(c, HH):
            put(f"/{HH}/{c['slug']}", happy_page(c, data))
    put("/pool-tables", pool_hub(data))
    for src in sorted((ROOT / "content").glob("*.html")):
        put(*written(src, data))
    return paths
