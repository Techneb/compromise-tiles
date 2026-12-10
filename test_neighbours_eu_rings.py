"""python3 test_neighbours_eu_rings.py — the municipalities next to Manchester, Newcastle upon Tyne, Liverpool, Dublin,
Athens, Porto, Geneva, Barcelona, Rotterdam, The Hague, Frankfurt, Copenhagen and Helsinki, each tiled whole by its own
entry (owner, 2026-12-10), and their heights rows; no network."""
import json
from shapely.geometry import shape
from shapely.validation import make_valid
from builder.cells import bounds, contains
from builder.buildings_vector import catastro_focus
import make_tiles as mt

# The entry each group follows in cities.json and counts-cities.json (Barcelona's after its 2026-12-09 neighbours'):
# city, slug, what "whole" is, town hall.
GROUPS = {
    "Manchester": [("Salford", "salford", "borough", (53.511, -2.3394)), ("Trafford", "trafford", "borough", (53.4587, -2.2876))],
    "Newcastle upon Tyne": [("Gateshead", "gateshead", "borough", (54.9592, -1.6029))],
    "Liverpool": [("Sefton", "sefton", "borough", (53.4457, -2.9928)), ("Wirral", "wirral", "borough", (53.4159, -3.023))],
    "Dublin": [("Dún Laoghaire–Rathdown", "dun-laoghaire-rathdown", "county", (53.2943, -6.1348)),
               ("South Dublin", "south-dublin", "county", (53.2889, -6.3729)), ("Fingal", "fingal", "county", (53.459, -6.219))],
    "Athens": [("Peristeri", "peristeri", "municipality", (38.0129, 23.6951)),
               ("Kallithea", "kallithea", "municipality", (37.9571, 23.7028)),
               ("Nea Smyrni", "nea-smyrni", "municipality", (37.9498, 23.7084)),
               ("Zografou", "zografou", "municipality", (37.9764, 23.7717)),
               ("Aigaleo", "aigaleo", "municipality", (37.9977, 23.6681)),
               ("Nea Ionia", "nea-ionia", "municipality", (38.0386, 23.7557)),
               ("Agioi Anargyroi-Kamatero", "agioi-anargyroi-kamatero", "municipality", (38.0306, 23.7199)),
               ("Vyronas", "vyronas", "municipality", (37.9566, 23.7631)),
               ("Galatsi", "galatsi", "municipality", (38.0132, 23.7498))],
    "Porto": [("Vila Nova de Gaia", "vila-nova-de-gaia", "municipality", (41.13, -8.6066)),
              ("Matosinhos", "matosinhos", "municipality", (41.1832, -8.6832))],
    "Geneva": [("Vernier", "vernier", "commune", (46.2151, 6.0848)), ("Lancy", "lancy", "commune", (46.1841, 6.1227)),
               ("Meyrin", "meyrin", "commune", (46.2327, 6.0816)), ("Carouge", "carouge", "commune", (46.1843, 6.14)),
               ("Onex", "onex", "commune", (46.1815, 6.1018)), ("Thônex", "thonex", "commune", (46.1883, 6.1982)),
               ("Le Grand-Saconnex", "le-grand-saconnex", "commune", (46.2357, 6.1262)),
               ("Chêne-Bougeries", "chene-bougeries", "commune", (46.1977, 6.1869))],
    "Badalona": [("Santa Coloma de Gramenet", "santa-coloma-de-gramenet", "municipality", (41.4522, 2.2079)),
                 ("Cornellà de Llobregat", "cornella-de-llobregat", "municipality", (41.3552, 2.0701)),
                 ("Esplugues de Llobregat", "esplugues-de-llobregat", "municipality", (41.3777, 2.0886)),
                 ("Sant Adrià de Besòs", "sant-adria-de-besos", "municipality", (41.4301, 2.2178))],
    "Rotterdam": [("Schiedam", "schiedam", "municipality", (51.9182, 4.4036))],
    "The Hague": [("Delft", "delft", "municipality", (52.0115, 4.3586)), ("Rijswijk", "rijswijk", "municipality", (52.0481, 4.3302))],
    "Frankfurt": [("Offenbach am Main", "offenbach-am-main", "city", (50.1058, 8.7612))],
    "Copenhagen": [("Gentofte", "gentofte", "municipality", (55.7494, 12.5561))],
    "Helsinki": [("Vantaa", "vantaa", "municipality", (60.2939, 25.0405))],
}
COUNTRY = {"Manchester": "United Kingdom", "Newcastle upon Tyne": "United Kingdom", "Liverpool": "United Kingdom",
           "Dublin": "Ireland", "Athens": "Greece", "Porto": "Portugal", "Geneva": "Switzerland", "Badalona": "Spain",
           "Rotterdam": "Netherlands", "The Hague": "Netherlands", "Frankfurt": "Germany", "Copenhagen": "Denmark",
           "Helsinki": "Finland"}
