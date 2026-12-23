"""python3 test_cities_poland_five.py — Radom, Białystok, Katowice, Gdynia and Częstochowa, each tiled whole as its city
with powiat rights (2026-12-13), the way Lublin and Bydgoszcz are: OpenStreetMap's outline, GUGiK's LoD1 heights for the
powiat; no network."""
import json
from shapely.geometry import shape
from shapely.validation import make_valid
from builder.cells import bounds, contains
from builder.buildings_citygml import lod1_archive
import make_tiles as mt

LOD1 = "https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/"
# In the order they follow Bydgoszcz's entry in cities.json and Lublin's in counts-cities.json.
# City, slug, województwo/powiat TERYT, town hall.
NEW = [
    ("Radom", "radom", "14/1463", (51.4018, 21.1575)),
    ("Białystok", "bialystok", "20/2061", (53.1341, 23.1727)),
    ("Katowice", "katowice", "24/2469", (50.2585, 19.0202)),
    ("Gdynia", "gdynia", "22/2262", (54.5096, 18.5392)),
    ("Częstochowa", "czestochowa", "24/2464", (50.8096, 19.1141)),
]
CITIES = [c for c, _, _, _ in NEW]
HALL = {c: hall for c, _, _, hall in NEW}

# cities.json: right after Bydgoszcz's entry, each whole and held to its outline, the box its outline's rounded outward
# to 1e-4; the outline one polygon on the 1e-5° grid.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
first = names.index("Bydgoszcz") + 1
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
for city, slug, _, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    shape_ = outline[city]
    assert list(shape_) == ["type", "coordinates"] and shape_["type"] == "Polygon", city
    assert shape(shape_).is_valid, city
    assert all(round(x, 5) == x for ring in shape_["coordinates"] for p in ring for x in p), city
    s, w, n, e_ = bounds(shape_)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city
    assert all(round(x, 4) == x for x in box), city

# Each town hall lies in its own outline and in no other tiled one; Gdynia meets Gdańsk along a line only.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, (lat, lon) in HALL.items():
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
solid = lambda city: make_valid(shape(outline[city]))
assert solid("Gdynia").intersection(solid("Gdańsk")).area < 3e-6
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, right after Lublin's, at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
first = cnames.index("Lublin") + 1
assert cnames[first:first + len(NEW)] == CITIES, cnames[first:first + len(NEW)]
for city, (lat, lon) in HALL.items():
    assert counts[cnames.index(city)] == {"city": city, "country": "Poland", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: GUGiK's LoD1 zip of the city's own powiat, a row each after Poznań's, named after the city, held to its outline,
# its box the entry's; a probe cell at the town hall.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
order = [b["city"] for b in mt.CITY_BUILDINGS]
assert order[order.index("Poznań") + 1:order.index("Poznań") + 1 + len(NEW)] == CITIES
url = lambda fetch: dict(zip(fetch.__code__.co_freevars, (c.cell_contents for c in fetch.__closure__)))["url"]
for city, _, teryt, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["fetch"].__code__ is lod1_archive("").__code__ and url(b["fetch"]) == f"{LOD1}{teryt}.zip", city
    assert b["boundary"] == outline[city] and b["credit"] is None and b["combine"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.CREDIT[city] == city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
probes = json.load(open("probes.json"))
for city, (lat, lon) in HALL.items():
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-13"}, city
print("ok (the new heights rows)")

# GUGiK's zips come from the store's copy first (2026-12-23), GUGiK itself only when the store has none.
import builder.buildings_citygml as bc
from builder.net import SourceError
asked = []
def fake(url, folder, max_days=6, headers=None):
    asked.append(url)
    if "tiles.alephb.uk" in url and "0663" in url: raise SourceError("404")
    return url
bc.download, real = fake, bc.download
assert bc.lod1_zip(LOD1 + "22/2264.zip") == "https://tiles.alephb.uk/sources/gugik-lod1/2024/22/2264.zip"
assert bc.lod1_zip(LOD1 + "06/0663.zip") == LOD1 + "06/0663.zip" and len(asked) == 3
assert bc.lod1_zip("https://example.org/ee.zip") == "https://example.org/ee.zip"
bc.download = real
print("ok (the store's copy first)")
