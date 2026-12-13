"""python3 test_neighbours_zaragoza.py — the municipalities around Zaragoza, each tiled whole by its own entry (owner,
2026-12-13): the seven that border it or sit in its built-up area, and the three others of 5,000+ that touch its outline
(Alagón, La Muela, Tauste); their outlines and Catastro heights rows; no network."""
import json
from shapely.geometry import shape
from shapely.validation import make_valid
from builder.cells import _overlaps, bounds, contains, padded
from builder.buildings_vector import catastro_focus
import make_tiles as mt

# In the order they follow Zaragoza's entry in cities.json and counts-cities.json. City, slug, town hall.
NEW = [
    ("Utebo", "utebo", (41.7098, -0.9983)),
    ("Cuarte de Huerva", "cuarte-de-huerva", (41.5917, -0.9325)),
    ("La Puebla de Alfindén", "la-puebla-de-alfinden", (41.6318, -0.7512)),
    ("Cadrete", "cadrete", (41.5549, -0.9596)),
    ("María de Huerva", "maria-de-huerva", (41.5377, -0.9965)),
    ("Villanueva de Gállego", "villanueva-de-gallego", (41.7678, -0.8217)),
    ("Zuera", "zuera", (41.8683, -0.7872)),
    ("Alagón", "alagon", (41.7704, -1.1209)),
    ("La Muela", "la-muela", (41.5801, -1.1185)),
    ("Tauste", "tauste", (41.9212, -1.2554)),
]
CITIES = [c for c, _, _ in NEW]
HALL = {c: hall for c, _, hall in NEW}

# cities.json: right after Zaragoza's entry, each entry whole and held to its outline; each box holds its outline,
# rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
first = names.index("Zaragoza") + 1
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
for city, slug, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    shape_ = outline[city]
    assert list(shape_) == ["type", "coordinates"] and shape_["type"] in ("Polygon", "MultiPolygon"), city
    assert make_valid(shape(shape_)).equals(shape(shape_)) and shape(shape_).is_valid, city
    s, w, n, e_ = bounds(shape_)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city
    assert all(round(x, 4) == x for x in box), city
# Zuera and Tauste keep their exclaves, as IGEAR draws them.
assert outline["Zuera"]["type"] == "MultiPolygon" and len(outline["Zuera"]["coordinates"]) == 2
assert outline["Tauste"]["type"] == "MultiPolygon" and len(outline["Tauste"]["coordinates"]) == 2

# Each town hall lies in its own outline and in no other tiled one (Zaragoza's, the other new ones).
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, (lat, lon) in HALL.items():
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
assert holding(41.6561, -0.8773) == ["Zaragoza"]   # the Pilar

# No new outline overlaps a tiled one by more than 3e-6 deg² (two surveys' lines meeting): where Zaragoza's tiled outline
# (OpenStreetMap's) reached in further (Utebo, Cuarte de Huerva, Cadrete, María de Huerva, Villanueva de Gállego,
# La Muela), the new one was cut by it.
def meet(a, b):
    (s1, w1, n1, e1), (s2, w2, n2, e2) = bounds(a), bounds(b)
    return s1 <= n2 and s2 <= n1 and w1 <= e2 and w2 <= e1
solid = lambda city: make_valid(shape(outline[city]))
for city in CITIES:
    for other in outline:
        if other != city and meet(outline[city], outline[other]):
            assert solid(city).intersection(solid(other)).area < 3e-6, (city, other)
# Each touches Zaragoza's tiled outline (a shared line, give or take the two surveys).
for city in CITIES:
    assert solid(city).distance(solid("Zaragoza")) < 1e-4, city
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, right after Zaragoza's, at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
first = cnames.index("Zaragoza") + 1
assert cnames[first:first + len(NEW)] == CITIES, cnames[first:first + len(NEW)]
for city, (lat, lon) in HALL.items():
    assert counts[cnames.index(city)] == {"city": city, "country": "Spain", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: Catastro covers every one, each its own row held to its outline and named for its own credit.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
for city in CITIES:
    b = row[city]
    assert b["fetch"] is mt.catastro and b["boundary"] == outline[city] and b["credit"] is None and b["combine"] is None, city
    assert mt.CREDIT[city] == city
    s, w, n, e = bounds(outline[city])
    assert b["lat"][0] <= s and b["lon"][0] <= w and n <= b["lat"][1] and e <= b["lon"][1], city
at = lambda lat, lon: mt.building_source(mt.cells_in(lat, lon, lat, lon)[0])
for city, (lat, lon) in HALL.items():
    assert at(lat, lon) == city, (city, at(lat, lon))
# Zaragoza's row holds no outline, only its box, which reaches into every one: each new row comes before it, and a row
# whose box overlaps an earlier one's is the smaller. Zaragoza's own cells beside them still read Zaragoza.
order = [b["city"] for b in mt.CITY_BUILDINGS]
box = lambda b: (b["lat"][0], b["lon"][0], b["lat"][1], b["lon"][1])
area = lambda b: (b["lat"][1] - b["lat"][0]) * (b["lon"][1] - b["lon"][0])
for i, city in enumerate(CITIES):
    assert order.index(city) < order.index("Zaragoza"), city
    for other in CITIES:
        if order.index(other) < order.index(city) and _overlaps(box(row[other]), box(row[city])):
            assert area(row[other]) <= area(row[city]), (other, city)
assert at(41.6561, -0.8773) == "Zaragoza" and at(41.7200, -1.0300) == "Zaragoza"   # the Pilar; Casetas, in Utebo's box
assert at(41.6000, -0.9450) == "Zaragoza"   # Valdespartera's south, in Cuarte de Huerva's box
assert len(set(order)) == len(order)
# Catastro: every new box joins Zaragoza's load box (catastro_focus), which grows from Zaragoza's own box, padded, to
# the union of the eleven, Tauste's and Zuera's to the north, La Muela's and Tauste's to the west, María de Huerva's to
# the south.
rows = mt.CITY_BUILDINGS
zaragoza = catastro_focus(rows, 41.6561, -0.8773)
for city, (lat, lon) in HALL.items():
    assert catastro_focus(rows, lat, lon) == zaragoza, city
    b = row[city]
    assert zaragoza[0] <= b["lat"][0] and zaragoza[1] <= b["lon"][0] and b["lat"][1] <= zaragoza[2] and b["lon"][1] <= zaragoza[3]
own = padded(box(row["Zaragoza"]), 300)
assert zaragoza[0] < own[0] and zaragoza[1] < own[1] and zaragoza[2] > own[2] and zaragoza[3] > own[3]
assert zaragoza[2] - zaragoza[0] < 0.65 and zaragoza[3] - zaragoza[1] < 0.8
print("ok (the new heights rows)")
