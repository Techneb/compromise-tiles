#!/usr/bin/env python3
"""London boroughs' granted pavement licences (and Oxford's and Cambridge's, below) → permits/<borough>.geojson,
hand-refreshed snapshots.

A few boroughs publish their granted pavement licences with addresses only (no coordinates, no stated licence).
Like Edinburgh's, each list is read and geocoded ONCE, here (geocode_edinburgh.py's place(): OpenStreetMap
Nominatim at the house, else the postcode's centre from postcodes.io), into a static GeoJSON that the tile build
reads whole through the `geojson` shape. Where they come from:
- Waltham Forest, Redbridge: a web page (premises names kept, as the page shows them);
- Tower Hamlets: the council's "sf/control" public register (make_tiles.sf_register), both its "Pavement" and its
  "Public footway" (tables and chairs) licences; Westminster and the City of London: each one's Idox licensing
  register, current pavement licences; Merton and Richmond upon Thames: the Regulatory Services Hub's licence register, read in
  Chrome (an AWS WAF challenge stops a script) into a text file "licence|address|expiry YYYYMMDD" per line;
  Harrow: the council's NEC register, current pavement licences, read in Chrome (it turns a script away) into
  "licence|address" lines, no dates shown; Hammersmith and Fulham: the same kind of register, which answers a
  script. These seven keep points only: no name, no address.
- Barnet: the council's Idox register, read in Chrome as Harrow's (2026-12-31); points only.
- Islington and Lambeth publish applications under consultation, never the outcome; the owner counts an application
  as a terrace (2026-12-08). Islington: the consultations ended within six months, addresses geocoded, points only.
  Lambeth: the live consultations' own points, added to the snapshot at each read and kept two years.
- Oxford and Cambridge (outside London, 2026-12-16): Oxford's Idox register read in Chrome as Harrow's, Cambridge's
  licence register as Merton's; points only.
- Hackney: the council's public sheet of pavement-licence applications, its approved rows of the last two years
  (business names kept, as the sheet shows them).

    python3 permits/geocode_london.py BOROUGH [--html file] [--text file] [--cache file]

Refresh by hand when the list changes; `_source.downloaded` records the day.
"""

import argparse
import csv
import datetime
import html
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geocode_edinburgh as geo  # noqa: E402


def waltham_forest(page):
    """The "Approved pavement licences" section: an <h3> per premises, its address on the next line."""
    start = page.find("Approved pavement licences")
    if start < 0: raise SystemExit("Waltham Forest: no 'Approved pavement licences' section")
    section = page[start:]
    end = re.search(r"<h2", section[30:])
    section = section[:30 + end.start()] if end else section
    out = []
    for name, body in re.findall(r"<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|$)", section, re.S):
        text = html.unescape(re.sub(r"<[^>]+>", "\n", body))
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        name = html.unescape(re.sub(r"<[^>]+>", "", name)).strip()
        if name and lines: out.append((name, lines[0]))
    return out


def day(text):
    """"10 Dec 2026", "30 Sept 2027", "02 January 2027": the page mixes them; None for anything else."""
    m = re.match(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s+(\d{4})$", text.strip())
    if not m: return None
    try: return datetime.datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %b %Y").date()
    except ValueError: return None


def redbridge(page, today=None):
    """The "Applications approved (by Ward)" tables: unexpired rows' "Name and location" ("Nova Cafe, 5 Rex Parade,
    …"), the name before its first comma; the applicant column is never read."""
    today = today or datetime.date.today()
    start, end = page.find("Applications approved"), page.find("Applications denied")
    if start < 0: raise SystemExit("Redbridge: no 'Applications approved' section")
    out = []
    for tr in re.findall(r"<tr.*?</tr>", page[start:end if end > start else None], re.S):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) < 3 or "," not in cells[2]: continue
        expiry = day(cells[1])
        if expiry is None or expiry < today: continue
        name, line = cells[2].split(",", 1)
        out.append((name.strip(), line.strip()))
    return out


