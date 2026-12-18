"""python3 test_cities_europe_seven_w.py — more Western European cities, each tiled whole (2026-12-18, owner, europe-7w):
French communes on IGN's BD TOPO, Spanish municipalities on Catastro, Bruges on DHMV II, Mons on Wallonia's LoD1, Udine on
the Region's CTRN, German Gemeinden on their state's LoD2, English districts on the Environment Agency's lidar; official
outlines; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.buildings_measured import flanders, lidar
from builder.buildings_vector import catastro
import builder.buildings_table as bt
import make_tiles as mt

# City, country, slug, point, the entry it follows, its heights.
NEW = [
    ('Chalon-sur-Saône', 'France', 'chalon-sur-saone', (46.7806, 4.8538), 'Santa Fe', 'ign'),
    ('Belfort', 'France', 'belfort', (47.6377, 6.8629), 'Chalon-sur-Saône', 'ign'),
    ('Bruges (Belgium)', 'Belgium', 'bruges-belgium', (51.2089, 3.2242), 'Belfort', 'flanders'),
    ('Mons', 'Belgium', 'mons', (50.4541, 3.9523), 'Bruges (Belgium)', 'wallonia'),
    ('Udine', 'Italy', 'udine', (46.0693, 13.2371), 'Mons', 'fvg'),
    ('Albacete', 'Spain', 'albacete', (38.9942, -1.8564), 'Udine', 'catastro'),
    ('Lleida', 'Spain', 'lleida', (41.6167, 0.6222), 'Albacete', 'catastro'),
    ('Alcalá de Henares', 'Spain', 'alcala-de-henares', (40.4821, -3.36), 'Lleida', 'catastro'),
    ('Lugo', 'Spain', 'lugo', (43.0099, -7.556), 'Alcalá de Henares', 'catastro'),
    ('Torrevieja', 'Spain', 'torrevieja', (37.9787, -0.6822), 'Lugo', 'catastro'),
    ('Marbella', 'Spain', 'marbella', (36.5154, -4.8858), 'Torrevieja', 'catastro'),
    ('Jaén', 'Spain', 'jaen', (37.7692, -3.7903), 'Marbella', 'catastro'),
    ('Logroño', 'Spain', 'logrono', (42.4661, -2.4512), 'Jaén', 'catastro'),
    ('Osnabrück', 'Germany', 'osnabrueck', (52.2741, 8.0506), 'Logroño', 'lgln'),
    ('Oldenburg', 'Germany', 'oldenburg', (53.1404, 8.2148), 'Osnabrück', 'lgln'),
    ('Wolfsburg', 'Germany', 'wolfsburg', (52.4236, 10.776), 'Oldenburg', 'lgln'),
    ('Hagen', 'Germany', 'hagen', (51.3608, 7.4717), 'Wolfsburg', 'nrw'),
    ('Erlangen', 'Germany', 'erlangen', (49.591, 11.0078), 'Hagen', 'bavaria'),
    ('Heilbronn', 'Germany', 'heilbronn', (49.1399, 9.2205), 'Erlangen', 'bw'),
    ('Koblenz', 'Germany', 'koblenz', (50.3536, 7.5788), 'Heilbronn', 'rlp'),
    ('Bournemouth', 'United Kingdom', 'bournemouth', (50.7205, -1.8795), 'Koblenz', 'lidar'),
    ('Portsmouth', 'United Kingdom', 'portsmouth', (50.799, -1.0913), 'Bournemouth', 'lidar'),
    ('Southampton', 'United Kingdom', 'southampton', (50.904, -1.4043), 'Portsmouth', 'lidar'),
    ('Wakefield', 'United Kingdom', 'wakefield', (53.6833, -1.4977), 'Southampton', 'lidar'),
    ('York', 'United Kingdom', 'york', (53.9576, -1.0827), 'Wakefield', 'lidar'),
    ('Norwich', 'United Kingdom', 'norwich', (52.6278, 1.2983), 'York', 'lidar'),
    ('Derby', 'United Kingdom', 'derby', (52.9228, -1.4766), 'Norwich', 'lidar'),
    ('Plymouth', 'United Kingdom', 'plymouth', (50.3715, -4.143), 'Derby', 'lidar'),
    ('Milton Keynes', 'United Kingdom', 'milton-keynes', (52.0417, -0.7558), 'Plymouth', 'lidar'),
    ('Exeter', 'United Kingdom', 'exeter', (50.7236, -3.5275), 'Milton Keynes', 'lidar'),
]
DISTRICT = {"Bruges (Belgium)": "Bruges", "Bournemouth": "Bournemouth, Christchurch and Poole"}
WORD = {"France": "commune", "United Kingdom": "district"}
FETCH = {"catastro": catastro, "flanders": flanders, "wallonia": bt.wallonia, "lidar": lidar}
SOURCE = {"lgln": (bt.LGLN_LOD2, 1, 32), "nrw": (bt.NRW_LOD2, 1, 32), "bavaria": (bt.BAVARIA_LOD2, 2, 32),
          "bw": (bt.BW_LOD2, 2, 32), "rlp": (bt.RLP_LOD2, 2, 32)}
COMBINE = {"flanders", "wallonia", "lidar"}

entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, country, slug, _, after, _ in NEW:
    e = entries[names.index(city)]
    assert names.count(city) == 1 and names.index(city) == names.index(after) + 1, city
    district = f"{DISTRICT.get(city, city)} (whole {WORD.get(country, 'municipality')})"
    assert e == {"city": city, "streets": True, "district": district, "box": e["box"], "boundary": f"boundaries/{slug}.geojson"}, city
    assert shape(outline[city]).is_valid, city
    s, w, n, e_ = bounds(outline[city])
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each point lies in its own outline and in no other tiled one.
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

# Heights: France through IGN with no row; every other city one row, held to its outline, its box the entry's, its probe
# at its point, and the cell there takes it.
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
    if kind in FETCH: assert b["fetch"] is FETCH[kind], city
    elif kind == "fvg": assert city == "Udine", city
    else: assert b["fetch"].source == SOURCE[kind], city
    assert b["combine"] == ("metres" if kind in COMBINE else None), city
    assert mt.CREDIT[city] == city and source == city, city
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-18",
                                           **({"combine": True} if kind in COMBINE else {})}, city
print("ok (the heights rows)")
