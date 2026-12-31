"""Overture Places' kinds and chains on the venues of the cities whose entry says "overture": true."""
import collections, functools, json, math, re, urllib.error, urllib.parse, urllib.request
from builder.cells import metres, padded
from builder.names import MATCH_REACH, names_match, normalised_name
from builder.net import SourceError
from builder.shapes import footprints, from_floors

# Overture Places on the venues of the areas whose cities.json entry says "overture": true (owner, 2026-11-18: "yes for Overture's data extraction. We start with
# Paris and London"; 2026-11-24: the French cities next, then the big cities elsewhere): its kind of bar, finer than OSM's amenity, as `style`; its brand's wikidata as `chain` where OSM
# names no brand; and a venue Overture holds permanently closed is left out. No Overture place becomes a venue. A place
# speaks for the one venue within MATCH_REACH whose name matches (names_match); with a second such venue it says nothing,
# and a venue two places disagree on (two kinds, closed and open) keeps OSM's alone. Overture: CDLA-Permissive 2.0; the
# sources behind these places are credited in the app under the stricter reading (README, Licences and credits).
OVERTURE_STYLES = {"cocktail_bar": "cocktail_bar", "wine_bar": "wine_bar", "speakeasy": "speakeasy", "hotel_bar": "hotel_bar",
                   "lounge": "lounge", "dive_bar": "dive_bar", "beer_bar": "beer_bar", "pub": "pub", "irish_pub": "pub",
                   "gastropub": "gastropub"}   # Overture's taxonomy.primary: the app's key
OVERTURE_BUCKET = "https://overturemaps-us-west-2.s3.amazonaws.com"
OVERTURE_CONFIDENCE = 0.6   # Overture's own confidence that an open place exists; below it the place says nothing
OVERTURE_CHAIN = 3          # places sharing a brand in the box for it to be a chain, as chains_only's least

@functools.cache   # once a run: the buildings ask it for every block
def overture_release():
    """The newest Overture release on its public bucket ("2026-10-21.0"): releases are dropped after a few months."""
    listing = urllib.request.urlopen(OVERTURE_BUCKET + "/?list-type=2&prefix=release/&delimiter=/", timeout=60).read().decode()
    return max(re.findall(r"<Prefix>release/([0-9.-]+)/</Prefix>", listing))

def overture_places(rect):
    """Overture's eating and drinking places inside the rect, [{"name", "lat", "lon", "status", "style", "qid"}]: `status`
    Overture's operating_status, `style` OVERTURE_STYLES' key or None, `qid` the brand's wikidata or None."""
    import duckdb   # here, not at the top: the tests and every other city need no DuckDB
    s, w, n, e = rect
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
    rows = con.execute(f"""SELECT names.primary, (bbox.ymin + bbox.ymax) / 2, (bbox.xmin + bbox.xmax) / 2,
            coalesce(operating_status, 'open'), taxonomy.primary, brand.wikidata, confidence
        FROM read_parquet('s3://overturemaps-us-west-2/release/{overture_release()}/theme=places/type=place/*', hive_partitioning=0)
        WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ? AND names.primary IS NOT NULL
          AND list_contains(taxonomy.hierarchy, 'food_and_drink')""", [w, e, s, n]).fetchall()
    return [overture_place(*row) for row in rows]

def overture_place(name, lat, lon, status, kind, qid, confidence):
    """One row of overture_places(): an open place below OVERTURE_CONFIDENCE gives no kind and no brand."""
    sure = status != "open" or (confidence or 0) >= OVERTURE_CONFIDENCE
    return {"name": name, "lat": lat, "lon": lon, "status": status, "style": OVERTURE_STYLES.get(kind) if sure else None,
            "qid": qid if sure else None}

def overture_facts(osm, places):
    """Writes Overture's say onto the venues of `osm` (its venues and matches tables): `style`, `chain` where OSM gives no
    brand and the brand has OVERTURE_CHAIN places in `places`, and drops the venues held permanently closed. Returns
    {fact: Counter(matched, ambiguous, unmatched)} over the places that say something, the facts "style:<key>", "chain",
    "closed" and "temporarily_closed" (counted only), chain's "added" the venues it made chains, and the dropped venues'
    names under "dropped"."""
    brands = collections.Counter(p["qid"] for p in places if p["qid"])
    claims, counts = {}, collections.defaultdict(collections.Counter)
    for p in places:   # every place, the open ones too: an open twin keeps a venue another place holds closed
        status = "closed" if p["status"] == "permanently_closed" else p["status"]
        says = [f for f in (("style:" + p["style"]) if p["style"] else None, "chain" if brands[p["qid"]] >= OVERTURE_CHAIN else None,
                            status if status != "open" else None) if f]
        wanted = normalised_name(p["name"])
        near = [v for table in (osm.venues, osm.matches) for v in osm.near(table, padded((p["lat"], p["lon"]) * 2, MATCH_REACH))
                if metres(p["lat"], p["lon"], v["coordinate"]["latitude"], v["coordinate"]["longitude"]) <= MATCH_REACH
                and names_match(normalised_name(v["name"]), wanted)]
        if len(near) != 1:
            for fact in says: counts[fact]["unmatched" if not near else "ambiguous"] += 1
            continue
        claims.setdefault(id(near[0]), (near[0], []))[1].append(says)
    dropped = set()
    for venue, said in claims.values():
        styles = {f for says in said for f in says if f.startswith("style:")}
        closed = sum("closed" in says for says in said)
        for says in said:
            for fact in says:
                torn = (fact.startswith("style:") and len(styles) > 1) or (fact == "closed" and closed < len(said))
                counts[fact]["ambiguous" if torn else "matched"] += 1
        if closed and closed == len(said):
            dropped.add(id(venue)); counts["dropped"][venue["name"]] += 1; continue
        style = next(iter(styles))[len("style:"):] if len(styles) == 1 else None
        if style and (style, venue["amenity"]) != ("pub", "pub"): venue["style"] = style   # a pub's "pub" says nothing new
        if any("chain" in says for says in said) and "brand" not in venue and not venue.get("chain"):
            venue["chain"] = True; counts["chain"]["added"] += 1
    for table in (osm.venues, osm.matches):
        for key in table: table[key] = [v for v in table[key] if id(v) not in dropped]
    return counts

