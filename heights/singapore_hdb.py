#!/usr/bin/env python3
"""Singapore's HDB blocks → heights/singapore-hdb.csv, a hand-refreshed snapshot: one point per block and its floors.

The Housing & Development Board publishes, on data.gov.sg under the Singapore Open Data Licence v1.0, its blocks'
highest floor (HDB Property Information: block number and street name, no point) and its blocks' outlines (HDB
Existing Building: block number and a street code, no name). Nothing links a street name to its code, so the two are
joined ONCE, here (join): a code takes the street whose block numbers it shares, among the streets of the HDB towns
around it. The tile build reads the points whole (buildings_measured.singapore_hdb): floors × 3 m on OSM's footprints.

    python3 heights/singapore_hdb.py [--out heights/singapore-hdb.csv]
"""

import argparse
import collections
import csv
import io
import json
import time
import urllib.request

API = "https://api-open.data.gov.sg/v1/public/api/datasets/{}/{}"
PROPERTY_INFO = "d_17f5382f26140b1fdae0ba2ef6239d2f"
EXISTING_BUILDING = "d_16b157c52ed637edd6ba1232e026258d"
AGENT = "compromise-tiles/1.0 (+https://github.com/Techneb/compromise-tiles)"
NEIGHBOURS = 5   # the sure street codes whose towns a code's street is sought in: 5 placed all 382 sure codes as their vote


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=300) as r:
        return r.read()


def dataset(dataset_id):
    """A dataset's file: data.gov.sg answers a signed link once the download is ready (it refuses a request in ten
    seconds or so after the last)."""
    get(API.format(dataset_id, "initiate-download"))
    for _ in range(30):
        time.sleep(12)
        url = json.loads(get(API.format(dataset_id, "poll-download")))["data"].get("url")
        if url: return get(url)
    raise SystemExit(f"{dataset_id}: no download link")


def inside_point(rings):
    """A point inside a polygon (its rings of (lon, lat), the outer first): the outer ring's vertices' mean, else the
    middle of the polygon's widest span along that latitude (an L-shaped block's mean falls outside it, a courtyard
    block's in its hole)."""
    lat = sum(p[1] for p in rings[0]) / len(rings[0])
    lon = sum(p[0] for p in rings[0]) / len(rings[0])
    xs = sorted(a[0] + (lat - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                for ring in rings for a, b in zip(ring, ring[1:] + ring[:1]) if (a[1] > lat) != (b[1] > lat))
    spans = list(zip(xs[::2], xs[1::2]))
    if any(x0 <= lon <= x1 for x0, x1 in spans): return lat, lon
    x0, x1 = max(spans, key=lambda s: s[1] - s[0])
    return lat, (x0 + x1) / 2


def join(rows, blocks):
    """rows: (block, street, town, floors), the property information's; blocks: (block, street code, (lat, lon)), the
    outlines'. → (lat, lon, floors) for each outline whose code is placed. A code is sure where one street holds its
    block numbers, each counted 1/(the streets holding it), half again as often as any other; every code then takes the
    street sharing most of its block numbers among the towns of the NEIGHBOURS nearest sure codes (an even vote
    places nothing)."""
    town, numbers, floors, of_number = {}, collections.defaultdict(set), {}, collections.defaultdict(set)
    for block, street, t, f in rows:
        town[street] = t; numbers[street].add(block); floors[(block, street)] = f; of_number[block].add(street)
    codes = collections.defaultdict(list)
    for block, code, point in blocks: codes[code].append((block, point))
    middle = {c: tuple(sum(p[i] for _, p in v) / len(v) for i in (0, 1)) for c, v in codes.items()}
    sure = {}
    for code, items in codes.items():
        votes = collections.Counter()
        for block, _ in items:
            for street in of_number[block]: votes[street] += 1 / len(of_number[block])
        top = votes.most_common(2)
        if top and (len(top) == 1 or top[0][1] > 1.5 * top[1][1]): sure[code] = top[0][0]
    placed = {}
    for code, items in codes.items():
        near = sorted(sure, key=lambda s: (middle[s][0] - middle[code][0]) ** 2 + (middle[s][1] - middle[code][1]) ** 2)[:NEIGHBOURS]
        towns, mine = {town[sure[s]] for s in near}, {b for b, _ in items}
        top = collections.Counter({s: len(numbers[s] & mine) for s in numbers if town[s] in towns}).most_common(2)
        if top and top[0][1] and (len(top) == 1 or top[0][1] > top[1][1]): placed[code] = top[0][0]
    return [(*point, floors[(block, placed[code])]) for block, code, point in blocks
            if code in placed and (block, placed[code]) in floors]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="heights/singapore-hdb.csv")
    out = parser.parse_args().out
    rows = [(r["blk_no"].upper(), r["street"], r["bldg_contract_town"], int(r["max_floor_lvl"]))
            for r in csv.DictReader(io.StringIO(dataset(PROPERTY_INFO).decode("utf-8-sig"))) if int(r["max_floor_lvl"] or 0) > 0]
    time.sleep(12)
    blocks = []
    for f in json.loads(dataset(EXISTING_BUILDING))["features"]:
        g = f["geometry"]
        rings = g["coordinates"] if g["type"] == "Polygon" else max(g["coordinates"], key=lambda p: len(p[0]))
        blocks.append(((f["properties"]["BLK_NO"] or "").upper(), f["properties"]["ST_COD"], inside_point(rings)))
    points = join(rows, blocks)
    with open(out, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["lat", "lon", "floors"])
        w.writerows((f"{lat:.6f}", f"{lon:.6f}", n) for lat, lon, n in sorted(points))
    print(f"{len(points)} of {len(blocks)} blocks placed, from {len(rows)} rows")


if __name__ == "__main__":
    main()
