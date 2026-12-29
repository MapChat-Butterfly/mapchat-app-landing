"""The "by night" guides (/trivia/, /karaoke/, /live-music/, /happy-hour/ and their
city pages) and the written pages in content/. Run through build_cities.py.
"""
import json
import re

from build_cities import (DAYS, FOOT, HEAD, MIN_NIGHTS, ROOT, SITE, STORES, catalog, crumbs, day, esc, graph, join, month,
                          rough)

MIN_PAGE = 65  # a city gets its own page for a kind of night only with this many venues

# slug -> (key in cities.json, Title Case, lower case)
KINDS = {
    "trivia": ("Trivia", "Trivia Nights", "trivia"),
    "karaoke": ("Karaoke", "Karaoke Nights", "karaoke"),
    "live-music": ("Live music", "Live Music", "live music"),
}
HH = "happy-hour"
MA_CHECKED = "December 2026"  # when the Massachusetts happy hour ban was last checked; update by hand, not on every build
LABELS = {"trivia": "Trivia", "karaoke": "Karaoke", "live-music": "Live music", HH: "Happy hour"}
APP = ("MapChat is a free app for iPhone and Android, made for adults 21 and up. It shows what's on near you "
       "tonight and who's checked in. Every upcoming event has an open party that anyone going can join in one tap.")
NEW = ('<p class="source">MapChat is new, so some nights nobody else is checked in yet. '
       'The listings work either way.</p>')
# One line for the reader who is going on their own, with the way into the full guide.
SOLO = {k: f'<p>Going on your own? {t} <a href="/going-out-alone">How to go to a bar alone</a> has the rest.</p>' for k, t in {
    "trivia": "Tell the host when you arrive. Most hosts will put you with a team that has room.",
    "karaoke": "You can sing or just cheer. Plenty of people come to watch.",
    "live-music": "Everyone faces the band, so nobody can tell who came with who.",
    "happy-hour": "It's early, short and easy to leave. Sit at the bar and give it 45 minutes.",
}.items()}
SOLO_QA = {
    "trivia": "Yes. Tell the host you came solo. Most hosts will put you with a team that has room.",
    "karaoke": "Yes. You can sing or just cheer, and plenty of people come to watch.",
    "live-music": "Yes. Everyone faces the band, so nobody can tell who came with who.",
}
BROWSE = "It's free, and you can look around without checking in. Nobody sees you at a venue until you do."
NAMES = f"""<p>The venue names, the exact times and who's checked in are in the app. {BROWSE}</p>
      {NEW}
      {STORES}"""
# for pages that name a few venues themselves, and have no times to promise
ALL_NAMES = f"""<p>The full list near you is in the app, with what's on at each place tonight and who's checked in. {BROWSE}</p>
      {NEW}
      {STORES}"""
# Questions people ask about the night itself. Hubs only, so 13 city pages don't repeat them.
HUB_QA = {
    "trivia": [
        ("Can you go to trivia night alone?",
         "Yes. Tell the host you came solo. Most hosts will put you with a team that has room, and many let you "
         "play as a team of one."),
        ("Is bar trivia free?",
         "Most pub trivia is free to play. You pay for what you eat and drink."),
        ("How long does trivia night last?",
         "About two hours. Most trivia starts around 7 PM, so you can be home by 9:30.")],
    "karaoke": [
        ("Do you have to sing at karaoke night?",
         "No. You can sing or just cheer. Plenty of people come to watch."),
        ("Can you go to karaoke alone?",
         "Yes. Put in one song if you feel like it, then clap for everyone else. The room does the talking.")],
    "live-music": [
        ("Is it weird to go to live music alone?",
         "No. Everyone faces the band, so nobody can tell who came with who. Talk between sets, when people are "
         "looking for something to say anyway.")],
}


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
    for name in (place(c), c["short"]):
        title = make(name)
        if len(title) <= 62:
            return title
    return title.replace(" | MapChat", "")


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
    here = [(f"{LABELS[k]} in {c['in_short']}", f"/{k}/{c['slug']}") for k in LABELS if k != kind and has_page(c, k)]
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
    by_area = len(hoods) >= 3
    title = fit(lambda x: f"{big} in {x}: Busiest Nights{' and Areas' if by_area else ''} | MapChat", c)
    top = f"{day(best)} {are(best, 'is the biggest night', 'are the biggest nights')}"
    desc = (f"MapChat lists {noun} at {n:,} venues in {c['in_short']}. {top}"
            + (f" and the usual start is {start}." if start else ".")
            + (" Counts by night and area." if by_area else " Counts for each night of the week."))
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
    qa.append((f"Can I go to {noun} alone in {c['in_short']}?",
               f"{SOLO_QA[kind]} {top} for {noun} in {c['in']}, with {max(days):,} venues to pick from."))
    qa.append((f"How do I find {noun} near me tonight?",
               f"Open MapChat and look at what's on tonight. It shows {noun} near you with the start time and who's "
               f"checked in. The app is free on iPhone and Android."))
    here, there = city_links(c, data, kind)
    late = ("" if not c.get("note") else f"\n      <p class=\"source\">MapChat added {esc(c['in_short'])} in December 2026 "
            "and event listings are still being added, so these counts run low.</p>")
    box = feat(c, "karaoke-rooms")
    rooms = late + ("" if kind != "karaoke" else "\n      <p class=\"source\">This counts venues with karaoke nights on their "
             "calendar. Karaoke bars with private rooms that sing every night may not show up here. "
             + (f"MapChat also lists {rough(box[0])} karaoke spots with private rooms in {esc(c['in'])}"
                + (f", with the most in {esc(box[1][0])}" if box[1] else "") + ". " if box[0] >= MIN_ROW else "")
             + "Search for karaoke in the app to see those too.</p>")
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
      {SOLO[kind]}
      <p>{APP}</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>{LABELS[kind]} by night of the week</h2>
      {day_table(days, "Venues")}
      <p class="source">Venues with at least one {noun} listing on MapChat from {data['window']}. A venue that hosts on two nights counts on both.</p>{rooms}{"" if by_area else chr(10) + "      " + NAMES}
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
    by_area = len(hoods) >= 3
    title = fit(lambda x: f"Happy Hour in {x}: Usual Times{' and Areas' if by_area else ''} | MapChat", c)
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
      {SOLO[HH]}
      <p>{APP}</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>Happy hour by day of the week</h2>
      {day_table(days, "Venues", "Day")}
      <p class="source">Venues with an active happy hour on MapChat as of {month(data)}, by the days it runs. Usual hours cover at least half of the venues that list a time.</p>{"" if by_area else chr(10) + "      " + NAMES}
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
                 + [("Find a bar by what it has", "/bars/"), ("About the data", "/data")]
                 + [("All cities", "/cities/"), ("How to meet people", "/meet-people"), ("Going out alone", "/going-out-alone"), ("Bar etiquette", "/bar-etiquette"),
                    ("Safety and privacy", "/safety")])


