"""python3 test_cities_europe_six.py — more cities each tiled whole (2026-12-18, owner, round 6): French communes on IGN's
BD TOPO, Dutch gemeenten on 3DBAG, Spanish municipalities on Catastro, Czech obce on ČÚZK's surface model, Austrian
municipalities on the BEV's, Portuguese ones on DGT's lidar behind a login (Funchal on OpenStreetMap alone); official
outlines; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.buildings_measured import austria, czechia, portugal
from builder.buildings_vector import bag3d, catastro
import make_tiles as mt

# City, country, slug, landmark, the entry it follows, its heights.
NEW = [
    ('Zwolle', 'Netherlands', 'zwolle', (52.5125, 6.0944), 'Alkmaar', 'bag3d'),
    ('Enschede', 'Netherlands', 'enschede', (52.2215, 6.8937), 'Zwolle', 'bag3d'),
    ('Dordrecht', 'Netherlands', 'dordrecht', (51.8107, 4.6617), 'Enschede', 'bag3d'),
    ('León', 'Spain', 'leon', (42.5987, -5.5671), 'Santa Cruz de Tenerife', 'catastro'),
    ('Almería', 'Spain', 'almeria', (36.8403, -2.468), 'León', 'catastro'),
    ('Jerez de la Frontera', 'Spain', 'jerez-de-la-frontera', (36.6866, -6.1372), 'Almería', 'catastro'),
    ('Girona', 'Spain', 'girona', (41.9831, 2.8249), 'Jerez de la Frontera', 'catastro'),
    ('Castellón de la Plana', 'Spain', 'castellon-de-la-plana', (39.9864, -0.0513), 'Girona', 'catastro'),
    ('Cartagena', 'Spain', 'cartagena', (37.6, -0.9819), 'Castellón de la Plana', 'catastro'),
    ('Elche', 'Spain', 'elche', (38.2669, -0.6984), 'Alicante', 'catastro'),
    ('Liberec', 'Czechia', 'liberec', (50.7699, 15.0584), 'České Budějovice', 'czechia'),
    ('Hradec Králové', 'Czechia', 'hradec-kralove', (50.2092, 15.8328), 'Liberec', 'czechia'),
    ('Klagenfurt', 'Austria', 'klagenfurt', (46.6247, 14.3053), 'Innsbruck', 'austria'),
    ('Villach', 'Austria', 'villach', (46.6145, 13.846), 'Klagenfurt', 'austria'),
    ('Wels', 'Austria', 'wels', (48.1575, 14.0289), 'Villach', 'austria'),
    ('Braga', 'Portugal', 'braga', (41.5503, -8.42), 'Matosinhos', 'dgt'),
    ('Coimbra', 'Portugal', 'coimbra', (40.2111, -8.4292), 'Braga', 'dgt'),
    ('Faro', 'Portugal', 'faro', (37.0154, -7.9351), 'Oeiras', 'dgt'),
    ('Funchal', 'Portugal', 'funchal', (32.6497, -16.9086), 'Faro', 'osm'),
]
FETCH = {"bag3d": bag3d, "catastro": catastro, "czechia": czechia, "austria": austria, "dgt": portugal}
COMBINE = {"czechia", "austria", "dgt"}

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

# Heights: France through IGN and Funchal through OpenStreetMap, with no row; every other city one row, held to its outline, its box the
# entry's, its probe at the landmark. DGT's rows (Braga, Coimbra, Faro) pass the cell on to OSM without the login (no login here).
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
for city, _, _, (lat, lon), _, kind in NEW:
    source = mt.building_source(mt.cells_in(lat, lon, lat, lon)[0])
    if kind in ("ign", "osm"):
        assert city not in row and source == {"ign": "IGN", "osm": "OSM"}[kind] and f"buildings/{city}" not in probes, city
        continue
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city], city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert b["fetch"] is FETCH[kind] and b["combine"] == ("metres" if kind in COMBINE else None), city
    assert mt.CREDIT[city] == city and source == ("OSM" if kind == "dgt" else city), city
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-18",
                                           **({"combine": True} if kind in COMBINE else {})}, city
# Elche's row comes before Alicante's, whose box reaches into it.
order = [b["city"] for b in mt.CITY_BUILDINGS]
assert "Elche" not in row or order.index("Elche") < order.index("Alicante")
print("ok (the heights rows)")
