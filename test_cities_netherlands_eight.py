"""python3 test_cities_netherlands_eight.py — Groningen, Tilburg, Almere, Breda, Nijmegen, Arnhem, Maastricht and Leiden,
each tiled whole as its municipality (2026-12-16), the way Haarlem is: CBS's Wijken en buurten 2025 outline, 3DBAG's
heights; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.buildings_vector import bag3d
import make_tiles as mt

# In the order they follow Utrecht's entry in cities.json, counts-cities.json, probes.json and the heights rows.
# City, slug, town hall.
NEW = [
    ("Groningen", "groningen", (53.2186, 6.5679)),
    ("Tilburg", "tilburg", (51.5587, 5.0846)),
    ("Almere", "almere", (52.3712, 5.2194)),
    ("Breda", "breda", (51.5888, 4.7759)),
    ("Nijmegen", "nijmegen", (51.8467, 5.8655)),
    ("Arnhem", "arnhem", (51.9808, 5.9110)),
    ("Maastricht", "maastricht", (50.8516, 5.6907)),
    ("Leiden", "leiden", (52.1587, 4.4930)),
]
CITIES = [c for c, _, _ in NEW]
HALL = {c: hall for c, _, hall in NEW}

def after(names, anchor):
    first = names.index(anchor) + 1
    return names[first:first + len(NEW)]

# cities.json: each whole and held to its outline, the box its outline's rounded outward to 1e-4; the outline one
# polygon on the 1e-5° grid.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
assert after(names, "Utrecht") == CITIES, after(names, "Utrecht")
for city, slug, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    shape_ = outline[city]
    assert list(shape_) == ["type", "coordinates"] and shape_["type"] == "Polygon", city
    assert shape(shape_).is_valid, city
    assert all(round(x, 5) == x for ring in shape_["coordinates"] for p in ring for x in p), city
    s, w, n, e_ = bounds(shape_)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city
    assert all(round(x, 4) == x for x in box), city

# Each town hall lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, (lat, lon) in HALL.items():
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
assert after(cnames, "Utrecht") == CITIES, after(cnames, "Utrecht")
for city, (lat, lon) in HALL.items():
    assert counts[cnames.index(city)] == {"city": city, "country": "Netherlands", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: 3DBAG, a row each after Utrecht's, named after the city, held to its outline, its box the entry's; the town
# hall's cell is the city's, with a probe there.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
order = [b["city"] for b in mt.CITY_BUILDINGS]
assert after(order, "Utrecht") == CITIES, after(order, "Utrecht")
for city, _, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["fetch"] is bag3d and b["boundary"] == outline[city] and b["credit"] is None and b["combine"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.CREDIT[city] == city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
probes = json.load(open("probes.json"))
assert after(list(probes), "buildings/Utrecht") == [f"buildings/{c}" for c in CITIES]
for city, (lat, lon) in HALL.items():
    assert probes[f"buildings/{city}"]["key"] == f"{int(lat * 500)},{int(lon * 500)}", city
    assert probes[f"buildings/{city}"]["licence"] == probes["buildings/Utrecht"]["licence"], city
print("ok (the new heights rows)")
