"""python3 test_cities_us_five.py — five more US cities tiled whole (2026-12-15, owner): the Census TIGER place less water
of 1 km² or more; USGS 3DEP lidar on OSM's footprints, Boise's on USA Structures; Asheville's outdoor dining permits.
No network."""
import json, urllib.parse
from shapely.geometry import shape
from builder import patch
from builder.buildings_table import usa_structures
from builder.cells import bounds, contains
import make_tiles as mt
from make_tiles import permit_city, permits, PERMIT_CITIES

# City, slug, 3DEP project (None: USA Structures), the grid's latitude, city hall; in cities.json's order.
NEW = [
    ("Asheville", "asheville", "NC_Phase5_Buncombe_2017", 35.6, (35.5953, -82.5486)),
    ("St. Petersburg", "st-petersburg-fl", "FL_Peninsular_Pinellas_2018", 27.77, (27.772, -82.6383)),
    ("Charleston", "charleston-sc", "USGS_LPC_SC_Charleston_2016_LAS_2019", 32.78, (32.7766, -79.9309)),
    ("Des Moines", "des-moines", "IA_NorthCentral_2_2020", 41.59, (41.5857, -93.6131)),
    ("Boise", "boise", None, None, (43.6156, -116.2034)),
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

# Heights: a row each, named after the city (its own credit), the box the entry's, held to its outline, combined; every
# cell of the outline asks it, and a probe cell sits at the city hall.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
for city, _, project, lat0, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    if project: assert b["fetch"].source == ("usgs_3dep", project, lat0), city
    else: assert b["fetch"] is usa_structures, city
    assert b["combine"] == "metres" and b["boundary"] == outline[city] and mt.CREDIT[city] == city, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
    assert probes[f"buildings/{city}"] == {"key": mt.cells_in(lat, lon, lat, lon)[0].key, "picked": "2026-12-15", "combine": True}, city
print("ok (the new heights rows)")

# Charleston's gap: Daniel Island (the probe) asks Berkeley County's 2016 project, credited as Charleston's row; the
# peninsula and the city hall still ask the city's; Mount Pleasant, in the box but not the city, asks neither.
berkeley = row["Charleston (Berkeley County)"]
assert berkeley["fetch"].source == ("usgs_3dep", "SC_Berkeley_2016", 32.92) and berkeley["combine"] == "metres"
assert berkeley["boundary"] == outline["Charleston"] and mt.CREDIT["Charleston (Berkeley County)"] == "Charleston"
assert mt.combined_name("Charleston (Berkeley County)") == "Charleston+OSM"
gap = mt.cells_in(32.9055, -79.9017, 32.9055, -79.9017)[0]
assert mt.building_source(gap) == "Charleston (Berkeley County)"
assert probes["buildings/Charleston (Berkeley County)"] == {"key": gap.key, "picked": "2026-12-15", "combine": True}
assert mt.building_source(mt.cells_in(32.79, -79.94, 32.79, -79.94)[0]) == "Charleston"
assert mt.building_source(mt.cells_in(32.87, -79.86, 32.87, -79.86)[0]) not in ("Charleston", "Charleston (Berkeley County)")
print("ok (Charleston's Berkeley County row)")

# Asheville's permits: the city hall's cell asks the feed, Tampa's does not; the query asks the program's issued
# Outdoor Dining records by objectid, the venue's name only.
asheville = next(c for c in PERMIT_CITIES if c["city"] == "Asheville")
spot = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
assert permit_city(spot(35.5953, -82.5486), None) is asheville and permit_city(spot(27.772, -82.6383), None) is None
asked = []
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    return {"features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [-82.5535, 35.5951]},
                          "properties": {"objectid": 7, "record_name": "A CAFE"}}]}
real_get = mt.get
patch(get=fake_get)
got = permits(asheville, (35.59, -82.56, 35.60, -82.55))
patch(get=real_get)
assert got == [{"kind": "TERRASSE", "coordinate": {"latitude": 35.5951, "longitude": -82.5535}, "name": "A CAFE"}], got
assert asked[0].startswith("https://gis.ashevillenc.gov/server/rest/services/Permits/AccelaPermitsView/MapServer/2/query?"), asked
assert "record_type = 'Outdoor Dining' AND record_status = 'Issued' AND date_opened >= DATE '2023-11-01'" in asked[0]
assert "outFields=objectid,record_name&" in asked[0] and "objectid>-1" in asked[0], asked
print("ok (Asheville's permits)")