def city_cell(c, kind):
    href = f"/{kind}/{c['slug']}" if has_page(c, kind) else f"/cities/{c['slug']}"
    return f"<th scope=\"row\"><a href=\"{href}\">{esc(c['short'])}</a></th>"


def private_rooms(data):
    """Karaoke bars with private rooms sing every night, so the calendar counts miss them."""
    cities = sorted((c for c in data["cities"] if feat(c, "karaoke-rooms")[0] >= MIN_ROW),
                    key=lambda c: -feat(c, "karaoke-rooms")[0])
    if not cities:
        return ""
    rows = "\n".join(
        f"          <tr><th scope=\"row\">{esc(c['short'])}</th><td>{rough(feat(c, 'karaoke-rooms')[0])}</td>"
        f"<td>{esc(', '.join(feat(c, 'karaoke-rooms')[1]) or 'Spread out')}</td></tr>" for c in cities)
    return f"""    <section class="wrap">
      <h2>Karaoke with private rooms</h2>
      <p>Want a room for just your group? These are karaoke spots with private rooms. Most are open every night, so they aren't in the counts above.</p>
      <table class="nights">
          <thead><tr><th scope="col">City</th><th scope="col">Places</th><th scope="col">Most are in</th></tr></thead>
          <tbody>
{rows}
          </tbody>
      </table>
      <p class="source">Venues tagged as karaoke rooms on MapChat as of {month(data)}. Rooms book up on weekends, so reserve ahead.</p>
    </section>
"""


