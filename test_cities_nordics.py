"""python3 test_cities_nordics.py — eleven Nordic and Baltic cities tiled whole (2026-12-16, owner): OSM's municipality cut to
land; heights from Aarhus's BBR floor areas, Tampere's and Turku's own layers, ETAK for Tartu and Kartverket's height
model for the three Norwegian cities; Tartu's seasonal outdoor cafés. No network."""
import json
from shapely.geometry import shape
from builder import patch
from builder.cells import bounds, contains
from builder.buildings_measured import norway, NORWAY_WCS
import make_tiles as mt
from make_tiles import permit_city, PERMIT_CITIES

# City, country, slug, the entry it follows in cities.json, the landmark (city hall, cathedral, main square), heights row.
NEW = [
    ("Aarhus", "Denmark", "aarhus", "Gentofte", (56.1527, 10.2039), "floors"),
    ("Odense", "Denmark", "odense", "Gentofte", (55.3959, 10.3885), None),
    ("Aalborg", "Denmark", "aalborg", "Gentofte", (57.0484, 9.9214), None),
    ("Bergen", "Norway", "bergen", "Oslo", (60.3934, 5.3253), "norway"),
    ("Trondheim", "Norway", "trondheim", "Oslo", (63.4305, 10.3951), "norway"),
    ("Tampere", "Finland", "tampere", "Vantaa", (61.4976, 23.7605), "own"),
    ("Turku", "Finland", "turku", "Vantaa", (60.4524, 22.2783), "own"),
    ("Oulu", "Finland", "oulu", "Vantaa", (65.0127, 25.47), None),
    ("Tartu", "Estonia", "tartu", "Tallinn", (58.3804, 26.7225), "own"),
    ("Uppsala", "Sweden", "uppsala", "Stockholm", (59.8582, 17.6336), None),
]

# cities.json: each group right after its sibling, whole and held to its outline, the box the outline's to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for sibling in dict.fromkeys(s for *_, s, _, _ in NEW):
    group = [c for c, _, _, s, _, _ in NEW if s == sibling]
    first = names.index(sibling) + 1
    assert names[first:first + len(group)] == group, names[first:first + len(group)]
for city, _, slug, _, _, _ in NEW:
    e = entries[names.index(city)]
    whole = "whole built-up area" if city in ("Oulu", "Uppsala") else "whole municipality"   # Oulu: 3,006 km² of land, Uppsala 2,203, mostly forest
    assert e == {"city": city, "streets": True, "district": f"{city} ({whole})", "box": e["box"],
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
for city, _, _, _, (lat, lon), _ in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
import math
oulu = shape(outline["Oulu"])
assert 150 < oulu.area * 111.32 ** 2 * math.cos(math.radians(65.05)) < 250, "Oulu: its built-up area, not its 3,006 km² of land"
uppsala = shape(outline["Uppsala"])   # OSM's buildings buffered 100 m, clusters of 3 km² or more (2026-12-16)
assert 40 < uppsala.area * 111.32 ** 2 * math.cos(math.radians(59.86)) < 100, "Uppsala: its built-up area, not its 2,203 km²"
print("ok (the Nordic entries and outlines)")

counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, country, _, _, (lat, lon), _ in NEW:
    assert cnames.count(city) == 1 and counts[cnames.index(city)] == {"city": city, "country": country, "lat": lat, "lon": lon}, city
print("ok (the Nordic counts)")

# Heights: a row for each city with a source, its box the entry's, held to the outline; the others fall to OSM.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
for city, _, _, _, (lat, lon), kind in NEW:
    if kind is None:
        assert city not in row and f"buildings/{city}" not in probes, city
        continue
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city] and b["credit"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert (b["fetch"] is norway) == (kind == "norway"), city
    assert b["combine"] == ("metres" if kind in ("norway", "floors") else None), city
    assert mt.CREDIT[city] == city and mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-16",
                                           **({"combine": True} if b["combine"] else {})}, city
assert "wcs.hoyde-{0}-nhm-25832" in NORWAY_WCS and "crs=EPSG:25832" in NORWAY_WCS
print("ok (the Nordic heights rows)")

# Aarhus: the total floor area over the built area, × 3 m; a building missing either is left to OSM.
asked = []
def fake_json(url, *a, **k):
    asked.append(url)
    if "aarhuskommune" in url:
        square = [[10.2039, 56.1527], [10.204, 56.1527], [10.204, 56.1528], [10.2039, 56.1528], [10.2039, 56.1527]]
        return {"features": [{"geometry": {"type": "Polygon", "coordinates": [square]}, "properties": p} for p in
                             ({"Byg_Arl_Saml": 1200, "Byg_Bebyg_Arl": 300}, {"Byg_Arl_Saml": None, "Byg_Bebyg_Arl": 300})]}
    if "TrimbleOGCApi" in url:   # one full page, then a short one: paged by offset, the box kept
        n = 2 if "offset=0" in url else 1
        square = [[22.2783, 60.4524], [22.2784, 60.4524], [22.2784, 60.4525], [22.2783, 60.4524]]
        return {"features": [{"geometry": {"type": "Polygon", "coordinates": [square]}, "properties": {"Kerrosluku": 3}}] * n}
    raise AssertionError(url)
real_json = mt.get_json
patch(get_json=fake_json)
aarhus = row["Aarhus"]["fetch"]((56.15, 10.20, 56.16, 10.21))
from builder.apis import ogc_features
turku = ogc_features("https://turku.asiointi.fi/TrimbleOGCApi/collections/GIS:Rakennukset", (60.45, 22.27, 60.46, 22.28), limit=2)
patch(get_json=real_json)
assert [b["height"] for b in aarhus] == [12], aarhus
assert len(turku) == 3 and all("bbox=22.27%2C60.45%2C22.28%2C60.46" in u for u in asked[1:]), asked
assert ["offset=0" in asked[1], "offset=2" in asked[2]] == [True, True], asked
print("ok (Aarhus's floor areas, Turku's pages)")

# Tartu's outdoor cafés: the landmark's cell asks the feed, Tallinn's does not; the stalls are left out by the query.
tartu = next(c for c in PERMIT_CITIES if c["city"] == "Tartu")
spot = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
assert permit_city(spot(58.3804, 26.7225), None) is tartu and permit_city(spot(59.437, 24.7535), None) is not tartu
assert tartu["dataset"] == "Linnavara/VA_valikohvik/FeatureServer/1" and tartu["name"] == "Nimetus"
assert tartu["filter"] == "Nimetus NOT LIKE '%müügikoht%'" and probes["permits/Tartu"].get("skip")
print("ok (Tartu's outdoor cafés)")