NEW = {city: (parent, slug, kind, hall) for parent, items in GROUPS.items() for city, slug, kind, hall in items}

# cities.json: each group right after the entry it follows, each entry whole and held to its outline; each box holds its
# outline, rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for parent, items in GROUPS.items():
    first = names.index(parent) + 1
    assert names[first:first + len(items)] == [c for c, _, _, _ in items], (parent, names[first:first + len(items)])
for city, (_, slug, kind, _) in NEW.items():
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole {kind})", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    shape_ = outline[city]
    assert list(shape_) == ["type", "coordinates"] and shape_["type"] in ("Polygon", "MultiPolygon"), city
    s, w, n, e_ = bounds(shape_)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city
    assert all(round(x, 4) == x for x in box), city

# Each town hall lies in its own outline and in no other tiled one (every entry whose box holds it: the parent, the
# parent's tiled neighbours, the other new ones).
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, (_, _, _, (lat, lon)) in NEW.items():
    assert holding(lat, lon) == [city], (city, holding(lat, lon))

# No new outline overlaps a tiled one by more than 3e-6 deg² (two surveys' lines meeting): where the parent's tiled
# outline (OpenStreetMap's, or "+ the old core") reached in further, the neighbour's was cut by it.
def meet(a, b):
    (s1, w1, n1, e1), (s2, w2, n2, e2) = bounds(a), bounds(b)
    return s1 <= n2 and s2 <= n1 and w1 <= e2 and w2 <= e1
solid = lambda city: make_valid(shape(outline[city]))
for city in NEW:
    for other in outline:
        if other != city and meet(outline[city], outline[other]):
            assert solid(city).intersection(solid(other)).area < 3e-6, (city, other)
print("ok (the neighbours' entries and outlines)")

# counts-cities.json: one line each, right after the entry the group follows, at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for parent, items in GROUPS.items():
    first = cnames.index(parent) + 1
    assert cnames[first:first + len(items)] == [c for c, _, _, _ in items], parent
    for city, _, _, (lat, lon) in items:
        assert counts[cnames.index(city)] == {"city": city, "country": COUNTRY[parent], "lat": lat, "lon": lon}, city
print("ok (the neighbours' counts)")

# Heights: the parent's source where it covers the neighbour, each its own row held to the neighbour's outline and named
# for its own credit: the Environment Agency's lidar for the English five, Catastro for Barcelona's four, 3DBAG for the
# Dutch three, SITG for Geneva's eight, HVBG's LoD2 for Offenbach. Dublin's survey is its centre's alone, Copenhagen's
# layer stops at its own line, Athens, Porto and Helsinki have no measured row: their neighbours stay on OSM's heights.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
geneva = row["Geneva"]["fetch"]
fetch = {"Salford": mt.lidar, "Trafford": mt.lidar, "Gateshead": mt.lidar, "Sefton": mt.lidar, "Wirral": mt.lidar,
         "Santa Coloma de Gramenet": mt.catastro, "Cornellà de Llobregat": mt.catastro,
         "Esplugues de Llobregat": mt.catastro, "Sant Adrià de Besòs": mt.catastro,
         "Schiedam": mt.bag3d, "Delft": mt.bag3d, "Rijswijk": mt.bag3d,
         **{c: geneva for c, _, _, _ in GROUPS["Geneva"]}}