def sf_licences(host, types, today=None):
    """An "sf/control" register's approved licences of these types ordered within the last year (the rows carry
    no end date; a pavement licence runs a year or two): (name, address) with the name left empty."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from make_tiles import sf_register
    today = today or datetime.date.today()
    out = []
    for t in types:
        for r in sf_register(host, t):
            try: ordered = datetime.datetime.strptime(r.get("orderDate") or "", "%d/%m/%Y").date()
            except ValueError: continue
            if r.get("status") == "APP_APPROVED" and (today - ordered).days <= 365 and r.get("address"):
                out.append(("", r["address"]))
    return out


def hub(text, today=None):
    """The Regulatory Services Hub's licences, saved as "licence|address|expiry YYYYMMDD" lines ("#" a comment):
    those unexpired today, with their town as the geocoder's city ("33 Church Street, TWICKENHAM, TW1 3NR")."""
    today = today or datetime.date.today()
    out = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"): continue
        _, address_line, expiry = line.split("|")
        if datetime.datetime.strptime(expiry.strip(), "%Y%m%d").date() < today: continue
        parts = [p.strip() for p in geo.POSTCODE.sub("", address_line).split(",") if p.strip()]
        out.append(("", address_line.strip(), parts[-1].title() if len(parts) > 1 else "London"))
    return out


STREET = re.compile(r"\b(Road|Lane|Street|Way|Avenue|Drive|Parade|Broadway|Circle|Close|Hill)$", re.I)


def harrow(text, default="Harrow"):
    """Harrow's NEC register (or Oxford's), saved as "licence|address" lines ("#" a comment), every one current on the
    day it was read: the last part before the postcode is the town when it names no street ("…, Pinner, HA5 3HR"),
    else `town`."""
    out = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"): continue
        address_line = line.split("|")[1].strip()
        parts = [p.strip() for p in geo.POSTCODE.sub("", address_line).split(",") if p.strip()]
        town = parts[-1] if len(parts) > 1 and not STREET.search(parts[-1]) else default
        out.append(("", address_line, town))
    return out


IDOX = "https://idoxpa.westminster.gov.uk/online-applications/"
CITY_IDOX = "https://www.planning2.cityoflondon.gov.uk/online-applications/"


