"""python3 test_cities_canada_us_3.py — Victoria, Kitchener and two US college towns tiled whole (2026-12-16, owner):
StatCan's census subdivision or the Census TIGER place less water of 1 km² or more; NRCan's buildings, USGS 3DEP lidar on
OSM's footprints; Victoria's patio areas. No network."""
import json, urllib.parse
from shapely.geometry import shape
from builder import patch
from builder.buildings_vector import NRCAN_VANCOUVER_ISLAND
from builder.cells import bounds, contains
import make_tiles as mt
from make_tiles import permit_city, permits, PERMIT_CITIES

# City, slug, country, heights (a 3DEP project with the grid's latitude, or "nrcan"), city hall; in
# cities.json's order.
NEW = [
    ("Victoria", "victoria-bc", "Canada", "nrcan", (48.4284, -123.3656)),
    ("Kitchener", "kitchener", "Canada", "nrcan", (43.4516, -80.4925)),
    ("Athens (Georgia)", "athens-ga", "United States", ("GA_Statewide_B4_2018", 33.96), (33.9598, -83.3757)),
    ("Ithaca", "ithaca", "United States", ("NY_FingerLakes_1_2020", 42.44), (42.439, -76.497)),
]
CITIES = [c for c, *_ in NEW]

# cities.json: each whole and held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
assert all(names.count(c) == 1 for c in CITIES)
first = names.index(CITIES[0])
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, slug, *_ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "overture": True, "district": f"{city} (whole city)", "box": e["box"],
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
for city, _, country, _, (lat, lon) in NEW:
    assert cnames.count(city) == 1 and counts[cnames.index(city)] == {"city": city, "country": country, "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: a row each, named after the city, the box the entry's, held to its outline; every cell of the outline asks it,
# and a probe cell sits at the city hall.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
spot = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
for city, _, _, heights, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    if isinstance(heights, tuple): assert b["fetch"].source == ("usgs_3dep", *heights) and b["combine"] == "metres", city
    if heights == "nrcan": assert b["combine"] is None and mt.CREDIT[city] == city, city
    assert b["boundary"] == outline[city], city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(spot(lat, lon)) == city, city
    probe = {"key": spot(lat, lon).key, "picked": "2026-12-16"}
    if b["combine"]: probe["combine"] = True
    assert probes[f"buildings/{city}"] == probe, city

# Kitchener reads its two NRCan files together; Victoria its one.
import builder.buildings_table as bt
asked = []
def fake_geopackage(url, height):
    return lambda rect: asked.append((url.rsplit("/", 1)[1], height)) or [url]
real_gp = bt.geopackage
bt.geopackage = fake_geopackage
assert row["Kitchener"]["fetch"]((43.45, -80.50, 43.46, -80.49)) == [bt.NRCAN_LAKE_ERIE_2018, bt.NRCAN_LAKE_ERIE_FALL_2017]
bt.geopackage = real_gp
assert asked == [("Autobuilding_ON_Lake_Erie_2018_gpkg.zip", "heightmax"), ("Autobuilding_ON_Lake_Erie_Fall_2017_gpkg.zip", "heightmax")], asked
assert NRCAN_VANCOUVER_ISLAND.endswith("Autobuilding_BC_Vancouver_Island_Sunshine_Coast_2018_gpkg.zip")
print("ok (the new heights rows)")

# Victoria's patios: the city hall's cell asks the feed, Vancouver's does not; the query asks the patio, BBV and parklet
# areas by OBJECTID, no name.
victoria = next(c for c in PERMIT_CITIES if c["city"] == "Victoria")
assert permit_city(spot(48.4284, -123.3656), None) is victoria and permit_city(spot(49.2827, -123.1207), None) is not victoria
asked = []
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    return {"features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-123.368, 48.4256], [-123.367, 48.4256],
                          [-123.367, 48.4258], [-123.368, 48.4256]]]}, "properties": {"OBJECTID": 7}}]}
real_get = mt.get
patch(get=fake_get)
got = permits(victoria, (48.42, -123.37, 48.43, -123.36))
patch(get=real_get)
assert len(got) == 1 and got[0]["kind"] == "TERRASSE" and "name" not in got[0], got
assert asked[0].startswith("https://maps.victoria.ca/server/rest/services/OpenData/OpenData_City/MapServer/31/query?"), asked
assert "PatioAreaType IN ('Patio Licence', 'BBV Licence', 'Parklet')" in asked[0] and "outFields=OBJECTID&" in asked[0], asked
print("ok (Victoria's patios)")
