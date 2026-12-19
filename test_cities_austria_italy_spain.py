"""python3 test_cities_austria_italy_spain.py — Linz, Salzburg, Innsbruck, Venice, Verona, Padua, Trieste and Granada,
each tiled whole (2026-12-16): official outlines (Statistik Austria, ISTAT, the Junta de Andalucía's DERA), and heights
from the BEV (Austria), Friuli Venezia Giulia's CTRN (Trieste), Catastro (Granada) or Overture's estimates (Veneto's
three); no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.buildings_measured import austria
from builder.buildings_table import estimated_row, fvg_ctrn
from builder.buildings_vector import catastro
import make_tiles as mt

# City, country, slug, landmark, the entry it follows.
NEW = [
    ("Linz", "Austria", "linz", (48.3059, 14.2862), "Graz"),
    ("Salzburg", "Austria", "salzburg", (47.7986, 13.0466), "Linz"),
    ("Innsbruck", "Austria", "innsbruck", (47.2686, 11.3933), "Salzburg"),
    ("Venice", "Italy", "venice", (45.4341, 12.3388), "Florence"),
    ("Verona", "Italy", "verona", (45.4390, 10.9944), "Venice"),
    ("Padua", "Italy", "padua", (45.4077, 11.8758), "Verona"),
    ("Trieste", "Italy", "trieste", (45.6503, 13.7681), "Padua"),
    ("Granada", "Spain", "granada", (37.1764, -3.5990), "Seville"),
]

# cities.json: each whole, after its neighbour, held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, _, slug, _, after in NEW:
    e = entries[names.index(city)]
    assert names.index(city) == names.index(after) + 1, city
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    assert shape(outline[city]).is_valid, city
    s, w, n, e_ = bounds(outline[city])
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each landmark lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, _, _, (lat, lon), _ in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the entries and outlines)")

counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, country, _, (lat, lon), after in NEW:
    assert cnames.index(city) == cnames.index(after) + 1, city
    assert counts[cnames.index(city)] == {"city": city, "country": country, "lat": lat, "lon": lon}, city
print("ok (the counts)")

# Heights: one row each, held to the outline, its box the entry's, its probe at the landmark.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
veneto = ("Venice", "Verona", "Padua")
for city, country, _, (lat, lon), _ in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city], city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    if country == "Austria": assert b["fetch"] is austria and b["combine"] == "metres", city
    elif city in veneto: assert b == estimated_row(city, b["lat"], b["lon"], b["boundary"]), city
    elif city == "Trieste": assert b["fetch"].__code__ is fvg_ctrn("110").__code__ and b["combine"] is None, city
    else: assert b["fetch"] is catastro and b["combine"] is None, city
    combine = country == "Austria" or city in veneto
    assert mt.CREDIT[city] == ("Overture" if city in veneto else city), city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-16",
                                           **({"combine": True} if combine else {})}, city
print("ok (the heights rows)")

# Trieste's sheet from the store's copy (2026-12-19: the WFS times out from GitHub's runners), read once and cut to each
# box; a sheet the store has no copy of goes to the live WFS, parsed the same way.
import gzip, os, tempfile
from builder import patch
from builder import buildings_table as bt
from builder.net import SourceError
def square(lon, lat, h): return {"type": "Feature", "properties": {"ALTEZZA": h}, "geometry": {"type": "Polygon", "coordinates": [[
    [lon, lat, 0], [lon + 0.0001, lat, 0], [lon + 0.0001, lat + 0.0001, 0], [lon, lat + 0.0001, 0], [lon, lat, 0]]]}}
copy = os.path.join(tempfile.mkdtemp(), "110.geojson.gz")
with gzip.open(copy, "wt") as f: json.dump({"type": "FeatureCollection", "features": [square(13.77, 45.65, 12.5), square(13.80, 45.66, 0)]}, f)
fetched, asked = [], []
def fake_download(url, folder, max_days=6, headers=None):
    fetched.append(url)
    if url.endswith("/110.geojson.gz"): return copy
    raise SourceError(f"{url}: HTTP Error 404")
patch(download=fake_download, wfs=lambda url, params, rect: asked.append(params["TYPENAMES"]) or [square(13.23, 46.06, 9.0)])
bt._fvg_sheets.clear()
here = fvg_ctrn("110")((45.6495, 13.7695, 45.6505, 13.7705))
assert [b.get("height") for b in here] == [12.5] and asked == [], here
assert [b.get("guessed") for b in fvg_ctrn("110")((45.6595, 13.7995, 45.6605, 13.8005))] == [True]   # ALTEZZA 0: the guess
assert fvg_ctrn("110")((45.70, 13.70, 45.71, 13.71)) == [] and fetched == [bt.FVG_COPY.format("110")], fetched   # read once
assert [b.get("height") for b in fvg_ctrn("066")((46.05, 13.22, 46.07, 13.24))] == [9.0] and asked == ["EDIFICI:EDIFICATO_CTRN_ED2_066"]
print("ok (the CTRN store copy)")
