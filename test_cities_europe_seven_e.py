"""python3 test_cities_europe_seven_e.py — 29 cities of Central and Eastern Europe, the Balkans, Greece, Malta and the Baltics,
each tiled whole (2026-12-18, owner): Polish cities on GUGiK's LoD1 (PRG outlines), Czech obce on ČÚZK's surface model,
Pärnu on ETAK, Žilina's and Nitra's terrace registers, the rest on OpenStreetMap (OSM outlines); no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.buildings_citygml import lod1_archive
from builder.buildings_measured import czechia
from builder.buildings_table import etak
from builder.permit_table import PERMIT_CITIES
import make_tiles as mt

LOD1 = "https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/"
# City, country, slug, landmark, the entry it follows, its heights (a GUGiK zip, "czechia", "etak" or None: OSM's).
NEW = [
    ("Kołobrzeg", "Poland", "kolobrzeg", (54.1757, 15.5834), "Częstochowa", "32/3208"),
    ("Kielce", "Poland", "kielce", (50.8703, 20.6275), "Kołobrzeg", "26/2661"),
    ("Rzeszów", "Poland", "rzeszow", (50.0375, 22.0047), "Kielce", "18/1863"),
    ("Gorzów Wielkopolski", "Poland", "gorzow-wielkopolski", (52.7325, 15.2369), "Rzeszów", "08/0861"),
    ("Sopot", "Poland", "sopot", (54.4416, 18.5601), "Gorzów Wielkopolski", "22/2264"),
    ("Gliwice", "Poland", "gliwice", (50.2945, 18.6714), "Sopot", "24/2466"),
    ("Pardubice", "Czechia", "pardubice", (50.0379, 15.7781), "Hradec Králové", "czechia"),
    ("Zlín", "Czechia", "zlin", (49.2265, 17.6707), "Pardubice", "czechia"),
    ("Karlovy Vary", "Czechia", "karlovy-vary", (50.231, 12.8711), "Zlín", "czechia"),
    ("Pärnu", "Estonia", "parnu", (58.3859, 24.4971), "Tartu", "etak"),
    ("Žilina", "Slovakia", "zilina", (49.2231, 18.7394), "Bratislava", None),
    ("Nitra", "Slovakia", "nitra", (48.3069, 18.0864), "Žilina", None),
    ("Košice", "Slovakia", "kosice", (48.7208, 21.2578), "Nitra", None),
    ("Prešov", "Slovakia", "presov", (48.9985, 21.2391), "Košice", None),
    ("Split", "Croatia", "split", (43.5081, 16.4402), "Maribor", None),
    ("Rijeka", "Croatia", "rijeka", (45.3271, 14.4422), "Split", None),
    ("Dubrovnik", "Croatia", "dubrovnik", (42.641, 18.11), "Rijeka", None),
    ("Novi Sad", "Serbia", "novi-sad", (45.2551, 19.8452), "Belgrade", None),
    ("Piraeus", "Greece", "piraeus", (37.942, 23.6465), "Galatsi", None),
    ("Cluj-Napoca", "Romania", "cluj-napoca", (46.7712, 23.6236), "Iași", None),
    ("Timișoara", "Romania", "timisoara", (45.7537, 21.2257), "Cluj-Napoca", None),
    ("Brașov", "Romania", "brasov", (45.6427, 25.5887), "Timișoara", None),
    ("Banja Luka", "Bosnia and Herzegovina", "banja-luka", (44.7722, 17.191), "Sarajevo", None),
    ("Mostar", "Bosnia and Herzegovina", "mostar", (43.3438, 17.8078), "Banja Luka", None),
    ("Podgorica", "Montenegro", "podgorica", (42.4304, 19.2594), "Mostar", None),
    ("Valletta", "Malta", "valletta", (35.8989, 14.5146), "Podgorica", None),
    ("Durrës", "Albania", "durres", (41.3246, 19.4565), "Tirana", None),
    ("Shkodër", "Albania", "shkoder", (42.0683, 19.5126), "Durrës", None),
    ("Kaunas", "Lithuania", "kaunas", (54.8985, 23.9036), "Vilnius", None),
]

# cities.json: each whole, right after its neighbour, held to its outline, the box its outline's rounded outward to 1e-4;
# the outline on the 1e-5° grid.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
last = lambda city: len(names) - 1 - names[::-1].index(city)   # a city with two entries (Zagreb, Sofia)
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, _, slug, _, after, _ in NEW:
    e = entries[names.index(city)]
    assert names.count(city) == 1 and names.index(city) == last(after) + 1, city
    assert e == {"city": city, "streets": True, "district": e["district"], "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"} and e["district"].startswith(f"{city} ("), city
    g = outline[city]
    assert g["type"] in ("Polygon", "MultiPolygon") and shape(g).is_valid, city
    rings = g["coordinates"] if g["type"] == "Polygon" else [r for p in g["coordinates"] for r in p]
    assert all(round(x, 5) == x for ring in rings for p in ring for x in p), city
    s, w, n, e_ = bounds(g)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each landmark lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, _, _, (lat, lon), _, _ in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the entries and outlines)")

# counts-cities.json: one line each, right after its neighbour's, at the landmark.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, country, _, (lat, lon), after, _ in NEW:
    assert cnames.index(city) == cnames.index(after) + 1, city
    assert counts[cnames.index(city)] == {"city": city, "country": country, "lat": lat, "lon": lon}, city
print("ok (the counts)")

# Heights: GUGiK's zip of the powiat holding the city, ČÚZK's or ETAK's, a row each named after the city, held to its outline,
# its box the entry's, and a probe at the landmark's cell; the others have no row of their own.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
url = lambda fetch: dict(zip(fetch.__code__.co_freevars, (c.cell_contents for c in fetch.__closure__)))["url"]
probes = json.load(open("probes.json"))
for city, _, _, (lat, lon), _, heights in NEW:
    if heights is None:
        assert city not in row and f"buildings/{city}" not in probes, city
        continue
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city] and (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    if heights == "czechia": assert b["fetch"] is czechia and b["combine"] == "metres", city
    elif heights == "etak": assert b["fetch"] is etak and b["combine"] is None, city
    else: assert b["fetch"].__code__ is lod1_archive("").__code__ and url(b["fetch"]) == f"{LOD1}{heights}.zip", city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
    probe = {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-18"}
    assert probes[f"buildings/{city}"] == ({**probe, "combine": True} if heights == "czechia" else probe), city
assert row["Tartu"]["fetch"] is etak
print("ok (the heights rows)")

# Terraces: Žilina's and Nitra's registers, ArcGIS layers named by venue, with a probe held until their first run.
permit = {c["city"]: c for c in PERMIT_CITIES}
for city, dataset, name, oid in [("Žilina", "terasy_v20_11_2025/FeatureServer/0", "Prevadzka", "OBJECTID"),
                                 ("Nitra", "Terasy_zobrazenie/FeatureServer/0", "nazov", "FID")]:
    c, box = permit[city], entries[names.index(city)]["box"]
    assert c["dataset"] == dataset and c["name"] == name and c["shape"] == "arcgis" and c.get("oid", "OBJECTID") == oid, city
    assert (c["lat"], c["lon"]) == ((box[0], box[2]), (box[1], box[3])) and "filter" not in c, city
    assert probes[f"permits/{city}"].get("key") and not probes[f"permits/{city}"].get("skip"), city   # built: probed
print("ok (the terrace registers)")