for city, f in fetch.items():
    b = row[city]
    assert b["fetch"] is f and b["boundary"] == outline[city] and b["credit"] is None, city
    assert b["combine"] == ("metres" if f is mt.lidar else None), city
    s, w, n, e = bounds(outline[city])
    assert b["lat"][0] <= s and b["lon"][0] <= w and n <= b["lat"][1] and e <= b["lon"][1], city
offenbach = row["Offenbach am Main"]
assert offenbach["boundary"] == outline["Offenbach am Main"] and offenbach["combine"] is None
assert offenbach["fetch"].__code__ is row["Frankfurt"]["fetch"].__code__
assert set(NEW) - set(fetch) - {"Offenbach am Main"} == {c for p in ("Dublin", "Athens", "Porto", "Copenhagen", "Helsinki")
                                                         for c, _, _, _ in GROUPS[p]}
at = lambda lat, lon: mt.building_source(mt.cells_in(lat, lon, lat, lon)[0])
for city, (_, _, _, (lat, lon)) in NEW.items():
    assert at(lat, lon) == (city if city in row else "OSM"), (city, at(lat, lon))
# Each row comes before its parent's, whose box (Barcelona's, Rotterdam's, The Hague's and Geneva's hold no outline)
# reaches into the neighbours; the parent's own cells beside them still read the parent.
order = [b["city"] for b in mt.CITY_BUILDINGS]
for city, parent in [*((c, "Geneva") for c, _, _, _ in GROUPS["Geneva"]), ("Schiedam", "Rotterdam"), ("Delft", "Rotterdam"),
                     ("Delft", "The Hague"), ("Rijswijk", "The Hague"), ("Offenbach am Main", "Frankfurt"),
                     *((c, "Barcelona") for c, _, _, _ in GROUPS["Badalona"]), ("Salford", "Manchester"),
                     ("Trafford", "Manchester"), ("Sefton", "Liverpool"), ("Wirral", "Liverpool"), ("Gateshead", "Newcastle upon Tyne")]:
    assert order.index(city) < order.index(parent), (city, parent)
assert at(46.2040, 6.1430) == "Geneva" and at(51.9225, 4.4792) == "Rotterdam" and at(52.0799, 4.3113) == "The Hague"
assert at(41.4036, 2.1744) == "Barcelona" and at(41.4245, 2.1895) == "Barcelona"   # Sant Andreu, in Santa Coloma's box
assert at(50.1109, 8.6821) == "Frankfurt" and at(53.4794, -2.2453) == "Manchester" and at(53.4084, -2.9916) == "Liverpool"
# Catastro: the four new boxes join Barcelona's load box (they overlap Barcelona's), whichever cell comes first.
rows = mt.CITY_BUILDINGS
barcelona = catastro_focus(rows, 41.3870, 2.1700)
for city in ("Santa Coloma de Gramenet", "Cornellà de Llobregat", "Esplugues de Llobregat", "Sant Adrià de Besòs"):
    lat, lon = NEW[city][3]
    assert catastro_focus(rows, lat, lon) == barcelona, city
    b = row[city]
    assert barcelona[0] <= b["lat"][0] and barcelona[1] <= b["lon"][0] and b["lat"][1] <= barcelona[2] and b["lon"][1] <= barcelona[3]
assert mt.CREDIT["Thônex"] == "Thônex" and len(set(order)) == len(order)
print("ok (the neighbours' heights rows)")
