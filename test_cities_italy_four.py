"""python3 test_cities_italy_four.py — Bergamo, Brescia, Parma, Modena, Reggio Emilia, Pisa, Prato, Livorno, Trento,
Bolzano and Cagliari, each tiled whole (2026-12-18): ISTAT's outlines, and heights from the comune (Bergamo, Parma,
Reggio Emilia, Prato), the province's lidar (Bolzano) or Overture's estimates (the rest); no network."""
import json, os, tempfile, zipfile
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.buildings_measured import bolzano
from builder.buildings_table import estimated_row, WGS84_PRJ
from builder.formats import zip_layer
import make_tiles as mt

# City, slug, landmark, the entry it follows.
NEW = [
    ("Bergamo", "bergamo", (45.7037, 9.6625), "Trieste"),
    ("Brescia", "brescia", (45.5400, 10.2190), "Bergamo"),
    ("Parma", "parma", (44.8015, 10.3279), "Brescia"),
    ("Modena", "modena", (44.6466, 10.9257), "Parma"),
    ("Reggio Emilia", "reggio-emilia", (44.6976, 10.6312), "Modena"),
    ("Pisa", "pisa", (43.7230, 10.3966), "Reggio Emilia"),
    ("Prato", "prato", (43.8809, 11.0966), "Pisa"),
    ("Livorno", "livorno", (43.5500, 10.3093), "Prato"),
    ("Trento", "trento", (46.0670, 11.1214), "Livorno"),
    ("Bolzano", "bolzano", (46.4983, 11.3548), "Trento"),
    ("Cagliari", "cagliari", (39.2168, 9.1155), "Bolzano"),
]
OFFICIAL = ("Bergamo", "Parma", "Reggio Emilia", "Prato")

entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, slug, _, after in NEW:
    e = entries[names.index(city)]
    assert names.index(city) == names.index(after) + 1, city
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    assert shape(outline[city]).is_valid, city
    s, w, n, e_ = bounds(outline[city])
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, _, (lat, lon), _ in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the entries and outlines)")

counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, _, (lat, lon), after in NEW:
    assert cnames.index(city) == cnames.index(after) + 1, city
    assert counts[cnames.index(city)] == {"city": city, "country": "Italy", "lat": lat, "lon": lon}, city
print("ok (the counts)")

row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
for city, _, (lat, lon), _ in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city], city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    if city == "Bolzano": assert b["fetch"] is bolzano and b["combine"] == "metres", city
    elif city in OFFICIAL: assert b["combine"] is None and b["credit"] is None, city
    else: assert b == estimated_row(city, b["lat"], b["lon"], b["boundary"]), city
    combine = city not in OFFICIAL
    assert mt.CREDIT[city] == (city if city in OFFICIAL or city == "Bolzano" else "Overture"), city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-18",
                                           **({"combine": True} if combine else {})}, city
print("ok (the heights rows)")

# A zip with no .prj (Prato's) takes the row's: longitude and latitude, read without a projection.
with tempfile.TemporaryDirectory() as d:
    here = os.getcwd()
    os.chdir(d)
    try:
        with zipfile.ZipFile("layer.zip", "w") as z:
            for x in (".shp", ".shx", ".dbf"): z.writestr("edifici" + x, b"")
        import builder.formats as formats
        ranged, formats.Ranged = formats.Ranged, lambda url, headers: open("layer.zip", "rb")
        try:
            base = zip_layer("https://example.org/layer.zip", "edifici", "prato", prj=WGS84_PRJ)
            assert open(base + ".prj").read() == WGS84_PRJ
            try:
                zip_layer("https://example.org/other.zip", "edifici", "other")
                raise AssertionError("a layer with no .prj and none given")
            except formats.SourceError: pass
        finally: formats.Ranged = ranged
    finally: os.chdir(here)
assert formats.wkt_projection(WGS84_PRJ) is None
print("ok (a zip with no .prj)")