def night_hub(data, kind):
    key, big, noun = KINDS[kind]
    cities = [c for c in data["cities"] if c["nights"].get(key, [0])[0] >= MIN_NIGHTS]
    total = sum(c["nights"][key][0] for c in cities)
    lead = groups((d, c["in_short"]) for c in cities for d in [c["nights"][key][1]] if not isinstance(d, list))
    starts = groups((c["start"][key], c["in_short"]) for c in cities if key in c["start"])
    url = f"{SITE}/{kind}/"
    head = big[0] + big[1:].lower()
    title = (f"{big} by City: Biggest Nights and Start Times | MapChat" if kind == "live-music"
             else f"What Night Is {LABELS[kind]} Night? Biggest Nights by City | MapChat")
    (d1, c1), (d2, c2) = lead[0], lead[1]
    tied = sorted(d for d, cs in lead[1:] if len(cs) == len(c2))  # two runner-up days with the same count
    second = f"{DAYS[d2]} in {len(c2)}" if len(tied) == 1 else f"{join(DAYS[d] for d in tied)} in {len(c2)} each"
    finding = (f"{DAYS[d1]} is the biggest night for {noun} in {len(c1)} of the {len(cities)} areas MapChat covers, "
               f"and {second}.")
    desc = f"{finding} See each city's biggest night and usual start time."
    if len(desc) > 160:
        desc = f"{finding} See each city's biggest night."
    lede = f"{finding} Across all of them, MapChat lists {noun} at {total:,} bars, restaurants and venues."
    qa = [(f"What night is {noun} night?" if kind != "live-music" else "What night has the most live music?",
           f"It depends on the city. {DAYS[d1]} is the biggest night for {noun} in {join(c1)}. "
           f"{DAYS[d2]} is the biggest in {join(c2)}."),
          (f"What time does {noun} usually start?",
           f"The usual start is {starts[0][0]} in {join(starts[0][1])}"
           + (f", and {starts[1][0]} in {join(starts[1][1])}." if len(starts) > 1 else ".")),
          (f"How do I find {noun} near me tonight?",
           f"Open MapChat and look at what's on tonight. It shows {noun} near you with the start time and who's "
           f"checked in. The app is free on iPhone and Android.")] + HUB_QA.get(kind, [])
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
      {NEW}
    </section>
{private_rooms(data) if kind == "karaoke" else ""}    <section class="wrap qa">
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
    title = "What Time Is Happy Hour? Usual Times, City by City | MapChat"
    usual = f"between {start[0].replace(' to ', ' and ')}" if " to " in start[0] else f"at {start[0]}"
    desc = (f"Happy hour usually starts {usual}. See the usual start and end times in {len(cities)} US areas, "
            f"from {rough(total)} bars and restaurants on MapChat.")
    lede = (f"Happy hour usually starts {usual}. That's the usual start in {len(start[1])} of the {len(cities)} areas "
            f"where MapChat lists happy hours, at {rough(total)} bars and restaurants in all, and {sat:,} of them "
            f"also run one on Saturday.")
    qa = [("What time is happy hour usually?",
           f"On MapChat the usual happy hour {when[0][0]} in {join(when[0][1])}"
           + (f", and {when[1][0]} in {join(when[1][1])}." if len(when) > 1 else ".")),
          ("Do bars have happy hour on weekends?",
           f"Some do. Of the {total:,} venues with a happy hour on MapChat in these areas, {sat:,} run one on "
           f"Saturday and {sun:,} on Sunday."),
          ("Does Boston have happy hour?",
           f"Not the discounted-drinks kind. As of {MA_CHECKED}, Massachusetts does not allow happy hour drink "
           "specials. Plenty of bars run food deals instead."),
          ("How do I find a happy hour near me right now?",
           "Open MapChat. It lists happy hours near you with the days and times they run, so you can see what is "
           "on right now. The app is free on iPhone and Android."),
          ("Do you tip on the happy hour price?",
           "Tip on what the drinks would cost at full price. The deal is on the drinks, not on the service."),
          ("Is happy hour a good time to go to a bar alone?",
           "Yes. It's early, short and low stakes, which makes it a good first try. Sit at the bar.")]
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
      {NEW}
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
            + (f" Good places to start are {join(c['pool'][1])}." if len(c["pool"][1]) > 1 else "")
            + picked_names("pool", c))
           for c in top]
    qa += [("How much does it cost to play pool at a bar?", KNOW["pool"][0][1]),
           ("How do you get a game on a bar pool table?", KNOW["pool"][1][1])]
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
      {ALL_NAMES}
    </section>
{picks_section("pool", cities, "Pool tables")}{know_section("pool", "Pool tables")}    <section class="wrap qa">
      <h2>Good questions</h2>
{faq_html(qa)}
    </section>
    <section class="wrap">
      <h2>More to go out for</h2>
      <ul class="links">
{links([(f["label"], feat_path(f)) for f in FEATURES if f["group"] == "Games"])}
{other_guides("")}
        <li><a href="/games">Games to play at the bar</a></li>
      </ul>
      <p class="source">Page updated {month(data)}.</p>
    </section>
