"""python3 test_cities_japan.py — Yokohama, Kawasaki, Saitama, Nagoya, Kyoto, Kobe, Hiroshima, Fukuoka, Kitakyushu, Sendai
and Sapporo, each tiled whole (2026-12-15): e-Stat's outline, PLATEAU's heights (Kobe: Hyogo's laser survey), e-Stat's
towns; no network."""
import json
from shapely.geometry import shape
from shapely.validation import make_valid
from builder.cells import bounds, contains
from builder.area_sources import AREA_SOURCES
from builder.buildings_citygml import plateau
import builder.buildings_measured as bm
import make_tiles as mt

# City, slug, PLATEAU codes (None: Kobe), city hall; in cities.json's order after Osaka's entry.
NEW = [
    ("Yokohama", "yokohama", ["14100", "14130"], (35.451, 139.6312)),
    ("Kawasaki", "kawasaki", ["14130", "14100", "13111", "13112"], (35.5308, 139.7029)),
    ("Saitama", "saitama", ["11100"], (35.8617, 139.6455)),
    ("Nagoya", "nagoya", ["23100"], (35.1815, 136.9066)),
    ("Kyoto", "kyoto", ["26100"], (35.0116, 135.7681)),
    ("Kobe", "kobe", None, (34.6901, 135.1955)),
    ("Hiroshima", "hiroshima", ["34100"], (34.3853, 132.4553)),
    ("Fukuoka", "fukuoka", ["40130"], (33.5902, 130.4017)),
    ("Kitakyushu", "kitakyushu", ["40100"], (33.8834, 130.8752)),
    ("Sendai", "sendai", ["04100"], (38.2682, 140.8694)),
    ("Sapporo", "sapporo", ["01100"], (43.0621, 141.3544)),
]
CITIES = [c for c, _, _, _ in NEW]
HALL = {c: hall for c, _, _, hall in NEW}

# cities.json: right after Osaka's entry, each whole and held to its outline, the box its outline's rounded outward to
# 1e-4; the outline on the 1e-5° grid.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
first = names.index("Osaka") + 1
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
for city, slug, _, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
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

# Each city hall lies in its own outline and in no other new one; Yokohama and Kawasaki overlap by
# slivers only (each simplified on its own).
def holding(lat, lon):
    return [c for c in CITIES if contains(outline[c], lat, lon)]
for city, (lat, lon) in HALL.items():
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
assert make_valid(shape(outline["Yokohama"])).intersection(make_valid(shape(outline["Kawasaki"]))).area < 3e-6
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, right after Tokyo's, at the city hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
first = cnames.index("Tokyo") + 1
assert cnames[first:first + len(NEW)] == CITIES, cnames[first:first + len(NEW)]
for city, (lat, lon) in HALL.items():
    assert counts[cnames.index(city)] == {"city": city, "country": "Japan", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: PLATEAU's files of the city (and of its tiled neighbours), held to its outline, the box the entry's; Yokohama's
# and Kawasaki's rows before Tokyo's box, which reaches into both. Kobe: Hyogo's DSM less DEM on OSM's footprints.
# A probe cell at each city hall, whose cell the city's row answers.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
order = [b["city"] for b in mt.CITY_BUILDINGS]
assert order.index("Yokohama") < order.index("Kawasaki") < order.index("Tokyo")
freevars = lambda fetch: dict(zip(fetch.__code__.co_freevars, (c.cell_contents for c in fetch.__closure__)))
for city, _, codes, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    if codes:
        assert b["fetch"].__code__ is plateau([]).__code__ and freevars(b["fetch"])["codes"] == codes, city
        assert b["combine"] is None, city
    else:
        assert b["fetch"] is bm.kobe and b["combine"] == "metres", city
    assert b["boundary"] == outline[city] and b["credit"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
probes = json.load(open("probes.json"))
for city, (lat, lon) in HALL.items():
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-15",
                                           **({"combine": True} if city == "Kobe" else {})}, city
print("ok (the new heights rows)")

# Towns: e-Stat's census small areas of each city's wards, merged into machi, as Tokyo's and Osaka's.
area = {a["city"]: a for a in AREA_SOURCES}
for city in CITIES:
    assert area[city]["source"] == city and area[city]["level"] == "machi", city
print("ok (the new towns)")

# Hyogo's sheets: the 1:2500 sheet of a zone V point and its south-west corner (05OF892, Kobe City Hall's: the survey's
# own file starts at 76000.5, -145499.5 in 05OF891, its western neighbour), and a sheet's twelve chunks from its XYZ text.
assert bm.hyogo_sheet(78994.4, -144976.6) == ("05OF892", 78000, -145500)
assert bm.hyogo_sheet(76000.5, -145499.5) == ("05OF891", 76000, -145500)
assert bm.hyogo_sheet(76000.5, -145500.5) == ("05OF893", 76000, -147000)
assert bm.hyogo_sheet(79999.5, -146999.5) == ("05OF894", 78000, -147000)
east, north = bm.to_tm(bm.JGD2000_V, 34.6901, 135.1955)
assert abs(east - 78994.4) < 1 and abs(north + 144976.6) < 1
texts = {"dsm": b"78000.500 -144000.500 40.0\r\n78001.500 -144000.500 30.2\r\n78499.500 -145499.500 12.0\r\n",
         "dtm": b"78000.500 -144000.500 10.0\r\n78001.500 -144000.500 30.0\r\n"}
real, bm.hyogo_member = bm.hyogo_member, lambda kind, name: texts[kind]
try:
    chunks = bm.hyogo_chunks("05OF892", 78000, -145500)
finally:
    bm.hyogo_member = real
assert sorted(chunks) == [(78000 + x, -145500 + y) for x in range(0, 2000, 500) for y in range(0, 1500, 500)]
top_left = chunks[(78000, -144500)]
assert len(top_left) == 500 * 500 and top_left[0] == 300 and top_left[1] == bm.VOID and top_left[2] == bm.VOID
assert all(v == bm.VOID for v in chunks[(78000, -145500)])   # a DSM point with no DEM under it
print("ok (Hyogo's sheets)")
