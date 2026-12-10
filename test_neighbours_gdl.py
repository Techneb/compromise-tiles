"""python3 test_neighbours_gdl.py — Guadalajara and San Pedro Tlaquepaque (2026-12-10), stdlib asserts and shapely, no network."""
import json
from make_tiles import bounds, building_source, cells_in, clip, contains, CREDIT
from shapely.geometry import shape

# 2026-12-10 (owner): Guadalajara, a city of its own, and San Pedro Tlaquepaque, each tiled whole by its own entry, as
# Zapopan and Tonalá are: INEGI's municipio through OCHA COD-AB, less what Zapopan's and Tonalá's outlines already hold
# (their old cores reach past their municipios). Each box holds its outline, and each town hall is in its own outline
# only, among the four.
halls = {"Guadalajara": (20.6778, -103.348), "San Pedro Tlaquepaque": (20.6394, -103.3109)}
earlier = ("Zapopan", "Tonalá")
entries = {e["city"]: e for e in json.load(open("cities.json")) if e["city"] in (*earlier, *halls)}
assert set(entries) == {*earlier, *halls}, set(entries)
shapes = {city: json.load(open(e["boundary"])) for city, e in entries.items()}
for city in halls:
    e = entries[city]
    assert e["district"] == f"{city} (whole municipality)" and e["streets"] is True, city
    s, w, n, e_ = bounds(shapes[city])
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
for city, (lat, lon) in {**halls, "Zapopan": (20.7211, -103.3874), "Tonalá": (20.6226, -103.2417)}.items():
    assert [c for c in shapes if contains(shapes[c], lat, lon)] == [city], city
solids = {city: shape(g) for city, g in shapes.items()}
for a in halls:
    for b in solids:
        assert a == b or solids[a].intersection(solids[b]).area < 3e-6, (a, b)
counts = {c["city"]: c for c in json.load(open("counts-cities.json")) if c["city"] in halls}
assert {city: (c["lat"], c["lon"]) for city, c in counts.items()} == halls and {c["country"] for c in counts.values()} == {"Mexico"}
print("ok (Guadalajara and San Pedro Tlaquepaque)")

# Heights: Google's Open Buildings 2.5D raster, as Zapopan's, one row each held to its outline, under its own name.
for city in halls:
    cells = clip(cells_in(*entries[city]["box"]), shapes[city])
    assert cells and {building_source(c) for c in cells} == {city}, city
    assert CREDIT[city] == "GoogleOpenBuildings", city
print("ok (their heights)")
