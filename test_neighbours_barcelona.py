"""python3 test_neighbours_barcelona.py — thirteen municipalities of Barcelona's ring and three cities beyond it (Sabadell,
Terrassa, Mataró), each tiled whole by its own entry (owner, 2026-12-13), and their Catastro heights rows; no network."""
import json
from shapely.geometry import shape
from shapely.validation import make_valid
from builder.cells import bounds, contains
from builder.buildings_vector import catastro_focus
import make_tiles as mt

# The entry each group follows in cities.json and counts-cities.json: the ring after Barcelona's 2026-12-10 neighbours,
# the three cities after the ring. City, slug, town hall.
GROUPS = {
    "Sant Adrià de Besòs": [
        ("Sant Boi de Llobregat", "sant-boi-de-llobregat", (41.3476, 2.0432)),
        ("El Prat de Llobregat", "el-prat-de-llobregat", (41.3308, 2.093)),
        ("Viladecans", "viladecans", (41.316, 2.0201)),
        ("Castelldefels", "castelldefels", (41.2801, 1.9767)),
        ("Gavà", "gava", (41.304, 1.9989)),
        ("Sant Feliu de Llobregat", "sant-feliu-de-llobregat", (41.3808, 2.0449)),
        ("Sant Joan Despí", "sant-joan-despi", (41.3678, 2.055)),
        ("Sant Just Desvern", "sant-just-desvern", (41.3861, 2.0756)),
        ("Molins de Rei", "molins-de-rei", (41.4136, 2.0161)),
        ("Sant Cugat del Vallès", "sant-cugat-del-valles", (41.4706, 2.0852)),
        ("Cerdanyola del Vallès", "cerdanyola-del-valles", (41.491, 2.1407)),
        ("Ripollet", "ripollet", (41.4965, 2.1534)),
        ("Montcada i Reixac", "montcada-i-reixac", (41.48, 2.1872))],
    "Montcada i Reixac": [
        ("Sabadell", "sabadell", (41.5463, 2.1085)),
        ("Terrassa", "terrassa", (41.5632, 2.0101)),
        ("Mataró", "mataro", (41.5398, 2.4449))],
}
NEW = {city: (slug, hall) for items in GROUPS.values() for city, slug, hall in items}
RING = [c for c, _, _ in GROUPS["Sant Adrià de Besòs"]]
TILED = ["Barcelona", "L'Hospitalet de Llobregat", "Badalona", "Santa Coloma de Gramenet", "Cornellà de Llobregat",
         "Esplugues de Llobregat", "Sant Adrià de Besòs"]

# cities.json: each group right after the entry it follows, each entry whole and held to its outline; each box holds its
# outline, rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for after, items in GROUPS.items():
    first = names.index(after) + 1
    assert names[first:first + len(items)] == [c for c, _, _ in items], (after, names[first:first + len(items)])
for city, (slug, _) in NEW.items():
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
# Montcada i Reixac keeps its exclave to the north (ICGC draws it as a ring outside the shell), a polygon of its own.
assert outline["Montcada i Reixac"]["type"] == "MultiPolygon" and len(outline["Montcada i Reixac"]["coordinates"]) == 2

# Each town hall lies in its own outline and in no other tiled one (Barcelona, its tiled neighbours, the other new ones).
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, (_, (lat, lon)) in NEW.items():
    assert holding(lat, lon) == [city], (city, holding(lat, lon))

# No new outline overlaps a tiled one by more than 3e-6 deg² (two surveys' lines meeting): where Barcelona's tiled
# outline (OpenStreetMap's) reached in further (El Prat, Sant Cugat, Cerdanyola, Montcada), the new one was cut by it.
def meet(a, b):
    (s1, w1, n1, e1), (s2, w2, n2, e2) = bounds(a), bounds(b)
    return s1 <= n2 and s2 <= n1 and w1 <= e2 and w2 <= e1
solid = lambda city: make_valid(shape(outline[city]))
for city in NEW:
    for other in outline:
        if other != city and meet(outline[city], outline[other]):
            assert solid(city).intersection(solid(other)).area < 3e-6, (city, other)
assert all(t in outline for t in TILED)
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, right after the entry the group follows, at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for after, items in GROUPS.items():
    first = cnames.index(after) + 1
    assert cnames[first:first + len(items)] == [c for c, _, _ in items], after
    for city, _, (lat, lon) in items:
        assert counts[cnames.index(city)] == {"city": city, "country": "Spain", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

