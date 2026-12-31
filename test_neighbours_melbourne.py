"""python3 test_neighbours_melbourne.py — Greater Melbourne around the City of Melbourne (2026-12-31): each municipality its
own entry (the nine largest: their urban area), Overture's estimated heights, no cell between two of them lost; no network."""
import json
from shapely.geometry import shape
from builder import patch
from builder.cells import bounds, cells_in, clip, contains
from builder.buildings_table import in_feed
import make_tiles as mt

NEW = {  # city: a landmark
    "Port Phillip": (-37.8676, 144.974), "Stonnington": (-37.8497, 144.993), "Merri-bek": (-37.768, 144.962), "Darebin": (-37.7705, 144.9985),
    "Maribyrnong": (-37.8, 144.8995), "Moonee Valley": (-37.7655, 144.92), "Boroondara": (-37.8225, 145.0345), "Glen Eira": (-37.8855, 145.005),
    "Bayside": (-37.9055, 144.9965), "Monash": (-37.8785, 145.164), "Whitehorse": (-37.8185, 145.123), "Hobsons Bay": (-37.8615, 144.8955),
    "Kingston (Victoria)": (-37.989, 145.062), "Manningham": (-37.785, 145.125), "Banyule": (-37.7565, 145.07), "Brimbank": (-37.7885, 144.832),
    "Maroondah": (-37.8145, 145.229), "Knox": (-37.869, 145.2415), "Greater Dandenong": (-37.987, 145.215), "Frankston": (-38.143, 145.1245),
    "Wyndham": (-37.9, 144.662), "Casey": (-38.0275, 145.3), "Hume": (-37.68, 144.919), "Whittlesea": (-37.653, 145.022), "Melton": (-37.683, 144.583),
    "Mornington Peninsula": (-38.2185, 145.038), "Cardinia": (-38.077, 145.485), "Nillumbik": (-37.712, 145.148), "Yarra Ranges": (-37.7565, 145.352),
}
entries = json.load(open("cities.json"))
by = {e["city"]: e for e in entries if e.get("boundary")}
outline = {c: json.load(open(by[c]["boundary"])) for c in [*NEW, "Melbourne", "Yarra"]}
cells = {c: {x.key for x in clip(cells_in(*by[c]["box"]), g)} for c, g in outline.items()}
counts = {c["city"]: c for c in json.load(open("counts-cities.json"))}
rows = {b["city"]: b for b in mt.CITY_BUILDINGS}
for city, (lat, lon) in NEW.items():
    e, b = by[city], rows[city]
    assert [x["city"] for x in entries].count(city) == 1 and e["streets"] is True and e["overture"] is True, city
    s, w, n, e_ = bounds(outline[city])
    assert all(0 <= d < 1.1e-4 for d in (s - e["box"][0], w - e["box"][1], e["box"][2] - n, e["box"][3] - e_)), city
    assert shape(outline[city]).is_valid and 500 < len(cells[city]) < 8000, (city, len(cells[city]))   # well inside a job's time
    assert [c for c, g in outline.items() if contains(g, lat, lon)] == [city], city
    assert b["fetch"] is mt.overture_heights and b["combine"] == "floors" and b["boundary"] == outline[city], city
    assert next(r for r in mt.CITY_BUILDINGS if in_feed(r, lat, lon)) is b and city not in mt.SURVEY, city
    assert (counts[city]["lat"], counts[city]["lon"]) == (lat, lon), city

# No cell belongs to two of them, none but Yarra's asks Yarra's portal, and none between the inner ones is left out.
assert sum(map(len, cells.values())) == len(set().union(*cells.values()))
for city in NEW:
    asked = {mt.building_source(c) for c in cells_in(*by[city]["box"]) if c.key in cells[city]}
    assert asked == {city}, (city, asked)
middle = cells_in(-37.92, 144.9, -37.72, 145.15)
gone = [c.key for c in middle if c.key not in set().union(*cells.values())]
bay = [c for c in middle if c.key in set(gone) and not (c.lon < 145.0 and c.lat < -37.83)]   # Hobsons Bay's water
assert not bay, [(c.lat, c.lon) for c in bay]

# A ~4 km cell over an entry's edge is read whole for streets-main/ and places/ (the neighbour writes the same tile).
read = []
class Stop(Exception): pass
def osm(pbf, rect): read.append(rect); raise Stop
real = mt.OSM, mt.geofabrik, mt.extract_of
mt.OSM, mt.geofabrik, mt.extract_of = osm, (lambda *a, **k: ("x", "disk")), (lambda *a: "x")
box = by["Stonnington"]["box"]
wide = [c for c in cells_in(*box, scale=mt.MAIN)]
for layers, whole in ((["streets-main"], True), (["venues"], False)):
    try: mt.run("t", tuple(box), "out-none", 5, layers, "extracts", boundary=None, city="Stonnington")
    except Stop: pass
    s, w, n, e = read.pop()
    assert all(s <= c.s and w <= c.w and c.n <= n and c.e <= e for c in wide) is whole, layers
mt.OSM, mt.geofabrik, mt.extract_of = real
print("ok", len(NEW))
