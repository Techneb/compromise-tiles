"""python3 test_cities_canada_us_4.py — four Canadian and seven US cities tiled whole (2026-12-18, owner): StatCan's census
subdivision or the Census TIGER place less water of 1 km² or more; NRCan's buildings, USGS 3DEP lidar (Santa Fe: USA
Structures) on OSM's footprints; Buffalo's sidewalk-café licences and St. Louis's placed excise permits. No network."""
import json, urllib.parse
from shapely.geometry import shape
from builder import patch
from builder.buildings_table import usa_structures
from builder.cells import bounds, contains
import builder.buildings_table as bt
import make_tiles as mt
from make_tiles import permit_city, permits, PERMIT_CITIES

# City, slug, country, heights (an NRCan constant's name, a 3DEP project with the grid's latitude, or "usa_structures"),
# city hall; in cities.json's order.
NEW = [
    ("Saskatoon", "saskatoon", "Canada", "saskatoon", (52.1306, -106.6608)),
    ("Regina", "regina", "Canada", "NRCAN_REGINA", (50.4478, -104.6145)),
    ("Surrey", "surrey-bc", "Canada", "NRCAN_SURREY", (49.1893, -122.8489)),
    ("Kelowna", "kelowna", "Canada", "NRCAN_OKANAGAN", (49.8879, -119.4958)),
    ("Salt Lake City", "salt-lake-city", "United States", ("USGS_LPC_UT_Wasatch_L4_2013_LAS_2016", 40.76), (40.7593, -111.8863)),
    ("St. Louis", "st-louis", "United States", ("USGS_LPC_MO_StLouis_2017_LAS_2018", 38.63), (38.6274, -90.1999)),
    ("Buffalo", "buffalo-ny", "United States", ("NY_3County_2019", 42.89), (42.8865, -78.8785)),
    ("New Haven", "new-haven", "United States", ("CT_Statewide_B1_2016", 41.31), (41.307, -72.9253)),
    ("Rochester (New York)", "rochester-ny", "United States", ("NY_FEMAR2_Central_3_2018", 43.16), (43.1567, -77.6125)),
    ("El Paso", "el-paso", "United States", ("USGS_LPC_TX_RioGrand_FTWhit_2014_LAS_2016", 31.76), (31.759, -106.488)),
    ("Santa Fe", "santa-fe", "United States", "usa_structures", (35.6858, -105.94)),
]
CITIES = [c for c, *_ in NEW]
spot = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]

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

# Heights: a row each, named after the city (its own credit), the box the entry's, held to its outline; the city hall's
# cell asks it, and a probe cell sits there.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
for city, _, country, heights, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    if isinstance(heights, tuple): assert b["fetch"].source == ("usgs_3dep", *heights) and b["combine"] == "metres", city
    elif heights == "usa_structures": assert b["fetch"] is usa_structures and b["combine"] == "metres", city
    elif heights.startswith("NRCAN_"):   # geopackage(url, "heightmax"): the file and column its closure holds
        assert [x.cell_contents for x in b["fetch"].__closure__] == ["heightmax", getattr(bt, heights)], city
        assert b["combine"] is None, city
    assert b["boundary"] == outline[city] and mt.CREDIT[city] == city, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(spot(lat, lon)) == city, city
    probe = {"key": spot(lat, lon).key, "picked": "2026-12-18"}
    if b["combine"]: probe["combine"] = True
    assert probes[f"buildings/{city}"] == probe, city
real_gp = bt.geopackage
print("ok (the new heights rows)")

# Saskatoon: the Saskatchewan River file first, then the valley file's footprints that overlap none of it.
square = lambda lat, lon, d: {"outline": [{"latitude": lat, "longitude": lon}, {"latitude": lat + d, "longitude": lon},
                                          {"latitude": lat + d, "longitude": lon + d}, {"latitude": lat, "longitude": lon + d}],
                              "height": 70 if d > 0.0002 else 9}
files = {bt.NRCAN_SASKATCHEWAN_RIVER: [square(52.1300, -106.6600, 0.0003)],
         bt.NRCAN_SASKATOON: [square(52.13005, -106.65995, 0.0001), square(52.1400, -106.6000, 0.0001)]}
bt.geopackage = lambda url, height: lambda rect: files[url]
got = row["Saskatoon"]["fetch"]((52.12, -106.67, 52.15, -106.59))
bt.geopackage = real_gp
assert [b["height"] for b in got] == [70, 9] and got[1]["outline"][0]["latitude"] == 52.14, got
print("ok (Saskatoon's two files)")

# Buffalo's sidewalk cafés: the city hall's cell asks the feed, Rochester's does not; the query asks the unexpired
# Sidewalk Cafe licences, the name and the point only.
buffalo = next(c for c in PERMIT_CITIES if c["city"] == "Buffalo")
assert permit_city(spot(42.8865, -78.8785), None) is buffalo and permit_city(spot(43.1567, -77.6125), None) is None
asked = []
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    return {"features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [-78.8748, 42.8964]},
                          "properties": {"businessname": "A CAFE"}}]}
real_get = mt.get
patch(get=fake_get)
got = permits(buffalo, (42.89, -78.88, 42.90, -78.87))
patch(get=real_get)
assert got == [{"kind": "TERRASSE", "coordinate": {"latitude": 42.8964, "longitude": -78.8748}, "name": "A CAFE"}], got
assert asked[0].startswith("https://data.buffalony.gov/resource/qcyy-feh8.geojson?"), asked
assert "descript = 'Sidewalk Cafe' AND expdttm >= '20" in asked[0] and "$select=businessname,location&" in asked[0], asked
print("ok (Buffalo's sidewalk cafés)")

# St. Louis: the placed snapshot in the repo, read whole, held to the city.
stl = next(c for c in PERMIT_CITIES if c["city"] == "St. Louis")
assert stl["shape"] == "geojson" and stl["dataset"] == "Techneb/compromise-tiles/master/permits/st-louis.geojson"
assert permit_city(spot(38.6274, -90.1999), None) is stl and stl["boundary"] == outline["St. Louis"]
doc = json.load(open("permits/st-louis.geojson"))
assert len(doc["features"]) > 300 and all(set(f["properties"]) == {"name"} for f in doc["features"])
from permits.geocode_st_louis import street, name
assert street("1725-27 PARK AVENUE") == "1725 PARK AVENUE" and street("5511 - 13 PERSHING AVE") == "5511 PERSHING AVE"
assert name("HAUNT THE") == "The Haunt" and name("SASHA'S ON  SHAW") == "Sasha's On Shaw"
print("ok (St. Louis's excise permits)")
