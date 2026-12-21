"""python3 test_cities_south.py — Sunshine Coast, Durban and Pretoria (2026-12-21, owner: the southern summer). Sunshine
Coast is its built-up area (the ABS Urban Centre, ASGS 2021) on Queensland's generated outlines; Durban and Pretoria are
Stats SA's Census 2011 main places (Durban, Umhlanga and Westville; Pretoria and Centurion) on OSM's heights. No network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
import make_tiles as mt

# City, slug, country, the row's fetch (None: OSM's alone), the district's words, city hall; in cities.json's order.
NEW = [
    ("Sunshine Coast", "sunshine-coast", "Australia", mt.queensland, "whole built-up area", (-26.654, 153.092)),
    ("Durban", "durban", "South Africa", None, "Durban, Umhlanga and Westville", (-29.8587, 31.0218)),
    ("Pretoria", "pretoria", "South Africa", None, "Pretoria and Centurion", (-25.7461, 28.1881)),
]
CITIES = [c for c, *_ in NEW]

# cities.json: each held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
assert all(names.count(c) == 1 for c in CITIES)
first = names.index(CITIES[0])
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, slug, _, _, words, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "overture": True, "district": f"{city} ({words})", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    g = outline[city]
    assert shape(g).is_valid, city
    s, w, n, e_ = bounds(g)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each city hall lies in its own outline and in no other tiled one (Pretoria's beside Johannesburg's).
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, *_, (lat, lon) in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
# Pretoria's outline and Johannesburg's do not overlap.
assert shape(outline["Pretoria"]).intersection(shape(outline["Johannesburg"])).area < 1e-6
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, at the city hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, _, country, *_, (lat, lon) in NEW:
    assert cnames.count(city) == 1 and counts[cnames.index(city)] == {"city": city, "country": country, "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: Sunshine Coast's row, the box the entry's, held to its outline, the city hall's cell asking it, a probe there;
# Durban and Pretoria stay OSM's, with no probe.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
cell = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
for city, _, _, fetch, _, (lat, lon) in NEW:
    if fetch is None:
        assert city not in row and mt.building_source(cell(lat, lon)) == "OSM" and f"buildings/{city}" not in probes, city
        continue
    b, e = row[city], entries[names.index(city)]
    assert b["fetch"] is fetch and b["boundary"] == outline[city] and b["combine"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(cell(lat, lon)) == city and city in mt.SURVEY, city
    assert probes[f"buildings/{city}"] == {"key": cell(lat, lon).key, "picked": "2026-12-21"}, city
print("ok (the new heights rows)")
