"""python3 test_neighbours_dec31_eu.py — European municipalities, each tiled whole (2026-12-31), and their heights rows; no
network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains, in_france
import make_tiles as mt
from builder.buildings_table import in_feed

# city: (outline slug, a point in the town centre, heights kind: "osm" and "ign" have no row of their own)
NEW = {
    "Klosterneuburg": ("klosterneuburg", (48.305, 16.3238), "austria"),
    "St. Andrä-Wördern": ("st-andrae-woerdern", (48.3214, 16.207), "austria"),
    "Biedermannsdorf": ("biedermannsdorf", (48.0835, 16.3462), "austria"),
    "Laxenburg": ("laxenburg", (48.0687, 16.3561), "austria"),
    "Achau": ("achau", (48.0803, 16.3866), "austria"),
    "Münchendorf": ("muenchendorf", (48.0298, 16.3792), "austria"),
    "Hornstein": ("hornstein", (47.8791, 16.443), "austria"),
    "Sierndorf": ("sierndorf", (48.4501, 16.18), "austria"),
    "Göllersdorf": ("goellersdorf", (48.4927, 16.1208), "austria"),
    "Hallwang": ("hallwang", (47.8324, 13.0838), "austria"),
    "Kössen": ("koessen", (47.6703, 12.4055), "austria"),
    "Bregenz": ("bregenz", (47.5026, 9.7473), "austria"),
    "Rankweil": ("rankweil", (47.2704, 9.6427), "austria"),
    "Göfis": ("goefis", (47.2364, 9.6313), "austria"),
    "Feldkirch": ("feldkirch", (47.2376, 9.5982), "austria"),
    "Nieuwkoop": ("nieuwkoop", (52.15, 4.7793), "bag3d"),
    "Siegbach": ("siegbach", (50.749, 8.411), "hessen"),
    "Murrhardt": ("murrhardt", (48.98, 9.581), "bw"),
    "Schwabhausen": ("schwabhausen", (48.3028, 11.3591), "bavaria"),
    "Jettingen-Scheppach": ("jettingen-scheppach", (48.4098, 10.439), "bavaria"),
    "Langdorf": ("langdorf", (49.0134, 13.1477), "bavaria"),
    "Tharandt": ("tharandt", (50.9853, 13.5795), "sn"),
    "Preist": ("preist", (49.906, 6.6299), "rlp"),
    "Eisenach (Eifel)": ("eisenach-eifel", (49.8511, 6.5092), "rlp"),
    "Ralingen": ("ralingen", (49.8062, 6.5136), "rlp"),
    "Gimbweiler": ("gimbweiler", (49.5851, 7.1891), "rlp"),
    "Nohfelden": ("nohfelden", (49.5871, 7.143), "saarland"),
    "Bellevigne-en-Layon": ("bellevigne-en-layon", (47.2671, -0.5034), "ign"),
    "Vibraye": ("vibraye", (48.0593, 0.7364), "ign"),
    "Saint-Germain-de-la-Grange": ("saint-germain-de-la-grange", (48.8337, 1.899), "ign"),
    "Thiverval-Grignon": ("thiverval-grignon", (48.8496, 1.9177), "ign"),
    "Plaisir": ("plaisir", (48.8173, 1.947), "ign"),
    "Lugny-Champagne": ("lugny-champagne", (47.1873, 2.8241), "ign"),
    "Sancergues": ("sancergues", (47.156, 2.9169), "ign"),
    "Verneuil": ("verneuil-nievre", (46.8665, 3.5702), "ign"),
    "Champvert": ("champvert", (46.8412, 3.5116), "ign"),
    "Guern": ("guern", (48.0295, -3.0919), "ign"),
    "Bosmoreau-les-Mines": ("bosmoreau-les-mines", (46.0019, 1.7575), "ign"),
    "Ásotthalom": ("asotthalom", (46.2001, 19.7841), "osm"),
    "Rača": ("raca-rs", (44.2253, 20.9802), "osm"),
    "Rovišće": ("rovisce", (45.9461, 16.7317), "osm"),
    "Inverigo": ("inverigo", (45.7405, 9.2236), "estimated"),
    "Selkirk": ("selkirk", (55.5471, -2.8415), "osm"),
}
entries = json.load(open("cities.json"))
by = {e["city"]: e for e in entries}
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
assert all([e["city"] for e in entries].count(c) == 1 for c in NEW)
for city, (slug, _, _) in NEW.items():
    e = by[city]
    assert e["streets"] is True and e["boundary"] == f"boundaries/{slug}.geojson" and e["district"].endswith(")"), city
    assert shape(outline[city]).is_valid, city
    s, w, n, e_ = bounds(outline[city])
    box = e["box"]
    assert 0 <= s - box[0] < 2e-4 and 0 <= w - box[1] < 2e-4 and 0 <= box[2] - n < 2e-4 and 0 <= box[3] - e_ < 2e-4, city

# Each centre lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, (_, (lat, lon), _) in NEW.items():
    assert holding(lat, lon) == [city], (city, holding(lat, lon))

# No new outline overlaps a tiled one by more than 3e-6 deg² (two surveys' lines meeting), but Klosterneuburg's, whose
# southern edge Vienna's old core also holds: its heights row, first in the table, serves those cells.
for c in NEW:
    g, b = shape(outline[c]).buffer(0), by[c]["box"]
    for e in entries:
        if e["box"][0] > b[2] or e["box"][2] < b[0] or e["box"][1] > b[3] or e["box"][3] < b[1]: continue
        if e["city"] != c and e.get("boundary") and (c, e["city"]) != ("Klosterneuburg", "Vienna"):
            assert shape(outline[e["city"]]).buffer(0).intersection(g).area <= 3e-6, (c, e["city"])

# Heights: a row of its own reached first (no older row's box takes its cells) and held to its outline; France's towns
# on IGN's BD TOPO, the others on OSM's.
for city, (_, (lat, lon), kind) in NEW.items():
    rows = [b for b in mt.CITY_BUILDINGS if b["city"] == city]
    first = next((b for b in mt.CITY_BUILDINGS if in_feed(b, lat, lon)), None)
    if kind in ("osm", "ign"):
        assert not rows and first is None and in_france(lat, lon) == (kind == "ign"), city
        continue
    assert len(rows) == 1 and first is rows[0] and rows[0]["boundary"], (city, first and first["city"])
    assert rows[0]["combine"] == {"austria": "metres", "estimated": "floors"}.get(kind), city
print("ok", len(NEW))
