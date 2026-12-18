"""python3 test_cities_uk_ireland.py — three English and two Irish cities tiled whole (2026-12-16, owner): ONS districts
and Tailte Éireann's local authorities; the Environment Agency's lidar on OSM's footprints in England, OSM alone in
Ireland; Oxford's and Cambridge's pavement licences. No network."""
import json
from shapely.geometry import shape
from builder.buildings_measured import lidar
from builder.cells import bounds, contains
import make_tiles as mt
from make_tiles import permit_city, PERMIT_CITIES

# City, slug, country, town hall (Galway: the City Council's offices); in cities.json's order. "Cambridge (UK)" as
# "London (Canada)": the app's Cambridge is Boston's.
NEW = [
    ("Brighton and Hove", "brighton-and-hove", "United Kingdom", (50.8207, -0.1401)),
    ("Oxford", "oxford", "United Kingdom", (51.7513, -1.2577)),
    ("Cambridge (UK)", "cambridge-uk", "United Kingdom", (52.2049, 0.1191)),
    ("Cork", "cork", "Ireland", (51.8967, -8.4659)),
    ("Galway", "galway", "Ireland", (53.2761, -9.0434)),
]
CITIES = [c for c, *_ in NEW]
ENGLAND = CITIES[:3]

# cities.json: each whole and held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
assert all(names.count(c) == 1 for c in CITIES)
first = names.index(CITIES[0])
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, slug, *_ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole city)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    g = outline[city]
    assert shape(g).is_valid, city
    s, w, n, e_ = bounds(g)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each town hall lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, *_, (lat, lon) in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, _, country, (lat, lon) in NEW:
    assert cnames.count(city) == 1 and counts[cnames.index(city)] == {"city": city, "country": country, "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: England's three on the lidar, each row named after the city (its own credit), the box the entry's, held to
# its outline, combined, a probe at the town hall; Cork and Galway ask no row (OSM's own heights).
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
for city, _, _, (lat, lon) in NEW:
    cell = mt.cells_in(lat, lon, lat, lon)[0]
    if city not in ENGLAND:
        assert city not in row and mt.building_source(cell) == "OSM", city
        continue
    b, e = row[city], entries[names.index(city)]
    assert b["fetch"] is lidar and b["combine"] == "metres" and b["boundary"] == outline[city] and mt.CREDIT[city] == city, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(cell) == city, city
    assert probes[f"buildings/{city}"] == {"key": cell.key, "picked": "2026-12-16", "combine": True}, city
print("ok (the new heights rows)")

# Permits: Oxford's and Cambridge's snapshots, points only, each held to its city, a probe at the town hall; Brighton's
# town hall asks no feed.
spot = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
for city, slug, _, (lat, lon) in NEW[1:3]:
    feed = next(c for c in PERMIT_CITIES if c["city"] == city)
    assert feed["shape"] == "geojson" and feed["dataset"] == f"Techneb/compromise-tiles/master/permits/{slug}.geojson", city
    assert feed["boundary"] == outline[city] and permit_city(spot(lat, lon), None) is feed, city
    snapshot = json.load(open(f"permits/{slug}.geojson"))
    assert len(snapshot["features"]) >= 30, city
    for f in snapshot["features"]:
        assert set(f["properties"]) == {"kind", "placed"}, city
        lon_, lat_ = f["geometry"]["coordinates"]
        assert contains(outline[city], lat_, lon_), city
    picked = {"Oxford": "2026-12-18"}.get(city, "2026-12-16")
    assert probes[f"permits/{city}"] == {"key": spot(lat, lon).key, "picked": picked}, city
assert permit_city(spot(50.8207, -0.1401), None) is None
print("ok (Oxford's and Cambridge's permits)")
