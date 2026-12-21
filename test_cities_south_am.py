"""python3 test_cities_south_am.py — South American cities tiled whole (2026-12-21, owner: the southern summer first):
each held to an outline (a município, partido, district or province, or the urban part of one), on Google's raster, with
Overture's footprints where OSM draws few; São Paulo's heights row held to its outline so its neighbours take theirs.
No network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
import make_tiles as mt

# City, slug, country, heights ("google", "footprints": google_row, footprints_row), district words, city hall; in
# cities.json's order.
NEW = [
    ("Salvador", "salvador", "Brazil", "google", "whole municipality", (-12.9737, -38.5128)),
    ("Fortaleza", "fortaleza", "Brazil", "google", "whole municipality", (-3.7271, -38.5251)),
    ("Recife", "recife", "Brazil", "footprints", "whole municipality", (-8.0631, -34.8711)),
    ("Belém", "belem", "Brazil", "google", "whole mainland urban area of the municipality", (-1.4560, -48.5040)),
    ("Campinas", "campinas", "Brazil", "footprints", "whole municipality", (-22.9064, -47.0616)),
    ("Callao", "callao", "Peru", "footprints", "whole Constitutional Province", (-12.0566, -77.1489)),
    ("São Bernardo do Campo", "sao-bernardo-do-campo", "Brazil", "google", "whole urban area of the municipality",
     (-23.6939, -46.5650)),
    ("Santo André", "santo-andre", "Brazil", "google", "whole urban area of the municipality", (-23.6542, -46.5331)),
    ("Niterói", "niteroi", "Brazil", "google", "whole municipality", (-22.8945, -43.1236)),
    ("Guayaquil", "guayaquil", "Ecuador", "footprints", "whole urban area of the city", (-2.1940, -79.8820)),
    ("Santa Cruz de la Sierra", "santa-cruz-bo", "Bolivia", "google", "whole urban area of the municipality", (-17.7834, -63.1821)),
    ("Arequipa", "arequipa", "Peru", "google", "whole built-up area of the province", (-16.3989, -71.5369)),
    ("Asunción", "asuncion", "Paraguay", "google", "whole Capital District", (-25.2820, -57.6350)),
    ("Cochabamba", "cochabamba", "Bolivia", "google", "whole urban area of the Cercado municipality", (-17.3935, -66.1570)),
    ("La Plata", "la-plata", "Argentina", "footprints", "whole urban area of the partido", (-34.9214, -57.9545)),
    ("Concepción", "concepcion-cl", "Chile", "google", "whole built-up area of Greater Concepción", (-36.8270, -73.0503)),
]
CITIES = [c for c, *_ in NEW]

# cities.json: each whole and held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
assert all(names.count(c) == 1 for c in CITIES)
first = names.index(CITIES[0])
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, slug, _, _, words, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "overture": True, "district": f"{city} ({words})", "box": e["box"],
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
# probe cell sits there, skipped until the first buildings run.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
spot = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
for city, _, _, heights, _, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city], city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(spot(lat, lon)) == city, city
    assert b["combine"] == "floors" and mt.CREDIT[city] == "GoogleOpenBuildings" and city not in mt.SURVEY, city
    assert (b["footprints"] is not None) == (heights == "footprints"), city
    assert probes[f"buildings/{city}"] == {"key": spot(lat, lon).key, "picked": "2026-12-21", "combine": True,
                                           "skip": "wired 2026-12-21, before its buildings run: delete this entry and run check_data.py pick after it"}, city
print("ok (the new heights rows)")

# São Paulo's row holds São Paulo's cells only: its box takes in Osasco, Guarulhos and the ABC, which GeoSampa does not
# map (Osasco's centre: no row), while Avenida Paulista still asks GeoSampa.
assert row["São Paulo"]["boundary"] == outline["São Paulo"]
assert mt.building_source(spot(-23.5614, -46.6559)) == "São Paulo"
assert mt.building_source(spot(-23.5329, -46.7918)) != "São Paulo"
print("ok (São Paulo held to its outline)")
