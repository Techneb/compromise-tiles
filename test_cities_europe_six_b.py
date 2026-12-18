"""python3 test_cities_europe_six_b.py — Zug, Biel/Bienne, Fribourg and Neuchâtel on swissBUILDINGS3D; Liège and Namur on
Wallonia's LoD1 buildings; Luxembourg and Esch-sur-Alzette on ACT's 3D buildings; Ljubljana and Maribor on CLSS's nDMP
(2026-12-18, owner), each tiled whole on its official outline; no network."""
import array, json, struct
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder.buildings_citygml import act_buildings, swissbuildings3d
from builder.buildings_measured import clss_metres
from builder.net import SourceError
from builder.projections import luref_to_wgs84
import builder.buildings_table as bt
import make_tiles as mt

# City, country, slug, town hall, the entry it follows, its heights.
NEW = [
    ("Zug", "Switzerland", "zug", (47.1663, 8.5155), "St. Gallen", "swiss"),
    ("Biel/Bienne", "Switzerland", "biel", (47.1368, 7.2468), "Zug", "swiss"),
    ("Fribourg", "Switzerland", "fribourg", (46.8065, 7.162), "Biel/Bienne", "swiss"),
    ("Neuchâtel", "Switzerland", "neuchatel", (46.992, 6.931), "Fribourg", "swiss"),
    ("Liège", "Belgium", "liege", (50.6452, 5.5756), "Kortrijk", "wallonia"),
    ("Namur", "Belgium", "namur", (50.4636, 4.867), "Liège", "wallonia"),
    ("Luxembourg", "Luxembourg", "luxembourg", (49.6116, 6.13), "Namur", "act"),
    ("Esch-sur-Alzette", "Luxembourg", "esch-sur-alzette", (49.4958, 5.9806), "Luxembourg", "act"),
    ("Ljubljana", "Slovenia", "ljubljana", (46.0503, 14.5063), "Zagreb", "clss"),
    ("Maribor", "Slovenia", "maribor", (46.5576, 15.6455), "Ljubljana", "clss"),
]
COMBINE = {"wallonia", "clss"}
BLOCK = {"Ljubljana": "05-ljubljana", "Maribor": "11-maribor"}

entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, _, slug, _, after, _ in NEW:
    e = entries[names.index(city)]
    assert names.index(city) == len(names) - 1 - names[::-1].index(after) + 1, city
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    assert shape(outline[city]).is_valid, city
    s, w, n, e_ = bounds(outline[city])
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each town hall lies in its own outline and in no other tiled one.
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, _, _, (lat, lon), _, _ in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the entries and outlines)")

counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
for city, country, _, (lat, lon), after, _ in NEW:
    assert cnames.index(city) == len(cnames) - 1 - cnames[::-1].index(after) + 1, city
    assert counts[cnames.index(city)] == {"city": city, "country": country, "lat": lat, "lon": lon}, city
print("ok (the counts)")

# Heights: one row each, held to the outline, its box the entry's, its probe at the town hall.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
probes = json.load(open("probes.json"))
for city, _, _, (lat, lon), _, kind in NEW:
    b, e = row[city], entries[names.index(city)]
    assert b["boundary"] == outline[city] and b["credit"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert b["combine"] == ("metres" if kind in COMBINE else None), city
    if kind == "swiss": assert b["fetch"].__code__ is swissbuildings3d([]).__code__, city
    if kind == "act": assert b["fetch"].__code__ is act_buildings("").__code__, city
    if kind == "wallonia": assert b["fetch"] is bt.wallonia, city
    if kind == "clss": assert b["fetch"].source == ("clss", BLOCK[city]), city
    assert mt.CREDIT[city] == city and mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
    assert probes[f"buildings/{city}"] == {"key": f"{int(lat * 500)},{int(lon * 500)}", "picked": "2026-12-18",
                                           **({"combine": True} if kind in COMBINE else {})}, city
print("ok (the heights rows)")

# LUREF (EPSG:2169) → WGS84 as PROJ answers it (a building in Esch-sur-Alzette; ACT's posLists give north first).
lat, lon = luref_to_wgs84(63669.64, 65779.29)
assert abs(lat - 49.5265074) < 1e-6 and abs(lon - 5.9425572) < 1e-6, (lat, lon)
print("ok (LUREF)")

# Wallonia's LoD1: the value in heightaboveground, and the solid's largest face as its footprint.
p = {"heightaboveground": "heightreference : generalRoof\nlowreference : generalGround\nvalue : 9.5\nuom : m;"}
assert bt.lod1_value(p) == 9.5 and bt.lod1_value({"heightaboveground": ""}) is None
floor = [[5.0, 50.0], [5.001, 50.0], [5.001, 50.001], [5.0, 50.001], [5.0, 50.0]]
wall = [[5.0, 50.0], [5.001, 50.0], [5.001, 50.0], [5.0, 50.0], [5.0, 50.0]]
f = bt.lod1_footprint({"properties": p, "geometry": {"type": "MultiPolygon", "coordinates": [[wall], [floor], [wall]]}})
assert f["geometry"] == {"type": "Polygon", "coordinates": [floor]} and f["properties"] is p
print("ok (Wallonia's LoD1 solids)")

# A CLSS sheet: a classic TIFF, 2000 px of int16 (or float32) in one strip a row, its tie point the first pixel's centre.
def sheet(code, e_km, n_km, value):
    rows, ifd = 2000, 8 + 2 + 10 * 12 + 4
    scale, tie, offsets = ifd, ifd + 24, ifd + 72
    counts, data = offsets + 4 * rows, offsets + 8 * rows
    row = array.array(code, [value] * 2000).tobytes()
    tags = [(256, 3, 1, 2000), (257, 3, 1, 2000), (258, 3, 1, 8 * struct.calcsize(code)), (259, 3, 1, 1),
            (273, 4, rows, offsets), (277, 3, 1, 1), (279, 4, rows, counts), (339, 3, 1, 2 if code == "h" else 3),
            (33550, 12, 3, scale), (33922, 12, 6, tie)]
    out = b"II*\0" + struct.pack("<IH", 8, len(tags))
    out += b"".join(struct.pack("<HHI", tag, kind, n) + struct.pack("<HH" if kind == 3 else "<I", *((v, 0) if kind == 3 else (v,)))
                    for tag, kind, n, v in tags) + struct.pack("<I", 0)
    out += struct.pack("<3d", 0.5, 0.5, 0.0) + struct.pack("<6d", 0, 0, 0, e_km * 1000 + 0.25, n_km * 1000 + 999.75, 0)
    out += struct.pack(f"<{rows}I", *[data + k * len(row) for k in range(rows)]) + struct.pack(f"<{rows}I", *[len(row)] * rows)
    return out + row * rows

metres = clss_metres(sheet("h", 461, 101, 23), 461 * 2000, 101 * 2000)
assert len(metres) == 4_000_000 and metres[0] == 23.0 and metres[-1] == 23.0
assert clss_metres(sheet("h", 461, 101, -32767), 461 * 2000, 101 * 2000)[7] is None
assert clss_metres(sheet("f", 549, 157, 12.5), 549 * 2000, 157 * 2000)[123] == 12.5
try:
    clss_metres(sheet("h", 461, 101, 1), 462 * 2000, 101 * 2000)
    raise AssertionError("a sheet on another corner was read")
except SourceError: pass
print("ok (CLSS sheets)")
