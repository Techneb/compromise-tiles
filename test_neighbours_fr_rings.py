"""python3 test_neighbours_fr_rings.py — stdlib and shapely asserts, no network."""
import json
from make_tiles import bounds, contains
from shapely.geometry import box as rect, MultiPolygon, Polygon

# 2026-12-10: every French commune of 10,000 people or more in the same intercommunality (EPCI) as a tiled French city
# whose outline touches a tiled entry (the city, a tiled neighbour, a box, or a commune of this same round), each tiled
# whole by its own entry (owner). Outlines, populations and mairies from the Etalab geo API (IGN Admin Express, Licence
# Ouverte 2.0); MultiPolygons kept as drawn (islands, Six-Fours-les-Plages's 27 among them). Saint-Gilles in the Gard
# is "Saint-Gilles (Gard)", as Brussels has a Saint-Gilles. Each parent's block follows its last tiled neighbour.
neighbours = {
    "Rouen": {"Saint-Étienne-du-Rouvray": (49.3798, 1.1083), "Oissel-sur-Seine": (49.3397, 1.0897),
              "Maromme": (49.4812, 1.0394)},
    "Perpignan": {"Canet-en-Roussillon": (42.7058, 3.0088), "Saint-Estève": (42.7077, 2.8462),
                  "Cabestany": (42.6789, 2.9372)},
    "Nice": {"Cagnes-sur-Mer": (43.6637, 7.1488), "Saint-Laurent-du-Var": (43.6752, 7.1918),
             "Vence": (43.7228, 7.1135), "La Trinité": (43.743, 7.3137)},
    "Metz": {"Montigny-lès-Metz": (49.0999, 6.1531), "Woippy": (49.1511, 6.1508), "Marly": (49.06, 6.1547)},
    "Cannes": {"Le Cannet": (43.5766, 7.0191), "Mandelieu-la-Napoule": (43.5428, 6.9319),
               "Mougins": (43.5994, 6.9946)},
    "Grenoble": {"Saint-Égrève": (45.2334, 5.6815), "Seyssinet-Pariset": (45.1805, 5.6964),
                 "Sassenage": (45.2066, 5.6637), "Le Pont-de-Claix": (45.1233, 5.698), "Eybens": (45.1477, 5.7506)},
    "Lorient": {"Ploemeur": (47.7368, -3.4263), "Guidel": (47.7893, -3.4891)},
    "Lyon": {"Saint-Priest": (45.6946, 4.9356), "Meyzieu": (45.7655, 5.0053), "Rillieux-la-Pape": (45.8187, 4.8978),
             "Décines-Charpieu": (45.7684, 4.957), "Tassin-la-Demi-Lune": (45.7613, 4.7772),
             "Sainte-Foy-lès-Lyon": (45.7362, 4.7997), "Saint-Genis-Laval": (45.6986, 4.794),
             "Saint-Fons": (45.7086, 4.8533), "Écully": (45.7756, 4.7786), "Francheville": (45.7356, 4.7644),
             "Mions": (45.6639, 4.9574), "Craponne": (45.7435, 4.7235), "Corbas": (45.6709, 4.8992),
             "Chassieu": (45.7435, 4.9725), "Feyzin": (45.6693, 4.8563)},
    "Paris": {"Savigny-sur-Orge": (48.6797, 2.3457), "Viry-Châtillon": (48.6713, 2.375)},
    "Marseille": {"Martigues": (43.4055, 5.0487), "Aubagne": (43.2924, 5.5695), "Istres": (43.517, 4.9898),
                  "Salon-de-Provence": (43.6407, 5.099), "Miramas": (43.5805, 5.0012),
                  "Les Pennes-Mirabeau": (43.4003, 5.34), "Allauch": (43.3362, 5.4817),
                  "Châteauneuf-les-Martigues": (43.383, 5.1647), "Fos-sur-Mer": (43.4546, 4.9435),
                  "Port-de-Bouc": (43.4054, 4.9859), "Septèmes-les-Vallons": (43.3991, 5.3661),
                  "Plan-de-Cuques": (43.3456, 5.4619), "Pélissanne": (43.6313, 5.1521),
                  "Gignac-la-Nerthe": (43.3934, 5.2357), "Lambesc": (43.655, 5.2622)},
    "Aix-en-Provence": {"Vitrolles": (43.448, 5.2498), "Marignane": (43.4172, 5.2155), "Gardanne": (43.4557, 5.4706),
                        "Bouc-Bel-Air": (43.4511, 5.4137), "Berre-l'Étang": (43.4758, 5.1673),
                        "Rognac": (43.4896, 5.2292), "Fuveau": (43.4539, 5.5609), "Cabriès": (43.4412, 5.38)},
    "Caen": {"Hérouville-Saint-Clair": (49.2035, -0.3337), "Ifs": (49.1374, -0.3494),
             "Mondeville": (49.1769, -0.3198)},
    "Mulhouse": {"Wittenheim": (47.8107, 7.3395), "Illzach": (47.7816, 7.3469), "Rixheim": (47.7445, 7.3967),
                 "Kingersheim": (47.7895, 7.3344), "Riedisheim": (47.7492, 7.3685), "Wittelsheim": (47.8092, 7.2406),
                 "Pfastatt": (47.7686, 7.302)},
    "Annecy": {"Fillière": (45.9989, 6.251)},
    "Reims": {"Tinqueux": (49.2504, 3.989)},
    "Pau": {"Billère": (43.3021, -0.3975), "Lons": (43.316, -0.4073)},
    "Le Havre": {"Montivilliers": (49.5457, 0.1924)},
    "Lille": {"Wattrelos": (50.7018, 3.2156), "Loos": (50.6151, 3.0148), "La Madeleine": (50.654, 3.0739),
              "Mons-en-Barœul": (50.6426, 3.1104), "Wasquehal": (50.6695, 3.1308), "Halluin": (50.7827, 3.1246),
              "Croix": (50.6804, 3.156), "Ronchin": (50.6059, 3.0784), "Faches-Thumesnil": (50.6028, 3.0696),
              "Hem": (50.6542, 3.1841), "Wattignies": (50.5878, 3.0508), "Haubourdin": (50.611, 2.9827),
              "Roncq": (50.7536, 3.1234), "Lys-lez-Lannoy": (50.6701, 3.2151), "Mouvaux": (50.7015, 3.1412),
              "Seclin": (50.545, 3.0257), "Saint-André-lez-Lille": (50.6611, 3.05),
              "Marquette-lez-Lille": (50.6767, 3.0643), "Wambrechies": (50.6868, 3.052),
              "Neuville-en-Ferrain": (50.7497, 3.1529)},
    "Antibes": {"Vallauris": (43.5798, 7.0555), "Villeneuve-Loubet": (43.6581, 7.1219),
                "Valbonne": (43.6401, 7.0076), "Biot": (43.6284, 7.0962)},
    "Arles": {"Tarascon": (43.806, 4.6575), "Saint-Martin-de-Crau": (43.6387, 4.812)},
    "Dijon": {"Chenôve": (47.2939, 5.0056), "Talant": (47.3358, 5.0049), "Chevigny-Saint-Sauveur": (47.302, 5.1344)},
    "Brest": {"Guipavas": (48.4362, -4.401), "Plouzané": (48.3803, -4.6012), "Le Relecq-Kerhuon": (48.4075, -4.3963)},
    "Nîmes": {"Saint-Gilles (Gard)": (43.677, 4.4336)},
    "Toulouse": {"Saint-Jean": (43.6652, 1.5043), "Villeneuve-Tolosane": (43.5257, 1.3436)},
    "Bordeaux": {"Villenave-d'Ornon": (44.7829, -0.5717), "Saint-Médard-en-Jalles": (44.8959, -0.7173),
                 "Gradignan": (44.7725, -0.6083), "Lormont": (44.8802, -0.5231), "Eysines": (44.8859, -0.6487),
                 "Bruges": (44.8815, -0.6127), "Floirac": (44.8305, -0.5276), "Blanquefort": (44.9087, -0.6295),
                 "Le Haillan": (44.8731, -0.6777), "Le Taillan-Médoc": (44.9047, -0.6694),
                 "Parempuyre": (44.9478, -0.6051)},
    "Montpellier": {"Juvignac": (43.6135, 3.805), "Saint-Jean-de-Védas": (43.5757, 3.8269),
                    "Villeneuve-lès-Maguelone": (43.5332, 3.8619)},
    "Rennes": {"Saint-Jacques-de-la-Lande": (48.0806, -1.713), "Betton": (48.1824, -1.6402),
               "Pacé": (48.1467, -1.7728), "Chantepie": (48.0884, -1.6204)},
    "Tours": {"Joué-lès-Tours": (47.3515, 0.6623), "Saint-Cyr-sur-Loire": (47.3991, 0.6675),
              "Saint-Pierre-des-Corps": (47.39, 0.7187), "Saint-Avertin": (47.3678, 0.7269),
              "Chambray-lès-Tours": (47.3392, 0.714), "Fondettes": (47.4049, 0.6), "La Riche": (47.3885, 0.6578)},
    "Saint-Étienne": {"Saint-Chamond": (45.4762, 4.5127)},
    "Nantes": {"Vertou": (47.1677, -1.4734), "Couëron": (47.2119, -1.7276), "Carquefou": (47.2991, -1.4926),
               "La Chapelle-sur-Erdre": (47.2994, -1.5513), "Bouguenais": (47.1792, -1.6188),
               "Sainte-Luce-sur-Loire": (47.248, -1.4833), "Thouaré-sur-Loire": (47.2673, -1.4397)},
    "Orléans": {"Olivet": (47.8653, 1.8972), "Saint-Jean-de-Braye": (47.9121, 1.9709),
                "Fleury-les-Aubrais": (47.9312, 1.9209), "Saran": (47.9517, 1.8745),
                "Saint-Jean-de-la-Ruelle": (47.9127, 1.8742), "La Chapelle-Saint-Mesmin": (47.8872, 1.8404),
                "Ingré": (47.92, 1.828)},
    "Angers": {"Loire-Authion": (47.4088, -0.3186), "Trélazé": (47.446, -0.4669), "Avrillé": (47.5053, -0.5907),
               "Les Ponts-de-Cé": (47.4246, -0.5246)},
    "Nancy": {"Vandœuvre-lès-Nancy": (48.6602, 6.1726), "Laxou": (48.6853, 6.1519),
              "Villers-lès-Nancy": (48.6732, 6.1539), "Maxéville": (48.7125, 6.163)},
    "Clermont-Ferrand": {"Cournon-d'Auvergne": (45.7418, 3.1994), "Chamalières": (45.7741, 3.0673),
                         "Beaumont": (45.754, 3.0859), "Aubière": (45.751, 3.1107), "Gerzat": (45.8239, 3.1442)},
    "Le Mans": {"Allonnes": (47.9685, 0.1606)},
    "Versailles": {"Le Chesnay-Rocquencourt": (48.8265, 2.1253), "Saint-Cyr-l'École": (48.7996, 2.0671),
                   "La Celle-Saint-Cloud": (48.8484, 2.1362), "Bois-d'Arcy": (48.8011, 2.0311),
                   "Fontenay-le-Fleury": (48.8109, 2.0457)},
    "Toulon": {"Six-Fours-les-Plages": (43.0933, 5.8393), "La Garde": (43.124, 6.0102), "La Crau": (43.1478, 6.073),
               "Ollioules": (43.1398, 5.8479), "Le Pradet": (43.1076, 6.0212)},
    "Avignon": {"Le Pontet": (43.9591, 4.8638), "Villeneuve-lès-Avignon": (43.9637, 4.7971),
                "Vedène": (43.978, 4.9041)},
    "Limoges": {"Panazol": (45.8372, 1.3057), "Couzeix": (45.8778, 1.2383)},
}
parts = {"Saint-Laurent-du-Var": 7, "Ploemeur": 3, "Vallauris": 3, "Plouzané": 2, "Villeneuve-lès-Maguelone": 2, "La Garde": 2, "Six-Fours-les-Plages": 27, "Berre-l'Étang": 4, "Martigues": 7, "Châteauneuf-les-Martigues": 2}
after = {"Lyon": "Oullins-Pierre-Bénite", "Lille": "Lambersart", "Bordeaux": "Cenon", "Nantes": "Orvault",
         "Montpellier": "Pérols", "Grenoble": "Fontaine", "Toulouse": "Saint-Orens-de-Gameville", "Rennes": "Bruz",
         "Toulon": "La Valette-du-Var"}


