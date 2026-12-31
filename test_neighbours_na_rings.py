"""python3 test_neighbours_na_rings.py — the municipalities beside ten North American cities (2026-12-10), no network."""
import json
from make_tiles import bounds, contains
from shapely.geometry import shape

# Each tiled whole by its own entry (owner, 2026-12-10): the US ones on the Census TIGER place less water of 1 km² or
# more, the Canadian ones on Statistics Canada's 2026 census subdivision; each less what a tiled outline already holds
# (Montréal's old core in Pont-Viau, New York's Ellis Island). Each box holds its outline, and each city hall is in its
# own outline only, among the new entries and their parents.
halls = {
    "Los Angeles": {"Santa Monica": (34.0108, -118.4912), "West Hollywood": (34.0906, -118.3727),
                    "Beverly Hills": (34.0724, -118.3993), "Culver City": (34.0217, -118.396),
                    "Pasadena": (34.1477, -118.1442), "Glendale": (34.1464, -118.2486)},
    "Miami": {"Miami Beach": (25.7922, -80.1349), "Coral Gables": (25.7493, -80.263)},
    "Oakland": {"Berkeley": (37.8694, -122.2706)},
    "New York": {"Jersey City": (40.7181, -74.0437), "Hoboken": (40.7369, -74.0311)},
    "Chicago": {"Evanston": (42.0471, -87.6839), "Oak Park": (41.8799, -87.7784)},
    "Seattle": {"Bellevue": (47.6142, -122.1935)},
    "Washington DC": {"Alexandria": (38.8046, -77.0426)},
    "Atlanta": {"Decatur": (33.7737, -84.2965)},
    "Montréal": {"Laval": (45.5522, -73.7443), "Longueuil": (45.514, -73.4313)},
    "Vancouver": {"Burnaby": (49.2431, -122.9724)},
}
new = {city: hall for group in halls.values() for city, hall in group.items()}
cities = json.load(open("cities.json"))
entries = {e["city"]: e for e in cities if e["city"] in new}
assert set(entries) == set(new), set(new) - set(entries)
shapes = {e["city"]: json.load(open(e["boundary"])) for e in cities if e.get("boundary") and e["city"] in (*halls, *new)}
assert set(shapes) == {*halls, *new}, set(shapes)
for city in new:
    e = entries[city]
    assert e["streets"] is True and e["district"] in (f"{city} (whole city)", f"{city} (whole village)"), city
    s, w, n, e_ = bounds(shapes[city])
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
for city, (lat, lon) in new.items():
    assert [c for c in shapes if contains(shapes[c], lat, lon)] == [city], city
# No new outline overlaps another, or any outline cities.json already tiles, by more than 3e-6 deg² (the sources
# differ along shared borders).
solids = {city: shape(shapes[city]) for city in new}
tiled = {e["boundary"]: shape(json.load(open(e["boundary"]))) for e in cities
         if e.get("boundary") and e["city"] not in new and e["box"][0] < 50 and e["box"][3] < -70 and e["box"][1] > -125}
for city, g in solids.items():
    for other, h in [*solids.items(), *tiled.items()]:
        if other != city and g.intersects(h):
            assert g.intersection(h).area < 3e-6, (city, other)
counts = {c["city"]: c for c in json.load(open("counts-cities.json")) if c["city"] in new}
assert {city: (c["lat"], c["lon"]) for city, c in counts.items()} == new
assert {c["country"] for city, c in counts.items() if city in ("Laval", "Longueuil", "Burnaby")} == {"Canada"}
print(f"ok (the {len(new)} North American neighbours)")

# Heights (2026-12-10): a row of its own, named for its credit and held to its outline, only where the source was
# checked to cover the whole municipality by sampling its cells: USA Structures (Atlanta's and Miami's, national) and
# NRCan's Automatically Extracted Buildings (Burnaby's own file, Vancouver's row being the City's 2009 survey; Laval on
# the 2017-18 lidar file "600017-31 Partie NO", Montréal's file reaching only Pont-Viau, Longueuil on
# the metropolitan lidar of 2023 and 2024 since 2026-12-31).
# Every other neighbour stays on OSM's heights, whatever row a parent's unbounded box would lend its cells.
from make_tiles import building_source, cells_in, clip, CREDIT
from builder.buildings_table import CITY_BUILDINGS, usa_structures
rows = {"Miami Beach": "Miami", "Coral Gables": "Miami", "Decatur": "Atlanta", "Burnaby": "Vancouver", "Laval": "Montréal",
        "Longueuil": "Montréal"}
named = [r["city"] for r in CITY_BUILDINGS]
assert len(named) == len(set(named))
for city, parent in rows.items():
    row = next(r for r in CITY_BUILDINGS if r["city"] == city)
    assert row["boundary"] == shapes[city] and CREDIT[city] == city, city
    assert named.index(city) < named.index(parent), city
    cells = clip(cells_in(*entries[city]["box"]), shapes[city])
    assert cells and {building_source(c) for c in cells} == {city}, city
assert all(next(r for r in CITY_BUILDINGS if r["city"] == c)["fetch"] is usa_structures for c in ("Miami Beach", "Coral Gables", "Decatur"))
for city in set(new) - set(rows):
    assert city not in named, city
print("ok (their heights rows)")