# Overture's buildings where a city has no official heights (owner, 2026-12-07, "do all"): the heights that come from a
# source other than OpenStreetMap, which the extract already reads — Microsoft's ML estimates, USGS lidar — each
# a building that a combine row lands on OSM's footprints. Estimated, not surveyed: the city's grade says so. The
# buildings theme is ODbL; its sources are credited under the stricter reading (README, Licences and credits).
# The sources whose heights a row takes, each credited (README): a source Overture adds later gives nothing until it is.
OVERTURE_HEIGHTS = {"Microsoft ML Buildings", "USGS Lidar"}   # Overture's dataset names; "OpenStreetMap" is the extract's

SQUARES = 10   # per degree: the ~11 km squares Overture's buildings are read in

@functools.lru_cache(maxsize=8)
def overture_square(ky, kx):
    """Overture's buildings whose bbox corner lies in a 1/SQUARES° square, those overture_buildings() may want: [(corner
    lat, corner lon, geometry as GeoJSON text, height, num_floors, [(property, dataset), …])]. A whole square at once and
    held (2026-12-31): each scan of the bucket takes ~20 s whatever its rect, and one a block took Canberra an hour."""
    import duckdb   # here, not at the top: the tests and every other city need no DuckDB (2.0 or later: ST_AsGeoJSON built in)
    try:
        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET enable_progress_bar=false;")
        rows = con.execute(f"""SELECT bbox.ymin, bbox.xmin, ST_AsGeoJSON(geometry), height, num_floors, [(x.property, x.dataset) for x in sources]
            FROM read_parquet('s3://overturemaps-us-west-2/release/{overture_release()}/theme=buildings/type=building/*', hive_partitioning=0)
            WHERE bbox.xmin >= ? AND bbox.xmin < ? AND bbox.ymin >= ? AND bbox.ymin < ?
            AND (height IS NOT NULL OR num_floors IS NOT NULL OR NOT list_contains([x.dataset for x in sources if x.property = ''], 'OpenStreetMap'))""",
                           [kx / SQUARES, (kx + 1) / SQUARES, ky / SQUARES, (ky + 1) / SQUARES]).fetchall()
    except (duckdb.Error, OSError) as e:   # the bucket or its listing did not answer: the cell waits for the next run
        raise SourceError(f"Overture buildings: {e}") from e
    return [(*row[:5], [tuple(x) for x in row[5]]) for row in rows]

def overture_buildings(rect, footprints=False):
    """Overture's buildings whose bbox corner lies in the rect: [(geometry as GeoJSON text, height, num_floors,
    [(property, dataset), …])], each source's property "" for the footprint, "/properties/height" for its height.
    Those with a height or floors; with footprints=True, those whose footprint is not OSM's, with or without."""
    s, w, n, e = rect
    wanted = (lambda h, f, src: ("", "OpenStreetMap") not in src) if footprints else (lambda h, f, src: h is not None or f is not None)
    return [(g, h, f, src) for ky in range(math.floor(s * SQUARES), math.floor(n * SQUARES) + 1)
            for kx in range(math.floor(w * SQUARES), math.floor(e * SQUARES) + 1)
            for lat, lon, g, h, f, src in overture_square(ky, kx) if s <= lat <= n and w <= lon <= e and wanted(h, f, src)]

def given_by(sources, field):
    """The dataset that gave a building's field ("height", "num_floors"): its own source entry, else the footprint's."""
    named = dict(sources)
    return named.get(f"/properties/{field}", named.get(""))

def estimated_height(height, floors, sources):
    """A building's height from Overture where one of OVERTURE_HEIGHTS gave it: its height, else its floors × 3 m."""
    if height is not None and height > 0 and given_by(sources, "height") in OVERTURE_HEIGHTS: return height
    if floors and given_by(sources, "num_floors") in OVERTURE_HEIGHTS: return from_floors(floors)
    return None

def overture_heights(rect):
    """A combine row's fetch: Overture's buildings in the rect with a height OSM does not give (estimated_height)."""
    return footprints(({"geometry": json.loads(g), "properties": {"height": estimated_height(h, f, src)}}
                       for g, h, f, src in overture_buildings(rect)), lambda p: p["height"], guess=False)

# Overture's footprints where OSM draws too few (2026-12-15: five Mexican cities whose own cells held under the app's 20):
# the outlines Overture takes from a source other than OSM, Google's Open Buildings and Microsoft's ML footprints, which
# Overture keeps only where its OSM copy has none (with_added checks again against the extract, which is newer).
@functools.lru_cache(maxsize=2)   # a block asks twice: for the row's footprints, and for the heights read on them
def overture_footprints(rect):
    """Overture's footprints that are not OSM's, each with its height where one of OVERTURE_HEIGHTS gave it (marked
    `tagged`, so that combined() keeps it as a mapper's), else the flagged guess."""
    out = []
    for g, h, f, src in overture_buildings(rect, footprints=True):
        height = estimated_height(h, f, src)
        out += [dict(b, tagged="height") if height else b
                for b in footprints([{"geometry": json.loads(g)}], lambda p: height)]
    return out