def search_form(page, chosen):
    """The licensing search's form as the page gives it, every field sent (a register answers 500 to a partial form):
    hidden inputs with their values (the CSRF token), the others empty, no button, then `chosen`."""
    fields = [f for f in re.findall(r"<(?:input|select)\b[^>]*>", page) if not re.search(r'type="(?:submit|button|reset)"', f)]
    form = {name: "" for f in fields for name in re.findall(r'\bname="([^"]+)"', f)}
    form.update(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', page))
    return {**form, **chosen}


def idox_pages(base):
    """An Idox licensing register's current pavement licences, every page of the search, 100 a page, 3 s apart."""
    import http.cookiejar
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def ask(url, form=None):
        time.sleep(3)
        req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode() if form else None, headers={"User-Agent": geo.AGENT})
        with opener.open(req, timeout=60) as r: return r.read().decode("cp1252", "replace")  # the pages are Latin-1
    def csrf(page): return re.search(r'name="_csrf" value="([^"]+)"', page).group(1)
    page = ask(base + "search.do?action=advanced&searchType=Licencing")
    page = ask(base + "advancedSearchResults.do?action=firstPage", search_form(page, {
        "searchType": "Licencing", "searchCriteria.categoryType": "Pavement", "searchCriteria.caseStatus": "Current Licence"}))
    total = int(re.search(r"Showing 1-\d+</strong> of (\d+)", page).group(1))
    pages = []
    for n in range(1, (total + 99) // 100 + 1):
        pages.append(ask(base + "pagedSearchResults.do", {"_csrf": csrf(page), "searchCriteria.page": n, "action": "page",
                         "orderBy": "DateReceived", "orderByDirection": "Descending", "searchCriteria.resultsPerPage": 100}))
    return pages


def idox_addresses(pages):
    """Each result's address, its last line ("Basement And Ground Floor 30 Charing Cross Road London WC2H 0DE"):
    the floor words dropped and London set apart, so the house number and road read as in the other lists."""
    out = []
    for page in pages:
        for block in re.findall(r'<p class="address">(.*?)</p>', page, re.S):
            lines = [html.unescape(l.strip()) for l in re.sub(r"<[^>]+>", "\n", block).splitlines() if l.strip()]
            if not lines: continue
            line = lines[-1]
            if re.search(r"\d", geo.POSTCODE.sub("", line)): line = re.sub(r"^[A-Za-z ,]*?(?=\d)", "", line)
            out.append(("", re.sub(r"\s+London\s+(?=[A-Z]{1,2}\d)", ", ", line)))
    return out


def idox(base):
    """The loader of an Idox register: its saved result pages (--html), else read from `base`."""
    def load(args):
        if not args.html: return idox_addresses(idox_pages(base))
        pages = []
        for path in args.html:
            with open(path, encoding="cp1252", errors="replace") as f: pages.append(f.read())
        return idox_addresses(pages)
    return load


HACKNEY_SHEET = "https://docs.google.com/spreadsheets/d/1yYkQRSkOhprmP4nyXFDebusRV4JO0rvVH7rWRZzc6Rw/"
HF_NEC = "https://publicprotection.lbhf.gov.uk/NECSWS/ES/Presentation/Public/OnlineLicence"
BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def short_day(text):
    """"12/06/26" or "01/02/2025", as Hackney's sheet writes a day; None for anything else."""
    for form in ("%d/%m/%y", "%d/%m/%Y"):
        try: return datetime.datetime.strptime(text.strip(), form).date()
        except ValueError: pass
    return None


def hackney(text, today=None):
    """Hackney's sheet of pavement-licence applications (CSV): the approved ones submitted within two years of today
    (the sheet has no expiry; a licence runs two years at most), the business name and "12 Example Street, N1 1AA"."""
    today = today or datetime.date.today()
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        submitted = short_day(r.get("Date of submission") or "")
        if (r.get("Licence status") or "").strip() != "Approved" or submitted is None: continue
        if not 0 <= (today - submitted).days <= 730: continue
        street = f"{(r.get('Street No.') or '').strip()} {(r.get('Street name') or '').strip()}".strip()
        out.append(((r.get("Business name") or "").strip(), f"{street}, {(r.get('Postcode') or '').strip()}"))
    return out


def nec_page(base, licence_type):
    """An NEC "OnlineLicence" register's current licences of one type, the first 50 (Hammersmith and Fulham has 15)."""
    import http.cookiejar
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def ask(url, form=None):
        time.sleep(3)
        req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode() if form else None,
                                     headers={"User-Agent": BROWSER, "Referer": base})  # it answers 404 to an unknown agent
        with opener.open(req, timeout=60) as r: return r.read().decode("utf-8", "replace")
    session = re.search(r'name="Search.PublicSessionID"[^>]*value="([^"]+)"', ask(base))
    if not session: raise SystemExit(f"{base}: no public session on the register's page")
    blank = {"Search." + k: "" for k in ("SearchAuthorityCode", "SearchReference", "SearchAddress", "SearchName",
                                         "SearchDateFrom", "SearchDateTo", "DateWhen")}
    return ask(base + "/SearchResults", {
        **blank, "ApplyBlankLayout": "True", "Search.PublicSessionID": session.group(1), "applicationProductType": "PublicRegistar",
        "isGISAvailable": "True", "Search.SearchLicenceType": licence_type, "Search.Status": "1",
        "Search.AuthorityHardCoded": "False", "Search.PageNumber": "1", "Search.PageSize": "50"})


def nec_addresses(page):
    """Each result row's Details cell ("The Example Arms, 57 Example Road, London, W6 0AA"): the name before the
    house number dropped and London left out, so it reads as the other lists; a row with no number keeps its line."""
    total = re.search(r"Total Results:\s*(\d+)", page)
    out = []
    for tr in re.findall(r"<tr.*?</tr>", page, re.S):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) < 3 or not cells[2]: continue
        parts = [p.strip() for p in cells[2].split(",") if p.strip() and p.strip().lower() != "london"]
        first = next((i for i, p in enumerate(parts) if p[0].isdigit()), 0)
        out.append(("", ", ".join(parts[first:])))
    if total and int(total.group(1)) != len(out): raise SystemExit(f"NEC register: {total.group(1)} results, {len(out)} read")
    return out


