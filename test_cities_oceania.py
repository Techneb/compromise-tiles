"""python3 test_cities_oceania.py — Dunedin, Tauranga, Hobart, Wollongong and Geelong, each its built-up area (2026-12-16,
owner): Stats NZ's Urban Rural 2023, the ABS Urban Centre in the municipality (ASGS 2021); LINZ lidar for the New Zealand
two, Overture's estimates for Wollongong, Geelong's Roofprints, Hobart on OSM. No network."""
import json, urllib.parse
from shapely.geometry import shape
from builder import patch
from builder.cells import bounds, contains
import make_tiles as mt

# City, slug, the row's fetch (None: OSM's alone), the centre's landmark; in cities.json's order.
NEW = [
    ("Dunedin", "dunedin", mt.dunedin, (-45.8742, 170.5036)),       # the Octagon
    ("Tauranga", "tauranga", mt.tauranga, (-37.6845, 176.168)),      # the Strand
    ("Hobart", "hobart", None, (-42.8821, 147.3272)),                # Franklin Square
    ("Wollongong", "wollongong", mt.overture_heights, (-34.4248, 150.8931)),   # Crown Street Mall
    ("Geelong", "geelong", "roofprints", (-38.1499, 144.3617)),      # Johnstone Park
]
CITIES = [c for c, *_ in NEW]

# cities.json: each its built-up area, held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
assert all(names.count(c) == 1 for c in CITIES)
first = names.index(CITIES[0])
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, slug, *_ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "overture": True, "district": f"{city} (whole built-up area)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    g = outline[city]
    assert shape(g).is_valid, city
    s, w, n, e_ = bounds(g)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each landmark lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, *_, (lat, lon) in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, at the landmark.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
country = lambda lat: "New Zealand" if lat < -45 or -38 < lat < -37 else "Australia"
for city, *_, (lat, lon) in NEW:
    assert cnames.count(city) == 1 and counts[cnames.index(city)] == {"city": city, "country": country(lat), "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: a row each but Hobart's, named after the city, the box the entry's, held to its outline, combined; the
# landmark's cell asks it, and a probe sits there.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
cell = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
for city, _, fetch, (lat, lon) in NEW:
    if fetch is None:
        assert city not in row and mt.building_source(cell(lat, lon)) == "OSM" and f"buildings/{city}" not in probes, city
        continue
    b, e = row[city], entries[names.index(city)]
    if fetch != "roofprints": assert b["fetch"] is fetch, city
    assert b["boundary"] == outline[city] and city in mt.COMBINE, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(cell(lat, lon)) == city, city
    assert probes[f"buildings/{city}"] == {"key": cell(lat, lon).key, "picked": "2026-12-16", "combine": True}, city
assert [row[c]["combine"] for c in ("Dunedin", "Tauranga", "Wollongong", "Geelong")] == ["metres", "metres", "floors", "metres"]
assert mt.CREDIT["Wollongong"] == "Overture" and "Wollongong" not in mt.SURVEY and "Geelong" in mt.SURVEY
print("ok (the new heights rows)")

# The New Zealand surveys: each city's collections, first survey first.
assert mt.DUNEDIN_SURVEYS == ("otago/dunedin-and-mosgiel_2021", "otago/coastal-catchments_2021")
assert mt.TAURANGA_SURVEYS == ("bay-of-plenty/tauranga_2025",)
assert mt.NZ_ELEVATION.format(mt.TAURANGA_SURVEYS[0], "dsm") == \
    "https://nz-elevation.s3.ap-southeast-2.amazonaws.com/bay-of-plenty/tauranga_2025/dsm_1m/2193/"
# The Octagon's and the Strand's 1:10k tiles, which their collections list.
assert mt.nz_tile(*mt.nztm(-45.8742, 170.5036))[0] == "CE17_10000_0303"
assert mt.nz_tile(*mt.nztm(-37.6845, 176.168))[0] == "BD37_10000_0201"

# Geelong's Roofprints: the Opendatasoft export in the cell's box, roof_ht in metres, a zero read as none.
asked = []
def fake_get_json(url, **k):
    asked.append(urllib.parse.unquote_plus(url))
    square = [[[144.36, -38.15], [144.3601, -38.15], [144.3601, -38.1499], [144.36, -38.1499], [144.36, -38.15]]]
    return {"features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": square}, "properties": {"roof_ht": h}}
                         for h in ("12.9", "0.0")]}
real = mt.get_json
patch(get_json=fake_get_json)
got = row["Geelong"]["fetch"]((-38.151, 144.359, -38.149, 144.361))
patch(get_json=real)
assert [b["height"] for b in got] == [12.9], got
assert asked[0].startswith("https://www.geelongdataexchange.com.au/api/explore/v2.1/catalog/datasets/roofprints-city-of-greater-geelong/exports/geojson?")
assert "in_bbox(geo_point_2d, -38.151, 144.359, -38.149, 144.361)" in asked[0] and "select=roof_ht" in asked[0], asked
print("ok (Geelong's Roofprints)")
