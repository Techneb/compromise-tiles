#!/usr/bin/env python3
"""The store's keys and ETags a run needs, for changed.py and make_tiles.py's --listing (remote.tsv).

  python3 listing.py --bucket "$R2_BUCKET" --endpoint "$ENDPOINT" --layers terraces-v2,venues --cities '["Paris"]' \
    [--rebuild-before 2026-12-28] --write remote.tsv

Every 1,000 keys listed is a billed request. Until 2026-12-29 a run of three cities listed whole layers: 5,400 requests in
75 minutes. A key starts with its latitude row, so of the ~200 m layers only the rows the cities reach are read (the
whole layer when every city is built); the coarser layers, some 140 requests together, are read whole. The ranges are read in parallel.
"""
import argparse, json, os
from concurrent.futures import ThreadPoolExecutor

from builder.cells import FINE, area, index
from stats import WORKERS, Bucket, cuts
from storage import LAYER_SCALE

BAND = 100    # rows a range holds at most, read in parallel
SHORT = 1000  # past this many short rows (a run of every city has 4,800) a layer read whole costs fewer requests


def listed_layers(asked):
    """The store's layers a run of the layers asked for writes: sources/ beside any, numbers/ beside streets/; the store
    holds buildings-v2/ for buildings, which a terraces-v2 run lists too (it builds the cells a new venue or terrace
    reaches); communes/ is never uploaded."""
    out = set(asked) - {"buildings", "communes"} | {"sources"}
    if {"buildings", "terraces-v2"} & set(asked): out.add("buildings-v2")
    if "streets" in asked: out.add("numbers")
    return sorted(out)


def bands(entries):
    """[(first, last)] rows the entries' boxes reach, first the one nearest zero: consecutive rows of one sign and
    five digits, whose keys follow each other in the store's (text) order. A row of fewer digits (within 20° of the
    equator) is a band of its own: from 65 to 75 the text order holds 650 to 7499 and 6500 to 74999 too."""
    rows = set()
    for e in entries:
        s, _, n, _ = area(e, 0.5)
        rows |= set(range(index(s), index(n) + 1))
    out = []
    for r in sorted(rows, key=lambda r: (r < 0, abs(r))):
        first, last = out[-1] if out else (None, None)
        if out and (r < 0) == (last < 0) and abs(r) == abs(last) + 1 and abs(first) >= 10000 and abs(r) - abs(first) < BAND:
            out[-1] = (first, r)
        else: out.append((r, r))
    return out


def ranges(layers, entries):
    """[(after, up to)] keys: "," sorts before every digit and "~" after, so a range holds its rows whole."""
    rows, out = bands(entries), []
    every = sum(abs(a) < 10000 for a, _ in rows) > SHORT
    for l in layers:
        ends = [f"tiles/{l}/", *(cuts([l], entries) if every else []), f"tiles/{l}/~"]
        if LAYER_SCALE.get(l) == FINE and not every: out += [(f"tiles/{l}/{a},", f"tiles/{l}/{b},~") for a, b in rows]
        else: out += zip(ends, ends[1:])
    return out


def listing(bucket, layers, entries, rebuild_before="", workers=WORKERS):
    """{key: ETag}; with rebuild_before, buildings-v2/ only the tiles written since that date (ISO times sort as text), so
    the build re-cuts the older ones and changed.py uploads them as new (Oakland's lidar, 2026-12-15)."""
    with ThreadPoolExecutor(workers) as pool:
        found = [o for part in pool.map(lambda r: bucket.range(*r), ranges(layers, entries)) for o in part]
    return {k: etag for k, etag, modified in found
            if not (rebuild_before and k.startswith("tiles/buildings-v2/") and modified < rebuild_before)}


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--bucket", required=True)
    a.add_argument("--endpoint", required=True)
    a.add_argument("--layers", required=True, help="the run's layers, comma-separated")
    a.add_argument("--cities", required=True, help="the run's city names, a JSON list")
    a.add_argument("--rebuild-before", default="")
    a.add_argument("--write", default="remote.tsv")
    args = a.parse_args()
    names, layers = set(json.loads(args.cities)), listed_layers([l for l in args.layers.split(",") if l])
    with open("cities.json") as f: entries = [e for e in json.load(f) if e["city"] in names]
    bucket = Bucket(args.endpoint, args.bucket, os.environ["AWS_ACCESS_KEY_ID"], os.environ["AWS_SECRET_ACCESS_KEY"],
                    fields=lambda f: (f["Key"], f["ETag"], f["LastModified"]))
    found = listing(bucket, layers, entries, args.rebuild_before)
    with open(args.write, "w") as f: f.writelines(f"{k}\t{etag}\n" for k, etag in found.items())
    kept = f"; buildings-v2/ tiles older than {args.rebuild_before} left out" if args.rebuild_before else ""
    print(f"Listed {len(found):,} keys under {' '.join(layers)} for {len(names)} cities in {bucket.requests:,} list requests{kept}")


if __name__ == "__main__":
    main()
