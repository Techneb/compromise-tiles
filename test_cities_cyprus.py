"""python3 test_cities_cyprus.py — Nicosia, Limassol, Larnaca and Paphos tiled whole (2026-12-18, owner): the Department
of Lands and Surveys' municipalities (August 2024), Nicosia's cut at the buffer zone; the department's INSPIRE buildings,
roof height else floors × 3 m. No network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
import builder.buildings_table as bt
import make_tiles as mt

# City, slug, city hall; in cities.json's order.
NEW = [
    ("Nicosia", "nicosia", (35.1735, 33.3657)),
    ("Limassol", "limassol", (34.6748, 33.0439)),
    ("Larnaca", "larnaca", (34.913, 33.6375)),
    ("Paphos", "paphos", (34.774, 32.4229)),
]
CITIES = [c for c, *_ in NEW]

# cities.json: each whole and held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
assert all(names.count(c) == 1 for c in CITIES)
first = names.index(CITIES[0])
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, slug, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "overture": True, "district": f"{city} (whole city)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    g = outline[city]
    assert shape(g).is_valid, city
    s, w, n, e_ = bounds(g)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each city hall lies in its own outline and in no other tiled one; north Nicosia (the Selimiye Mosque) in none.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, _, (lat, lon) in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
assert holding(35.1765, 33.3642) == [], holding(35.1765, 33.3642)
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, at the city hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, _, (lat, lon) in NEW:
    assert cnames.count(city) == 1 and counts[cnames.index(city)] == {"city": city, "country": "Cyprus", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: a row each on the DLS layer, named after the city, the box the entry's, held to its outline; the city hall's
# cell asks it, and a probe cell sits there.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
spot = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
for city, _, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["fetch"] is bt.cyprus_dls and b["combine"] is None and mt.CREDIT[city] == city, city
    assert b["boundary"] == outline[city], city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(spot(lat, lon)) == city, city
    assert probes[f"buildings/{city}"] == {"key": spot(lat, lon).key, "picked": "2026-12-18"}, city
assert mt.building_source(spot(35.1765, 33.3642)) != "Nicosia"

# The layer's roof height in metres, else its floor count × 3 m.
asked = []
def fake_arcgis(url, rect, fields, **k):
    asked.append((url, fields))
    ring = [[33.0440, 34.6745], [33.0441, 34.6745], [33.0441, 34.6746], [33.0440, 34.6745]]
    return [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]}, "properties": p}
            for p in ({"H_ROOF_A_1": 26.27, "FLOOR_QTY": 9}, {"H_ROOF_A_1": None, "FLOOR_QTY": 4})]
real = bt.arcgis
bt.arcgis = fake_arcgis
got = bt.cyprus_dls((34.67, 33.04, 34.68, 33.05))
bt.arcgis = real
assert asked == [(bt.CYPRUS_DLS, ["H_ROOF_A_1", "FLOOR_QTY"])], asked
assert [(b["height"], b.get("floors")) for b in got] == [(26.3, None), (12.0, 4.0)], got
print("ok (the new heights rows)")
