"""python3 test_cities_latam.py — fifteen Latin American cities tiled whole (2026-12-18, owner): each held to an official
outline (a commune, municipio or department, or the built-up part of one); three on their city's buildings (Córdoba,
Mendoza, Brasília), the rest on Google's raster, with Overture's footprints where OSM draws few; Providencia's terraces.
No network."""
import json, urllib.parse
from shapely.geometry import shape
from builder import patch
from builder.cells import bounds, contains
import make_tiles as mt
from make_tiles import permit_city, permits, PERMIT_CITIES

# City, slug, country, heights ("city": the city's own buildings; "google", "footprints": google_row, footprints_row),
# district, city hall; in cities.json's order.
NEW = [
    ("Santiago", "santiago-cl", "Chile", "google",
     "Santiago (whole communes of Santiago, Providencia, Las Condes and Ñuñoa)", (-33.4378, -70.6505)),
    ("Valparaíso", "valparaiso", "Chile", "footprints", "Valparaíso (whole built-up area)", (-33.0393, -71.6276)),
    ("Viña del Mar", "vina-del-mar", "Chile", "footprints", "Viña del Mar (whole built-up area)", (-33.0245, -71.5518)),
    ("Montevideo", "montevideo", "Uruguay", "footprints", "Montevideo (whole department)", (-34.9056, -56.1855)),
    ("Córdoba (Argentina)", "cordoba-ar", "Argentina", "city", "Córdoba (Argentina) (whole municipality)", (-31.4166, -64.1834)),
    ("Rosario", "rosario", "Argentina", "footprints", "Rosario (whole municipality)", (-32.9475, -60.6302)),
    ("Mendoza", "mendoza", "Argentina", "city", "Mendoza (whole municipality)", (-32.8895, -68.8458)),
    ("Medellín", "medellin", "Colombia", "footprints", "Medellín (whole urban area, the 16 comunas)", (6.2442, -75.5737)),
    ("Cali", "cali", "Colombia", "footprints", "Cali (whole urban perimeter)", (3.4526, -76.5338)),
    ("Quito", "quito", "Ecuador", "google", "Quito (whole urban parishes)", (-0.2201, -78.5121)),
    ("Curitiba", "curitiba", "Brazil", "footprints", "Curitiba (whole municipality)", (-25.4166, -49.2687)),
    ("Porto Alegre", "porto-alegre", "Brazil", "google", "Porto Alegre (whole municipality)", (-30.0277, -51.2287)),
    ("Florianópolis", "florianopolis", "Brazil", "google", "Florianópolis (whole municipality)", (-27.5966, -48.5491)),
    ("Belo Horizonte", "belo-horizonte", "Brazil", "footprints", "Belo Horizonte (whole municipality)", (-19.9227, -43.9378)),
    ("Brasília", "brasilia", "Brazil", "city",
     "Brasília (whole built-up area of the Plano Piloto, Sudoeste and Cruzeiro)", (-15.7836, -47.9124)),
]
CITIES = [c for c, *_ in NEW]

# cities.json: each whole and held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
assert all(names.count(c) == 1 for c in CITIES)
first = names.index(CITIES[0])
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, slug, _, _, district, _ in NEW:
    e = entries[names.index(city)]
    assert "whole" in district, city   # counts.py's municipality extent
    assert e == {"city": city, "streets": True, "overture": True, "district": district, "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    g = outline[city]
    assert shape(g).is_valid, city
    s, w, n, e_ = bounds(g)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each city hall lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, *_, (lat, lon) in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, at the city hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, _, country, *_, (lat, lon) in NEW:
    assert cnames.count(city) == 1 and counts[cnames.index(city)] == {"city": city, "country": country, "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: a row each, named after the city, the box the entry's, held to its outline; the city hall's cell asks it, and a
# probe cell sits there (the estimated rows skipped until their first buildings run).
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
spot = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
for city, _, _, heights, _, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city], city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(spot(lat, lon)) == city, city
    probe = {"key": spot(lat, lon).key, "picked": "2026-12-18"}
    if heights == "city":
        assert b["combine"] is None and mt.CREDIT[city] == city and city in mt.SURVEY, city
    else:
        assert b["combine"] == "floors" and mt.CREDIT[city] == "GoogleOpenBuildings" and city not in mt.SURVEY, city
        assert (b["footprints"] is not None) == (heights == "footprints"), city
        probe.update(combine=True, skip="wired 2026-12-18, before its buildings run: delete this entry and run check_data.py pick after it")
    assert probes[f"buildings/{city}"] == probe, city

# The three city rows: each asks its layer for the box, with its filter, and reads metres or floors × 3 m.
import builder.buildings_table as bt
asked = []
def fake_arcgis(url, rect, fields, where="1=1", oid="OBJECTID"):
    asked.append((url, tuple(fields), where, oid))
    props = {"plantas": 4, "edi_plantas": 2, "vlr_edif_alt_aprox": 71.46, "qtd_edif_pav": 23}
    return [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-64.184, -31.417], [-64.183, -31.417],
             [-64.183, -31.416], [-64.184, -31.417]]]}, "properties": {k: props[k] for k in fields}}]
real = bt.arcgis
bt.arcgis = fake_arcgis
got = {city: row[city]["fetch"]((-31.42, -64.19, -31.41, -64.18)) for city in ("Córdoba (Argentina)", "Mendoza", "Brasília")}
bt.arcgis = real
assert [(u.split("/services/")[1], f, w, o) for u, f, w, o in asked] == [
    ("Catastro/Edificaciones_v2/FeatureServer/0", ("plantas",), "tipo_sup = 'CU'", "objectid_1"),
    ("Catastro_p%C3%BAblico/FeatureServer/6", ("edi_plantas",), "edi_tipo = 'CU' AND edi_baja IS NULL", "objectid"),
    ("Publico/edificacao/MapServer/0", ("vlr_edif_alt_aprox", "qtd_edif_pav"), "1=1", "objectid")], asked
heights = {city: [b["height"] for b in bs] for city, bs in got.items()}
assert heights == {"Córdoba (Argentina)": [12.0], "Mendoza": [6.0], "Brasília": [71.5]}, heights
print("ok (the new heights rows)")

# Providencia's terraces: a cell of the commune asks the feed, Santiago's centre does not; the query asks the layer by FID,
# no name (the field holds the holder's company name).
providencia = next(c for c in PERMIT_CITIES if c["city"] == "Providencia")
assert permit_city(spot(-33.4263, -70.617), None) is providencia and permit_city(spot(-33.4378, -70.6505), None) is not providencia
assert probes["permits/Providencia"] == {"key": spot(-33.4278, -70.6197).key, "picked": "2026-12-18",
                                         "skip": "wired 2026-12-18, before its permits run: delete this entry and run check_data.py pick after it"}
asked = []
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    return {"features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [-70.6198, -33.4278]}, "properties": {"FID": 1}}]}
real_get = mt.get
patch(get=fake_get)
got = permits(providencia, (-33.432, -70.625, -33.422, -70.612))
patch(get=real_get)
assert len(got) == 1 and got[0]["kind"] == "TERRASSE" and "name" not in got[0], got
assert asked[0].startswith("https://services5.arcgis.com/HBydSh3UXvRchl5X/arcgis/rest/services/TERRAZAS_EN_BNUP_23042026_WFL1/FeatureServer/0/query?"), asked
assert "outFields=FID&" in asked[0], asked
print("ok (Providencia's terraces)")
