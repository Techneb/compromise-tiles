"""python3 test_neighbours_europe.py — the ten municipalities beside Barcelona, Madrid, Lisbon, Milan and Amsterdam, each
tiled whole by its own entry (owner, 2026-12-09), and their heights rows; no network."""
import json
from builder.cells import bounds, contains, in_france
from builder.buildings_vector import catastro_focus
import make_tiles as mt

# city: (parent, slug, town hall)
NEIGHBOURS = {
    "L'Hospitalet de Llobregat": ("Barcelona", "lhospitalet-de-llobregat", (41.3597, 2.0997)),
    "Badalona": ("Barcelona", "badalona", (41.45, 2.2475)),
    "Getafe": ("Madrid", "getafe", (40.3083, -3.7327)),
    "Alcobendas": ("Madrid", "alcobendas", (40.5375, -3.6365)),
    "Almada": ("Lisbon", "almada", (38.6797, -9.1574)),
    "Oeiras": ("Lisbon", "oeiras", (38.691, -9.3108)),
    "Sesto San Giovanni": ("Milan", "sesto-san-giovanni", (45.5355, 9.2341)),
    "Monza": ("Milan", "monza", (45.5847, 9.2741)),
    "Amstelveen": ("Amsterdam", "amstelveen", (52.3027, 4.8592)),
    "Haarlem": ("Amsterdam", "haarlem", (52.3812, 4.6363)),
}
COUNTRY = {"Barcelona": "Spain", "Madrid": "Spain", "Lisbon": "Portugal", "Milan": "Italy", "Amsterdam": "Netherlands"}

# cities.json: each entry right after its parent's (or after the siblings before it), whole, held to its outline. Each
# box holds its outline, rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
for city, (parent, slug, _) in NEIGHBOURS.items():
    siblings = [c for c, (p, _, _) in NEIGHBOURS.items() if p == parent]
    first = names.index(parent) + 1
    assert names[first:first + len(siblings)] == siblings, (city, names[first:first + len(siblings)])
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    shape = json.load(open(e["boundary"]))
    assert list(shape) == ["type", "coordinates"] and shape["type"] == "Polygon", city
    s, w, n, e_ = bounds(shape)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city
    assert all(round(x, 4) == x for x in box), city

# Each town hall lies in its own outline and in no other new one. Two lie in their parent's tiled outline too: Lisbon's
# and Milan's "+ the old core" reach across the Tagus into Almada and over Milan's line into Sesto San Giovanni (cells
# tiled before those cities became whole); Milan's own Comune outline (its heights row's) does not hold Sesto's.
outline = lambda city: json.load(open(entries[names.index(city)]["boundary"]))
in_parent = {"Almada", "Sesto San Giovanni"}
for city, (parent, _, (lat, lon)) in NEIGHBOURS.items():
    assert [c for c in NEIGHBOURS if contains(outline(c), lat, lon)] == [city], city
    assert contains(outline(parent), lat, lon) == (city in in_parent), city
assert not contains(json.load(open("boundaries/milan.geojson")), *NEIGHBOURS["Sesto San Giovanni"][2])

# counts-cities.json: one line each, right after its parent's (and the siblings before it), at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, (parent, _, (lat, lon)) in NEIGHBOURS.items():
    siblings = [c for c, (p, _, _) in NEIGHBOURS.items() if p == parent]
    first = cnames.index(parent) + 1
    assert cnames[first:first + len(siblings)] == siblings, city
    assert counts[cnames.index(city)] == {"city": city, "country": COUNTRY[parent], "lat": lat, "lon": lon}, city

# Heights: Catastro (national but for the Basque Country and Navarre) for the four Spanish ones, 3DBAG (national) for
# the two Dutch ones, each its own row held to its outline, so the app credits each by name. Lisbon's and Milan's
# neighbours have no measured source wired: no city row (IGN's box, which reaches Milan, answers nothing there: OSM).
at = lambda lat, lon: mt.building_source(mt.cells_in(lat, lon, lat, lon)[0])
fetch = {"L'Hospitalet de Llobregat": mt.catastro, "Badalona": mt.catastro, "Getafe": mt.catastro,
         "Alcobendas": mt.catastro, "Amstelveen": mt.bag3d, "Haarlem": mt.bag3d}
for city, (parent, slug, (lat, lon)) in NEIGHBOURS.items():
    assert at(lat, lon) == (city if city in fetch else "IGN" if in_france(lat, lon) else "OSM"), (city, at(lat, lon))
for city, f in fetch.items():
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["fetch"] is f and row["boundary"] == outline(city) and row["combine"] is None and row["credit"] is None, city
    s, w, n, e = bounds(outline(city))
    assert row["lat"][0] <= s and row["lon"][0] <= w and n <= row["lat"][1] and e <= row["lon"][1], city
assert len([b for b in mt.CITY_BUILDINGS if b["city"] in fetch]) == len(fetch)
# Barcelona's and Amsterdam's rows hold no outline: the neighbours' rows come first, so a neighbour's cell inside the
# parent's box reads the neighbour, and the parent's own cells beside it still read the parent.
assert at(41.3597, 2.0997) == "L'Hospitalet de Llobregat" and at(41.4380, 2.2290) == "Badalona"
# 41.4300, 2.2150 (in Badalona's box) read Barcelona's row until 2026-12-10; it is Sant Adrià de Besòs's, its own row since.
assert at(41.4300, 2.2150) == "Sant Adrià de Besòs" and at(41.3870, 2.1700) == "Barcelona"
assert at(52.2950, 4.8800) == "Amstelveen" and at(52.3300, 4.8700) == "Amsterdam" == at(52.3730, 4.8920)   # Buitenveldert, in Amstelveen's box
assert at(40.4169, -3.7035) == "Madrid" and at(40.3300, -3.7100) == "Madrid"   # Villaverde, in Getafe's box

# Catastro loads a municipality once, clipped to the box it is first asked for. Rows whose boxes overlap share one box
# (the union of every row's box reached through an overlap), whichever cell comes first: Madrid's, Getafe's and
# Alcobendas's; Barcelona's, L'Hospitalet's and Badalona's. A row alone keeps its own padded box.
rows = mt.CITY_BUILDINGS
box = lambda city: next((b["lat"][0], b["lon"][0], b["lat"][1], b["lon"][1]) for b in rows if b["city"] == city)
holds = lambda outer, inner: outer[0] <= inner[0] and outer[1] <= inner[1] and inner[2] <= outer[2] and inner[3] <= outer[3]
madrid = catastro_focus(rows, 40.4169, -3.7035)
assert madrid == catastro_focus(rows, 40.3083, -3.7327) == catastro_focus(rows, 40.2700, -3.6500) == catastro_focus(rows, 40.5375, -3.6365)
assert all(holds(madrid, box(c)) for c in ("Madrid", "Getafe", "Alcobendas"))
barcelona = catastro_focus(rows, 41.3870, 2.1700)
assert barcelona == catastro_focus(rows, 41.4300, 2.2150) == catastro_focus(rows, 41.4900, 2.2600) == catastro_focus(rows, 41.3500, 2.0900)
assert all(holds(barcelona, box(c)) for c in ("Barcelona", "L'Hospitalet de Llobregat", "Badalona"))
seville = catastro_focus(rows, 37.3891, -5.9845)
assert holds(seville, box("Seville")) and not holds(box("Seville"), seville) and seville == mt.padded(box("Seville"), 300)
assert catastro_focus(rows, 48.8566, 2.3522) is None
print("ok (neighbours of Barcelona, Madrid, Lisbon, Milan and Amsterdam)")