def fetch_text(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": geo.AGENT}), timeout=60) as r:
        return r.read().decode("utf-8")


def saved_or(fetch):
    """A loader's text: the saved file (--html), else fetched."""
    def text(args):
        if not args.html: return fetch()
        with open(args.html[0], encoding="utf-8") as f: return f.read()
    return text


hackney_sheet = saved_or(lambda: fetch_text(HACKNEY_SHEET + "export?format=csv"))
hf_register = saved_or(lambda: nec_page(HF_NEC, "0747"))


ISLINGTON = "https://www.islington.gov.uk/business/licences-permits-registration/trading-on-our-streets/pavement-licence/pavement-licence-consultations"
LAMBETH = "https://streetlicences.lambeth.gov.uk/app/consultations"


def islington_links(page, today=None):
    """Islington's archive of pavement-licence consultations: the pages of those whose consultation ended within six
    months of today or is still open (a licence there runs six months; the outcome is never published)."""
    today = today or datetime.date.today()
    out = []
    for href, body in re.findall(r'<a href="([^"]*pavement-licence-consultations/[^"]+)"[^>]*>(.*?)</a>', page, re.S):
        dates = re.search(r"<p[^>]*>.*?\bto\s+(\d{1,2}\s+[A-Za-z]+\s+\d{4})\s*</p>", body, re.S)
        end = day(dates.group(1)) if dates else None
        if end is None or (today - end).days > 183: continue
        out.append(urllib.parse.urljoin("https://www.islington.gov.uk/", href))
    return out


def islington_address(page):
    """A consultation page's "Premises address"; the applicant and the premises name are never read."""
    text = [l.strip() for l in html.unescape(re.sub(r"<[^>]+>", "\n", page)).splitlines() if l.strip()]
    if "Premises address" not in text[:-1]: return None
    return ("", text[text.index("Premises address") + 1])


def islington(args):
    """Every recent consultation's address, a page a second."""
    out = []
    for url in islington_links(fetch_text(ISLINGTON)):
        time.sleep(1)
        found = islington_address(fetch_text(url))
        if found: out.append(found)
    return out


def lambeth_points(page):
    """Lambeth's live pavement-licence consultations, embedded in the page as JSON with their own points."""
    block = re.search(r'<script id="consultations"[^>]*>(.*?)</script>', page, re.S)
    if not block: raise SystemExit("Lambeth: no consultations on the page")
    return [(round(r["lat"], 6), round(r["lng"], 6)) for r in json.loads(html.unescape(block.group(1)))
            if r.get("licenceType") == "Pavement Licence" and r.get("lat") is not None and r.get("lng") is not None]


def merge_seen(features, points, today):
    """A snapshot that grows: the features seen within two years of today (a licence runs two at most), plus each of
    today's points not already there, marked with the day it was first seen. The same twice over."""
    kept = [f for f in features if (today - datetime.date.fromisoformat(f["properties"]["seen"])).days <= 730]
    have = {tuple(f["geometry"]["coordinates"]) for f in kept}
    for lat, lon in points:
        if (lon, lat) in have: continue
        have.add((lon, lat))
        kept.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
                     "properties": {"kind": "TERRASSE", "placed": "register", "seen": today.isoformat()}})
    return kept


