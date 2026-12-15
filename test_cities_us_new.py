"""python3 test_cities_us_new.py — US cities tiled whole (2026-12-15, owner): the Census TIGER place less water of 1 km²
or more, USGS 3DEP lidar on OSM's footprints; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
import make_tiles as mt

# City, slug, 3DEP project, the grid's latitude, city hall; in their cities.json, counts-cities.json and heights order.
NEW = [
    ("Richmond", "richmond-va", "USGS_LPC_VA_Sandy_2014_LAS_2015", 37.54, (37.5404, -77.4337)),
    ("Madison", "madison-wi", "WI_DaneCo_2017", 43.07, (43.0727, -89.3838)),
    ("Tacoma", "tacoma", "WA_PierceCounty_1_2020", 47.25, (47.255, -122.4431)),
    ("Providence", "providence", "RI_Statewide_1_D22", 41.82, (41.824, -71.4128)),
    ("Spokane", "spokane", "WA_NorthEast_2_B22", 47.66, (47.6609, -117.4255)),
    ("Boulder", "boulder", "CO_DRCOG_1_2020", 40.01, (40.0137, -105.2809)),
    ("Ann Arbor", "ann-arbor", "USGS_LPC_MI_31Co_Washtenaw_2016_LAS_2019", 42.28, (42.2817, -83.7449)),
    ("Santa Barbara", "santa-barbara", "USGS_LPC_CA_SoCal_Wildfires_B4_2018_LAS_2019", 34.42, (34.4204, -119.6984)),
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
for city, *_, (lat, lon) in NEW:
    assert cnames.count(city) == 1 and counts[cnames.index(city)] == {"city": city, "country": "United States", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: a 3DEP row each, named after the city (its own credit), the box the entry's, held to its outline, combined;
# every cell of the outline asks it, and a probe cell sits at the city hall.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
for city, _, project, lat0, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["fetch"].source == ("usgs_3dep", project, lat0) and b["combine"] == "metres", city
    assert b["boundary"] == outline[city] and mt.CREDIT[city] == city, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
    assert probes[f"buildings/{city}"] == {"key": mt.cells_in(lat, lon, lat, lon)[0].key, "picked": "2026-12-15", "combine": True}, city
print("ok (the new heights rows)")