""")


MIN_ROW = 20  # a city gets a row for a feature at this many venues

# One page each under /bars/. key is the name in a city's "features"; places reads after "MapChat lists 300+".
FEATURES = [
    dict(key="darts", near="Where can I play darts near me?", group="Games", label="Darts", places="bars and venues with darts", search="darts",
         ask="Where can I play darts in {x}?", h1="Bars with darts, city by city",
         title="Bars With Darts by City and Neighborhood",
         tip="Most bars with a board keep a set of darts behind the bar, so ask. Dart leagues tend to play on weeknights, when the boards can be taken."),
    dict(key="arcade", near="Where is an arcade bar near me?", group="Games", label="Arcade games", places="arcade bars and venues with arcade games", search="arcade games",
         ask="Where are the arcade bars in {x}?", h1="Arcade bars, city by city",
         title="Arcade Bars by City and Neighborhood",
         tip="This covers full arcade bars and regular bars with a few cabinets in the corner. Bring quarters or a card, since some machines still take coins."),
    dict(key="board-games", near="Where can I play board games near me?", group="Games", label="Board games", places="bars and cafes with board games", search="board games",
         ask="Where can I play board games in {x}?", h1="Board game bars and cafes, city by city",
         title="Board Game Bars and Cafes by City",
         tip="Some of these are board game cafes with a full library and a table fee. Others are bars with a shelf of games you can borrow for free."),
    dict(key="pinball", near="Where can I play pinball near me?", group="Games", label="Pinball", places="bars and venues with pinball", search="pinball",
         ask="Where can I play pinball in {x}?", h1="Bars with pinball, city by city",
         title="Bars With Pinball by City and Neighborhood",
         tip="Machines move around and break down, so a bar's lineup changes. If you're after one table in particular, call ahead."),
    dict(key="shuffleboard", near="Where can I play shuffleboard near me?", group="Games", label="Shuffleboard", places="bars with shuffleboard", search="shuffleboard",
         ask="Where can I play shuffleboard in {x}?", h1="Bars with shuffleboard, city by city",
         title="Bars With Shuffleboard by City",
         tip="Table shuffleboard is an easy one to share. Two strangers can learn it in a minute, which makes it a good way to meet the next table."),
    dict(key="cornhole", near="Where can I play cornhole near me?", group="Games", label="Cornhole", places="bars and breweries with cornhole", search="cornhole",
         ask="Where can I play cornhole in {x}?", h1="Bars with cornhole, city by city",
         title="Bars and Breweries With Cornhole by City",
         tip="Cornhole usually lives on the patio or in the yard, so it's a warm weather game at most places."),
    dict(key="dog-friendly", near="How do I find a dog friendly bar near me?", group="Places", label="Dog friendly", places="dog friendly bars, patios and restaurants", search="dog friendly",
         ask="Where are the dog friendly bars in {x}?", h1="Dog friendly bars and patios, city by city",
         title="Dog Friendly Bars and Patios by City",
         tip="Dog friendly usually means the patio. Some places welcome dogs inside too, and MapChat marks which is which. Rules change, so check before you bring a big dog."),
    dict(key="rooftop", near="How do I find a rooftop bar near me?", group="Places", label="Rooftops", places="rooftop bars and restaurants", search="rooftops",
         ask="Where are the rooftop bars in {x}?", h1="Rooftop bars and restaurants, city by city",
         title="Rooftop Bars and Restaurants by City",
         tip="Rooftops depend on the weather. Many close in winter or on rainy days, and the popular ones take reservations."),
    dict(key="patio", near="How do I find a bar with a patio near me?", group="Places", label="Patios", places="bars and restaurants with a patio or outdoor seating", search="patios",
         ask="Where are the bars with patios in {x}?", h1="Bars and restaurants with patios, city by city",
         title="Bars and Restaurants With Patios by City",
         tip="A patio can be a full garden or two tables on the sidewalk. Look at the venue's photos in the app before you plan around it."),
    dict(key="fireplace", near="How do I find a bar with a fireplace near me?", group="Places", label="Fireplaces", places="bars and restaurants with a fireplace", search="fireplaces",
         ask="Which bars and restaurants in {x} have a fireplace?", h1="Bars and restaurants with fireplaces, city by city",
         title="Bars and Restaurants With Fireplaces by City",
         tip="The seats by the fire go first, so get there early on a cold night."),
    dict(key="jukebox", near="How do I find a bar with a jukebox near me?", group="Places", label="Jukeboxes", places="bars with a jukebox", search="jukebox",
         ask="Where are the bars with a jukebox in {x}?", h1="Bars with a jukebox, city by city",
         title="Bars With a Jukebox by City and Neighborhood",
         tip="A jukebox is a good sign you've found a neighborhood bar. It's also an easy way to start a conversation: ask what to play next."),
    dict(key="hookah", near="How do I find a hookah lounge near me?", group="Places", label="Hookah", places="hookah bars and lounges", search="hookah",
         ask="Where are the hookah lounges in {x}?", h1="Hookah bars and lounges, city by city",
         title="Hookah Bars and Lounges by City",
         tip="Hookah lounges often have their own age rules, and some charge a cover or a table minimum. Check before you go."),
    dict(key="soccer", near="Where can I watch soccer near me?", group="Sports", label="Soccer bars", places="soccer bars", search="soccer",
         ask="Where can I watch soccer in {x}?", h1="Soccer bars, city by city",
         title="Soccer Bars by City: Where to Watch a Match",
         tip="European matches kick off early in the US, so many soccer bars open in the morning on weekends. Check the venue's hours before an early game."),
    dict(key="sunday-ticket", near="Which bars near me have NFL Sunday Ticket?", group="Sports", label="NFL Sunday Ticket", places="bars with NFL Sunday Ticket", search="NFL Sunday Ticket",
         ask="Which bars in {x} have NFL Sunday Ticket?", h1="Bars with NFL Sunday Ticket, city by city",
         title="Bars With NFL Sunday Ticket by City",
         tip="NFL Sunday Ticket lets a bar show out-of-market games, so it's where to go when your team isn't on local TV. Call ahead to make sure your game will be on with sound."),
]
SMALL = [("ping-pong", "Ping pong"), ("skee-ball", "Skee-ball"), ("foosball", "Foosball"), ("bowling", "Bowling"),
         ("golf-simulator", "Golf simulators")]  # counted on the hub, too few for a page of their own


def big(n):
    """Round down to two figures: 813,570 -> 810,000+."""
    step = 10 ** max(len(str(n)) - 2, 0)
    return f"{n // step * step:,}+"


_PICKS = ROOT / "data" / "picks.json"
PICKS = json.loads(_PICKS.read_text(encoding="utf-8")) if _PICKS.exists() else {"picks": {}}


def picked(key, c):
    """Named places for one feature in one city: [[name, neighborhood], ...]. See data/picks.json."""
    return PICKS["picks"].get(key, {}).get(c["slug"], [])


def picked_names(key, c):
    names = [f"{n} ({h})" if h else n for n, h in picked(key, c)]
    if not names:
        return ""
    return (f" A few that have been around a while: {join(names)}." if len(names) > 1
            else f" One that has been around a while: {names[0]}.")


# Features whose DC row in data/cities.json names neighborhoods in D.C., Arlington and Alexandria,
# not the whole DC and Baltimore area, where the top spots by count are far suburbs.
DC_CORE = {"arcade", "board-games", "darts", "hookah", "jukebox", "sunday-ticket", "patio", "shuffleboard", "rooftop"}

KNOW = {
    "pool": [
        ("What it costs", "Most bar tables are coin operated, usually a dollar or two a game. Pool halls rent tables by the hour instead."),
        ("How to get a game", "The usual bar rule is to put your quarters on the rail to claim the next game. The winner keeps the table, so it's an easy way to meet whoever is playing."),
        ("Agree on the rules first", "Bar rules for eight ball vary from place to place. Ask before the break whether shots have to be called."),
    ],
    "darts": [
        ("The two bar games", "501, where you count down to exactly zero, and Cricket, where you close out 15 through 20 and the bullseye."),
        ("Two kinds of board", "Steel tip boards are bristle and you keep score by hand. Soft tip boards are electronic and keep score for you."),
        ("How to get a game", "Put your name on the chalkboard if there is one, or ask whoever is playing if you can take on the winner."),
    ],
    "arcade": [
        ("Check the age rule", "Most arcade bars are 21 and up at night. Some let all ages in during the day."),
        ("How you pay", "Machines run on quarters, tokens or a reloadable card, depending on the bar. Some bars run free play nights."),
        ("An easy way in", "Two player cabinets do the introductions for you. Asking a stranger for a round of a racing or fighting game is normal here."),
    ],
    "board-games": [
        ("Cafe or bar", "Board game cafes usually charge a small table fee for the use of the library. Bars with a shelf of games usually don't."),
        ("You don't need to know the rules", "Many cafes have staff who will pick a game for your group and teach it."),
        ("Going alone", "Look for an open play or meetup night, where the point is to join a table of people you don't know yet."),
    ],
    "pinball": [
        ("What it costs", "Most machines cost between 50 cents and a dollar a game. Plenty still take quarters, so bring some."),
        ("Leagues welcome beginners", "A lot of pinball bars host a weekly league or a monthly tournament. It's a room full of people who want to talk about the game."),
        ("Not sure what to shoot for", "Newer machines show the goals on a screen. On older ones, read the card under the glass near the flippers."),
    ],
    "shuffleboard": [
        ("How it works", "You play one on one or in pairs, taking turns sliding four weights each down the table. Only the side with the weight furthest down scores that round."),
        ("How long a game is", "Most bar games go to 15 or 21 points."),
        ("Mind the table", "It's dusted with fine wax so the weights glide. Don't lean on it or set a drink on it."),
    ],
    "cornhole": [
        ("The setup", "Two boards sit 27 feet apart. A bag on the board is worth one point and a bag in the hole is worth three."),
        ("The scoring", "Points cancel out, so only the difference between the two sides counts each round. First to 21 wins."),
        ("When to find it", "It's mostly a brewery and patio game, so expect it when the weather is good. Many breweries run a weekly cornhole night."),
    ],
    "dog-friendly": [
        ("It usually means the patio", "Health rules in most places keep pets out of rooms where food is made or served. Service animals are the exception."),
        ("Before you go", "Bring a leash and water, and check the bar's own rules. Some set hours for dogs."),
        ("An easy opener", "A dog starts conversations for you. People will come over."),
    ],
    "rooftop": [
        ("They're seasonal", "In colder cities many rooftops close for winter, or enclose and heat the space."),
        ("Check the door policy", "Popular ones take reservations, charge a cover on weekend nights or have a dress code."),
        ("The easy time to go", "Right at opening, or around sunset on a weeknight."),
    ],
    "patio": [
        ("Patio covers a lot", "Sidewalk tables, back gardens, beer gardens and decks all count."),
        ("Seating", "Most patios are first come, first served, even where the dining room takes reservations."),
        ("Hours", "Many stay open in cooler months with heaters or fire pits. Outdoor seating often closes earlier than the bar because of noise rules."),
    ],
    "fireplace": [
        ("Gas or wood", "Most are gas now. The bars that still burn wood tend to say so."),
        ("The seats go first", "Get there early on a cold night, or go on a weeknight."),
        ("It's seasonal", "The season runs roughly from late fall to early spring. Many places don't light the fire in summer."),
    ],
    "jukebox": [
        ("Most are digital now", "You pay by card or through an app such as TouchTunes, and can pick from a huge catalog."),
        ("The old ones are special", "A few bars keep a CD or 45 jukebox with a hand picked selection. Regulars are proud of those."),
        ("Jukebox manners", "You can usually pay extra to jump the queue. Read the room before you play ten songs in a row."),
    ],
    "hookah": [
        ("How it works", "You order by flavor and the table usually shares one hookah. A session lasts about an hour."),
        ("Age", "The federal minimum age to buy tobacco is 21, so most lounges are 21 and up."),
        ("Good to know", "Some lounges serve no alcohol and stay open late. Hookah smoke carries health risks like other tobacco smoke."),
    ],
    "soccer": [
        ("The hours are different", "European matches air in the morning and early afternoon in the US, so soccer bars often open early on weekends."),
        ("Supporters clubs", "Many soccer bars are home to the local supporters club for one team. Everyone is welcome, and it gets loud."),
        ("Big matches", "For derbies, cup finals and the World Cup, get there early. Some bars charge a cover or sell tickets."),
    ],
    "sunday-ticket": [
        ("What it is", "NFL Sunday Ticket carries the Sunday afternoon games that aren't on local TV. It's how one bar can show every game at once."),
        ("Find your team's bar", "Many bars are the local home for one out of town team's fans. Ask which game has the sound on."),
        ("West Coast mornings", "The early games kick off at 1 PM Eastern, which is 10 AM Pacific, so bars out west open for breakfast."),
    ],
}


def know_section(key, label):
    items = KNOW.get(key)
    if not items:
        return ""
    lines = "\n".join(f"        <li><b>{esc(h)}.</b> {esc(t)}</li>" for h, t in items)
    return f"""    <section class="wrap">
      <h2>{esc(label)}: good to know</h2>
      <ul class="steps">
{lines}
      </ul>
    </section>
