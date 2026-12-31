"""python3 test_neighbours_dec31_us.py — towns beside Los Angeles, Anaheim, Oakland and Belgrade, Napoleon (Ohio), Hartford and
West Hartford (2026-12-31), each tiled whole inside its official outline; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder import buildings_table as bt
import make_tiles as mt

SOCAL, ORANGE = "USGS_LPC_CA_SoCal_Wildfires_B1_2018_LAS_2019", "CA_OrangeCo_2011"
# City: outline, a centre, the 3DEP projects in the order asked (none: OSM's heights).
NEW = {
    "Napoleon": ("napoleon-oh", (41.3921, -84.1252), ["USGS_LPC_OH_LowerMaumee_B16_2016_LAS_2017"]),
    "La Habra": ("la-habra", (33.9319, -117.9462), ["CA_LosAngeles_1_B23", SOCAL]),
    "Santa Ana": ("santa-ana", (33.7478, -117.8722), [SOCAL, ORANGE]),
    "Tustin": ("tustin", (33.742, -117.8236), [SOCAL, ORANGE]),
    "North Tustin": ("north-tustin", (33.7644, -117.7945), [SOCAL, ORANGE]),
    "Rosemead": ("rosemead", (34.0806, -118.0728), ["CA_LosAngeles_1_B23"]),
    "Temple City": ("temple-city", (34.1072, -118.0578), ["CA_LosAngeles_1_B23"]),
    "Alameda": ("alameda", (37.7653, -122.242), ["CA_AlamedaCo_3_2021", "CA_AlamedaCo_2_2021"]),
    "West Hartford": ("west-hartford", (41.762, -72.742), ["CT_Statewide_B5_2016"]),
    "Hartford": ("hartford", (41.7637, -72.6734), [f"CT_Statewide_B{n}_2016" for n in (4, 5, 6)]),
    "Čukarica": ("cukarica", (44.6765, 20.3925), []),
}
entries = json.load(open("cities.json"))
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
counts = {c["city"]: (c["lat"], c["lon"]) for c in json.load(open("counts-cities.json"))}
probes = json.load(open("probes.json"))
for city, (slug, (lat, lon), projects) in NEW.items():
    [e] = [e for e in entries if e["city"] == city]
    assert e["streets"] is True and e["boundary"] == f"boundaries/{slug}.geojson", city
    (s, w, n, e_), box = bounds(outline[city]), e["box"]
    assert all(0 <= d < 1.01e-4 for d in (s - box[0], w - box[1], box[2] - n, box[3] - e_)), city
    assert counts[city] == (lat, lon), city
    # The centre is in no other tiled outline, and no tiled outline overlaps by more than two surveys' lines meeting.
    near = [o for o in entries if o["city"] != city and o.get("boundary") and o["box"][0] <= box[2] and o["box"][2] >= box[0]
            and o["box"][1] <= box[3] and o["box"][3] >= box[1]]
    solid = shape(outline[city])
    assert solid.is_valid and contains(outline[city], lat, lon) and not any(contains(outline[o["city"]], lat, lon) for o in near), city
    for o in near: assert solid.intersection(shape(outline[o["city"]]).buffer(0)).area < 3e-6, (city, o["city"])
    # Heights: a row of its own, asked before any older row whose box reaches the centre.
    cell = mt.cells_in(lat, lon, lat, lon)[0]
    assert mt.building_source(cell) == (city if projects else "OSM"), city
    if not projects: continue
    [row] = [b for b in mt.CITY_BUILDINGS if b["city"] == city]
    source = row["fetch"].source
    assert [p for _, p, _ in (source if isinstance(source[0], tuple) else [source])] == projects, city
    assert row["boundary"] == outline[city] and row["combine"] == "metres", city
    assert probes[f"buildings/{city}"] == {"key": cell.key, "picked": "2026-12-31", "combine": True}, city

# newest_lidar: each footprint once, from the first survey that reads it.
def footprint(at, height): return {"outline": [{"latitude": at, "longitude": 0}], "height": height}
surveys = {"new": [footprint(1, 10)], "old": [footprint(1, 5), footprint(2, 7)]}
real, bt.point_cloud = bt.point_cloud, lambda name, project, lat0: type("S", (), {
    "__call__": lambda self, rect: surveys[project], "source": (name, project, lat0)})()
try: read = bt.newest_lidar(0, "new", "old")(None)
finally: bt.point_cloud = real
assert [(b["outline"][0]["latitude"], b["height"]) for b in read] == [(1, 10), (2, 7)], read
print("ok", len(NEW))
