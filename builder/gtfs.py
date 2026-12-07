"""transit/ from a city's GTFS feed, where OpenStreetMap has no routes mapped as relations (Memphis, then Fresno,
Virginia Beach and Oklahoma City, 2026-12-07)."""
import csv, io, re, zipfile
from builder.net import get
from builder.streets import simplified
from builder.transit import TRANSIT_TOLERANCE, distinct, left_out, stopping

# {cities.json "city": the feed's zip}. Its lines replace OpenStreetMap's for the whole city.
GTFS_FEEDS = {
    # Memphis Area Transit Authority (2026-12-07): OSM maps none of MATA's buses as route relations (run 47642360142
    # built no transit/ tile). The feed's link is on matatransit.com, How Do You Travel › Route Schedules › GTFS Feed.
    "Memphis": "https://gtfs.mata.cadavl.com/MATA/GTFS/GTFS_MATA.zip",
    # Fresno Area Express (2026-12-07): the status feed showed no transit/ lines (OSM maps none of FAX's routes as
    # relations). The City of Fresno serves the feed from its GIS server; the Mobility Database lists it as official.
    "Fresno": "https://gis4u.fresno.gov/downloads/fax_gtfs.zip",
    # Hampton Roads Transit (2026-12-07): the same, for Virginia Beach. Its link is on Virginia DRPT's GTFS Feed
    # Clearinghouse (drpt.virginia.gov › Data › GTFS Feed Clearinghouse); the feed also holds Norfolk's and Hampton's lines.
    "Virginia Beach": "https://gtfs.gohrt.com/gtfs/google_transit.zip",
    # EMBARK (2026-12-07): the same, for Oklahoma City. Its link is on embarkok.com, Transit Data Resources, "download
    # the latest data": Mecatran's server, with the public key EMBARK puts in that link (no registration). The feed also
    # holds Norman's (EMBARK Norman, CART) and Edmond's (Citylink) buses.
    "Oklahoma City": "https://mna.mecatran.com/utw/ws/gtfsfeed/static/okc?apiKey=6a3b186a334d1e3e064f42782f6002520e60394c",
}

# GTFS route_type to transit/'s mode: the basic types, and the extended types' everyday ones (local buses, urban
# rail, trams). Coaches (200s), long-distance and night trains (101–105), ferries, funiculars, monorails and taxis have
# no mode here and are left out, as OpenStreetMap's are.
GTFS_MODES = {0: "tram", 1: "subway", 2: "train", 3: "bus", 5: "tram", 6: "aerialway", 11: "trolleybus",
              100: "train", 106: "train", 109: "train", 400: "subway", 401: "subway", 402: "subway", 403: "subway",
              700: "bus", 702: "bus", 704: "bus", 800: "trolleybus", 900: "tram", 901: "tram", 902: "tram",
              1300: "aerialway", 1301: "aerialway"}

def gtfs_lines(raw):
    """transit_lines()'s lines from a GTFS zip's bytes: one per route and distinct stop sequence of its trips (stop_times
    in stop_sequence order), its stops' names and positions, its first trip's shapes.txt track simplified as one run
    ([] without one). The ref is route_short_name, else route_long_name; the network the agency's name; the colour
    route_color. The filters are OpenStreetMap's: a route with no mode (GTFS_MODES) or no ref, left_out(), stopping(),
    distinct()."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def rows(name):
            if name not in z.namelist(): return
            with z.open(name) as f: yield from csv.DictReader(io.TextIOWrapper(f, "utf-8-sig"))
        agencies = {a.get("agency_id", ""): a.get("agency_name", "").strip() for a in rows("agency.txt")}
        lone = next(iter(agencies.values()), "") if len(agencies) == 1 else ""
        routes = {}
        for r in rows("routes.txt"):
            mode = GTFS_MODES.get(int(r.get("route_type") or -1))
            ref = clean(r.get("route_short_name")) or clean(r.get("route_long_name"))
            network = agencies.get(r.get("agency_id", ""), lone)
            if mode and ref and not left_out(mode, ref, network, ""):
                routes[r["route_id"]] = dict(mode=mode, ref=ref, network=network, colour=(r.get("route_color") or "").strip())
        trips = {t["trip_id"]: (t["route_id"], t.get("shape_id", "")) for t in rows("trips.txt") if t["route_id"] in routes}
        calls = {}
        for s in rows("stop_times.txt"):
            if s["trip_id"] in trips: calls.setdefault(s["trip_id"], []).append((int(s["stop_sequence"]), s["stop_id"]))
        patterns = {}   # (route id, stop ids): the first trip's shape id, in the order the trips come
        for trip, called in calls.items():
            patterns.setdefault((trips[trip][0], tuple(i for _, i in sorted(called))), trips[trip][1])
        used = {i for _, ids in patterns for i in ids}
        stops = {s["stop_id"]: (float(s["stop_lat"]), float(s["stop_lon"]), clean(s.get("stop_name")))
                 for s in rows("stops.txt") if s["stop_id"] in used}
        wanted, tracks = set(patterns.values()), {}
        for p in rows("shapes.txt"):
            if p["shape_id"] in wanted:
                tracks.setdefault(p["shape_id"], []).append((int(p["shape_pt_sequence"]), float(p["shape_pt_lat"]), float(p["shape_pt_lon"])))
    found = []
    for (route_id, ids), shape_id in patterns.items():
        route = routes[route_id]
        if not (called := stopping(route["mode"], [stops[i] for i in ids if i in stops])): continue
        track = [(lat, lon) for _, lat, lon in sorted(tracks.get(shape_id, []))]
        line = {"mode": route["mode"], "ref": route["ref"], "stops": [s[2] for s in called],
                "points": [(s[0], s[1]) for s in called], "shape": [simplified(track, TRANSIT_TOLERANCE)] if len(track) > 1 else []}
        if re.fullmatch(r"[0-9A-Fa-f]{6}", route["colour"]): line["colour"] = "#" + route["colour"].upper()
        if route["network"]: line["network"] = route["network"]
        found.append(line)
    return distinct(found)

def clean(text):
    """A feed's name with its runs of spaces made one ("HOLMES ROAD  at TCHULAHOMA ROAD")."""
    return " ".join((text or "").split())

def feed_lines(city):
    """The city's GTFS lines (gtfs_lines() parsed inside get()'s retry, so a cut-off zip is asked again), None for a
    city without a feed."""
    return get(GTFS_FEEDS[city], parse=gtfs_lines) if city in GTFS_FEEDS else None