"""


def picks_section(key, cities, label):
    """A short named list under the table. Only cities with checked picks get a line."""
    lines = "\n".join(
        f"        <li><b>{esc(c['short'])}:</b> "
        + ", ".join(f"{esc(n)} ({esc(h)})" if h else esc(n) for n, h in picked(key, c)) + "</li>"
        for c in cities if picked(key, c))
    if not lines:
        return ""
    when = month({"updated": PICKS["checked"]})
    return f"""    <section class="wrap">
      <h2>{esc(label)}: a few that have been around</h2>
      <p>A few names in some of our cities. Every one has been open five years or more.</p>
      <ul class="steps">
{lines}
      </ul>
      <p class="source">Picked by MapChat and checked against recent listings and local coverage in {when}. Not ranked, and nobody paid to be here. The full list near you is in the app.</p>
    </section>
"""


def feat(c, key):
    return c.get("features", {}).get(key, [0, []])


def feat_total(data, key):
    return sum(feat(c, key)[0] for c in data["cities"])


def feat_path(f):
    return "/bars/" + f["key"]


def feature_page(f, data):
    key = f["key"]
    cities = sorted((c for c in data["cities"] if feat(c, key)[0] >= MIN_ROW), key=lambda c: -feat(c, key)[0])
    total = feat_total(data, key)
    url = SITE + feat_path(f)
    title = f["title"] + " | MapChat"
    lede = (f"MapChat lists {rough(total)} {f['places']} in {len(cities)} areas across the US. "
            f"Search the app for {f['search']} to see the ones near you.")
    desc = (f"MapChat lists {rough(total)} {f['places']} in {len(cities)} US areas. "
            f"See how many are in each city and which neighborhoods to start with.")
    dc_note = (". For the DC area we show neighborhoods in D.C., Arlington and Alexandria"
               if key in DC_CORE and any(c["slug"] == "washington-dc" for c in cities) else "")
    qa = [(f["near"],
           f"Open MapChat and search for {f['search']}. It shows the places near you, what's on there tonight and "
           f"who's checked in. The app is free on iPhone and Android.")]
    qa += [(f["ask"].format(x=c["in_short"]),
            f"MapChat lists {rough(feat(c, key)[0])} {f['places']} in {c['in']}."
            + (f" Good places to start are {join(feat(c, key)[1])}." if len(feat(c, key)[1]) > 1 else "")
            + picked_names(key, c))
           for c in cities[:5]]
    rows = "\n".join(
        f"          <tr><th scope=\"row\"><a href=\"/cities/{c['slug']}\">{esc(c['short'])}</a></th>"
        f"<td>{rough(feat(c, key)[0])}</td><td>{esc(', '.join(feat(c, key)[1]) or 'Spread out')}</td></tr>" for c in cities)
    more = links([(o["label"], feat_path(o)) for o in FEATURES if o is not f and o["group"] == f["group"]]
                 + ([("Pool tables", "/pool-tables"), ("Games to play at the bar", "/games")] if f["group"] == "Games" else [])
                 + [("Everything you can search for", "/bars/")])
    ld = graph(
        {"@type": "CollectionPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"}, "about": {"@id": f"{SITE}/#app"}},
        crumbs(("Home", f"{SITE}/"), ("Bars", f"{SITE}/bars/"), (f["label"], url)),
        faq_ld(qa))
    return page(title, desc, url, ld, f"""    <section class="wrap hero">
      <p class="crumbs"><a href="/">MapChat</a> / <a href="/bars/">Bars</a> / {esc(f['label'])}</p>
      <h1>{esc(f['h1'])}</h1>
      <p class="lede">{esc(lede)}</p>
      <p>{esc(f['tip'])}</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>How many, and where to look</h2>
      <table class="nights">
          <thead><tr><th scope="col">City</th><th scope="col">Places</th><th scope="col">Where to look</th></tr></thead>
          <tbody>
{rows}
          </tbody>
      </table>
      <p class="source">Venues tagged for this on MapChat as of {month(data)}, in cities with {MIN_ROW} or more. The neighborhoods are the ones with the most{dc_note}. Things change, so call ahead if your night depends on it.</p>
      {ALL_NAMES}
    </section>
{picks_section(key, cities, f["label"])}{know_section(key, f["label"])}    <section class="wrap qa">
      <h2>Good questions</h2>
{faq_html(qa)}
    </section>
    <section class="wrap">
      <h2>More to look for</h2>
      <ul class="links">
{more}
      </ul>
      <h3 class="sub">By the night</h3>
      <ul class="links">
{other_guides("")}
      </ul>
      <p class="source">Page updated {month(data)}.</p>
    </section>
