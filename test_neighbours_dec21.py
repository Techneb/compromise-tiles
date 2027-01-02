"""python3 test_neighbours_dec21.py — towns and cities beside tiled ones, each tiled whole (2026-12-21), and their heights
rows; no network."""
import json
from shapely.geometry import shape, Point
from builder.cells import bounds, contains
import make_tiles as mt
from builder.buildings_table import in_feed

# city: (outline slug, or None for Giza's box; a point in the town centre; heights kind, "osm" for none)
NEW = {
    "Wangen im Allgäu": ("wangen-im-allgau", (47.6857, 9.8335), "bw"),
    "Eriskirch": ("eriskirch", (47.6266, 9.5428), "bw"),
    "Oberkochen": ("oberkochen", (48.7836, 10.1033), "bw"),
    "Barsbüttel": ("barsbuettel", (53.5695, 10.1712), "sh"),
    "Schwentinental": ("schwentinental", (54.297, 10.225), "sh"),
    "Bad Langensalza": ("bad-langensalza", (51.1078, 10.6467), "osm"),
    "Mülheim an der Ruhr": ("muelheim-an-der-ruhr", (51.4275, 6.8825), "nrw"),
    "Weert": ("weert", (51.251, 5.706), "bag3d"),
    "Nederweert": ("nederweert", (51.286, 5.748), "bag3d"),
    "Sneek": ("sudwest-fryslan", (53.033, 5.659), "bag3d"),
    "Zaventem": ("zaventem", (50.8836, 4.4728), "flanders"),
    "Tubize": ("tubize", (50.6927, 4.2054), "wallonia"),
    "Henley-on-Thames": ("south-oxfordshire", (51.5357, -0.9014), "lidar"),
    "Torrelles de Llobregat": ("torrelles-de-llobregat", (41.357, 1.98), "catastro"),
    "Pozuelo de Alarcón": ("pozuelo-de-alarcon", (40.4353, -3.8135), "catastro"),
    "Derendingen": ("derendingen", (47.198, 7.588), "swiss"),
    "Vyšší Brod": ("vyssi-brod", (48.617, 14.311), "czechia"),
    "Volders": ("volders", (47.2873, 11.5697), "austria"),
    "Wattens": ("wattens", (47.2936, 11.5907), "austria"),   # 2027-01-02, for Volders' spots
    "Tulfes": ("tulfes", (47.2584, 11.5343), "austria"),   # 2027-01-02, for Volders' spots
    "San Pietro Clarenza": ("san-pietro-clarenza", (37.5686, 15.0233), "sitr"),
    "Alessandria della Rocca": ("alessandria-della-rocca", (37.5691, 13.4534), "sitr"),
    "Vicenza": ("vicenza", (45.5467, 11.5475), "estimated"),
    "Torri di Quartesolo": ("torri-di-quartesolo", (45.5196, 11.6233), "estimated"),
    "Lonigo": ("lonigo", (45.3879, 11.3854), "estimated"),
    "Preganziol": ("preganziol", (45.6013, 12.2363), "estimated"),
    "Paese": ("paese", (45.6743, 12.1625), "estimated"),
    "Zero Branco": ("zero-branco", (45.5994, 12.163), "estimated"),
    "Carate Brianza": ("carate-brianza", (45.6739, 9.2369), "estimated"),
    "Sunnyvale": ("sunnyvale", (37.3688, -122.0363), "santa_clara"),
    "Mountain View": ("mountain-view", (37.3861, -122.0839), "santa_clara"),
    "Elizabeth": ("elizabeth-nj", (40.664, -74.2107), "osm"),
    "Garden City": ("garden-city-ny", (40.7268, -73.6343), "osm"),
    "Plainview": ("plainview-ny", (40.7765, -73.4673), "osm"),
    "Craiova": ("craiova", (44.319, 23.7967), "osm"),
    "Kfar Saba": ("kfar-saba", (32.1782, 34.9076), "osm"),
    "Giza": (None, (30.0385, 31.205), "google"),
}
entries = json.load(open("cities.json"))
by = {e["city"]: e for e in entries}
assert all([e["city"] for e in entries].count(c) == 1 for c in NEW)
for city, (slug, _, _) in NEW.items():
    e = by[city]
    if slug is None:
        assert "boundary" not in e and e["box"] == [29.98, 31.13, 30.1, 31.21], city
        continue
    assert e["streets"] is True and e["boundary"] == f"boundaries/{slug}.geojson" and e["district"].endswith(")"), city
    s, w, n, e_ = bounds(json.load(open(e["boundary"])))
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each centre lies in its own outline and in no other tiled one; Giza's box meets no tiled outline but Cairo's edge.
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, (slug, (lat, lon), _) in NEW.items():
    assert holding(lat, lon) == ([city] if slug else []), (city, holding(lat, lon))
giza = by["Giza"]["box"]
assert giza[3] <= by["Cairo"]["box"][1]

# No new outline overlaps a tiled one by more than 3e-6 deg² (two surveys' lines meeting).
solids = {c: shape(outline[c]).buffer(0) for c, (slug, _, _) in NEW.items() if slug}
for c, g in solids.items():
    b = by[c]["box"]
    for e in entries:
        if e["box"][0] > b[2] or e["box"][2] < b[0] or e["box"][1] > b[3] or e["box"][3] < b[1]: continue
        if e["city"] != c and e.get("boundary") and shape(outline[e["city"]]).buffer(0).intersection(g).area > 3e-6:
            raise AssertionError((c, e["city"]))

# Heights: each row first in the table (no older row's box takes its cells), held to its outline; "osm" ones have none
# of their own and no older row reaches their centre but New York's (as Jersey City's).
for city, (slug, (lat, lon), kind) in NEW.items():
    rows = [b for b in mt.CITY_BUILDINGS if b["city"] == city]
    assert len(rows) == (0 if kind == "osm" else 1), city
    first = next((b for b in mt.CITY_BUILDINGS if in_feed(b, lat, lon)), None)
    if not rows:
        assert first is None or first["city"] == "New York", (city, first["city"])
    if rows:
        first = next(b for b in mt.CITY_BUILDINGS if in_feed(b, lat, lon))
        assert first is rows[0], (city, first["city"])
        assert (rows[0]["boundary"] is None) == (slug is None), city
        assert rows[0]["combine"] == ("floors" if kind in ("estimated", "google") else
                                      "metres" if kind in ("flanders", "wallonia", "lidar", "czechia", "austria") else None), city
# The spots a search in Volders finds 4 km out, where the sun filter widens to, had no tile (2027-01-02).
for spot in ((47.29175, 11.59254), (47.29115, 11.5932), (47.29482, 11.58737), (47.29775, 11.5887), (47.28913, 11.59477), (47.2986, 11.58042)):
    assert holding(*spot) == ["Wattens"], spot
assert holding(47.26761, 11.5454) == ["Tulfes"]
print("ok", len(NEW))