def solid(g):
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return MultiPolygon([Polygon(p[0], [r for r in p[1:] if len(r) >= 4]) for p in polys if len(p[0]) >= 4]).buffer(0)


cities = json.load(open("cities.json"))
order = [e["city"] for e in cities]
new = {city: hall for communes in neighbours.values() for city, hall in communes.items()}
assert len(new) == 182 and len(set(order)) == len(set(order) - set(new)) + 182
outlined = {e["city"]: json.load(open(e["boundary"])) for e in cities if e.get("boundary")}
boxes = [rect(e["box"][1], e["box"][0], e["box"][3], e["box"][2]) for e in cities if not e.get("boundary")]
counts = {c["city"]: c for c in json.load(open("counts-cities.json"))}
for parent, communes in neighbours.items():
    anchor = max(i for i, c in enumerate(order) if c == after.get(parent, parent))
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
print("ok (the French rings: blocks, boxes, mairies, counts)")

# No new outline overlaps another tiled outline, and each touches a tiled outline or box other than its own. Bordeaux's
# outline is Bordeaux Métropole's (secteurs de vie), not IGN's, so two IGN neighbours cross its northern edge by a
# sliver: Bruges by 6.0e-6 deg² (16 m wide on average), Blanquefort by 2.0e-5 (a ~100 m strip along the Jalle).
seams = {("Bruges", "Bordeaux"): 7e-6, ("Blanquefort", "Bordeaux"): 2.1e-5}
solids = {city: solid(g) for city, g in outlined.items()}
for city in new:
    near = [c for c in solids if c != city and solids[c].distance(solids[city]) < 3e-4]
    assert near or any(b.distance(solids[city]) < 3e-4 for b in boxes), city
    for other in near:
        assert solids[city].intersection(solids[other]).area < seams.get((city, other), 3e-6), (city, other)
print("ok (the French rings: no overlap, each touches a tiled entry)")