""")


def bars_hub(data):
    url = f"{SITE}/bars/"
    title = "Bars With Games, Rooftops, Patios and More, by City | MapChat"
    pool = sum(c["pool"][0] for c in data["cities"] if "pool" in c)
    n = len(FEATURES) + 1 + len(SMALL)
    lede = (f"MapChat has cataloged {catalog(data)} bars, restaurants and venues. Each one on the map is tagged "
            f"with what it has, from a list of {data['stats']['tags']} tags. Here are {n} of the things you can search "
            f"for, with how many places have each.")
    desc = (f"Bars with darts, pool tables, pinball, rooftops, patios, fireplaces, dog friendly spots and soccer bars: "
            f"how many MapChat lists for each, across {len(data['cities'])} US areas.")

    def top(key):
        best = max(data["cities"], key=lambda c: feat(c, key)[0])
        return best["short"]

    def table(group):
        rows = [(f["label"], feat_path(f), feat_total(data, f["key"]), top(f["key"])) for f in FEATURES if f["group"] == group]
        if group == "Games":
            best = max((c for c in data["cities"] if "pool" in c), key=lambda c: c["pool"][0])
            rows.append(("Pool tables", "/pool-tables", pool, best["short"]))
            rows += [(label, None, feat_total(data, key), top(key)) for key, label in SMALL]
        rows.sort(key=lambda r: -r[2])
        body = "\n".join(
            f"          <tr><th scope=\"row\">" + (f"<a href=\"{u}\">{esc(l)}</a>" if u else esc(l))
            + f"</th><td>{rough(t)}</td><td>{esc(b)}</td></tr>" for l, u, t, b in rows)
        return f"""<table class="nights">
          <thead><tr><th scope="col">Look for</th><th scope="col">Places</th><th scope="col">Most in</th></tr></thead>
          <tbody>
{body}
          </tbody>
      </table>"""

    qa = [("Can I search MapChat for a certain kind of bar?",
           "Yes. Every venue on MapChat is tagged with what it has, so you can search for things like darts, pool "
           "tables, pinball, a rooftop, a patio, a fireplace or a dog friendly spot and see the places near you."),
          ("How many bars with darts are on MapChat?",
           f"MapChat lists {rough(feat_total(data, 'darts'))} bars and venues with darts across "
           f"{len(data['cities'])} US areas as of {month(data)}."),
          ("How do I find a dog friendly bar near me?",
           f"Open MapChat and search for dog friendly. MapChat lists {rough(feat_total(data, 'dog-friendly'))} dog "
           f"friendly bars, patios and restaurants, and marks whether dogs are allowed inside or on the patio."),
          ("Where does this information come from?",
           "MapChat catalogs each venue and tags what it has. Things change, so call ahead if your night depends on "
           "one feature.")]
    ld = graph(
        {"@type": "CollectionPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": data["updated"], "isPartOf": {"@id": f"{SITE}/#website"}, "about": {"@id": f"{SITE}/#app"}},
        crumbs(("Home", f"{SITE}/"), ("Bars", url)),
        faq_ld(qa))
    return page(title, desc, url, ld, f"""    <section class="wrap hero">
      <p class="crumbs"><a href="/">MapChat</a> / Bars</p>
      <h1>Find a bar by what it has</h1>
      <p class="lede">{esc(lede)}</p>
      <p>Pick one to see the count for each city and the neighborhoods with the most.</p>
      {STORES}
    </section>
    <section class="wrap">
      <h2>Bar games</h2>
      {table("Games")}
    </section>
    <section class="wrap">
      <h2>The room itself</h2>
      {table("Places")}
    </section>
    <section class="wrap">
      <h2>Watching the game</h2>
      {table("Sports")}
      <p class="source">Venues tagged for each on MapChat as of {month(data)}, across all {len(data['cities'])} areas. Most in is the area with the most places.</p>
      {NAMES}
    </section>
    <section class="wrap qa">
      <h2>Good questions</h2>
{faq_html(qa)}
    </section>
    <section class="wrap">
      <h2>By the night</h2>
      <ul class="links">
{other_guides("")}
      </ul>
      <p class="source">Page updated {month(data)}.</p>
    </section>
