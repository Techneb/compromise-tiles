"""python3 test_cities_japan_two.py — Chiba, Sagamihara, Shizuoka, Hamamatsu, Niigata, Kanazawa, Okayama,
Matsuyama, Utsunomiya and Naha, each tiled whole (2026-12-16) as test_cities_japan.py's eleven: e-Stat's outline,
PLATEAU's heights, e-Stat's towns; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.area_sources import AREA_SOURCES
from builder.buildings_citygml import plateau
import make_tiles as mt

# City, slug, PLATEAU code, city hall; in cities.json's order after Sapporo's entry.
NEW = [
    ("Chiba", "chiba", "12100", (35.6073, 140.1063)),
    ("Sagamihara", "sagamihara", "14150", (35.5713, 139.3733)),
    ("Shizuoka", "shizuoka", "22100", (34.9756, 138.3828)),
    ("Hamamatsu", "hamamatsu", "22130", (34.7108, 137.7261)),
    ("Niigata", "niigata", "15100", (37.9161, 139.0364)),
    ("Kanazawa", "kanazawa", "17201", (36.5613, 136.6562)),
    ("Okayama", "okayama", "33100", (34.6551, 133.9195)),
    ("Matsuyama", "matsuyama", "38201", (33.8392, 132.7657)),
    ("Utsunomiya", "utsunomiya", "09201", (36.5551, 139.8828)),
    ("Naha", "naha", "47201", (26.2124, 127.6792)),
]
CITIES = [c for c, _, _, _ in NEW]
# Held to their built-up area (e-Stat's Densely Inhabited Districts and the going-out cells' disks), not their mountains.
BUILT_UP = {"Shizuoka": 106.3, "Hamamatsu": 95.1}
HALL = {c: hall for c, _, _, hall in NEW}

# cities.json: right after Sapporo's entry, each whole and held to its outline, the box its outline's rounded outward to
# 1e-4; the outline on the 1e-5° grid.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
first = names.index("Sapporo") + 1
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
for city, slug, _, _ in NEW:
    e = entries[names.index(city)]
    whole = "whole built-up area" if city in BUILT_UP else "whole municipality"
    assert e == {"city": city, "streets": True, "district": f"{city} ({whole})", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    shape_ = outline[city]
    assert list(shape_) == ["type", "coordinates"] and shape_["type"] in ("Polygon", "MultiPolygon"), city
    assert shape(shape_).is_valid, city
    rings = shape_["coordinates"] if shape_["type"] == "MultiPolygon" else [shape_["coordinates"]]
    assert all(round(x, 5) == x for poly in rings for ring in poly for p in ring for x in p), city
    s, w, n, e_ = bounds(shape_)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each city hall lies in its own outline and in no other city's.
for city, (lat, lon) in HALL.items():
    holding = [c for c in outline if contains(outline[c], lat, lon)]
    assert holding == [city], (city, holding)
import math
for city, km2 in BUILT_UP.items():
    g = shape(outline[city])
    assert abs(g.area * 111.32 * 110.57 * math.cos(math.radians(g.centroid.y)) - km2) < 1, city
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, right after Sapporo's, at the city hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
first = cnames.index("Sapporo") + 1
assert cnames[first:first + len(NEW)] == CITIES, cnames[first:first + len(NEW)]
for city, (lat, lon) in HALL.items():
    assert counts[cnames.index(city)] == {"city": city, "country": "Japan", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: the city's PLATEAU files, held to its outline, the box the entry's; a probe cell at each city hall, whose
# cell the city's row answers.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
freevars = lambda fetch: dict(zip(fetch.__code__.co_freevars, (c.cell_contents for c in fetch.__closure__)))
for city, _, code, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["fetch"].__code__ is plateau([]).__code__ and freevars(b["fetch"])["codes"] == [code], city
    assert b["combine"] is None and b["boundary"] == outline[city] and b["credit"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
probes = json.load(open("probes.json"))
for city, (lat, lon) in HALL.items():
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-16"}, city
print("ok (the new heights rows)")

# Towns: e-Stat's census small areas of each city (its wards), merged into machi.
area = {a["city"]: a for a in AREA_SOURCES}
for city in CITIES:
    assert area[city]["source"] == city and area[city]["level"] == "machi", city
print("ok (the new towns)")
