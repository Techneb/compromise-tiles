"""python3 test_neighbours_fr_west.py — stdlib asserts, no network."""
import json
from make_tiles import bounds, contains

# 2026-12-09: communes beside Bordeaux, Nantes, Rennes, Montpellier and Toulon, each tiled whole by its own entry
# (owner), outlines from the Etalab geo API (Hyères's and La Seyne-sur-Mer's MultiPolygons, every part as drawn: the
# islands, Porquerolles among them, are Hyères's). Each box holds its whole outline; each mairie is in its own commune's outline only, among the commune, its
# parent city and the parent's other new neighbours; counts-cities.json places each commune at that mairie.
neighbours = {
    "Bordeaux": {"Mérignac": (44.845, -0.6565), "Pessac": (44.8057, -0.6303), "Talence": (44.8084, -0.5886),
                 "Bègles": (44.8082, -0.5437), "Le Bouscat": (44.8653, -0.5997), "Cenon": (44.8577, -0.531)},
    "Nantes": {"Saint-Herblain": (47.2111, -1.6484), "Rezé": (47.1906, -1.5692),
               "Saint-Sébastien-sur-Loire": (47.206, -1.5018), "Orvault": (47.2708, -1.6245)},
    "Rennes": {"Cesson-Sévigné": (48.1194, -1.6032), "Saint-Grégoire": (48.1539, -1.6824), "Bruz": (48.0245, -1.7461)},
    "Montpellier": {"Castelnau-le-Lez": (43.6327, 3.8975), "Lattes": (43.5681, 3.9019), "Pérols": (43.564, 3.9536)},
    "Toulon": {"La Seyne-sur-Mer": (43.1021, 5.8811), "Hyères": (43.1197, 6.1301), "La Valette-du-Var": (43.1377, 5.984)},
}
parts = {"Hyères": 46, "La Seyne-sur-Mer": 3}
cities = json.load(open("cities.json"))
entries = {e["city"]: e for e in cities}
counts = {c["city"]: (c["lat"], c["lon"]) for c in json.load(open("counts-cities.json"))}
order = [e["city"] for e in cities]
for parent, communes in neighbours.items():
    assert order[order.index(parent) + 1:order.index(parent) + 1 + len(communes)] == list(communes), parent
    shapes = {city: json.load(open(entries[city]["boundary"])) for city in (parent, *communes)}
    for city, (lat, lon) in communes.items():
        e = entries[city]
        assert e["district"] == f"{city} (whole commune)" and e["streets"] is True, city
        assert shapes[city]["type"] == ("MultiPolygon" if city in parts else "Polygon"), city
        assert len(shapes[city]["coordinates"]) == parts.get(city, len(shapes[city]["coordinates"])), city
        s, w, n, e_ = bounds(shapes[city])
        assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
        assert [c for c in shapes if contains(shapes[c], lat, lon)] == [city], city
        assert counts[city] == (lat, lon), city
assert contains(json.load(open(entries["Hyères"]["boundary"])), 43.0, 6.2)   # Porquerolles, an island part
print("ok (neighbours of Bordeaux, Nantes, Rennes, Montpellier and Toulon)")
