"""python3 test_cities_germany.py — Münster, Aachen, Freiburg, Heidelberg, Karlsruhe, Mainz, Wiesbaden, Kiel, Lübeck,
Rostock, Erfurt, Jena, Regensburg and Würzburg, each tiled whole as its municipality (2026-12-16) after Offenbach am Main:
BKG's VG25 outline, each state's LoD2 heights (Erfurt and Jena: OSM's, Thuringia's download is not reachable by a
build); no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder import buildings_citygml as bc
from builder import buildings_table as bt
import make_tiles as mt

# City, slug, town hall, heights fetch's source (None: OSM's).
NEW = [
    ("Münster", "munster", (51.9617, 7.6280), (bt.NRW_LOD2, 1, 32)),
    ("Aachen", "aachen", (50.7762, 6.0838), (bt.NRW_LOD2, 1, 32)),
    ("Freiburg", "freiburg", (47.9963, 7.8494), (bt.BW_LOD2, 2, 32)),
    ("Heidelberg", "heidelberg", (49.4122, 8.7100), (bt.BW_LOD2, 2, 32)),
    ("Karlsruhe", "karlsruhe", (49.0093, 8.4037), (bt.BW_LOD2, 2, 32)),
    ("Mainz", "mainz", (50.0013, 8.2773), (bt.RLP_LOD2, 2, 32)),
    ("Wiesbaden", "wiesbaden", (50.0820, 8.2419), ("hessen", "3D-Daten/3D-Gebäudemodelle/3D-Gebäudemodelle LoD2/Kreisfreie Stadt Wiesbaden")),
    ("Kiel", "kiel", (54.3195, 10.1354), (bc.sh_lod2_url, 1, 32)),
    ("Lübeck", "lubeck", (53.8672, 10.6857), (bc.sh_lod2_url, 1, 32)),
    ("Rostock", "rostock", (54.0887, 12.1405), (bt.MV_LOD2, 2, 33)),
    ("Erfurt", "erfurt", (50.9779, 11.0290), None),
    ("Jena", "jena", (50.9283, 11.5893), None),
    ("Regensburg", "regensburg", (49.0198, 12.0951), (bt.BAVARIA_LOD2, 2, 32)),
    ("Würzburg", "wurzburg", (49.7929, 9.9298), (bt.BAVARIA_LOD2, 2, 32)),
]
CITIES = [c for c, _, _, _ in NEW]
MEASURED = [c for c, _, _, source in NEW if source]

def after(names, anchor, count=len(NEW)):
    first = names.index(anchor) + 1
    return names[first:first + count]

# cities.json: each whole and held to its outline, the box its outline's rounded outward to 1e-4; the outline on the
# 1e-5° grid.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
assert after(names, "Offenbach am Main") == CITIES, after(names, "Offenbach am Main")
for city, slug, _, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    shape_ = outline[city]
    assert list(shape_) == ["type", "coordinates"] and shape_["type"] in ("Polygon", "MultiPolygon"), city
    assert shape(shape_).is_valid, city
    s, w, n, e_ = bounds(shape_)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city
    assert all(round(x, 4) == x for x in box), city

# Each town hall lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, _, (lat, lon), _ in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
assert after(cnames, "Offenbach am Main") == CITIES, after(cnames, "Offenbach am Main")
for city, _, (lat, lon), _ in NEW:
    assert counts[cnames.index(city)] == {"city": city, "country": "Germany", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: a row each after Frankfurt's for the twelve with a state model, named after the city, held to its outline, its
# box the entry's; the town hall's cell is the city's, with a probe there. Erfurt and Jena have none.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
order = [b["city"] for b in mt.CITY_BUILDINGS]
assert after(order, "Frankfurt", len(MEASURED)) == MEASURED, after(order, "Frankfurt", len(MEASURED))
for city, _, (lat, lon), source in NEW:
    if not source:
        assert city not in row, city
        continue
    b, e = row[city], entries[names.index(city)]
    assert b["fetch"].source == source, (city, b["fetch"].source)
    assert b["boundary"] == outline[city] and b["credit"] is None and b["combine"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.CREDIT[city] == city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
probes = json.load(open("probes.json"))
assert after(list(probes), "buildings/Frankfurt", len(MEASURED)) == [f"buildings/{c}" for c in MEASURED]
for city, _, (lat, lon), source in NEW:
    if source: assert probes[f"buildings/{city}"]["key"] == f"{int(lat * 500)},{int(lon * 500)}", city
print("ok (the new heights rows)")

# Schleswig-Holstein's tiles: each one's URL as the mass-download index gives it (its `live` and `km` parameters are
# the portal's); a tile the index does not list has none.
LINK = ("https://geodaten.schleswig-holstein.de/gaialight-sh/_apps/dladownload/massen.php?"
        "file=LoD2_32_573_6019_1_SH.xml&id=4&live=2024&km=32570_6010")
index = {"features": [{"properties": {"id": "325736019", "datum": "2024-06-30", "data_link": LINK}}]}
links = bc.sh_lod2_links(index)
assert links == {(573, 6019): LINK}, links
print("ok (Schleswig-Holstein's tile index)")
