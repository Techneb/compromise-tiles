"""python3 test_cities_france_small.py — more French communes, each tiled whole on IGN's BD TOPO (2026-12-21):
outlines from the Etalab geo API (IGN Admin Express); no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains, in_france

# Commune, slug, its mairie; appended in this order after Exeter.
NEW = [
    ('Narbonne', 'narbonne', (43.1839, 3.0038)),
    ('Meaux', 'meaux', (48.9584, 2.878)),
    ('Castres', 'castres', (43.6037, 2.2419)),
    ('Torcy', 'torcy', (48.8494, 2.6526)),
    ('Sélestat', 'selestat', (48.2592, 7.4541)),
    ('Le Pecq', 'le-pecq', (48.8974, 2.1063)),
    ('Montesson', 'montesson', (48.9086, 2.1497)),
    ('Figeac', 'figeac', (44.61, 2.0348)),
    ('Grenade', 'grenade', (43.77, 1.2955)),
    ('Jouy-en-Josas', 'jouy-en-josas', (48.7647, 2.1686)),
    ("Castelnau-d'Estrétefonds", 'castelnau-d-estretefonds', (43.7838, 1.3577)),
    ('Nègrepelisse', 'negrepelisse', (44.0754, 1.522)),
    ('Saint-Mathieu-de-Tréviers', 'saint-mathieu-de-treviers', (43.7694, 3.8642)),
    ('Bièvres', 'bievres', (48.7542, 2.2152)),
    ('Les Molières', 'les-molieres', (48.673, 2.0696)),
    ('Dieupentale', 'dieupentale', (43.862, 1.2694)),
    ('Giroussens', 'giroussens', (43.7635, 1.7742)),
    ('Triguères', 'trigueres', (47.9394, 2.9847)),
    ('Kogenheim', 'kogenheim', (48.3371, 7.5414)),
    ('Berry-Bouy', 'berry-bouy', (47.1108, 2.2904)),
    ('Técou', 'tecou', (43.8437, 1.9491)),
    ('Castelnau-de-Montmiral', 'castelnau-de-montmiral', (43.9656, 1.8201)),
    ('Bruch', 'bruch', (44.2048, 0.4108)),
    ('Montalzat', 'montalzat', (44.2072, 1.4979)),
    ('Montaut', 'montaut', (43.3561, 1.2957)),
    ('Bolsenheim', 'bolsenheim', (48.4198, 7.6087)),
    ('Anzême', 'anzeme', (46.2676, 1.8645)),
    ('Cronat', 'cronat', (46.7215, 3.6845)),
    ('Rouvroy', 'rouvroy', (49.8542, 3.3181)),
    ('Saint-Michel-de-Volangis', 'saint-michel-de-volangis', (47.148, 2.4892)),
    ('Brunoy', 'brunoy', (48.6979, 2.5044)),   # 2026-12-31, for its neighbours' bar
    ('Gaillac', 'gaillac', (43.9018, 1.8967)),   # 2027-01-01, for a neighbour's bar
    ('Lisle-sur-Tarn', 'lisle-sur-tarn', (43.8527, 1.8108)),   # 2027-01-01, for a neighbour's bar
    ('Noé', 'noe', (43.3552, 1.2753)),   # 2027-01-01, for a neighbour's bar
    ('Graulhet', 'graulhet', (43.7598, 1.9889)),   # 2027-01-01, for a neighbour's bar
    ('Morcourt', 'morcourt', (49.8754, 3.3228)),   # 2027-01-01, for a neighbour's bar
    ('Bouloc', 'bouloc', (43.7814, 1.4052)),   # 2027-01-02, for a neighbour's bars
]

# Every cell keeps its buildings: a bar there that OSM lacks is what a search finds (2027-01-01).
EVERY_CELL = {"Castelnau-d'Estrétefonds", 'Bouloc', 'Graulhet', 'Lisle-sur-Tarn', 'Noé'}

entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
assert names[names.index("Exeter") + 1:names.index("Exeter") + 1 + len(NEW)] == [c for c, _, _ in NEW]
for city, slug, (lat, lon) in NEW:
    e = entries[names.index(city)]
    assert names.count(city) == 1, city
    assert e == {"city": city, "streets": True, "district": f"{city} (whole commune)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson", **({"every_cell": True} if city in EVERY_CELL else {})}, city
    assert shape(outline[city]).is_valid and in_france(lat, lon), city
    s, w, n, e_ = bounds(outline[city])
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city


def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]


for city, _, (lat, lon) in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the entries and outlines)")

counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, _, (lat, lon) in NEW:
    assert cnames.count(city) == 1 and counts[cnames.index(city)] == {"city": city, "country": "France", "lat": lat, "lon": lon}, city
print("ok (the counts)")

# The bar that searches in Mandres-les-Roses and Villecresnes find had no tile (2026-12-31).
assert holding(48.706947, 2.527391) == ['Brunoy']
# The spots searches in Castelnau-d'Estrétefonds, Técou, Montaut and Rouvroy find, each by a wall, had no buildings (2027-01-01).
assert holding(43.78699, 1.33983) == ["Castelnau-d'Estrétefonds"]
assert holding(43.90020, 1.89664) == ['Gaillac'] and holding(43.85270, 1.80981) == ['Lisle-sur-Tarn']
assert holding(43.35446, 1.27441) == ['Noé']
assert holding(43.76591, 1.99375) == ['Graulhet'] and holding(49.87556, 3.32309) == ['Morcourt']
assert holding(43.77739, 1.40554) == ['Bouloc'] and holding(43.78031, 1.40534) == ['Bouloc']   # Castelnau's, 4 km out (2027-01-02)
