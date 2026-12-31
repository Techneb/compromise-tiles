"""python3 test_neighbours_sydney.py — the councils around Sydney, each tiled whole, Coleambally's box, and their
heights rows (2026-12-31); no network."""
import json
from shapely.geometry import shape
from builder import patch
from builder.cells import bounds, contains
import make_tiles as mt
from builder.overture import overture_buildings as buildings

entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
first = names.index("Parramatta")
NEW = names[first:first + 25]
assert NEW[-1] == "Penrith" and names[first + 25] == "Coleambally" and all(names.count(c) == 1 for c in NEW + ["Coleambally"])
by = {c: entries[names.index(c)] for c in NEW + ["Coleambally"]}
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary") and e["box"][0] < -30 and e["box"][1] > 140}
counts = {c["city"]: (c["lat"], c["lon"]) for c in json.load(open("counts-cities.json"))}
probes, rows = json.load(open("probes.json")), mt.CITY_BUILDINGS
at = lambda lat, lon: mt.building_source(mt.cells_in(lat, lon, lat, lon)[0])

for city in NEW:
    e, g, centre = by[city], outline[city], counts[city]
    assert shape(g).is_valid and e["streets"] is True and e["overture"] is True, city
    s, w, n, east = bounds(g)
    assert all(0 <= d < 1.01e-4 for d in (s - e["box"][0], w - e["box"][1], e["box"][2] - n, e["box"][3] - east)), city
    assert [c for c in outline if contains(outline[c], *centre)] == [city], city
    row = next(b for b in rows if b["city"] == city)
    assert (row["lat"], row["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])) and row["boundary"] == g, city
    assert at(*centre) == city and f"buildings/{city}" in probes, city
    assert len(mt.clip(mt.cells_in(*e["box"]), g)) < 20_000, city

# No two outlines overlap by more than two surveys' lines meeting.
for city in NEW:
    for other in outline:
        assert other == city or shape(outline[other]).intersection(shape(outline[city])).area < 3e-6, (city, other)

# Sydney's row takes its box's cells that no council's does; Coleambally stays on OSM.
assert at(*counts["Sydney"]) == "Sydney" and at(*counts["Coleambally"]) == "OSM" and "Coleambally" not in {b["city"] for b in rows}

# A row's cell: a mapper's levels stay, an estimate lands on OSM's outline, and Overture's outline is added with its own.
def square(lat, lon, d=5e-5): return [mt.vertex(lat + y, lon + x) for y, x in ((-d, -d), (-d, d), (d, d), (d, -d))]
def geo(ring): return json.dumps({"type": "Polygon", "coordinates": [[[p["longitude"], p["latitude"]] for p in ring + ring[:1]]]})
levels, bare, lacking = square(-33.8170, 151.0030), square(-33.8172, 151.0040), square(-33.8174, 151.0050)
ml, osm = [("", "Microsoft ML Buildings")], [("", "OpenStreetMap"), ("/properties/height", "Microsoft ML Buildings")]
patch(osm_buildings=lambda rect, tagged=False: [dict(mt.building(levels, mt.osm_height({"building:levels": "8"})), tagged="levels"), mt.building(bare)],
      overture_buildings=lambda rect, footprints=False: [(geo(lacking), 4.5, None, ml)] if footprints else
      [(geo(levels), 12.0, None, osm), (geo(bare), 6.5, None, osm), (geo(lacking), 4.5, None, ml)])
got = mt.FETCH_BUILDINGS["Parramatta"]((-33.82, 151.0, -33.81, 151.01))
assert [(b["height"], bool(b.get("guessed")), bool(b.get("added"))) for b in got] == [(24.0, False, False), (6.5, False, False), (4.5, False, True)], got
assert mt.combined_name("Parramatta", added=True) == "OvertureFootprints+Overture+OSM"

# overture_buildings: read a square at a time and held; the rect cut to the building's corner, on either side of a square's edge.
import builder.overture as ov
asked = []
def fake_square(ky, kx):
    asked.append((ky, kx))
    return [(-33.805, 150.995, "west", None, None, ml)] if kx == 1509 else [(-33.805, 151.005, "east", 9.0, None, osm), (-33.85, 151.05, "far", 3.0, None, ml)]
ov.overture_square = fake_square
rect = (-33.81, 150.99, -33.801, 151.01)
assert [b[0] for b in buildings(rect)] == ["east"] and asked == [(-339, 1509), (-339, 1510)], asked
assert [b[0] for b in buildings(rect, footprints=True)] == ["west"]
print("ok", len(NEW))
