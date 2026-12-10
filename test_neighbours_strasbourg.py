import json

from make_tiles import bounds, contains

# 2026-12-10: the Eurométropole de Strasbourg's other 28 communes, each tiled whole by its own entry (owner), outlines
# from the Etalab geo API. Each box holds its outline, and each mairie is in its own commune's outline only, among
# Strasbourg and all 32 of its tiled neighbours.
neighbours = {
    "Ostwald": (48.5511, 7.7137), "Hœnheim": (48.6213, 7.7558), "Souffelweyersheim": (48.6355, 7.7412),
    "Geispolsheim": (48.5147, 7.6437), "Eckbolsheim": (48.5789, 7.6877), "Vendenheim": (48.6657, 7.7106),
    "Eschau": (48.4854, 7.7145), "La Wantzenau": (48.6579, 7.8272), "Oberhausbergen": (48.6057, 7.6858),
    "Fegersheim": (48.4895, 7.6794), "Mundolsheim": (48.6415, 7.7154), "Reichstett": (48.648, 7.7539),
    "Plobsheim": (48.4705, 7.7261), "Wolfisheim": (48.583, 7.6665), "Holtzheim": (48.5599, 7.643),
    "Lampertheim": (48.6503, 7.7002), "Lipsheim": (48.4902, 7.6648), "Achenheim": (48.5777, 7.625),
    "Oberschaeffolsheim": (48.584, 7.6484), "Entzheim": (48.5346, 7.6356), "Mittelhausbergen": (48.6139, 7.6929),
    "Hangenbieten": (48.5594, 7.613), "Niederhausbergen": (48.6232, 7.7005), "Blaesheim": (48.5059, 7.6095),
    "Eckwersheim": (48.682, 7.6924), "Breuschwickersheim": (48.5794, 7.6021), "Kolbsheim": (48.5603, 7.587),
    "Osthoffen": (48.585, 7.5562),
}
earlier = ("Strasbourg", "Illkirch-Graffenstaden", "Lingolsheim", "Schiltigheim", "Bischheim")
cities = json.load(open("cities.json"))
entries = {e["city"]: e for e in cities if e["city"] in (*earlier, *neighbours)}
assert len(entries) == 33, sorted(entries)
shapes = {name: json.load(open(e["boundary"])) for name, e in entries.items()}
for commune in neighbours:
    box = entries[commune]["box"]
    s, w, n, e_ = bounds(shapes[commune])
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], commune
for commune, (lat, lon) in neighbours.items():
    assert [c for c in shapes if contains(shapes[c], lat, lon)] == [commune], commune
print("ok (Strasbourg's 28 other communes)")