BOROUGHS = {
    "waltham-forest": dict(
        publisher="London Borough of Waltham Forest", parse=waltham_forest,
        page="https://www.walthamforest.gov.uk/businesses/licences-and-street-trading/alcohol-and-entertainment-licences/pavement-licence",
        kept="the page's granted pavement licences (no dates on the page); premises name only"),
    "redbridge": dict(
        publisher="London Borough of Redbridge", parse=redbridge,
        page="https://www.redbridge.gov.uk/business/licences-and-permits/tables-and-chairs-licence-register/",
        kept="approved licences unexpired on the day of the snapshot; premises name only, never the applicant"),
    "tower-hamlets": dict(
        publisher="London Borough of Tower Hamlets", points_only=True,
        load=lambda args: sf_licences("streettrading.towerhamlets.gov.uk", ("Pavement", "Public footway")),
        page="https://streettrading.towerhamlets.gov.uk/sf/control/publicregister",
        kept="approved pavement and public-footway (tables and chairs) licences ordered within the year before the "
             "snapshot; points only"),
    "westminster": dict(
        publisher="Westminster City Council", points_only=True,
        load=idox(IDOX),
        page=IDOX + "search.do?action=advanced&searchType=Licencing",
        kept="current pavement licences (status Current Licence) on the day of the snapshot; points only"),
    "city-of-london": dict(
        publisher="City of London Corporation", points_only=True, load=idox(CITY_IDOX),
        page=CITY_IDOX + "search.do?action=advanced&searchType=Licencing",
        kept="current pavement licences (status Current Licence) on the day of the snapshot; points only"),
    "hackney": dict(
        publisher="London Borough of Hackney", load=lambda args: hackney(hackney_sheet(args)),
        licence="UK Open Government Licence v3.0 (the council's site: all content, except where otherwise stated)",
        page=HACKNEY_SHEET,
        kept="approved applications submitted within two years of the snapshot (the sheet has no expiry dates); "
             "business name only"),
    "hammersmith-and-fulham": dict(
        publisher="London Borough of Hammersmith and Fulham", points_only=True,
        load=lambda args: nec_addresses(hf_register(args)), page=HF_NEC,
        kept="current pavement licences (licence type 0747, status Current Licence) on the day of the snapshot; "
             "points only"),
    "islington": dict(
        publisher="London Borough of Islington", points_only=True, load=islington, page=ISLINGTON,
        kept="pavement-licence applications whose consultation ended within six months of the snapshot (the outcome "
             "is not published); points only"),
    "lambeth": dict(
        publisher="London Borough of Lambeth", points=lambda args: lambeth_points(saved_or(lambda: fetch_text(LAMBETH))(args)),
        page=LAMBETH,
        kept="pavement-licence applications under consultation on each day the page was read, kept two years (the "
             "outcome is not published); the page's own points, no name, no address"),
    "merton": dict(
        publisher="London Borough of Merton", points_only=True, load=lambda args: hub(open(args.text[0]).read()),
        page="https://rspandlp.merton.gov.uk/registers/index.html?fa=licence_register&section=licence_register",
        kept="current pavement licences (council area Merton) unexpired on the day of the snapshot; points only"),
    "richmond-upon-thames": dict(
        publisher="London Borough of Richmond upon Thames", points_only=True, load=lambda args: hub(open(args.text[0]).read()),
        page="https://rspandlp.merton.gov.uk/registers/index.html?fa=licence_register&section=licence_register",
        kept="current pavement licences (council area Richmond) unexpired on the day of the snapshot; points only"),
    "harrow": dict(
        publisher="London Borough of Harrow", points_only=True, load=lambda args: harrow(open(args.text[0]).read()),
        page="https://assurepp.harrow.gov.uk/NECSWS/ES/Presentation/Public/OnlineLicence",
        kept="current pavement licences (licence type PVL, status Current Licence) on the day of the snapshot; "
             "points only"),
    # Barnet (2026-12-31): the council's Idox register, read in Chrome as Harrow's (its form carries a bot check), the
    # references STRPAV with tables and chairs, status Current Licence, less four premises that are no café.
    "barnet": dict(
        publisher="London Borough of Barnet", points_only=True, load=lambda args: harrow(open(args.text[0]).read(), "London"),
        licence="© London Borough of Barnet",
        page="https://publicaccess.barnet.gov.uk/online-applications/search.do?action=advanced&searchType=Licencing",
        kept="current pavement licences for tables and chairs (status Current Licence, references of 2025 and 2026) on "
             "the day of the snapshot; points only"),
    # Outside London (2026-12-16): Oxford's Idox register (no pavement category: the references ending PAVE, status
    # Current Licence, read in Chrome into "licence|address" lines) and Cambridge's licence register (3C Shared
    # Services, the Merton kind, behind an AWS WAF challenge: read in Chrome as Merton's).
    "oxford": dict(
        publisher="Oxford City Council", points_only=True, load=lambda args: harrow(open(args.text[0]).read(), "Oxford"),
        page="https://public.oxford.gov.uk/online-applications/search.do?action=advanced&searchType=Licencing",
        kept="current pavement licences (references ending PAVE, status Current Licence) on the day of the snapshot; "
             "points only"),
    "cambridge-uk": dict(
        publisher="Cambridge City Council", points_only=True, load=lambda args: hub(open(args.text[0]).read()),
        page="https://pp.3csharedservices.org/registers/index.html?fa=licence_register&council_id=1",
        kept="granted pavement licences (council area Cambridge City Council) unexpired on the day of the snapshot; "
             "points only"),
}


def address(text):
    """"8 to 9 Albert Crescent" reads as a range, as "8-9" does."""
    return re.sub(r"(\d+[A-Za-z]?)\s+to\s+(\d+)", r"\1-\2", text)


