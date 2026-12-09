import json

from make_tiles import bounds, contains

# 2026-12-09: eighteen communes beside Lyon, Lille, Strasbourg and Grenoble, each tiled whole by its own entry (owner),
# outlines from the Etalab geo API (Schiltigheim's and Bischheim's MultiPolygons, every part as drawn). Each box holds its
# outline, and each mairie is in its own commune's outline only, among the commune, its city and that city's other new communes.
neighbours = {
    "Villeurbanne": {"Vénissieux": (45.6971, 4.8855), "Caluire-et-Cuire": (45.7968, 4.8422),
                     "Vaulx-en-Velin": (45.7785, 4.9202), "Bron": (45.7338, 4.9093),
                     "Oullins-Pierre-Bénite": (45.7139, 4.8072)},
    "Lille": {"Roubaix": (50.691, 3.1741), "Tourcoing": (50.724, 3.161), "Villeneuve-d'Ascq": (50.6195, 3.1318),
              "Marcq-en-Barœul": (50.6732, 3.0936), "Lambersart": (50.6474, 3.0212)},
    "Strasbourg": {"Illkirch-Graffenstaden": (48.5284, 7.7109), "Lingolsheim": (48.5559, 7.6821),
                   "Schiltigheim": (48.6052, 7.7487), "Bischheim": (48.6149, 7.752)},
    "Grenoble": {"Saint-Martin-d'Hères": (45.1837, 5.7552), "Échirolles": (45.1483, 5.7168),
                 "Meylan": (45.2098, 5.7777), "Fontaine": (45.1918, 5.6882)},
}
cities = json.load(open("cities.json"))
for city, communes in neighbours.items():
    around = (city, "Lyon", *communes) if city == "Villeurbanne" else (city, *communes)
    entries = {e["city"]: e for e in cities if e["city"] in around}
    shapes = {name: json.load(open(e["boundary"])) for name, e in entries.items()}
    for commune in communes:
        box = entries[commune]["box"]
        s, w, n, e_ = bounds(shapes[commune])
        assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], commune
    for commune, (lat, lon) in communes.items():
        assert [c for c in shapes if contains(shapes[c], lat, lon)] == [commune], commune
print("ok (communes beside Lyon, Lille, Strasbourg and Grenoble)")
