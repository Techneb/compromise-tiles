"""python3 test_neighbours_dec31.py — the municipalities around Copenhagen, Amsterdam and Lisbon, each its own entry
(2026-12-31), and their heights rows; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, cells_in, contains
import make_tiles as mt
from builder.buildings_measured import DGT_LOGIN, portugal
from builder.buildings_table import in_feed

# heights kind: the cities
NEW = {
    "estimated": ["Hvidovre", "Rødovre", "Tårnby", "Gladsaxe", "Herlev", "Ballerup", "Brøndby", "Glostrup", "Albertslund",
                  "Lyngby-Taarbæk", "Dragør", "Vallensbæk", "Ishøj", "Høje-Taastrup", "Rudersdal", "Furesø", "Greve", "Hørsholm"],
    "bag3d": ["Diemen", "Ouder-Amstel", "Zaanstad", "Landsmeer", "Oostzaan", "Haarlemmermeer", "Waterland", "Purmerend",
              "Aalsmeer", "Uithoorn", "Heemstede", "Bloemendaal", "Zandvoort", "Velsen", "Beverwijk", "Heemskerk",
              "Wormerland", "Edam-Volendam", "Gooise Meren"],
    "dgt": ["Amadora", "Odivelas", "Loures", "Cascais", "Sintra", "Seixal", "Barreiro", "Moita", "Montijo",
            "Vila Franca de Xira", "Alcochete"],
}
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
by = {e["city"]: e for e in entries}
counts = {c["city"]: c for c in json.load(open("counts-cities.json"))}
probes = json.load(open("probes.json"))
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]

for kind, cities in NEW.items():
    for city in cities:
        e = by[city]
        assert names.count(city) == 1 and e["streets"] is True and e["district"].startswith(city + " ("), city
        s, w, n, e_ = bounds(outline[city])
        box = e["box"]
        assert 0 <= s - box[0] < 1e-4 and 0 <= w - box[1] < 1e-4 and 0 <= box[2] - n < 1e-4 and 0 <= box[3] - e_ < 1e-4, city

        # The centre and the probe's cell are the city's own and no other's; no outline overlaps a tiled one.
        lat, lon = counts[city]["lat"], counts[city]["lon"]
        cell = cells_in(lat, lon, lat, lon)[0]
        assert holding(lat, lon) == holding(cell.lat, cell.lon) == [city], (city, holding(lat, lon), holding(cell.lat, cell.lon))
        assert probes[f"buildings/{city}"]["key"] == cell.key, city
        own = shape(outline[city]).buffer(0)
        for other in entries:
            b = other["box"]
            if other["city"] == city or not other.get("boundary") or b[0] > n or b[2] < s or b[1] > e_ or b[3] < w: continue
            assert shape(outline[other["city"]]).buffer(0).intersection(own).area < 3e-6, (city, other["city"])

        # One heights row, the first to reach the centre, held to the outline.
        row, = (b for b in mt.CITY_BUILDINGS if b["city"] == city)
        assert next(b for b in mt.CITY_BUILDINGS if in_feed(b, lat, lon)) is row and row["boundary"] == outline[city], city
        assert row["lat"] == (box[0], box[2]) and row["lon"] == (box[1], box[3]), city
        if kind == "bag3d": assert row["fetch"] is mt.bag3d and row["combine"] is None, city
        if kind == "dgt": assert row["fetch"] is portugal and row["combine"] == "metres" and row["login"] == DGT_LOGIN, city
        if kind == "estimated": assert row["credit"] == "Overture" and row["combine"] == "floors", city

# Montijo's part 20 km east (Canha, Pegões), Vila Franca's fields east of the Tagus and Alcochete's inland are left out.
assert not holding(38.77, -8.62) and not holding(38.92, -8.90) and not holding(38.75, -8.85)
print("ok", sum(map(len, NEW.values())))
