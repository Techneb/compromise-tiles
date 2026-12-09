#!/usr/bin/env python3
"""Nightly events tiles: what is on in an area over the next days, from Ticketmaster's Discovery API.

  python3 events.py build --out out --only Paris [--days 7] [--cities cities.json]   # the API -> out/events/
  python3 events.py build --out out --pages saved/                                   # from saved answers (no network)

The key is TICKETMASTER_KEY in the environment, never printed (an error names the request without it).
Without it `build` says so and exits 0 having written nothing. Any failed request exits non-zero, so a
partial set is never uploaded over yesterday's. Rows as FORMAT.md's `events/`. Standard library only.
"""
import argparse, datetime, json, math, os, sys, time, urllib.error, urllib.parse, urllib.request

API = "https://app.ticketmaster.com/discovery/v2/events.json"
PAGE = 200         # the API's largest page
DEEP = 1000        # size * page stays under this (the API's deep-paging limit), hence one query a day
PAUSE = 0.25       # seconds between calls: under the 5 a second of a default key
KINDS = {"Music": "music", "Sports": "sports", "Arts & Theatre": "arts", "Film": "film"}


def row(event):
    """One event as its tile row, or None: only what is on sale, at a known time and place."""
    start = event.get("dates", {}).get("start", {})
    venues = event.get("_embedded", {}).get("venues") or [{}]
    place = venues[0].get("location") or {}
    if event.get("dates", {}).get("status", {}).get("code") != "onsale" or not start.get("dateTime"):
        return None
    try:
        point = {"latitude": float(place["latitude"]), "longitude": float(place["longitude"])}
    except (KeyError, TypeError, ValueError):
        return None
    if not (event.get("id") and event.get("name") and str(event.get("url", "")).startswith("https://")) or point == {"latitude": 0, "longitude": 0}:
        return None
    out = {"id": event["id"], "name": event["name"], "start": start["dateTime"], "coordinate": point,
           "url": event["url"], "source": "ticketmaster"}
    if venues[0].get("name"):
        out["venue"] = venues[0]["name"]
    segment = ((event.get("classifications") or [{}])[0].get("segment") or {}).get("name")
    if segment in KINDS:
        out["kind"] = KINDS[segment]
    return out


def tiles(events):
    """Rows by ~4 km cell key (`int(lat*25),int(lon*25)`, as places/), one per event id, by start then id."""
    cells, seen = {}, set()
    for r in sorted(filter(None, map(row, events)), key=lambda r: (r["start"], r["id"])):
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        key = f"{int(r['coordinate']['latitude'] * 25)},{int(r['coordinate']['longitude'] * 25)}"
        cells.setdefault(key, []).append(r)
    return cells


def circle(boxes):
    """The centre and radius (km, rounded up) of the circle around every box `[south, west, north, east]`."""
    south, west = min(b[0] for b in boxes), min(b[1] for b in boxes)
    north, east = max(b[2] for b in boxes), max(b[3] for b in boxes)
    lat, lon = (south + north) / 2, (west + east) / 2
    half = math.hypot((north - south) / 2 * 111.2, (east - west) / 2 * 111.2 * math.cos(math.radians(lat)))
    return lat, lon, max(1, math.ceil(half))


def queries(boxes, today, days):
    """One query a day: its parameters, without the key or the page."""
    lat, lon, radius = circle(boxes)
    for d in range(days):
        day = today + datetime.timedelta(days=d)
        yield {"latlong": f"{lat:.4f},{lon:.4f}", "radius": radius, "unit": "km", "sort": "date,asc", "size": PAGE,
               "startDateTime": f"{day.isoformat()}T00:00:00Z", "endDateTime": f"{day.isoformat()}T23:59:59Z"}


def fetch(query, key, get=None):
    """Every event of one query, page by page. `get(url)` returns the decoded answer (the tests' stand-in)."""
    get = get or read
    events, page = [], 0
    while True:
        answer = get(API + "?" + urllib.parse.urlencode({**query, "page": page, "apikey": key}))
        events += answer.get("_embedded", {}).get("events", [])
        page += 1
        if page >= answer.get("page", {}).get("totalPages", 0) or (page + 1) * PAGE > DEEP:
            return events


def read(url):
    time.sleep(PAUSE)
    try:
        with urllib.request.urlopen(url, timeout=30) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as e:   # never the URL: it holds the key
        raise SystemExit(f"Discovery API answered {e.code}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise SystemExit(f"Discovery API not read: {type(e).__name__}") from None


def write(cells, out):
    folder = os.path.join(out, "events")
    os.makedirs(folder, exist_ok=True)
    for key, rows in cells.items():
        with open(os.path.join(folder, key + ".json"), "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))


def build(args):
    if args.pages:
        events = [e for name in sorted(os.listdir(args.pages)) if name.endswith(".json")
                  for e in json.load(open(os.path.join(args.pages, name), encoding="utf-8")).get("_embedded", {}).get("events", [])]
    else:
        key = os.environ.get("TICKETMASTER_KEY")
        if not key:
            print("TICKETMASTER_KEY is not set: nothing to build.")
            return
        wanted = {c.strip().lower() for c in args.only.split(",") if c.strip()}
        boxes = {}
        for area in json.load(open(args.cities, encoding="utf-8")):
            if area["city"].lower() in wanted:
                boxes.setdefault(area["city"], []).append(area["box"])
        missing = wanted - {c.lower() for c in boxes}
        if missing:
            raise SystemExit(f"Not in {args.cities}: {', '.join(sorted(missing))}")
        today = datetime.datetime.now(datetime.timezone.utc).date()
        events = [e for city in sorted(boxes) for q in queries(boxes[city], today, args.days) for e in fetch(q, key)]
    cells = tiles(events)
    write(cells, args.out)
    print(f"{sum(map(len, cells.values()))} events in {len(cells)} cells (of {len(events)} read)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", required=True)
    b.add_argument("--only", default="", help="city names of cities.json, comma-separated")
    b.add_argument("--days", type=int, default=7)
    b.add_argument("--cities", default="cities.json")
    b.add_argument("--pages", help="a folder of saved Discovery answers, read instead of the API")
    build(parser.parse_args())