def write_seen(b, slug, out, points):
    """The growing snapshot of a borough whose page gives points: today's merged into the file, held to the borough."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from make_tiles import boundary, contains
    inside = boundary(slug)
    points = [p for p in points if contains(inside, *p)]
    features = []
    if os.path.exists(out):
        with open(out) as f: features = json.load(f)["features"]
    today = datetime.date.today()
    collection = {
        "type": "FeatureCollection",
        "_source": {"dataset": b["page"], "publisher": b["publisher"],
                    "licence": f"not stated by the publisher; credited to the {b['publisher']}",
                    "downloaded": today.isoformat(), "kept": b["kept"],
                    "refresh": f"by hand, as often as wanted (each read adds the day's): permits/geocode_london.py {slug}"},
        "features": merge_seen(features, points, today),
    }
    with open(out, "w") as f: json.dump(collection, f, ensure_ascii=False)
    print(f"{len(points)} points on the page, {len(collection['features'])} in the snapshot → {out}", file=sys.stderr)


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("borough", choices=sorted(BOROUGHS))
    a.add_argument("--html", nargs="+", help="the page (Westminster, City of London: the result pages; Hackney: the CSV), saved; downloaded when absent")
    a.add_argument("--text", nargs=1, help="Merton, Richmond, Harrow, Barnet, Oxford, Cambridge (UK): the register read in Chrome (licence|address[|expiry])")
    a.add_argument("--out")
    a.add_argument("--cache", help="a JSON file of every answer, so a re-run asks nothing twice")
    args = a.parse_args()
    b = BOROUGHS[args.borough]
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), args.borough + ".geojson")
    if args.cache and os.path.exists(args.cache):
        with open(args.cache) as f: geo._cache.update(json.load(f))
    if "points" in b: return write_seen(b, args.borough, out, b["points"](args))
    if "load" in b:
        rows = b["load"](args)
    else:
        if args.html:
            with open(args.html[0], encoding="utf-8") as f: page = f.read()
        else:
            with urllib.request.urlopen(urllib.request.Request(b["page"], headers={"User-Agent": geo.AGENT}), timeout=60) as r:
                page = r.read().decode("utf-8")
        rows = b["parse"](page)
    print(f"{len(rows)} licences on the page", file=sys.stderr)
    seen, features, later, unplaced = set(), [], [], []
    try:
        for name, line, *town in rows:
            # "E1 6PU" and "E16PU" are one premises: spaces left out of the key
            key = (geo.clean(name), geo.clean(line).replace(" ", ""))
            if key in seen: continue
            seen.add(key)
            found = geo.place(name, address(line), city=town[0] if town else "London")
            if found: features.append((name, *found))
            else: later.append((name, line, geo.parse(line)[2]))
        centres = geo.centroids([pc for _, _, pc in later if pc])
        for name, line, pc in later:
            if pc in centres: features.append((name, *centres[pc], "postcode"))
            else: unplaced.append((name, line))
    finally:
        if args.cache:
            with open(args.cache, "w") as f: json.dump(geo._cache, f)
    # A point outside the borough (ONS boundary, boundaries/<borough>.geojson) is a wrong match: dropped.
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from make_tiles import boundary, contains
    inside = boundary(args.borough)
    for f in [f for f in features if not contains(inside, f[1], f[2])]:
        features.remove(f); unplaced.append((f[0], "placed outside the borough"))
    houses = sum(1 for f in features if f[3] == "house")
    print(f"{len(seen)} distinct premises: {houses} at the house, {len(features) - houses} at the postcode's centre, "
          f"{len(unplaced)} not placed", file=sys.stderr)
    for name, line in unplaced: print(f"  not placed: {name} | {line}", file=sys.stderr)
    collection = {
        "type": "FeatureCollection",
        "_source": {
            "dataset": b["page"], "publisher": b["publisher"],
            "licence": b.get("licence") or f"not stated by the publisher; credited to the {b['publisher']}",
            "downloaded": datetime.date.today().isoformat(), "kept": b["kept"],
            "geocoder": "OpenStreetMap Nominatim (ODbL), house number and road checked; else the postcode's centre "
                        "from postcodes.io (ONS Postcode Directory, OGL), marked placed=postcode",
            "refresh": f"by hand, when the page changes: permits/geocode_london.py {args.borough}",
        },
        "features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                      "properties": {"kind": "TERRASSE", "placed": how} if b.get("points_only") else
                                    {"name": name, "kind": "TERRASSE", "placed": how}}
                     for name, lat, lon, how in sorted(features, key=lambda f: (f[0].lower(), f[1], f[2]))],
    }
    with open(out, "w") as f: json.dump(collection, f, ensure_ascii=False)
    print(f"{len(collection['features'])} points → {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
