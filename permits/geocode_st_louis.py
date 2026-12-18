#!/usr/bin/env python3
"""St. Louis's sidewalk cafés and summer gardens → permits/st-louis.geojson, a hand-refreshed snapshot.

The City of St. Louis's Excise Division publishes its liquor licences and permits (stlouis-mo.gov open data,
"Excise Establishments", dataset 66; no licence stated by the publisher) with a venue name and a street address, no
point. Kept: the active Sidewalk Cafe Liquor Permits and Summer Garden Permits (an outdoor area where drinks are served)
not yet expired. Like Winnipeg's, the addresses are placed ONCE, here, into a static GeoJSON the tile build reads whole
through the `geojson` shape: in one request to the US Census Bureau's batch geocoder (public domain), the first number
of a range ("1725-27 PARK AVENUE" → 1725). A row it does not place, or places outside the city, is left out. Only the
venue's name (CASE_NAME) is written, never the licensee's.

    python3 permits/geocode_st_louis.py [--out permits/st-louis.geojson]
"""

import argparse
import csv
import datetime
import io
import json
import re
import string
import urllib.request
import uuid

FEED = "https://www.stlouis-mo.gov/data/upload/data-files/excise-data/excise-permits-licenses.csv"
CENSUS = "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"
AGENT = "compromise-tiles/1.0 (+https://github.com/Techneb/compromise-tiles)"
KINDS = {"Sidewalk Cafe Liquor Permit", "Summer Garden Permit"}


def street(location):
    """'1725-27 PARK AVENUE' → '1725 PARK AVENUE'; '5511 - 13 PERSHING AVE' → '5511 PERSHING AVE'."""
    return re.sub(r"^(\d+)\s*-\s*\d+\w*\b", r"\1", " ".join(location.split()))


def name(case_name):
    """'HAUNT THE' → 'The Haunt': title case, a trailing article put back in front."""
    n = string.capwords(case_name)
    return re.sub(r"^(.*) The$", r"The \1", n)


def kept(rows, today):
    return [r for r in rows if r["CASE_TYPE_DESC"] in KINDS and r["STATUS_CODE"] == "ACTIVE"
            and r["DATE_EXPIRATION"][:10] >= today and r["CASE_NAME"].strip() and r["LOCATION"].strip()]


def in_st_louis(lat, lon):
    return 38.53 <= lat <= 38.78 and -90.33 <= lon <= -90.17


def geocode(rows):
    """{row index: (lat, lon)} from one batch request to the Census geocoder."""
    body = io.StringIO()
    csv.writer(body).writerows([i, street(r["LOCATION"]), "St. Louis", "MO", ""] for i, r in enumerate(rows))
    boundary = uuid.uuid4().hex
    data = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"benchmark\"\r\n\r\nPublic_AR_Current\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"addressFile\"; filename=\"a.csv\"\r\n"
            f"Content-Type: text/csv\r\n\r\n{body.getvalue()}\r\n--{boundary}--\r\n").encode()
    request = urllib.request.Request(CENSUS, data=data, headers={"User-Agent": AGENT,
                                     "Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(request, timeout=600) as r:
        answer = r.read().decode()
    points = {}
    for line in csv.reader(io.StringIO(answer)):
        if len(line) >= 6 and line[2] == "Match":
            lon, lat = (float(v) for v in line[5].split(","))
            points[int(line[0])] = (lat, lon)
    return points


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", default="permits/st-louis.geojson")
    out = a.parse_args().out
    with urllib.request.urlopen(urllib.request.Request(FEED, headers={"User-Agent": AGENT}), timeout=300) as r:
        rows = kept(list(csv.DictReader(io.StringIO(r.read().decode("utf-8-sig")))), datetime.date.today().isoformat())
    points = geocode(rows)
    features, seen, dropped = [], set(), 0
    for i, row in enumerate(rows):
        point = points.get(i)
        if point is None or not in_st_louis(*point):
            dropped += 1
            continue
        n, (lat, lon) = name(row["CASE_NAME"]), point
        if (n.lower(), round(lat, 4), round(lon, 4)) in seen:
            continue
        seen.add((n.lower(), round(lat, 4), round(lon, 4)))
        features.append({"type": "Feature", "properties": {"name": n},
                         "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}})
    doc = {"type": "FeatureCollection", "_source": {
        "feed": FEED, "publisher": "City of St. Louis, Excise Division", "licence": "not stated by the publisher",
        "placed": "US Census Bureau Geocoder, batch (public domain)",
        "downloaded": datetime.date.today().isoformat(),
        "kept": "active Sidewalk Cafe Liquor Permits and Summer Garden Permits not yet expired, placed in St. Louis"},
        "features": features}
    with open(out, "w") as f:
        json.dump(doc, f, sort_keys=True, ensure_ascii=False)
    print(f"{len(features)} written to {out} ({len(rows)} kept rows, {dropped} not placed)")


if __name__ == "__main__":
    main()
