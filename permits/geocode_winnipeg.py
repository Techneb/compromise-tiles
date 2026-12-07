#!/usr/bin/env python3
"""Winnipeg's seasonal patios → permits/winnipeg.geojson, a hand-refreshed snapshot.

The City of Winnipeg publishes its temporary seasonal patio registrations (data.winnipeg.ca, Socrata cd49-nk9h,
"Seasonal Patios", Canada Open Government Licence) with a name and an address; since 2025 almost none carry a
point. Like Houston's, the addresses are placed ONCE, here, into a static GeoJSON the tile build reads whole through
the `geojson` shape (with match="venues": the registrations are seasonal). Kept: the seasons that end in 2025 or
later. A row with a published point keeps it; the others are matched on street number and normalised street name
against the City's own address points (Socrata cam2-ii3u, "Addresses", Open Government Licence – Winnipeg), downloaded in one request;
a row still unplaced asks OpenStreetMap's Nominatim (ODbL), one request a second; a row neither places is left out.
Only the name is written.

    python3 permits/geocode_winnipeg.py [--out permits/winnipeg.geojson]
"""

import argparse
import datetime
import functools
import json
import re
import time
import urllib.parse
import urllib.request

FEED = "https://data.winnipeg.ca/resource/cd49-nk9h.json?$limit=5000"
ADDRESSES = "https://data.winnipeg.ca/resource/cam2-ii3u.json?$select=street_address,point&$limit=400000"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
AGENT = "compromise-tiles/1.0 (+https://github.com/Techneb/compromise-tiles)"
KEPT = ["2025 – October", "2026 – October", "2027 – October", "November 1, 2025", "November 1, 2026"]
TYPES = {"STREET": "ST", "AVENUE": "AVE", "ROAD": "RD", "BOULEVARD": "BLVD", "DRIVE": "DR", "HIGHWAY": "HWY",
         "CRESCENT": "CRES", "PLACE": "PL", "COURT": "CRT", "LANE": "LANE", "ROW": "ROW", "BAY": "BAY",
         "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=300) as r:
        return json.loads(r.read())


def key(address):
    """'113 St Anne's Road, unit B' → '113 ST ANNES RD': the street number and street, as the City writes them."""
    a = re.split(r",| - | UNIT\b| BLDG\b", address.upper())[0]
    words = re.sub(r"[^A-Z0-9 ]", "", a).split()
    return " ".join(TYPES.get(w, w) for w in words)


def in_winnipeg(lat, lon):
    return 49.71 <= lat <= 50.02 and -97.35 <= lon <= -96.95


@functools.cache
def nominatim(address):
    """Nominatim's first match in Winnipeg as (lat, lon), or None; one request a second at most."""
    time.sleep(1.1)
    street = re.split(r",| - | Unit\b| UNIT\b| Bldg\b", address)[0].strip()
    q = urllib.parse.urlencode({"street": street, "city": "Winnipeg", "state": "Manitoba", "country": "Canada",
                                "format": "jsonv2", "limit": 1})
    found = get(f"{NOMINATIM}?{q}")
    return (float(found[0]["lat"]), float(found[0]["lon"])) if found else None


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", default="permits/winnipeg.geojson")
    out = a.parse_args().out
    rows = [r for r in get(FEED) if any(k in (r.get("operational_dates") or "") for k in KEPT)]
    points = {}
    for p in get(ADDRESSES):
        if p.get("street_address") and p.get("point"):
            lon, lat = p["point"]["coordinates"]
            points.setdefault(key(p["street_address"]), (float(lat), float(lon)))
    features, seen, by = [], set(), {"feed": 0, "city": 0, "osm": 0, "dropped": 0}
    for r in rows:
        name, address = " ".join((r.get("name") or "").split()), (r.get("address") or "").strip()
        if not name or not address:
            continue
        c = (r.get("location") or {}).get("coordinates")
        point, source = ((c[1], c[0]), "feed") if c and len(c) == 2 else (points.get(key(address)), "city")
        if point is None:
            point, source = nominatim(address), "osm"
        if point is None or not in_winnipeg(*point):
            by["dropped"] += 1
            continue
        lat, lon = point
        if (name.lower(), round(lat, 4), round(lon, 4)) in seen:
            continue
        seen.add((name.lower(), round(lat, 4), round(lon, 4)))
        by[source] += 1
        features.append({"type": "Feature", "properties": {"name": name},
                         "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}})
    doc = {"type": "FeatureCollection", "_source": {
        "feed": FEED, "publisher": "City of Winnipeg", "licence": "Canada Open Government Licence",
        "placed": "the feed's point; else the City of Winnipeg's address points (data.winnipeg.ca cam2-ii3u, "
                  "Open Government Licence – Winnipeg); else OpenStreetMap Nominatim (© OpenStreetMap contributors, ODbL)",
        "downloaded": datetime.date.today().isoformat(),
        "kept": "every seasonal patio of a season ending in 2025 or later placed in Winnipeg"},
        "features": features}
    with open(out, "w") as f:
        json.dump(doc, f, sort_keys=True, ensure_ascii=False)
    print(f"{len(features)} patios written to {out}: {by}")


if __name__ == "__main__":
    main()
