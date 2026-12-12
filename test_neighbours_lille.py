"""python3 test_neighbours_lille.py — stdlib and shapely asserts, no network."""
import json
from make_tiles import bounds, contains
from shapely.geometry import MultiPolygon, Polygon

# 2026-12-12: the Métropole Européenne de Lille's other 69 communes (EPCI 200093201), each tiled whole by its own entry.
# Outlines, populations and mairies from the Etalab geo API (IGN Admin Express, Licence Ouverte 2.0), as for the 25
# communes tiled before, whose outlines it matches byte for byte. Comines and Warneton are the French communes only
# (Comines-Warneton is Belgian). The block follows Wambrechies, the last of Lille's earlier communes, by population.
neighbours = {
    "Armentières": (50.6867, 2.8825), "Comines": (50.7651, 3.0061), "Annœullin": (50.5296, 2.9313),
    "Bondues": (50.7032, 3.0921), "Lesquin": (50.5884, 3.1106), "Leers": (50.679, 3.2401),
    "La Chapelle-d'Armentières": (50.673, 2.8968), "Pérenchies": (50.6687, 2.9733), "Linselles": (50.7393, 3.0801),
    "Houplines": (50.689, 2.9081), "Wavrin": (50.5694, 2.9308), "Quesnoy-sur-Deûle": (50.7126, 3.0012),
    "La Bassée": (50.5324, 2.804), "Santes": (50.59, 2.9629), "Sainghin-en-Weppes": (50.563, 2.8999),
    "Baisieux": (50.6153, 3.2408), "Wervicq-Sud": (50.7731, 3.0496), "Erquinghem-Lys": (50.6783, 2.8458),
    "Bauvin": (50.5154, 2.8968), "Bousbecque": (50.7719, 3.0767), "Hallennes-lez-Haubourdin": (50.6159, 2.9601),
    "Sequedin": (50.6232, 2.9876), "Provin": (50.5122, 2.9148), "Toufflers": (50.6606, 3.225),
    "Templemars": (50.5762, 3.0526), "Allennes-les-Marais": (50.5372, 2.9523), "Houplin-Ancoisne": (50.562, 3.0006),
    "Fretin": (50.5594, 3.1352), "Salomé": (50.5357, 2.8421), "Chéreng": (50.6109, 3.2023),
    "Emmerin": (50.5929, 3.0025), "Lezennes": (50.6151, 3.1169), "Willems": (50.6316, 3.2403),
    "Sainghin-en-Mélantois": (50.5894, 3.1669), "Capinghem": (50.6451, 2.966), "Verlinghem": (50.6812, 2.9956),
    "Frelinghien": (50.7114, 2.9322), "Herlies": (50.5767, 2.8543), "Fournes-en-Weppes": (50.5842, 2.891),
    "Lompret": (50.6703, 2.9906), "Prémesques": (50.6559, 2.9518), "Marquillies": (50.5581, 2.869),
    "Sailly-lez-Lannoy": (50.6481, 3.2223), "Lannoy": (50.6659, 3.2116), "Deûlémont": (50.7348, 2.9449),
    "Bois-Grenier": (50.6489, 2.8743), "Aubers": (50.5948, 2.8243), "Illies": (50.561, 2.8317),
    "Forest-sur-Marque": (50.6339, 3.1892), "Vendeville": (50.575, 3.0775), "Anstaing": (50.606, 3.19),
    "Radinghem-en-Weppes": (50.622, 2.9048), "Don": (50.5473, 2.9209), "Tressin": (50.6169, 3.1925),
    "Ennetières-en-Weppes": (50.6351, 2.9394), "Hantay": (50.5338, 2.8677), "Gruson": (50.596, 3.2053),
    "Fromelles": (50.6058, 2.8537), "Carnin": (50.5183, 2.9586), "Péronne-en-Mélantois": (50.5666, 3.167),
    "Beaucamps-Ligny": (50.605, 2.916), "Noyelles-lès-Seclin": (50.5762, 3.0171), "Bouvines": (50.5792, 3.1889),
    "Le Maisnil": (50.6151, 2.8839), "Erquinghem-le-Sec": (50.6138, 2.9305), "Englos": (50.6264, 2.9573),
    "Wicres": (50.5706, 2.8676), "Escobecques": (50.622, 2.93), "Warneton": (50.7475, 2.9526),
}
earlier = ("Lille", "Roubaix", "Tourcoing", "Villeneuve-d'Ascq", "Marcq-en-Barœul", "Lambersart", "Wattrelos", "Loos",
           "La Madeleine", "Mons-en-Barœul", "Wasquehal", "Croix", "Ronchin", "Faches-Thumesnil", "Hem", "Wattignies",
           "Roncq", "Lys-lez-Lannoy", "Mouvaux", "Saint-André-lez-Lille", "Marquette-lez-Lille",
           "Neuville-en-Ferrain", "Halluin", "Haubourdin", "Seclin", "Wambrechies")


def solid(g):
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return MultiPolygon([Polygon(p[0], [r for r in p[1:] if len(r) >= 4]) for p in polys if len(p[0]) >= 4]).buffer(0)


cities = json.load(open("cities.json"))
order = [e["city"] for e in cities]
assert len(neighbours) == 69 and all(order.count(c) == 1 for c in (*earlier, *neighbours))
anchor = order.index("Wambrechies")
assert order[anchor - len(earlier) + 1:anchor + 1] == list(earlier)
assert order[anchor + 1:anchor + 70] == list(neighbours)
counts = [c["city"] for c in json.load(open("counts-cities.json"))]
anchor = counts.index("Wambrechies")
assert counts[anchor + 1:anchor + 70] == list(neighbours)
outlined = {e["city"]: json.load(open(e["boundary"])) for e in cities if e.get("boundary")}
halls = {c["city"]: c for c in json.load(open("counts-cities.json"))}
for e in (e for e in cities if e["city"] in neighbours):
    city, shape = e["city"], outlined[e["city"]]
    assert e["district"] == f"{city} (whole commune)" and e["streets"] is True and shape["type"] == "Polygon", city
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    lat, lon = neighbours[city]
    assert [c for c, g in outlined.items() if contains(g, lat, lon)] == [city], city
    assert (halls[city]["lat"], halls[city]["lon"], halls[city]["country"]) == (lat, lon, "France"), city
print("ok (Lille's 69 other communes: block, boxes, mairies, counts)")

# No new outline overlaps another French tiled outline, and each reaches Lille's earlier communes through touching ones.
french = {city for city in outlined if halls.get(city, {}).get("country") == "France"}
solids = {city: solid(outlined[city]) for city in french}
near = {city: [c for c in solids if c != city and solids[c].distance(solids[city]) < 3e-4] for city in neighbours}
for city in neighbours:
    for other in near[city]:
        assert solids[city].intersection(solids[other]).area < 3e-6, (city, other)
reached = set(earlier)
while grown := {city for city in neighbours if city not in reached and reached & set(near[city])}:
    reached |= grown
assert reached == set(earlier) | set(neighbours), set(neighbours) - reached
print("ok (Lille's 69 other communes: no overlap, each reaches Lille's earlier communes)")
