"""python3 test_neighbours_brussels.py — the Brussels-Capital Region's other 18 communes (2026-12-09), stdlib asserts, no network."""
import json
from make_tiles import bounds, building_source, cells_in, clip, contains, CREDIT
from shapely.geometry import shape

# Each commune tiled whole by its own entry (owner, 2026-12-09), on UrbIS's Municipalities (CC0). Each box holds its
# outline, and each maison communale (UrbIS's points of interest) is in its own commune's outline only, among the 19.
halls = {"Anderlecht": (50.8391, 4.3291), "Auderghem": (50.8168, 4.4278), "Berchem-Sainte-Agathe": (50.8648, 4.2949),
         "Etterbeek": (50.8366, 4.3864), "Evere": (50.8725, 4.4033), "Forest": (50.8112, 4.3189),
         "Ganshoren": (50.8699, 4.3077), "Ixelles": (50.8327, 4.3673), "Jette": (50.8758, 4.3242),
         "Koekelberg": (50.8608, 4.3312), "Molenbeek-Saint-Jean": (50.8552, 4.3389), "Saint-Gilles": (50.8249, 4.3459),
         "Saint-Josse-ten-Noode": (50.8505, 4.3695), "Schaerbeek": (50.8674, 4.3736), "Uccle": (50.8036, 4.3331),
         "Watermael-Boitsfort": (50.7981, 4.4171), "Woluwe-Saint-Lambert": (50.8437, 4.4258),
         "Woluwe-Saint-Pierre": (50.8368, 4.4271)}
entries = {e["city"]: e for e in json.load(open("cities.json")) if e["city"] in ("Brussels", *halls)}
assert set(entries) == {"Brussels", *halls}, set(entries)
shapes = {city: json.load(open(e["boundary"])) for city, e in entries.items()}
for city in halls:
    e = entries[city]
    assert e["district"] == f"{city} (whole commune)" and e["streets"] is True, city
    s, w, n, e_ = bounds(shapes[city])
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
for city, (lat, lon) in halls.items():
    assert [c for c in shapes if contains(shapes[c], lat, lon)] == [city], city
# Ixelles is two pieces (Avenue Louise is the City's), Saint-Gilles two (a 0.006 km² piece, as UrbIS draws it).
assert [len(shapes[c]["coordinates"]) for c in ("Ixelles", "Saint-Gilles")] == [2, 2]
# The 19 do not overlap. The City's outline is from another survey than UrbIS's (Monitoring des quartiers), so it
# meets its neighbours to within ~2e-6 deg² (Ixelles 2.2e-6, Schaerbeek 1.3e-6) rather than exactly.
solids = {city: shape(g) for city, g in shapes.items()}
names = sorted(solids)
for i, a in enumerate(names):
    for b in names[i + 1:]:
        assert solids[a].intersection(solids[b]).area < 3e-6, (a, b)
counts = {c["city"]: c for c in json.load(open("counts-cities.json")) if c["city"] in halls}
assert {city: (c["lat"], c["lon"]) for city, c in counts.items()} == halls and {c["country"] for c in counts.values()} == {"Belgium"}
print("ok (Brussels's communes)")

# Heights: UrbIS-Buildings3D is region-wide, so the one "Brussels" row is held to the Region's outline
# (brussels-region.geojson, the 19 merged with the City's own outline): every cell of the 19 entries takes it, under
# the credit the app already has, and a cell past the Region (Flanders) does not.
for city in entries:
    box = entries[city]["box"]
    cells = clip(cells_in(*box), shapes[city])
    assert cells and {building_source(c) for c in cells} == {"Brussels"}, city
at = lambda lat, lon: building_source(cells_in(lat, lon, lat + 0.0002, lon + 0.0002)[0])
for lat, lon in [(50.9270, 4.4270), (50.8840, 4.4720), (50.8520, 4.2300), (50.7800, 4.3100)]:   # Vilvoorde, Zaventem, Dilbeek, Drogenbos's south
    assert at(lat, lon) != "Brussels", (lat, lon)
assert CREDIT["Brussels"] == "Brussels"
print("ok (Brussels's heights, the Region)")
