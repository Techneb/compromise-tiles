"""python3 test_cities_oceania_asia.py — Cairns, Hamilton (New Zealand), Napier–Hastings, Busan, Incheon, Daegu, Daejeon,
Taichung, Kaohsiung, Tainan and New Taipei (2026-12-18, owner). Cairns and the New Zealand two are each their built-up area
(the ABS Urban Centre in the municipality, ASGS 2021; Stats NZ's Urban Rural 2023); the Korean four their districts, the
counties left out; the Taiwanese four the districts of the city before the 2010 mergers (OSM's boundaries, cut to land).
Queensland's generated outlines for Cairns, LINZ lidar for the New Zealand two, OSM's heights for the Korean and Taiwanese
eight. No network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
import make_tiles as mt

# City, slug, country, the row's fetch (None: OSM's alone), the district's words, city hall; in cities.json's order.
BUILT_UP, NO_COUNTIES, OLD_CITY = "whole built-up area", "whole city without its counties", "the former city's districts"
NEW = [
    ("Cairns", "cairns", "Australia", mt.queensland, BUILT_UP, (-16.9234, 145.7712)),
    ("Hamilton (New Zealand)", "hamilton-nz", "New Zealand", mt.hamilton_nz, BUILT_UP, (-37.787, 175.2793)),
    ("Napier–Hastings", "napier-hastings", "New Zealand", mt.napier_hastings, BUILT_UP, (-39.4928, 176.912)),
    ("Busan", "busan", "South Korea", None, NO_COUNTIES, (35.1798, 129.075)),
    ("Incheon", "incheon", "South Korea", None, NO_COUNTIES, (37.4563, 126.7052)),
    ("Daegu", "daegu", "South Korea", None, NO_COUNTIES, (35.8714, 128.6014)),
    ("Daejeon", "daejeon", "South Korea", None, NO_COUNTIES, (36.3504, 127.3845)),
    ("Taichung", "taichung", "Taiwan", None, OLD_CITY, (24.1617, 120.6469)),
    ("Kaohsiung", "kaohsiung", "Taiwan", None, OLD_CITY, (22.6203, 120.3121)),
    ("Tainan", "tainan", "Taiwan", None, OLD_CITY, (22.9921, 120.185)),
    ("New Taipei", "new-taipei", "Taiwan", None, OLD_CITY, (25.0124, 121.4651)),
]
CITIES = [c for c, *_ in NEW]

# cities.json: each held to its outline, the box its outline's rounded outward to 1e-4.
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

# Each city hall lies in its own outline and in no other tiled one (New Taipei's beside Taipei's, Incheon's beside Seoul's).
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

# Heights: a row for Cairns and each New Zealand city, named after it, the box the entry's, held to its outline; the
# city hall's cell asks it, and a probe sits there. The Korean and Taiwanese eight stay OSM's, with no probe.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
cell = lambda lat, lon: mt.cells_in(lat, lon, lat, lon)[0]
for city, _, _, fetch, _, (lat, lon) in NEW:
    if fetch is None:
        assert city not in row and mt.building_source(cell(lat, lon)) == "OSM" and f"buildings/{city}" not in probes, city
        continue
    b, e = row[city], entries[names.index(city)]
    assert b["fetch"] is fetch and b["boundary"] == outline[city], city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.building_source(cell(lat, lon)) == city, city
    combine = city in mt.COMBINE
    assert probes[f"buildings/{city}"] == {"key": cell(lat, lon).key, "picked": "2026-12-18", **({"combine": True} if combine else {})}, city
assert [row[c]["combine"] for c in ("Cairns", "Hamilton (New Zealand)", "Napier–Hastings")] == [None, "metres", "metres"]
assert {"Cairns", "Hamilton (New Zealand)", "Napier–Hastings"} <= mt.SURVEY
print("ok (the new heights rows)")

# The New Zealand surveys, and the city halls' 1:10k tiles, which their collections list.
assert mt.HAMILTON_NZ_SURVEYS == ("waikato/hamilton_2025",)
assert mt.NAPIER_HASTINGS_SURVEYS == ("hawkes-bay/hawkes-bay_2023",)
assert mt.NZ_ELEVATION.format(mt.NAPIER_HASTINGS_SURVEYS[0], "dem") == \
    "https://nz-elevation.s3.ap-southeast-2.amazonaws.com/hawkes-bay/hawkes-bay_2023/dem_1m/2193/"
assert mt.nz_tile(*mt.nztm(-37.787, 175.2793))[0] == "BD33_10000_0405"
assert mt.nz_tile(*mt.nztm(-39.4928, 176.912))[0] == "BK39_10000_0103"
print("ok (the New Zealand surveys)")
