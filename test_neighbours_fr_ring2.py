"""python3 test_neighbours_fr_ring2.py — stdlib and shapely asserts, no network."""
import json
from make_tiles import bounds, contains
from shapely.geometry import box as rect, MultiPolygon, Polygon

# 2026-12-11: the second ring (owner, through Main). The 38 communes of 10,000 people or more that the first ring
# (test_neighbours_fr_rings.py, 2026-12-10) left out because they touched only another new commune: each is in the
# same intercommunality (EPCI) as a tiled French city and touches an entry tiled before this round, first ring included.
# Each is tiled whole by its own entry. Outlines, populations and mairies from the Etalab geo API (IGN Admin Express,
# Licence Ouverte 2.0). Each parent's block follows the last commune of its first ring.
neighbours = {
    "Lyon": {"Meyzieu": (45.7655, 5.0053), "Mions": (45.6639, 4.9574), "Craponne": (45.7435, 4.7235)},
    "Paris": {"Viry-Châtillon": (48.6713, 2.375)},
    "Marseille": {"Martigues": (43.4055, 5.0487), "Istres": (43.517, 4.9898), "Salon-de-Provence": (43.6407, 5.099),
                  "Miramas": (43.5805, 5.0012), "Châteauneuf-les-Martigues": (43.383, 5.1647),
                  "Port-de-Bouc": (43.4054, 4.9859), "Pélissanne": (43.6313, 5.1521),
                  "Gignac-la-Nerthe": (43.3934, 5.2357), "Lambesc": (43.655, 5.2622)},
    "Mulhouse": {"Wittenheim": (47.8107, 7.3395), "Rixheim": (47.7445, 7.3967), "Wittelsheim": (47.8092, 7.2406)},
    "Lille": {"Halluin": (50.7827, 3.1246), "Haubourdin": (50.611, 2.9827), "Seclin": (50.545, 3.0257),
              "Wambrechies": (50.6868, 3.052)},
    "Brest": {"Le Relecq-Kerhuon": (48.4075, -4.3963)},
    "Bordeaux": {"Le Taillan-Médoc": (44.9047, -0.6694), "Parempuyre": (44.9478, -0.6051)},
    "Nantes": {"Thouaré-sur-Loire": (47.2673, -1.4397)},
    "Angers": {"Loire-Authion": (47.4088, -0.3186)},
    "Toulon": {"Le Pradet": (43.1076, 6.0212)},
    "Rouen": {"Oissel-sur-Seine": (49.3397, 1.0897)},
    "Nice": {"Cagnes-sur-Mer": (43.6637, 7.1488), "Vence": (43.7228, 7.1135)},
    "Lorient": {"Guidel": (47.7893, -3.4891)},
    "Aix-en-Provence": {"Marignane": (43.4172, 5.2155), "Berre-l'Étang": (43.4758, 5.1673),
                        "Fuveau": (43.4539, 5.5609)},
    "Tours": {"Fondettes": (47.4049, 0.6)},
    "Orléans": {"La Chapelle-Saint-Mesmin": (47.8872, 1.8404), "Ingré": (47.92, 1.828)},
    "Versailles": {"Bois-d'Arcy": (48.8011, 2.0311), "Fontenay-le-Fleury": (48.8109, 2.0457)},
}
parts = {"Berre-l'Étang": 4, "Martigues": 7, "Châteauneuf-les-Martigues": 2}
ring1 = {}
exec("ring1 = " + open("test_neighbours_fr_rings.py").read().split("neighbours = ", 1)[1].split("\nparts = ")[0])


def solid(g):
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return MultiPolygon([Polygon(p[0], [r for r in p[1:] if len(r) >= 4]) for p in polys if len(p[0]) >= 4]).buffer(0)


cities = json.load(open("cities.json"))
order = [e["city"] for e in cities]
new = {city: hall for communes in neighbours.values() for city, hall in communes.items()}
assert len(new) == 38 and len(set(order)) == len(set(order) - set(new)) + 38
outlined = {e["city"]: json.load(open(e["boundary"])) for e in cities if e.get("boundary")}
boxes = [rect(e["box"][1], e["box"][0], e["box"][3], e["box"][2]) for e in cities if not e.get("boundary")]
counts = {c["city"]: c for c in json.load(open("counts-cities.json"))}
for parent, communes in neighbours.items():
    anchor = order.index(list(ring1[parent])[-1])
    assert order[anchor + 1:anchor + 1 + len(communes)] == list(communes), parent
for e in (e for e in cities if e["city"] in new):
    city, shape = e["city"], outlined[e["city"]]
    assert e["district"] == f"{city} (whole commune)" and e["streets"] is True, city
    assert shape["type"] == ("MultiPolygon" if city in parts else "Polygon"), city
    assert city not in parts or len(shape["coordinates"]) == parts[city], city
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    lat, lon = new[city]
    assert [c for c, g in outlined.items() if contains(g, lat, lon)] == [city], city
    assert (counts[city]["lat"], counts[city]["lon"], counts[city]["country"]) == (lat, lon, "France"), city
print("ok (the French second ring: blocks, boxes, mairies, counts)")

# No new outline overlaps another tiled outline. Each touches an entry tiled before this round, except five that
# reach one only through this round's other communes (the owner took all 38): Martigues, Pélissanne,
# Châteauneuf-les-Martigues and Vence one commune out, Lambesc two.
further = {"Martigues": 2, "Pélissanne": 2, "Châteauneuf-les-Martigues": 2, "Vence": 2, "Lambesc": 3}
solids = {city: solid(g) for city, g in outlined.items()}
near = {city: [c for c in solids if c != city and solids[c].distance(solids[city]) < 3e-4] for city in new}
ring = {city: 1 for city in new
        if [c for c in near[city] if c not in new] or any(b.distance(solids[city]) < 3e-4 for b in boxes)}
for k in (2, 3):
    ring.update({city: k for city in new if city not in ring and any(ring.get(c) == k - 1 for c in near[city])})
assert ring == {**{city: 1 for city in new}, **further}, ring
for city in new:
    for other in near[city]:
        assert solids[city].intersection(solids[other]).area < 3e-6, (city, other)
print("ok (the French second ring: no overlap, each reaches an entry tiled before this round)")