""")


def written(path, data):
    """A page from content/: a JSON header in an HTML comment, then the body. [[name]] fills in a number."""
    text = path.read_text(encoding="utf-8")
    meta, body = re.match(r"<!--\s*(\{.*?\})\s*-->\n(.*)", text, re.S).groups()
    key = {k: sum(c["nights"].get(k, [0])[0] for c in data["cities"]) for k in ("Trivia", "Karaoke", "Live music")}
    fill = {"total": rough(data["total_venues"]), "catalog": catalog(data), "areas": str(len(data["cities"])), "month": month(data),
            "window": data["window"],
            "happy": rough(sum(c["happy_hour"] for c in data["cities"])), "trivia": rough(key["Trivia"]),
            "karaoke": rough(key["Karaoke"]), "music": rough(key["Live music"]), "stores": STORES}
    st = data.get("stats", {})
    fill.update({k: big(st[k]) for k in ("details", "events_30d", "event_venues", "specials", "special_venues", "hours_venues", "hours_rows",
                                         "described", "neighborhoods", "bars", "restaurants") if k in st})
    fill.update({k: str(st[k]) for k in ("tags", "tag_categories", "median_tags", "avg_tags", "ten_plus_pct") if k in st})
    groups = st.get("tag_groups", {})  # the tagged details split by the question they answer, for the table on /data
    assert not groups or sum(groups.values()) == st["details"], "tag_groups must add up to stats.details"
    fill.update({"tg_" + k: big(n) for k, n in groups.items()})
    every = sum(st.get(k, 0) for k in ("details", "hours_rows", "specials", "events_30d"))
    assert every >= 1_000_000, "pages say 'more than a million details': tags, opening hours, specials and events must add up to it"
    fill["details_all"] = big(every)
    fill["features"] = str(len(FEATURES) + 1)
    for f in FEATURES:
        fill["n_" + f["key"].replace("-", "_")] = rough(feat_total(data, f["key"]))
    fill["n_pool"] = rough(sum(c["pool"][0] for c in data["cities"] if "pool" in c))
    for name, k in (("trivia", "Trivia"), ("karaoke", "Karaoke"), ("music", "Live music")):  # busiest night overall
        days = [sum(c["detail"][k]["days"][i] for c in data["cities"]) for i in range(7)]
        fill[name + "_day"] = DAYS[days.index(max(days)) + 1]
        fill[name + "_day_n"] = rough(max(days))
        fill[name + "_weeknight"] = DAYS[days.index(max(days[:4])) + 1]  # Monday to Thursday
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
    if node["@type"] == "Dataset":
        node.update(creator=dict(ORG), isAccessibleForFree=True,
                    license=f"{url}#cite",  # the page's own terms for quoting: credit MapChat and link
                    spatialCoverage="United States", temporalCoverage=data["updated"],
                    keywords=meta.get("keywords", []), variableMeasured=meta.get("measured", []))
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
    for old in (ROOT / "bars").glob("*.html"):
        old.unlink()
    put("/bars/", bars_hub(data))
    for f in FEATURES:
        put(feat_path(f), feature_page(f, data))
    for src in sorted((ROOT / "content").glob("*.html")):
        put(*written(src, data))
    return paths
