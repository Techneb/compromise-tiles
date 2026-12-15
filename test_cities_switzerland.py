"""python3 test_cities_switzerland.py — Bern, Lausanne, Lucerne, Lugano, Winterthur and St. Gallen, each tiled whole
(2026-12-16) after Basel: swissBOUNDARIES3D's outline, swissBUILDINGS3D's heights (Lausanne: the federal buildings
register's floors on OSM's footprints); no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.buildings_citygml import swissbuildings3d
from builder.buildings_measured import gwr_points
import make_tiles as mt

# City, slug, town hall.
NEW = [
    ("Bern", "bern", (46.9481, 7.4519)),
    ("Lausanne", "lausanne", (46.5214, 6.6328)),
    ("Lucerne", "lucerne", (47.0518, 8.3061)),
    ("Lugano", "lugano", (46.0049, 8.9520)),
    ("Winterthur", "winterthur", (47.4997, 8.7291)),
    ("St. Gallen", "st-gallen", (47.4240, 9.3703)),
]
CITIES = [c for c, _, _ in NEW]

# cities.json: right after Basel's entry, each whole and held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
first = names.index("Basel") + 1
assert names[first:first + len(NEW)] == CITIES, names[first:first + len(NEW)]
for city, slug, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    assert shape(outline[city]).is_valid, city
    s, w, n, e_ = bounds(outline[city])
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each town hall lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, _, (lat, lon) in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the Swiss entries and outlines)")

counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
first = cnames.index("Basel") + 1
assert cnames[first:first + len(NEW)] == CITIES, cnames[first:first + len(NEW)]
for city, _, (lat, lon) in NEW:
    assert counts[cnames.index(city)] == {"city": city, "country": "Switzerland", "lat": lat, "lon": lon}, city
print("ok (the Swiss counts)")

# Heights: one row each after Basel's, held to the outline, its box the entry's; swissBUILDINGS3D's fetch but Lausanne's.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
order = [b["city"] for b in mt.CITY_BUILDINGS]
assert order[order.index("Basel") + 1:order.index("Basel") + 1 + len(NEW)] == ["Bern", "Lucerne", "Lugano", "Winterthur", "St. Gallen", "Lausanne"]
probes = json.load(open("probes.json"))
for city, _, (lat, lon) in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city] and b["credit"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert (b["fetch"].__code__ is swissbuildings3d([]).__code__) == (city != "Lausanne"), city
    assert b["combine"] == ("floors" if city == "Lausanne" else None), city
    assert mt.CREDIT[city] == city and mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-16",
                                           **({"combine": True} if city == "Lausanne" else {})}, city
print("ok (the Swiss heights rows)")

# The register's rows (a trimmed copy of Vaud's file's columns): the commune's standing buildings with a point and floors.
rows = [{"GGDENR": "5586", "GSTAT": "1004", "GKODE": "2538280", "GKODN": "1152860", "GASTW": "5"},
        {"GGDENR": "5586", "GSTAT": "1007", "GKODE": "2538290", "GKODN": "1152870", "GASTW": "4"},   # demolished
        {"GGDENR": "5586", "GSTAT": "1004", "GKODE": "2538300", "GKODN": "1152880", "GASTW": ""},
        {"GGDENR": "5591", "GSTAT": "1004", "GKODE": "2538310", "GKODN": "1152890", "GASTW": "3"}]  # Renens
points = gwr_points(rows, "5586")
assert len(points) == 1 and points[0][2] == 5 and abs(points[0][0] - 46.5242) < 1e-4 and abs(points[0][1] - 6.6343) < 1e-4, points
print("ok (the federal buildings register's floors)")
