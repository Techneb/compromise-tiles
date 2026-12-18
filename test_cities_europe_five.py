"""python3 test_cities_europe_five.py — more cities each tiled whole (2026-12-18, owner): French communes on IGN's BD TOPO
(two in La Réunion, through their own rows), Dutch gemeenten on 3DBAG, Flemish gemeenten on DHMV II, Spanish municipalities
on Catastro, Czech obce on ČÚZK's surface model, Austrian municipalities on the BEV's; official outlines; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.buildings_measured import austria, czechia, flanders
from builder.buildings_vector import bag3d, catastro, ign_buildings
import make_tiles as mt

# City, country, slug, landmark, the entry it follows, its heights.
NEW = [
    ('Poitiers', 'France', 'poitiers', (46.5801, 0.3412), 'Saint-Martin-de-Crau', 'ign'),
    ('Dunkerque', 'France', 'dunkerque', (51.0377, 2.3764), 'Poitiers', 'ign'),
    ('Quimper', 'France', 'quimper', (47.9965, -4.1019), 'Dunkerque', 'ign'),
    ('Saint-Nazaire', 'France', 'saint-nazaire', (47.2733, -2.2139), 'Quimper', 'ign'),
    ('Chambéry', 'France', 'chambery', (45.5665, 5.9207), 'Saint-Nazaire', 'ign'),
    ('Vannes', 'France', 'vannes', (47.6584, -2.7609), 'Chambéry', 'ign'),
    ('Valenciennes', 'France', 'valenciennes', (50.3578, 3.5241), 'Vannes', 'ign'),
    ('Saint-Denis (La Réunion)', 'France', 'saint-denis-la-reunion', (-20.8794, 55.4478), 'Valenciennes', 'ign_row'),
    ('Saint-Pierre (La Réunion)', 'France', 'saint-pierre-la-reunion', (-21.3418, 55.4778), 'Saint-Denis (La Réunion)', 'ign_row'),
    ("'s-Hertogenbosch", 'Netherlands', 's-hertogenbosch', (51.6886, 5.3036), 'Leiden', 'bag3d'),
    ('Amersfoort', 'Netherlands', 'amersfoort', (52.1561, 5.3878), "'s-Hertogenbosch", 'bag3d'),
    ('Leeuwarden', 'Netherlands', 'leeuwarden', (53.2012, 5.7999), 'Amersfoort', 'bag3d'),
    ('Alkmaar', 'Netherlands', 'alkmaar', (52.6324, 4.7534), 'Leeuwarden', 'bag3d'),
    ('Leuven', 'Belgium', 'leuven', (50.8789, 4.701), 'Ghent', 'flanders'),
    ('Mechelen', 'Belgium', 'mechelen', (51.0279, 4.4801), 'Leuven', 'flanders'),
    ('Ostend', 'Belgium', 'ostend', (51.23, 2.92), 'Mechelen', 'flanders'),
    ('Hasselt', 'Belgium', 'hasselt', (50.9307, 5.3378), 'Ostend', 'flanders'),
    ('Kortrijk', 'Belgium', 'kortrijk', (50.828, 3.2649), 'Hasselt', 'flanders'),
    ('A Coruña', 'Spain', 'a-coruna', (43.3713, -8.396), 'Granada', 'catastro'),
    ('Santiago de Compostela', 'Spain', 'santiago-de-compostela', (42.8805, -8.5457), 'A Coruña', 'catastro'),
    ('Santander', 'Spain', 'santander', (43.4623, -3.81), 'Santiago de Compostela', 'catastro'),
    ('Oviedo', 'Spain', 'oviedo', (43.3614, -5.8494), 'Santander', 'catastro'),
    ('Salamanca', 'Spain', 'salamanca', (40.965, -5.664), 'Oviedo', 'catastro'),
    ('Burgos', 'Spain', 'burgos', (42.3408, -3.6997), 'Salamanca', 'catastro'),
    ('Cádiz', 'Spain', 'cadiz', (36.5297, -6.2925), 'Burgos', 'catastro'),
    ('Tarragona', 'Spain', 'tarragona', (41.117, 1.255), 'Cádiz', 'catastro'),
    ('Santa Cruz de Tenerife', 'Spain', 'santa-cruz-de-tenerife', (28.4682, -16.2546), 'Tarragona', 'catastro'),
    ('Ostrava', 'Czechia', 'ostrava', (49.8355, 18.2925), 'Brno', 'czechia'),
    ('Plzeň', 'Czechia', 'plzen', (49.7475, 13.3776), 'Ostrava', 'czechia'),
    ('Olomouc', 'Czechia', 'olomouc', (49.5938, 17.2509), 'Plzeň', 'czechia'),
    ('České Budějovice', 'Czechia', 'ceske-budejovice', (48.9745, 14.4743), 'Olomouc', 'czechia'),
]
FETCH = {"bag3d": bag3d, "flanders": flanders, "catastro": catastro, "czechia": czechia, "austria": austria, "ign_row": ign_buildings}
COMBINE = {"flanders", "czechia", "austria"}

# cities.json: each whole, after its neighbour, held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, country, slug, _, after, _ in NEW:
    e = entries[names.index(city)]
    assert names.index(city) == names.index(after) + 1, city
    word = "commune" if country == "France" else "municipality"
    assert e == {"city": city, "streets": True, "district": f"{city} (whole {word})", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    assert shape(outline[city]).is_valid, city
    s, w, n, e_ = bounds(outline[city])
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each landmark lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, _, _, (lat, lon), _, _ in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the entries and outlines)")

counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, country, _, (lat, lon), after, _ in NEW:
    assert cnames.index(city) == cnames.index(after) + 1, city
    assert counts[cnames.index(city)] == {"city": city, "country": country, "lat": lat, "lon": lon}, city
print("ok (the counts)")

# Heights: metropolitan France through IGN with no row; every other city one row, held to its outline, its box the
# entry's, its probe at the landmark.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
for city, _, _, (lat, lon), _, kind in NEW:
    source = mt.building_source(mt.cells_in(lat, lon, lat, lon)[0])
    if kind == "ign":
        assert city not in row and source == "IGN" and f"buildings/{city}" not in probes, city
        continue
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city], city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert b["fetch"] is FETCH[kind] and b["combine"] == ("metres" if kind in COMBINE else None), city
    assert mt.CREDIT[city] == city and source == city, city
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-18",
                                           **({"combine": True} if kind in COMBINE else {})}, city
print("ok (the heights rows)")
