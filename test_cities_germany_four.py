"""python3 test_cities_germany_four.py — Braunschweig, Göttingen, Chemnitz, Halle (Saale), Magdeburg, Potsdam, Kassel,
Darmstadt, Saarbrücken, Ulm, Konstanz, Gelsenkirchen, Oberhausen, Mönchengladbach and Krefeld, each tiled whole as its
municipality (2026-12-18) after Würzburg: BKG's VG25 outline, each state's LoD2 heights; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
from builder import buildings_citygml as bc
from builder import buildings_table as bt
import make_tiles as mt

HESSEN = "3D-Daten/3D-Gebäudemodelle/3D-Gebäudemodelle LoD2/Kreisfreie Stadt "
# City, slug, town hall, heights fetch's source (None: a fetch with no .source, Saarland's WFS).
NEW = [
    ("Braunschweig", "braunschweig", (52.2626, 10.5228), (bt.LGLN_LOD2, 1, 32)),
    ("Göttingen", "gottingen", (51.5332, 9.9355), (bt.LGLN_LOD2, 1, 32)),
    ("Chemnitz", "chemnitz", (50.8327, 12.9205), (bt.SN_LOD2, 2, 33)),
    ("Halle (Saale)", "halle-saale", (51.4826, 11.9697), (bc.st_lod2_url, 2, 32)),
    ("Magdeburg", "magdeburg", (52.1316, 11.64), (bc.st_lod2_url, 2, 32)),
    ("Potsdam", "potsdam", (52.4032, 13.0599), (bt.BB_LOD2, 1, 33)),
    ("Kassel", "kassel", (51.3122, 9.493), ("hessen", HESSEN + "Kassel")),
    ("Darmstadt", "darmstadt", (49.8726, 8.6555), ("hessen", HESSEN + "Darmstadt")),
    ("Saarbrücken", "saarbrucken", (49.2365, 6.9965), None),
    ("Ulm", "ulm", (48.3972, 9.9925), (bt.BW_LOD2, 2, 32)),
    ("Konstanz", "konstanz", (47.6609, 9.1748), (bt.BW_LOD2, 2, 32)),
    ("Gelsenkirchen", "gelsenkirchen", (51.5079, 7.0965), (bt.NRW_LOD2, 1, 32)),
    ("Oberhausen", "oberhausen", (51.4734, 6.853), (bt.NRW_LOD2, 1, 32)),
    ("Mönchengladbach", "monchengladbach", (51.1945, 6.4357), (bt.NRW_LOD2, 1, 32)),
    ("Krefeld", "krefeld", (51.3317, 6.5627), (bt.NRW_LOD2, 1, 32)),
]
CITIES = [c for c, _, _, _ in NEW]

def after(names, anchor, count=len(NEW)):
    first = names.index(anchor) + 1
    return names[first:first + count]

# cities.json: each whole and held to its outline, the box its outline's rounded outward to 1e-4.
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
assert after(names, "Würzburg") == CITIES, after(names, "Würzburg")
for city, slug, _, _ in NEW:
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    shape_ = outline[city]
    assert list(shape_) == ["type", "coordinates"] and shape_["type"] in ("Polygon", "MultiPolygon"), city
    assert shape(shape_).is_valid, city
    s, w, n, e_ = bounds(shape_)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city

# Each town hall lies in its own outline and in no other tiled one (Gelsenkirchen and Oberhausen beside Essen, Duisburg
# and Bochum: their outlines meet, none holds the other's).
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, _, (lat, lon), _ in NEW:
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
print("ok (the new entries and outlines)")

# counts-cities.json: one line each, at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
assert after(cnames, "Würzburg") == CITIES, after(cnames, "Würzburg")
for city, _, (lat, lon), _ in NEW:
    assert counts[cnames.index(city)] == {"city": city, "country": "Germany", "lat": lat, "lon": lon}, city
print("ok (the new counts)")

# Heights: a row each after Würzburg's, named after the city, held to its outline, its box the entry's; the town hall's
# cell is the city's, with a probe there.
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
order = [b["city"] for b in mt.CITY_BUILDINGS]
assert after(order, "Würzburg") == CITIES, after(order, "Würzburg")
for city, _, (lat, lon), source in NEW:
    b, e = row[city], entries[names.index(city)]
    assert getattr(b["fetch"], "source", None) == source, (city, getattr(b["fetch"], "source", None))
    assert b["boundary"] == outline[city] and b["credit"] is None and b["combine"] is None, city
    assert (b["lat"], b["lon"]) == ((e["box"][0], e["box"][2]), (e["box"][1], e["box"][3])), city
    assert mt.CREDIT[city] == city
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city
assert row["Saarbrücken"]["fetch"] is bc.saarland
probes = json.load(open("probes.json"))
assert after(list(probes), "buildings/Würzburg") == [f"buildings/{c}" for c in CITIES]
for city, _, (lat, lon), _ in NEW:
    assert probes[f"buildings/{city}"]["key"] == f"{int(lat * 500)},{int(lon * 500)}", city
print("ok (the new heights rows)")

# Saxony-Anhalt's downloader page: each tile's item id by its south-west corner in km (EPSG:4647 eastings carry the zone).
PAGE = """map_selector = new gc.mod.MapDownloadSelector(
    'mapdownloader_content',
    '{"type": "FeatureCollection","features": [{"type": "Feature","geometry": {"type":"Polygon",
    "bbox":[32706000.0000031,5706000.0000036,32708000.0000031,5708000.00000361],"coordinates":[]},
    "properties": {"id": "690440", "label": "327065706"}}]}',
    'EPSG:4647',"""
assert bc.st_lod2_ids(PAGE) == {(706, 5706): "690440"}, bc.st_lod2_ids(PAGE)
print("ok (Saxony-Anhalt's tile index)")

# Saarland's INSPIRE 3D buildings: the terrain intersection's ring (lat lon) as the outline, heightAboveGround as the height.
GML = b"""<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:gml="http://www.opengis.net/gml/3.2"
 xmlns:bu-base="http://inspire.ec.europa.eu/schemas/bu-base/4.0" xmlns:bu-core3d="http://inspire.ec.europa.eu/schemas/bu-core3d/4.0">
 <wfs:member><bu-core3d:Building>
  <bu-base:heightAboveGround><bu-base:HeightAboveGround><bu-base:value uom="m">16.231</bu-base:value></bu-base:HeightAboveGround></bu-base:heightAboveGround>
  <bu-core3d:geometry3DLoD2><bu-core3d:BuildingGeometry3DLoD2>
   <bu-core3d:geometryMultiSurface><gml:MultiSurface><gml:surfaceMember><gml:Polygon><gml:exterior><gml:LinearRing>
    <gml:posList>49.0 7.0 49.1 7.0 49.1 7.1 49.0 7.0</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon></gml:surfaceMember></gml:MultiSurface></bu-core3d:geometryMultiSurface>
   <bu-core3d:terrainIntersection><gml:MultiCurve><gml:curveMember><gml:LineString>
    <gml:posList>49.2 6.9 49.3 6.9 49.3 7.0 49.2 6.9</gml:posList></gml:LineString></gml:curveMember></gml:MultiCurve></bu-core3d:terrainIntersection>
  </bu-core3d:BuildingGeometry3DLoD2></bu-core3d:geometry3DLoD2>
 </bu-core3d:Building></wfs:member>
 <wfs:member><bu-core3d:Building><bu-base:heightAboveGround><bu-base:HeightAboveGround><bu-base:value uom="m">9</bu-base:value>
 </bu-base:HeightAboveGround></bu-base:heightAboveGround></bu-core3d:Building></wfs:member>
</wfs:FeatureCollection>"""
got = bc.saarland_buildings(GML)
assert len(got) == 1 and got[0]["height"] == 16.2, got
assert [(p["latitude"], p["longitude"]) for p in got[0]["outline"]][:3] == [(49.2, 6.9), (49.3, 6.9), (49.3, 7.0)], got
print("ok (Saarland's buildings)")
