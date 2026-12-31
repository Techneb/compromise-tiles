"""python3 test_combine.py — combine rows (Bratislava, Oakland, London) on samples of the real feeds; no network.

fixtures/<city>.json: OpenStreetMap's buildings (osm_buildings(rect, tagged=True)) and the city layer's raw
features, fetched 2026-10-02 in three small boxes each: Bratislava's Old Town Hall, the Manderla block,
Nivy Tower; Oakland's City Hall, the Laconia Apartments, the Ordway Building. fixtures/london.json: OSM's buildings
in one 64 m lidar chunk of a Walthamstow terrace, beside the WCS's answers for it and for 30 St Mary Axe."""
import gzip, io, json, math, os, struct, tempfile, zipfile
import make_tiles as mt
from builder import patch
from builder.lerc import lerc2, unstuff
from make_tiles import cells_in, path, read

def fixture(city):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", city + ".json")) as f: return json.load(f)

def centre(b): return (sum(p["latitude"] for p in b["outline"]) / len(b["outline"]),
                       sum(p["longitude"] for p in b["outline"]) / len(b["outline"]))

def by_place(buildings, lat, lon):
    """The building whose centre is nearest the point."""
    return min(buildings, key=lambda b: mt.metres(lat, lon, *centre(b)))

def run(city, data):
    """The row's own fetch over the fixture's features, combined as FETCH_BUILDINGS combines it."""
    fake = lambda *a, **k: data["city"]
    patch(arcgis=fake, socrata=fake)
    patch(osm_buildings=lambda rect, tagged=False: data["osm"])
    return mt.FETCH_BUILDINGS[city]((0, 0, 1, 1))

# Bratislava (Vyska, metres): the Manderla block, residential, has no OSM height and takes the city's;
# Nivy Tower is not in the residential layer and keeps OSM's 125 m; Old Town Hall, in neither height
# source, keeps OSM's 15 m; a building with only levels gives way to the city's metres.
bratislava = run("Bratislava", fixture("bratislava"))
assert len(bratislava) == len(fixture("bratislava")["osm"])   # OSM's footprints, no city one added
manderla = by_place(bratislava, 48.14451, 17.11222)
assert manderla["height"] == 47.7 and manderla["city"], manderla
nivy = by_place(bratislava, 48.14620, 17.12975)
assert nivy["height"] == 125.0 and "city" not in nivy
town_hall = by_place(bratislava, 48.14370, 17.10880)
assert town_hall["height"] >= 6 and "city" not in town_hall
levels = [{"outline": manderla["outline"], "height": 21.0, "tagged": "levels"}]
assert mt.combined(levels, [manderla], metres=True)[0]["height"] == 47.7
assert mt.combined(levels, [manderla], metres=False)[0]["height"] == 21.0

# Oakland (nostory × 3 m): the Laconia Apartments take the city's 4 floors; the Ordway Building is in the
# layer (28 floors, 84 m) but keeps OSM's height tag, 123 m; City Hall is tagged 98 m.
data = fixture("oakland"); patch(socrata=lambda *a, **k: data["city"])
oakland = mt.combined(data["osm"], mt.oakland((0, 0, 1, 1)), False)   # the floors combine, as Oakland's 2015 row ran it
laconia = by_place(oakland, 37.80493, -122.26610)
assert laconia["height"] == 12.0 and laconia["city"], laconia
ordway = by_place(oakland, 37.80995, -122.26414)
assert ordway["height"] == 123.0 and "city" not in ordway
assert by_place(oakland, 37.80538, -122.27259)["height"] == 98.0
# Since 2026-12-16 Oakland's row reads the lidar first and the city's floors where it has none (lidar_then_floors):
# the Laconia takes the lidar's 14.2 m; 9th Street's 3-floor building, no lidar, the city's 9 m; the levels-tagged
# building keeps its levels, as the floors combine does; the Ordway keeps its height tag.
import builder.buildings_table as bt
patch(socrata=lambda *a, **k: data["city"])
saved, bt.osm_buildings = bt.osm_buildings, lambda rect, tagged=False: data["osm"]
lidar = lambda rect: [{"outline": laconia["outline"], "height": 14.2}]
lidar.source = ("usgs_3dep", "x", 0)
both = mt.combined(data["osm"], bt.lidar_then_floors(lidar, mt.oakland)((0, 0, 1, 1)), metres=True)
assert by_place(both, 37.80493, -122.26610)["height"] == 14.2
assert by_place(both, 37.805051, -122.265978)["height"] == 9.0
levels_tagged = next(b for b in data["osm"] if b.get("tagged") == "levels")
assert by_place(both, *centre(levels_tagged))["height"] == levels_tagged["height"]
assert by_place(both, 37.80995, -122.26414)["height"] == 123.0
bt.osm_buildings = saved
assert next(b for b in mt.CITY_BUILDINGS if b["city"] == "Oakland")["fetch"].source == ("usgs_3dep", "CA_AlamedaCo_2_2021", 37.8)
# The layer's 20-floor houses are left out; a footprint without a floor count is too (OSM's height stays).
house = {"geometry": {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]]}}
patch(socrata=lambda *a, **k: [dict(house, properties={"nostory": "20.0", "shape_area": "2182.48"}),
                              dict(house, properties={"nostory": "20.0", "shape_area": "17415.88"}),
                              dict(house, properties={"nostory": "", "shape_area": "900"})])
assert [b["height"] for b in mt.oakland((0, 0, 1, 1))] == [60.0]

# Each footprint must hold the other's centre: a small OSM annex inside a city office block's outline
# keeps its own height; an OSM outline drawn round two city buildings takes the one under its centre.
square = lambda s, w, n, e: [{"latitude": a / 1e4, "longitude": o / 1e4} for a, o in ((s, w), (s, e), (n, e), (n, w))]  # ~10 m
annex, office = {"outline": square(0, 0, 1, 1), "height": 15.0}, {"outline": square(0, 0, 4, 4), "height": 60.0}
assert mt.combined([annex], [office]) == [annex]
block = {"outline": square(0, 0, 1, 2), "height": 15.0}
halves = [{"outline": square(0, 0, 1, 1.2), "height": 30.0}, {"outline": square(0, 1.2, 1, 2), "height": 9.0}]
assert mt.combined([block], halves)[0]["height"] == 30.0

# do_buildings: a cell the city gave a height to is credited "<city>+OSM", one it gave none "OSM";
# the tile holds only outline and height, as every other row's (the fixture's OSM sample predates the
# guessed flag, so none carries it).
run("Bratislava", fixture("bratislava"))   # the fetches answer Bratislava's sample again
patch(near_buildings=lambda cell, items: [b for b in items if mt.metres(cell.lat, cell.lon, *centre(b)) < 300])
patch(STORE=None)
with tempfile.TemporaryDirectory() as out:
    at_manderla, at_nivy = cells_in(48.1445, 17.1122, 48.1446, 17.1123)[0], cells_in(48.1462, 17.1297, 48.1463, 17.1298)[0]
    assert mt.building_source(at_manderla) == "Bratislava" == mt.building_source(at_nivy)
    mt.do_buildings([at_manderla, at_nivy], out, failures := [])
    assert failures == []
    assert read(path(out, "sources", at_manderla)) == [{"buildings": "Bratislava+OSM", "survey": True, "built": mt.built_stamp(at_manderla)}]
    assert read(path(out, "sources", at_nivy)) == [{"buildings": "OSM", "survey": False, "built": mt.built_stamp(at_nivy)}]   # OSM's footprints, no survey height
    tile = read(path(out, "buildings", at_manderla))
    assert all(list(b) == ["outline", "height"] for b in tile) and 47.7 in [b["height"] for b in tile]
    # An OSM footprint of guessed height the city has no building for keeps its flag through the combine
    # row's tile; the "tagged" and "city" working keys never reach it (2026-10-04).
    guess = mt.building([{"latitude": at_nivy.lat, "longitude": at_nivy.lon}] * 3)
    patch(osm_buildings=lambda rect, tagged=False: [guess, dict(mt.building(guess["outline"], 20), tagged="height")])
    mt.do_buildings([at_nivy], out, failures := [])
    assert failures == [] and read(path(out, "buildings", at_nivy)) == [guess, {"outline": guess["outline"], "height": 20.0}]
# London (the Environment Agency's lidar on OSM's footprints, chunks cut to 64 m to keep the fixtures small): the
# Walthamstow terrace's 19 houses, untagged so 15 m in OSM, take 8.2 to 9.1 m from one DSM and one DTM request.
asked = []
def lidar_tiff(kind, e0, n0, e1, n1):
    asked.append((kind, e0, n0, e1, n1))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", f"london-{e0}-{n0}-{kind}.tif"), "rb") as f:
        return mt.geotiff(f.read())
patch(LIDAR_CHUNK=64, lidar_tiff=lidar_tiff)
london = fixture("london")
terrace = run("London", london)
assert sorted(b["height"] for b in terrace) == [8.2, 8.3, 8.3, 8.4, 8.5, 8.5, 8.6, 8.6, 8.7, 8.7, 8.8, 8.8, 8.8, 8.8, 8.9, 8.9,
                                                9.0, 9.0, 9.1] and all(b["city"] for b in terrace)
assert sorted(asked) == [("dsm", 537280, 188864, 537344, 188928), ("dtm", 537280, 188864, 537344, 188928)]  # once a run
# A height tag stays; building:levels gives way to the lidar's metres.
by_height = dict(london["osm"][0], height=12.0, tagged="height")
by_levels = dict(london["osm"][1], height=6.0, tagged="levels")
patch(osm_buildings=lambda rect, tagged=False: [by_height, by_levels])
assert [b["height"] for b in mt.FETCH_BUILDINGS["London"]((0, 0, 1, 1))] == [12.0, 8.4]
# 30 St Mary Axe: dark glass the composite filled from the DTM. A footprint inside the void reads no height (OSM's
# stays), though the chunk holds the tower's 180.6 m top.
inside = [mt.vertex(51.51468 + a, -0.08045 + o) for a, o in ((-7e-5, -1e-4), (-7e-5, 1e-4), (7e-5, 1e-4), (7e-5, -1e-4))]
assert mt.lidar_height(inside) is None and max(mt.lidar_chunk(533248, 181248)) == 1806
# The WCS refusing (2026-12-11: HTTP 429 to every GetCoverage): the run turns to the survey's square files for good,
# and the terrace reads the same heights from the same grids, zipped as the download serves them (squares cut to 64 m).
import builder.buildings_measured as bm
def refused(*a, **k): raise mt.SourceError("environment.data.gov.uk: HTTP 429")
downloads, real_get = [], bm.get
def survey_get(url, parse=None, **k):
    downloads.append(url)
    kind = "dsm" if "first_return_dsm" in url else "dtm"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("x.tfw", "1"); z.writestr("x_Metadata.gpkg", "")
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", f"london-537280-188864-{kind}.tif"), "rb") as f:
            z.writestr("x.tif", f.read())
    return parse(buffer.getvalue())
bm._lidar.clear()
patch(lidar_tiff=refused, EA_SQUARE=64, get=survey_get)
patch(osm_buildings=lambda rect, tagged=False: london["osm"])
from_files = mt.FETCH_BUILDINGS["London"]((0, 0, 1, 1))
assert sorted(b["height"] for b in from_files) == sorted(b["height"] for b in terrace) and len(bm._wcs_refused) == 1
assert sorted(downloads) == ["https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/TQ3788",
                             "https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_first_return_dsm/2022/1/TQ3788"]
assert bm.ea_square(375000, 395000) == "SJ7595" and bm.wcs_refusing("environment.data.gov.uk: skipped, failed 3 requests in a row")
assert not bm.wcs_refusing("environment.data.gov.uk: HTTP 500")
# "Not found" is asked again before it is believed (2026-12-28). Once missing, then there: the heights come. Neither file: no
# survey there (the sea), no heights. One file of the two: the square fails, so the cells keep their published tiles.
def square(missing):
    """One EA square's chunk with `missing` {kind: how many times it answers 404}, and how many requests it took."""
    left, before = dict(missing), len(downloads)
    def answer(url, parse):
        kind = "dsm" if "first_return_dsm" in url else "dtm"
        if left.get(kind, 0) > 0:
            left[kind] -= 1; downloads.append(url)
            raise bm.SourceError("environment.data.gov.uk: HTTP 404")
        return survey_get(url, parse)
    patch(get=answer); bm._ea.clear(); bm._ea_without.clear()
    try: chunk = bm.ea_chunk(537280, 188864)
    except bm.SourceError as e: chunk = str(e)
    return chunk, len(downloads) - before
patch(EA_ASK_AGAIN=(0, 0))
whole, _ = square({})
assert any(h != bm.VOID for h in whole) and square({"dtm": 1}) == (whole, 3) == square({"dsm": 1})
sea, requests = square({"dsm": 9, "dtm": 9})
assert set(sea) == {bm.VOID} and requests == 6
bm._ea.clear(); count = len(downloads)
assert set(bm.ea_chunk(537280, 188864)) == {bm.VOID} and len(downloads) == count   # remembered, not asked again
for alone in ("dsm", "dtm"):
    failed, _ = square({alone: 9}); assert "TQ3788 has no" in failed, failed
    count = len(downloads)
    try: bm.ea_chunk(537280, 188864); raise AssertionError("a square with one file answered")
    except bm.SourceError: assert len(downloads) == count   # its other cells fail at once
bm._ea_without.clear()
patch(get=real_get, EA_SQUARE=5000, EA_ASK_AGAIN=(10, 30), lidar_tiff=lidar_tiff); bm._wcs_refused.clear(); bm._ea.clear()
# The same outline on both sides matches whatever its shape: an L whose centre lies outside it.
ell = {"outline": [{"latitude": a / 1e4, "longitude": o / 1e4} for a, o in ((0, 0), (0, 3), (1, 3), (1, 1), (3, 1), (3, 0))],
       "height": 15.0}
assert not mt.contains({"type": "Polygon", "coordinates": [[[p["longitude"], p["latitude"]] for p in ell["outline"]]]}, *centre(ell))
assert mt.combined([ell], [dict(ell, height=30.0)])[0]["height"] == 30.0
# Held to Greater London's boundary: Croydon and the Thames at Westminster Bridge in, Watford (inside the box) out.
at = lambda lat, lon: mt.building_source(cells_in(lat, lon, lat, lon)[0])
assert at(51.3762, -0.0982) == "London" == at(51.5008, -0.1218) and at(51.6565, -0.3960) == "OSM"
# British National Grid, stdlib: the Shard within 0.4 m of OSTN15's 532901.41 E, 180131.53 N.
east, north = mt.bng(51.5045, -0.0865)
assert abs(east - 532901.41) < 0.4 and abs(north - 180131.53) < 0.4
# The five other lidar cities (2026-10-04), each the same fetch and combine as London's, held to its Local Authority
# District: the centre in; a tiled cell outside the district (Bristol's box reaches North Somerset at Long Ashton,
# Liverpool's the Mersey off Garston, Sheffield's Rotherham's edge) stays OSM, and Solihull and Bradford, inside
# the Birmingham and Leeds row boxes, too.
for city, lat, lon in (("Birmingham", 52.4797, -1.9027), ("Bristol", 51.4545, -2.5879), ("Leeds", 53.7997, -1.5492),
                       ("Liverpool", 53.4084, -2.9916), ("Sheffield", 53.3811, -1.4701)):
    assert at(lat, lon) == city, (city, at(lat, lon))
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["fetch"] is mt.lidar and row["combine"] == "metres" and city in mt.COMBINE
assert at(51.419, -2.655) == "OSM" and at(53.330, -2.930) == "OSM" and at(53.335, -1.445) == "OSM"
# Wirral's own row (2026-12-10) holds the Wirral half of the Mersey, further down off Garston.
assert at(53.311, -3.019) == "Wirral"
assert at(52.4130, -1.7780) == "OSM" and at(53.7940, -1.7520) == "Bradford"
# Nine more English cities and Glasgow (2026-12-06), the same rule: the centre in, each with its own fetch; Salford
# Quays, Gateshead's MetroCentre, West Bridgford, Hessle and Paisley, inside a new row's box, stay OSM (Salford Quays
# and the MetroCentre read Salford's and Gateshead's own rows since 2026-12-10).
for city, lat, lon, fetch in (("Manchester", 53.4794, -2.2453, mt.lidar), ("Bradford", 53.7940, -1.7520, mt.lidar),
                              ("Newcastle upon Tyne", 54.9738, -1.6131, mt.lidar), ("Nottingham", 52.9536, -1.1505, mt.lidar),
                              ("Leicester", 52.6345, -1.1316, mt.lidar), ("Kingston upon Hull", 53.7433, -0.3326, mt.lidar),
                              ("Reading", 51.4560, -0.9696, mt.lidar), ("Preston", 53.7590, -2.6990, mt.lidar),
                              ("Coventry", 52.4081, -1.5106, mt.lidar), ("Glasgow", 55.8609, -4.2514, mt.scotland)):
    assert at(lat, lon) == city, (city, at(lat, lon))
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["fetch"] is fetch and row["combine"] == "metres" and city in mt.COMBINE
for lat, lon in ((52.9300, -1.1270), (53.7230, -0.4380), (55.8456, -4.4239)):
    assert at(lat, lon) == "OSM", (lat, lon, at(lat, lon))
assert at(53.4710, -2.2960) == "Salford" and at(54.9580, -1.6650) == "Gateshead"
# Each city's centre within 0.4 m of OSTN15 (PROJ's grid, 2026-10-04): the Helmert's own offset there reaches 2 m north.
for lat, lon, e, n in ((52.4797, -1.9027, 406704.95, 286866.63), (51.4545, -2.5879, 359247.32, 172999.69), (53.7997, -1.5492, 429790.07, 433803.12),
                       (53.4084, -2.9916, 334179.37, 390632.47), (53.3811, -1.4701, 435346.13, 387267.63)):
    east, north = mt.bng(lat, lon)
    assert abs(east - e) < 0.4 and abs(north - n) < 0.4, (lat, lon, east - e, north - n)
# Washington DC (2026-11-24): DC GIS's 2024 nDSM (height above ground, 1 m) on OSM's footprints, read on the
# Maryland State Plane grid the ImageServer keeps, chunks cut to 64 m (two GeoTIFFs it sent): the Washington
# Monument's 16.8 m base reads its shaft, the 90th percentile under the 169 m tip.
def dc_tiff(e0, n0, e1, n1):
    asked.append(("dc", e0, n0, e1, n1))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", f"washington-dc-{e0}-{n0}.tif"), "rb") as f:
        return mt.geotiff(f.read())
def square_m(lat, lon, half):
    """A square footprint `half` metres from its centre each way."""
    da, do = half / 111_320, half / (111_320 * math.cos(math.radians(lat)))
    return [mt.vertex(lat + a, lon + o) for a, o in ((-da, -do), (-da, do), (da, do), (da, -do))]
patch(DC_CHUNK=64, dc_tiff=dc_tiff)
asked.clear()
assert round(mt.dc_height(square_m(38.88948, -77.03524, 8.4)), 1) == 162.0
assert sorted(asked) == [("dc", 396928, 135680, 396992, 135744), ("dc", 396928, 135744, 396992, 135808)]
assert at(38.8895, -77.0353) == "Washington DC" and at(38.8800, -77.1000) == "OSM"   # Arlington, inside the box
row = next(b for b in mt.CITY_BUILDINGS if b["city"] == "Washington DC")
assert row["fetch"] is mt.washington_dc and row["combine"] == "metres"
# Naples (2026-11-24): the Città Metropolitana's 2009 lidar, DSM minus DTM from its 500 m Esri ASCII tiles (cut to 64 m
# here, around the Maschio Angioino's courtyard and towers), found through the tile index; no tile there (the sea), no height.
def naples_tile(kind, e0, n0):
    if (e0, n0) != (436935, 4521076): return None
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", f"naples-{e0}-{n0}-{kind}.asc"), "rb") as f:
        return mt.esri_ascii(f.read())
patch(NAPLES_TILE=64, naples_tile=naples_tile)
assert round(mt.naples_height(square_m(40.8384, 14.2525, 10)), 1) == 29.8
assert mt.naples_height(square_m(40.8300, 14.2525, 10)) is None
assert at(40.8384, 14.2525) == "Naples" and at(40.9000, 14.3500) == "OSM"   # Casalnuovo, inside the box
assert next(b for b in mt.CITY_BUILDINGS if b["city"] == "Naples")["fetch"] is mt.naples
# A coastal tile cut short (the sea's rows and columns left out) lands where its corner says, the rest no data.
cut = lambda w, h, north: (436935.0, float(north), w, h, mt.array.array("f", [12.0] * (w * h)))
assert list(mt.placed("t", cut(2, 1, 4521073), 436935, 4521072, 4)[4]) == [float("-inf")] * 4 * 3 + [12.0, 12.0, float("-inf"), float("-inf")]
assert mt.placed("t", cut(4, 4, 4521076), 436935, 4521072, 4) == cut(4, 4, 4521076)
# One reaching past its chunk (a 128 × 567 tile in the index's 500 m cell) gives the chunk its overlap; a corner within
# 0.1 m of the metre (436827.059) is the metre's; one further off is another grid.
assert list(mt.placed("t", cut(2, 2, 4521077), 436935, 4521072, 4)[4]) == [12.0, 12.0] + [float("-inf")] * 14
assert mt.placed("t", (436935.06, 4521076.0, 4, 4, cut(4, 4, 0)[4]), 436935, 4521072, 4)[:4] == (436935, 4521076, 4, 4)
assert mt.placed("t", (436934.67, 4521076.46, 4, 4, cut(4, 4, 0)[4]), 436935, 4521072, 4, off=0.5)[:4] == (436935, 4521076, 4, 4)   # Naples
try: mt.placed("t", (436935.5, 4521076.0, 4, 4, cut(4, 4, 0)[4]), 436935, 4521072, 4); raise AssertionError("half a pixel off")
except mt.SourceError: pass
# The tile index: each tile's URL by its south-west corner on the metre grid (the WFS's corners are off by under 0.5 m).
ring = [[436827.17, 4520744.46], [437327.17, 4520744.46], [437327.17, 4521244.46], [436827.17, 4521244.46], [436827.17, 4520744.46]]
assert mt.tile_index({"features": [{"geometry": {"type": "MultiPolygon", "coordinates": [[ring]]}, "properties": {"url": "https://x/1.asc   "}}]}) \
       == {(436827, 4520744): "https://x/1.asc"}
# Edinburgh (2026-11-24): Scotland's LiDAR Phase V, DSM minus DTM at 0.5 m, read by HTTP range from 5 km LZW GeoTIFFs
# (each fixture the file's first 16 KB, its tags, then the one 256 px tile a 125 half-metre chunk needs): the Scott
# Monument's spire, 57.5 m at its top pixel (61 m built), reads 48.2 m at the 90th percentile of a 12 m square.
def srsp_range(url, start, end):
    kind = "dsm" if "/dsm/" in url else "dtm"
    assert "NT27SE_50CM" in url, url
    asked.append((kind, start, end))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", f"edinburgh-NT27SE-{kind}.bin"), "rb") as f:
        blob = f.read()
    if start == 0: return blob[:end + 1]
    assert start == mt.tiff_tags(blob[:16384])[1][324][8 * 40 + 4], start
    return blob[16384:][:end - start + 1]
patch(SRSP_CHUNK=125, SRSP_HEAD=16383, srsp_range=srsp_range)
asked.clear()
assert mt.scotland_height(square_m(55.95234, -3.19327, 6)) == 48.2
assert len(asked) == 4 and mt.scotland_height(square_m(55.95234, -3.19327, 5)) and len(asked) == 4   # chunk and tags held
assert mt.os_quarter(*mt.bng(55.9533, -3.1883)) == "NT27SE" and mt.os_quarter(533000, 181000) == "TQ38SW"
assert at(55.9533, -3.1883) == "Edinburgh" and at(55.8790, -3.1500) == "OSM"   # Loanhead (Midlothian), inside the box
assert next(b for b in mt.CITY_BUILDINGS if b["city"] == "Edinburgh")["fetch"] is mt.scotland
# Edinburgh's centre within 0.3 m of OSTN15 (PROJ's grid, 2026-11-24).
east, north = mt.bng(55.9533, -3.1883)
assert abs(east - 325897.32) < 0.3 and abs(north - 674001.74) < 0.3
# Cardiff and Swansea (2026-12-07): Wales's 1 m LiDAR, DSM minus DTM, read by HTTP range from two all-Wales BigTIFF
# COGs (each fixture the four ranges a 64 m chunk asked of the real file: its head, a tile row's offsets and sizes,
# the one tile): Swansea's Meridian Tower, 107 m to its tip, reads 88.4 m at the 90th percentile of a 12 m square.
def wales_range(url, start, end):
    kind = "dsm" if "_dsm_" in url else "dtm"
    asked.append((kind, start, end))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", f"wales-meridian-{kind}.bin"), "rb") as f:
        blob = f.read()
    size = int.from_bytes(blob[:4], "little")
    at = next(o for s, e, o in json.loads(blob[4:4 + size]) if (s, e) == (start, end))
    return blob[4 + size + at:][:end - start + 1]
patch(WALES_CHUNK=64, WALES_HEAD=4095, wales_range=wales_range)
asked.clear()
assert mt.wales_height(square_m(51.6140, -3.9428, 6)) == 88.42
assert len(asked) == 8 and mt.wales_height(square_m(51.6140, -3.9428, 5)) and len(asked) == 8   # chunk, rows and tags held
try: mt.bigtiff_tags(b"II*\x00" + bytes(12)); raise AssertionError("a classic TIFF read as BigTIFF")
except mt.SourceError: pass
for city, lat, lon in (("Cardiff", 51.4816, -3.1791), ("Swansea", 51.6195, -3.9420)):
    assert at(lat, lon) == city, (city, at(lat, lon))
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["fetch"] is mt.wales and row["combine"] == "metres" and city in mt.COMBINE
assert at(51.4380, -3.1750) == "OSM" and at(51.6560, -3.8150) == "OSM"   # Penarth (Vale of Glamorgan), Neath Port Talbot
# The ranged COG reader's fixtures (2026-12-07): the ranges a small chunk asked of the real files, by (start, end), the
# one tile re-encoded with only the chunk's window kept (the rest -9999, so a few KB).
def ranges_fixture(name):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", name), "rb") as f: blob = f.read()
    size = int.from_bytes(blob[:4], "little")
    return {(s, e): blob[4 + size + at:4 + size + at + n] for s, e, at, n in json.loads(blob[4:4 + size])}
# Graz (2026-12-07): the BEV's ALS-DOM minus ALS-DGM at 1 m, read by HTTP range from the 50 km BigTIFF COGs (LAEA, LZW
# with the floating-point predictor): the Science Tower, 60 m built, reads 54.1 m at the 90th percentile of an 18 m square.
graz_ranges = {kind: ranges_fixture(f"graz-science-tower-{kind}.bin") for kind in ("dsm", "dtm")}
def austria_range(url, start, end):
    assert "N2650000E4700000" in url, url
    asked.append((url, start, end))
    return graz_ranges["dsm" if "/DSM/" in url else "dtm"][(start, end)]
patch(AUSTRIA_CHUNK=64, AUSTRIA_HEAD=4095, austria_range=austria_range)
asked.clear()
assert mt.austria_height(square_m(47.07988, 15.41110, 9)) == 54.1
assert len(asked) == 8 and mt.austria_height(square_m(47.07988, 15.41110, 8)) and len(asked) == 8   # chunk, rows and tags held
assert at(47.0707, 15.4395) == "Graz" and at(47.0300, 15.5000) == "OSM"   # Raaba-Grambach, inside the box
row = next(b for b in mt.CITY_BUILDINGS if b["city"] == "Graz")
assert row["fetch"] is mt.austria and row["combine"] == "metres" and "Graz" in mt.COMBINE
# EPSG:3035 within a millimetre of PROJ's (pyproj 3.7, 2026-12-07); the half-pixel shift puts a file's corner on its square.
east, north = mt.laea_europe(47.0707, 15.4395)
assert abs(east - 4734079.9147) < 1e-3 and abs(north - 2677069.6863) < 1e-3
assert mt.austria_grid_point(47.0707, 15.4395) == (east + 0.5, north - 0.5)
# The floating-point predictor: 1.0 and 2.0 as byte planes (3F 40 | 80 00 | 00 00 | 00 00), differenced along the row.
assert list(mt.float_predicted(bytes([0x3F, 0x01, 0x40, 0x80, 0, 0, 0, 0]), 2)) == [1.0, 2.0]
# Auckland (2026-12-07): LINZ's 2024 DSM minus DEM at 1 m, read by HTTP range from a 1:10k tile's COG (NZTM, LERC):
# the Sky Tower, 328 m to its tip (324.4 m its top pixel), reads 298.0 m at the 90th percentile of a 12 m square.
akl_ranges = {kind: ranges_fixture(f"auckland-sky-tower-{kind}.bin") for kind in ("dsm", "dem")}
def auckland_range(url, start, end):
    assert url.endswith("/BA32_10000_0401.tiff") and "part-1" in url, url
    asked.append((url, start, end))
    return akl_ranges["dsm" if "/dsm_1m/" in url else "dem"][(start, end)]
patch(NZ_CHUNK=80, NZ_HEAD=4095, nz_range=auckland_range,
      nz_items=lambda survey, kind: {"BA32_10000_0401"} if survey.endswith("part-1_2024") else {"BA32_10000_0402"})
asked.clear()
assert mt.nz_height(mt.AUCKLAND_SURVEYS, square_m(-36.84846, 174.76219, 6)) == 298.04
assert len(asked) == 4 and mt.nz_height(mt.AUCKLAND_SURVEYS, square_m(-36.84846, 174.76219, 5)) and len(asked) == 4
assert at(-36.8485, 174.7633) == "Auckland" and at(-37.0000, 174.9500) == "OSM"   # farmland south-east of Manukau, inside the box
row = next(b for b in mt.CITY_BUILDINGS if b["city"] == "Auckland")
assert row["fetch"] is mt.auckland and row["combine"] == "metres" and "Auckland" in mt.COMBINE
# A 1:10k tile's name and north-west corner from NZTM (the collections' own: the CBD's, and one of Part 2's), within a
# millimetre of PROJ's NZTM.
assert mt.nz_tile(*mt.nztm(-36.84846, 174.76219)) == ("BA32_10000_0401", (1756000, 5924400))
assert mt.nz_tile(1806000, 5985000) == ("AY34_10000_0501", (1804000, 5989200))
east, north = mt.nztm(-36.8485, 174.7622)
assert abs(east - 1757111.1728) < 1e-3 and abs(north - 5920484.6191) < 1e-3
# LERC2 (version 3) by hand: one row of three pixels, the middle one masked (run-length: one byte, 1010 0000), one block
# bit-stuffed from an offset of 1.0 in steps of 0.001 (0 and 2000, 11 bits each, count in one byte).
blob = (b"Lerc2 " + struct.pack("<iI6i3d", 3, 0, 1, 3, 2, 8, 0, 6, 0.0005, 1.0, 3.0) + struct.pack("<ihBh", 5, 1, 0xA0, -32768)
        + bytes([0, 1]) + struct.pack("<f", 1.0) + bytes([0x80 | 11, 2]) + (2000 << 11).to_bytes(3, "little"))
assert list(lerc2(blob)) == [1.0, -9999.0, 3.0]
assert unstuff(bytes([0x80 | 0x20 | 4, 3, 3]) + (5 | 9 << 4).to_bytes(1, "little") + (1 | 0 << 2 | 2 << 4).to_bytes(1, "little"), 0) == ([5, 0, 9], 5)
# Antwerp and Ghent (2026-12-07): Flanders' DHMV II, DSM minus DTM, each fixture the WCS's whole multipart answer
# (GML, then the GeoTIFF) for a 64 m chunk, gzipped: the Boerentoren, 97 m, reads 96.8 m at the 90th percentile of a
# 12 m square on its tower; Ghent's Belfry, 91 m to the dragon, 70.7 m over a 10 m square under its spire.
def fixture_bytes(name):
    with gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", name)) as f: return f.read()
flanders_city = {(152448, 212032): "antwerp", (104832, 193856): "ghent"}
def flanders_tiff(kind, e0, n0, e1, n1):
    asked.append(("flanders", kind, e0, n0, e1, n1))
    return mt.flanders_geotiff(fixture_bytes(f"flanders-{flanders_city[(e0, n0)]}-{mt.FLANDERS_LAYERS[kind]}.bin.gz"))
patch(FLANDERS_CHUNK=64, flanders_tiff=flanders_tiff)
asked.clear()
assert round(mt.flanders_height(square_m(51.21865, 4.40400, 6)), 1) == 96.8
assert round(mt.flanders_height(square_m(51.05361, 3.72477, 5)), 1) == 70.7
assert sorted(asked) == sorted(("flanders", k, e, n, e + 64, n + 64) for e, n in flanders_city for k in ("ground", "surface"))
assert mt.flanders_height(square_m(51.21865, 4.40400, 5)) and len(asked) == 4   # the chunk held
try: mt.multipart_part(b"II*\x00", "image/tiff"); raise AssertionError("a bare TIFF read as multipart")
except mt.SourceError: pass
assert mt.multipart_part(b"--b\r\nContent-Type: text/xml\r\n\r\n<x/>\r\n--b\r\nContent-Type: image/tiff\r\n\r\nII*\r\n--b--",
                         "image/tiff").startswith(b"II*")
# Prague (2026-12-07): ČÚZK's DMP 1G less its DMR 5G (exportImage on Krovak East North, a 64 m chunk each, gzipped):
# City Tower, 109 m to its roof, reads 113.1 m over a 16 m square on its top (masts and plant).
def cuzk_tiff(kind, e0, n0, e1, n1):
    asked.append(("cuzk", kind, e0, n0, e1, n1))
    return mt.geotiff(fixture_bytes(f"prague-cuzk-{mt.CUZK_LAYERS[kind]}.tif.gz"))
patch(CUZK_CHUNK=64, cuzk_tiff=cuzk_tiff)
asked.clear()
assert round(mt.czechia_height(square_m(50.05059, 14.43606, 8)), 1) == 113.1
assert sorted(asked) == [("cuzk", k, -742336, -1047232, -742272, -1047168) for k in ("ground", "surface")]
# Krovak East North through EPSG's transformation 5239, against PROJ's default there (pyproj 3.8, 2026-12-07).
east, north = mt.wgs84_to_krovak(50.08, 14.42)
assert abs(east + 743011.72) < 0.05 and abs(north + 1043823.18) < 0.05, (east, north)
# Each row held to its city's boundary: the centre in; Mortsel, Merelbeke and Černošice, inside the boxes, out (to OSM,
# Merelbeke through IGN, whose box in_france reaches it and which answers nothing there).
for city, lat, lon, fetch in (("Antwerp", 51.2194, 4.4025, mt.flanders), ("Ghent", 51.0543, 3.7174, mt.flanders),
                              ("Prague", 50.0875, 14.4213, mt.czechia)):
    assert at(lat, lon) == city, (city, at(lat, lon))
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["fetch"] is fetch and row["combine"] == "metres" and city in mt.COMBINE
for lat, lon, source in ((51.1700, 4.4570, "OSM"), (51.0000, 3.7470, "IGN"), (49.9600, 14.3200, "OSM")):
    assert at(lat, lon) == source, (lat, lon, at(lat, lon))
# Florence (2026-12-07): the Comune's Lidar 2023, DSM minus DTM at 0.5 m from 500 m Esri ASCII tiles (cut to 32 m here,
# around Palazzo Vecchio's tower, 94 m built, its top pixel 93.9 m: the fixtures' corners in half metres); a tile the zips lack, no height.
# The tiles are Deflate64 members of two 1 GB zips, read by range: a real small one (the DTM's 32_684500_4851500,
# its local header and data) inflates through funzip to a grid cut short at the city's edge, its corner the first
# cell's centre less half a cell.
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
def florence_tile(kind, e0, n0):
    if (e0, n0) != (1363136, 9697408): return None
    with open(os.path.join(FIXTURES, f"florence-{e0}-{n0}-{kind}.asc"), "rb") as f:
        west, north, *grid = mt.esri_ascii(f.read())
    return (2 * west, 2 * north, *grid)
patch(FLORENCE_TILE=64, florence_tile=florence_tile)
assert abs(mt.florence_height(square_m(43.76930, 11.25599, 1.5)) - 89.15) < 0.01   # its belfry, 3 m square
assert mt.florence_height(square_m(43.7800, 11.2500, 5)) is None
with open(os.path.join(FIXTURES, "florence-684500-4851500-dtm.bin"), "rb") as f: member = f.read()
patch(florence_range=lambda url, start, end: member[start - 822522530:end - 822522530 + 1])
info = zipfile.ZipInfo("32_684500_4851500.ASC")
info.header_offset, info.compress_size = 822522530, 1358
west, north, width, height, values = mt.esri_ascii(mt.funzipped(mt.member_bytes("https://f/MDT.zip", info)))
assert (west, north, width, height) == (684500.0, 4851521.5, 23, 43) and abs(values[0] - 96.16) < 1e-4 and values[1] == float("-inf")
assert mt.placed("Florence lidar", (2 * west, 2 * north, width, height, values), 1369000, 9703000, 1000)[4][957_000] == values[0]
assert mt.half_metre_tiles([info, zipfile.ZipInfo("readme.txt")]) == {(1369000, 9703000): info}
try: mt.funzipped(member[:500]); raise AssertionError("a member cut short inflated")
except mt.SourceError: pass
assert at(43.7693, 11.2560) == "Florence" and at(43.8320, 11.1990) == "OSM"   # Sesto Fiorentino, inside the box
row = next(b for b in mt.CITY_BUILDINGS if b["city"] == "Florence")
assert row["fetch"] is mt.florence and row["combine"] == "metres" and "Florence" in mt.COMBINE
# Belfast (2026-12-08): DfI Rivers' Belfast City LIDAR 2006, DSM minus DTM at 0.5 m from 1 km Esri ASCII tiles in Irish
# Grid (cut to 32 m here, on Windsor House's slab, 80 m built: the fixtures' corners in half metres); a tile the zips
# lack, no height. The tiles are Deflate members of four zone zips, named by Irish Grid square, read by range.
def belfast_tile(kind, e0, n0):
    if (e0, n0) != (667392, 747648): return None
    with open(os.path.join(FIXTURES, f"belfast-{e0}-{n0}-{kind}.asc"), "rb") as f:
        west, north, *grid = mt.esri_ascii(f.read())
    return (2 * west, 2 * north, *grid)
patch(BELFAST_TILE=64, belfast_tile=belfast_tile)
assert mt.belfast_height(square_m(54.59517, -5.93192, 8)) == 79.8
assert mt.belfast_height(square_m(54.5960, -5.9300, 5)) is None
# A zone zip's members by layer and corner: J3373 is the 100 km square J (300 km east, 300 km north), then 33 and 73 km.
names = ["BelfastCityLidar_SouthEast_18032006/BelfastCityLidar_SouthEast_18032006/" + n for n in
         ("DSM_SouthEast/J3373_DEM.asc", "DTM_SouthEast/J3373_DTM.asc", "BelfastCityLIDAR_Notes/RiverBasin_LIDAR_Grid_Index.zip", "DSM_SouthEast/")]
tiles = mt.irish_grid_tiles("https://b/SE.zip", [zipfile.ZipInfo(n) for n in names])
assert sorted(tiles) == [("dsm", 666000, 746000), ("dtm", 666000, 746000)] and tiles[("dtm", 666000, 746000)][0] == "https://b/SE.zip"
# One member by range (its local header and data), inflated by funzip: the DTM fixture deflated in a zip of its own.
buffer = io.BytesIO()
with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
    with open(os.path.join(FIXTURES, "belfast-667392-747648-dtm.asc"), "rb") as f: z.writestr("DTM_SouthEast/J3373_DTM.asc", f.read())
info, = zipfile.ZipFile(buffer).infolist()
west, north, width, height, values = mt.esri_ascii(mt.funzipped(mt.member_bytes("https://b/SE.zip", info,
                                                                               read=lambda url, a, b: buffer.getvalue()[a:b + 1])))
assert (west, north, width, height) == (333696.0, 373856.0, 64, 64)
# Irish Grid (EPSG:29903) through EPSG's TM75 → WGS84 (2), against PROJ's default there (pyproj 3.7, 2026-12-08): within 1 cm.
for (lat, lon), (east, north) in (((54.5951, -5.9318), (333725.6861, 373839.4195)), ((53.35, -6.26), (315919.9953, 234694.1023))):
    got = mt.irish_grid(lat, lon)
    assert abs(got[0] - east) < 0.01 and abs(got[1] - north) < 0.01, got
assert at(54.5973, -5.9301) == "Belfast" and at(54.6385, -5.8375) == "OSM"   # Holywood, inside the box
row = next(b for b in mt.CITY_BUILDINGS if b["city"] == "Belfast")
assert row["fetch"] is mt.belfast and row["combine"] == "metres" and "Belfast" in mt.COMBINE
# Frankfurt (2026-12-07): HVBG's LoD2, one zip a Stadtteil listed by the download centre's JSON API (pages of 20, each
# URI under the listing's day); the fixture is Bezirk 1's file cut to the Commerzbank Tower (its two parts, 224.5 and
# 261.8 m), its envelope the whole Bezirk's. A box off the envelope opens no file.
pages = {1: {"downloads": [{"downloadLink": {"uri": "/downloadcenter/20261208/LoD2/Frankfurt Bezirk 1-LoD2.zip"}}],
             "paging": {"total": 21, "pageSize": 20}},
         2: {"downloads": [{"downloadLink": {"uri": "/downloadcenter/20261208/LoD2/Main-LoD2.zip"}}], "paging": {"total": 21, "pageSize": 20}}}
asked.clear()
def hessen_get(url, parse=None, **k):
    asked.append(url)
    return {"searchresult": pages[int(url.rsplit("=", 1)[1])]}
patch(get=hessen_get)
assert mt.hessen_listing("3D-Daten/LoD2/Kreisfreie Stadt Frankfurt") == [
    "https://gds.hessen.de/downloadcenter/20261208/LoD2/Frankfurt%20Bezirk%201-LoD2.zip", "https://gds.hessen.de/downloadcenter/20261208/LoD2/Main-LoD2.zip"]
assert asked[0].endswith("path=3D-Daten%2FLoD2%2FKreisfreie+Stadt+Frankfurt&page=1") and len(asked) == 2
patch(hessen_listing=lambda folder: ["https://h/Frankfurt%20Bezirk%201-LoD2.zip"],
      download=lambda url, folder, max_days=6, headers=None: os.path.join(FIXTURES, "frankfurt-bezirk-1-lod2.zip"))
fetch = mt.hessen_lod2("Frankfurt")
assert sorted(b["height"] for b in fetch((50.1105, 8.6735, 50.1115, 8.6745))) == [224.5, 261.8]
assert fetch((50.1700, 8.6700, 50.1710, 8.6710)) == [] and len(mt._hessen) == 1
# A Landkreis's folder holds a file a Gemeinde: the named one alone is downloaded, and one no longer listed is an error.
taken = []
patch(hessen_listing=lambda folder: ["https://h/Haiger-LoD2.zip", "https://h/Siegbach-LoD2.zip"],
      download=lambda url, folder, max_days=6, headers=None: taken.append(url) or os.path.join(FIXTURES, "frankfurt-bezirk-1-lod2.zip"))
assert len(mt.hessen_lod2("Lahn-Dill-Kreis", "Siegbach-LoD2.zip")((50.1105, 8.6735, 50.1115, 8.6745))) == 2 and taken == ["https://h/Siegbach-LoD2.zip"]
try: mt.hessen_lod2("Lahn-Dill-Kreis", "Gone-LoD2.zip")((50.1105, 8.6735, 50.1115, 8.6745)); raise AssertionError("a missing file passed")
except mt.SourceError as e: assert "Gone-LoD2.zip" in str(e)
assert mt.citygml_extent(b'<gml:lowerCorner srsDimension="3">1 2 3</gml:lowerCorner><gml:upperCorner>4 5 6</gml:upperCorner>') == (1, 2, 4, 5)
assert at(50.1103, 8.6743) == "Frankfurt" and at(50.1000, 8.7700) != "Frankfurt"   # Offenbach, inside the box
assert next(b for b in mt.CITY_BUILDINGS if b["city"] == "Frankfurt")["combine"] is None
print("ok")
# The heights survey of 2026-12-06: 17 US cities on USA Structures (Houston's rule, combined, no guess), Aurora's row
# before Denver's (whose box, held to no boundary, reaches Aurora's district), and four cities' own layers.
for city, lat, lon in (("Aurora", 39.7080, -104.8250), ("Dallas", 32.7810, -96.7980), ("Miami", 25.7743, -80.1937),
                       ("Ottawa", 45.4215, -75.6972), ("Bilbao", 43.2630, -2.9350), ("Rio de Janeiro", -22.9068, -43.1729),
                       ("Petah Tikva", 32.0870, 34.8870)):
    assert mt.building_source(cells_in(lat, lon, lat, lon)[0]) == city, (city, mt.building_source(cells_in(lat, lon, lat, lon)[0]))
assert mt.building_source(cells_in(39.7392, -104.9903, 39.7392, -104.9903)[0]) == "Denver"
for city in ("San Antonio", "Atlanta", "New Orleans", "Aurora", "Colorado Springs"):
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["fetch"] is mt.usa_structures and row["combine"] == "metres" and city in mt.COMBINE
# Point clouds (2026-12-07; numpy, laspy and lazrs from requirements.txt). Each fixture is real points cut from the
# source around a tower: each 1 m pixel's highest first return, and a share of the returns that may be ground.
from builder import buildings_points as bp
def fixture_laz(name):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", name)
# USGS 3DEP: Minneapolis's 2022 survey to depth 10 around the IDS Center (Web Mercator, as its EPT nodes; every third
# ground return): the tower,
# 241 m to its roof, whose top the survey classes high noise (kept), reads 240.8 m at the 90th percentile of a 30 m square.
asked.clear()
patch(ept_info=lambda project: {"bounds": [-10489935, 5586056, -62690, -10363617, 5712374, 63628], "span": 128},
      hierarchy_page=lambda project, key: {"0-0-0-0": 13138},
      ept_node=lambda project, key: asked.append(key) or bp.las_points(bp.laspy.read(fixture_laz("minneapolis-ids.laz"))))
height = lambda outline: bp.raster_height(outline, bp.scaled_mercator(44.97), bp.EPT_CHUNK,
                                          lambda e0, n0: bp.ept_chunk("MN_CentralMissRiver_4_B22", 44.97, e0, n0))
assert height(square_m(44.97597, -93.27230, 15)) == 240.81
assert height(square_m(44.97597, -93.27230, 10)) and asked == ["0-0-0-0"]   # the chunk held
# The hierarchy walk: a node meeting the box is kept down to the depth asked, a page asked only above it.
pages = {"0-0-0-0": {"0-0-0-0": 5, "1-0-0-0": 3, "1-1-1-0": 4, "2-0-0-0": -1}, "2-0-0-0": {"2-0-0-0": 2, "3-0-0-0": 1}}
walk = lambda box, depth, asked=[]: sorted(bp.ept_nodes([0, 0, 0, 8, 8, 8], box, lambda key: asked.append(key) or dict(pages[key]), depth))
assert walk((0, 0, 1, 1), 3) == ["0-0-0-0", "1-0-0-0", "2-0-0-0", "3-0-0-0"]
assert walk((5, 5, 6, 6), 3) == ["0-0-0-0", "1-1-1-0"]
assert walk((0, 0, 1, 1), 2, asked := []) == ["0-0-0-0", "1-0-0-0", "2-0-0-0"] and "2-0-0-0" not in asked
assert bp.deepest({"bounds": [0, 0, 0, 128_000, 128_000, 0], "span": 128}, 1.0) == 11   # 1,000 m / 2^11 = 0.49 m
# The ground under a building is the ground around it; a roof wider than the reach reads as ground.
nan = float("nan")
assert bp.filled(bp.np.array([[1.0, nan, 3.0]])).tolist() == [[1.0, 2.0, 3.0]]
assert bp.low_near(bp.np.array([[5.0, 9.0, 9.0, 9.0, 2.0]]), 1, 0).tolist() == [[5.0, 5.0, 9.0, 2.0, 2.0]]
assert bp.low_near(bp.np.array([[nan, 4.0, -40.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0]]), 4, 50)[0, 2] == 4.0   # a reflection
grid = bp.np.full(3, -bp.np.inf, bp.np.float32)
bp.keep_max(grid, bp.np.array([0, 0, 2]), bp.np.array([4.0, 7.0, 1.0], bp.np.float32))
assert grid.tolist() == [7.0, -bp.np.inf, 1.0]
# Dublin: NYU's 2015 survey (Irish Grid; its classes are not ASPRS's, so the ground is the low end of the surface
# within 60 m; every 200th return in the fixture, so none dropped here):
# Liberty Hall, 59.4 m with its rooftop structures, reads 60.3 m at the 90th percentile of a 16 m square; no tile, none.
patch(NYU_EVERY=1, nyu_url=lambda e0, n0: (e0, n0) == (316000, 234500) and "https://x/T_316000_234500.zip",
      nyu_laz=lambda url, folder: fixture_laz("dublin-liberty-hall.laz"))
assert bp.dublin_height(square_m(53.34846, -6.25533, 8)) == 60.3
assert bp.dublin_height(square_m(53.3200, -6.2500, 8)) is None
east, north = bp.irish_grid(53.34845, -6.25534)   # PROJ, EPSG:29902: 316234.505, 234529.190
assert abs(east - 316234.505) < 0.01 and abs(north - 234529.190) < 0.01
assert bp.nyu_tiles({"entries": [{"key": "nyu_2451_38607_manifest_T_316000_234500.zip", "links": {"content": "https://x/c"}},
                                 {"key": "nyu_2451_38684_DublinLiDAR_Documentation.zip", "links": {"content": "https://x/d"}}]}) \
       == {(316000, 234500): "https://x/c"}
for city, lat, lon, source in (("Albuquerque", 35.0858, -106.6505, ("usgs_3dep", "NM_MRCOG_B1_2018", 35.09)),
                               ("Minneapolis", 44.9759, -93.2723, ("usgs_3dep", "MN_CentralMissRiver_4_B22", 44.97)),
                               ("Saint Paul", 44.9475, -93.0890, ("usgs_3dep", "MN_CentralMissRiver_5_B22", 44.95)),
                               ("Mesa", 33.4152, -111.8315, ("usgs_3dep", "AZ_MaricopaPinal_1_2020", 33.4)),
                               ("Lexington", 38.0475, -84.4975, ("usgs_3dep", "KY_Eastern_B1_2019", 38.04)),
                               ("Sacramento", 38.5790, -121.4925, ("usgs_3dep", "USGS_LPC_CA_NoCAL_Wildfires_B5a_2018", 38.58)),
                               ("Fresno", 36.7375, -119.7880, ("usgs_3dep", "CA_SanJoaquin_3_2021", 36.74)),
                               ("Milwaukee", 43.0390, -87.9020, ("usgs_3dep", "USGS_LPC_WI_SEWRPC_2017_LAS_2019", 43.05)),
                               ("San Juan", 18.4570, -66.0710, ("usgs_3dep", "USGS_LPC_PR_PRVI_E_2018", 18.46)),
                               ("Dublin", 53.3486, -6.2547, ("dublin",))):
    assert at(lat, lon) == city, (city, at(lat, lon))
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["fetch"].source == source and row["combine"] == "metres" and city in mt.COMBINE
assert at(44.9800, -93.2000) == "OSM" and at(53.3400, -6.2950) == "OSM"   # Saint Paul's Midway, in Minneapolis's box; Kilmainham, west of the survey
# Overture's estimated heights (2026-12-07, owner: "do all"), for the cities with no official heights: only a height a
# credited source other than OSM gave (Microsoft's ML estimates, USGS lidar), else such a source's floors × 3 m; OSM's
# own tags are the extract's. fixtures/overture-mesa.json: Overture 2026-11-18.0's buildings in a 600 m box of downtown Mesa, as
# overture_buildings() returns them; OSM's side here is Overture's copy of OSM's footprints, with OSM's tags.
from builder.overture import estimated_height
osm, ml, lidar_, esri = "OpenStreetMap", "Microsoft ML Buildings", "USGS Lidar", "Esri Community Maps"
assert estimated_height(12.0, None, [("", osm)]) is None                                          # OSM's height: the extract's
assert estimated_height(9.5, None, [("", osm), ("/properties/height", ml)]) == 9.5
assert estimated_height(None, 4, [("", osm)]) is None                                             # OSM's levels: the extract's
assert estimated_height(None, 4, [("", ml)]) == 12.0 and estimated_height(None, 4, [("", ml)]).count == 4
assert estimated_height(8.0, None, [("", esri)]) is None                                          # not credited yet: nothing
assert estimated_height(30.0, None, [("", osm), ("/properties/height", lidar_)]) == 30.0
assert estimated_height(0.0, None, [("", ml)]) is None and estimated_height(None, None, [("", ml)]) is None
mesa = fixture("overture-mesa")
rows = [(g, h, f, [tuple(s) for s in src]) for g, h, f, src in mesa["rows"]]
def osm_side(g, h, f, src):
    """The OSM footprint behind an Overture building, tagged as the extract reads it."""
    ring = [mt.vertex(y, x) for x, y in json.loads(g)["coordinates"][0]]
    tags = dict({"height": str(h)} if h is not None and dict(src).get("/properties/height") is None else {},
                **({"building:levels": str(f)} if f else {}))
    return dict(mt.building(ring, mt.osm_height(tags)), **({"tagged": mt.osm_tagged(tags)} if mt.osm_tagged(tags) else {}))
mesa_osm = [osm_side(*r) for r in rows if dict(r[3])[""] == osm]
patch(overture_buildings=lambda rect: rows, osm_buildings=lambda rect, tagged=False: mesa_osm)
got = mt.FETCH_BUILDINGS["Canberra"](mesa["rect"])   # Mesa's own row is 3DEP's point clouds since #250; any estimated row reads the same
assert len(got) == len(mesa_osm) == 78                     # OSM's footprints; Microsoft's own eight are not added
assert sum(1 for b in got if b.get("city")) == 70          # 42 Microsoft and 28 lidar heights: every one OSM's tags lack
assert sum(1 for b in got if b.get("guessed")) == 1        # the one with no height anywhere keeps the guess
tower = by_place(got, 33.41565, -111.83085)                # 8 levels in OSM, 12.0 m estimated: the mapper's levels stay
assert tower["height"] == 24.0 and "city" not in tower, tower
lidar_block = by_place(got, 33.41490, -111.83325)          # 1 level in OSM, lidar's metres beside it: the levels stay too
assert lidar_block["height"] == 3.0 and "city" not in lidar_block, lidar_block
assert all(not b.get("guessed") for b in got if b.get("city"))
at = lambda lat, lon: mt.building_source(cells_in(lat, lon, lat, lon)[0])
for city, lat, lon in (("Canberra", -35.2810, 149.1300),):   # Mesa and Albuquerque: 3DEP since #250; Logan City and Brisbane Queensland's outlines
    assert at(lat, lon) == city, (city, at(lat, lon))
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["fetch"] is mt.overture_heights and row["credit"] == "Overture" and city in mt.COMBINE
    assert mt.combined_name(city) == "Overture+OSM"
assert mt.combined_name("London") == "London+OSM"           # every other row names its city, as before
assert at(33.4300, -111.8320) == "OSM" and at(-27.6150, 152.7600) == "OSM"   # north of Mesa; Ipswich, in Brisbane's box past its boundary
for city in ("Logan City", "Brisbane"):   # measured since 2026-12-08: Queensland's own outlines, no longer combined
    assert at(-27.6300, 153.1200) == "Logan City" and city not in mt.COMBINE and next(b for b in mt.CITY_BUILDINGS if b["city"] == city)["fetch"] is mt.queensland
# Google's Open Buildings 2.5D Temporal (2026-12-07), estimated heights where Overture has none: the newest year's
# building_height band where building_presence is 0.4 or more, read by HTTP range from the 12.5 km COGs (WGS84 / UTM,
# half metres, three bands stored apart, DEFLATE with the floating-point predictor, -99 where none) on OSM's footprints.
# fixtures/gob-torre-latino.bin.gz: the ranges a 64 half-metre chunk asked of the four 2023 files over Mexico City's
# Torre Latinoamericana (each file's head, its tile index left only with the tiles asked; each band's one tile
# re-encoded with only the chunk's window kept): 182 m to its tip, the source caps heights at 100 m, it reads 95.5 m
# at the 90th percentile of a 12 m square.
from builder.open_buildings import manifest_files, newest_manifests, presence_masked
gob = fixture_bytes("gob-torre-latino.bin.gz")
gob_index = json.loads(gob[4:4 + int.from_bytes(gob[:4], "little")])
gob_files = [tuple(f) for f in gob_index["files"]]
gob_ranges = {(gob_files[k][0], s, e): gob[4 + int.from_bytes(gob[:4], "little") + at:][:n] for k, s, e, at, n in gob_index["ranges"]}
def gob_range(url, start, end):
    asked.append((url, start, end))
    return gob_ranges[(url, start, end)]
patch(GOB_CHUNK=64, gob_range=gob_range, gob_files=lambda epsg: gob_files if epsg == 32614 else [])
asked.clear()
assert mt.gob_height(square_m(19.43393, -99.14063, 6)) == 95.5
assert len(asked) == 12 and mt.gob_height(square_m(19.43393, -99.14063, 5)) and len(asked) == 12   # 4 heads, 2 bands × 4 tiles, held
assert mt.gob_height(square_m(-6.2078, 106.8163, 6)) is None   # no file in the zone: nothing, and no request
assert len(asked) == 12
# A pixel's height counts where its presence is 0.4 or more; -99 presence is no data, left for another file.
assert presence_masked([12.0, 12.0, 30.0, -99.0], [0.9, 0.3, -99.0, 0.8]) == [12.0, None, -99.0, None]
# The zone's EPSG code, and its grid within a millimetre of PROJ's (pyproj 3.7, 2026-12-07), south of the equator too.
assert mt.utm_zone(19.4339, -99.1406) == 32614 and mt.utm_zone(-6.2078, 106.8163) == 32748 and mt.utm_zone(-12.106, -77.0306) == 32718
for (lat, lon, epsg), (east, north) in (((19.4339, -99.1406, 32614), (485240.6322, 2148844.6866)),
                                        ((-6.2078, 106.8163, 32748), (700964.561, 9313480.1489))):
    x, y = mt.gob_grid_point(epsg)(lat, lon)
    assert abs(x / 2 - east) < 1e-3 and abs(y / 2 - north) < 1e-3, (x, y)
# The newest year's manifest of each S2 cell in the zone; a file's corner in half metres from its manifest.
names = ["v1/manifests/", "v1/manifests/85_EPSG_32614_2022_06_30.json", "v1/manifests/85_EPSG_32614_2023_06_30.json",
         "v1/manifests/87_EPSG_32614_2016_06_30.json", "v1/manifests/85_EPSG_32613_2023_06_30.json"]
assert newest_manifests(names, 32614) == ["v1/manifests/85_EPSG_32614_2023_06_30.json", "v1/manifests/87_EPSG_32614_2016_06_30.json"]
manifest = {"name": "m", "uriPrefix": "gs://open-buildings-temporal-data/v1/geotiffs/85", "tilesets": [{"sources": [
    {"uris": ["d24_2023_06_30/tile_a.tif"], "affineTransform": {"scaleX": 0.5, "translateX": 477432.0, "scaleY": -0.5, "translateY": 2156968.0},
     "dimensions": {"width": 25000, "height": 25000}}]}]}
assert manifest_files(manifest) == [("https://storage.googleapis.com/open-buildings-temporal-data/v1/geotiffs/85d24_2023_06_30/tile_a.tif",
                                     954864, 4313936, 25000, 25000)]
# The rows: every city Google's raster covers and Overture gives nothing to, each on its own row, credited apart.
gob_cities = [b["city"] for b in mt.CITY_BUILDINGS if b["credit"] == "GoogleOpenBuildings"]
assert len(gob_cities) == 80, gob_cities   # twenty-one round Rio de Janeiro and Mexico City since 2026-12-31; Singapore with HDB's floors since 2026-12-21 (test_singapore_hdb.py); Giza since 2026-12-21; Guadalajara and San Pedro Tlaquepaque since 2026-12-10; four on Overture's footprints too since 2026-12-15; twelve Latin American cities since 2026-12-18; sixteen South American since 2026-12-21
for city, lat, lon in (("Mexico City", 19.4199, -99.1600), ("Manila", 14.5995, 120.9842), ("Lima", -12.1060, -77.0306),
                       ("Kinshasa", -4.3449, 15.3043), ("Mumbai", 19.0559, 72.8331), ("Santo Domingo", 18.4752, -69.8834)):
    assert at(lat, lon) == city, (city, at(lat, lon))
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["fetch"] is mt.open_buildings and row["combine"] == "floors" and city in mt.COMBINE
    assert mt.combined_name(city) == "GoogleOpenBuildings+OSM"
assert at(28.4285, 76.8641) == "OSM"   # Haryana: in Delhi's box, past its boundary
assert at(3.1478, 101.6953) == "OSM"   # Kuala Lumpur: left out (owner, 2026-12-08: Google reads their towers 19-30 m low)
assert (at(-6.2078, 106.8163), at(13.7563, 100.5018)) == ("Jakarta", "OSM")   # left out of Google's too: the DKI's floors; Bangkok on OSM
assert at(19.5500, -99.0000) == "OSM"   # Lake Texcoco's bed: in Mexico City's box and Ecatepec's, past both outlines
assert at(19.6018, -99.0507) == "Ecatepec de Morelos"   # its own row since 2026-12-31
assert at(19.5000, -99.1600) == at(19.3000, -99.1000) == "Mexico City"   # Gustavo A. Madero, Xochimilco: off the old two boxes
# On OSM's footprints, "floors": the tower's footprint with no tag takes the raster's 95.5 m; tagged with 44 levels, the
# mapper's 132 m stays; a footprint off every file keeps the guess.
latino = square_m(19.43393, -99.14063, 6)
patch(osm_buildings=lambda rect, tagged=False: [mt.building(latino), dict(mt.building(latino, mt.osm_height({"building:levels": "44"})), tagged="levels"),
                                                mt.building(square_m(-6.2078, 106.8163, 6))])
got = mt.FETCH_BUILDINGS["Mexico City"]((19.4, -99.2, 19.5, -99.1))
assert [(b["height"], bool(b.get("city")), bool(b.get("guessed"))) for b in got] == [(95.5, True, False), (132.0, False, False), (15.0, False, True)], got
# Overture's footprints where OSM has too few (2026-12-15): five Mexican cities whose own cells hold under 20 of OSM's
# footprints take Overture's outlines from a source other than OSM (Google's and Microsoft's machine-learned ones), each
# kept only where it overlaps none of OSM's (one holds the other's centre, either way round), with the raster's heights
# on both, as google_row's. An outline with an Overture height (OVERTURE_HEIGHTS) keeps it; with none, the guess.
from builder.shapes import with_added
far = square_m(19.4100, -99.0000, 6)
inside = square_m(19.43393 + 2 / 111_320, -99.14063, 4)       # its centre in the OSM tower's outline: the same building
around = square_m(19.43393, -99.14063, 20)                    # it holds the tower's centre: the same building drawn larger
got = with_added([mt.building(latino)], [mt.building(far), mt.building(inside), mt.building(around)])
assert [bool(b.get("added")) for b in got] == [False, True] and got[1]["outline"] == far, got
ml, gob_ds = [("", "Microsoft ML Buildings")], [("", "Google Open Buildings")]
geo = lambda ring: json.dumps({"type": "Polygon", "coordinates": [[[p["longitude"], p["latitude"]] for p in ring + ring[:1]]]})
patch(overture_buildings=lambda rect, footprints=False: [(geo(latino), None, None, gob_ds), (geo(far), 7.5, None, ml),
                                                         (geo(square_m(19.4300, -99.1400, 4)), None, None, ml)] if footprints else [],
      osm_buildings=lambda rect, tagged=False: [mt.building(square_m(19.4300, -99.1400, 6))])
mexican = ("Ciudad Nezahualcoyotl", "Tonalá", "Santiago de Querétaro", "Naucalpan de Juárez", "San Pedro Tlaquepaque")
got = mt.FETCH_BUILDINGS["Ciudad Nezahualcoyotl"]((19.40, -99.20, 19.50, -99.00))
assert [(b["height"], bool(b.get("added")), bool(b.get("city")), bool(b.get("guessed"))) for b in got] == [
    (15.0, False, False, True),    # OSM's, off every raster file: the guess
    (95.5, True, True, False),     # Google's outline over the tower: the raster's height
    (7.5, True, False, False)], got   # Microsoft's with its own estimate: kept; Microsoft's inside OSM's: left out
assert mt.combined_name("Tonalá", added=True) == "OvertureFootprints+GoogleOpenBuildings+OSM"
assert mt.combined_name("Tonalá", heights=False, added=True) == "OvertureFootprints+OSM"
assert mt.combined_name("Tonalá", heights=False) == "OSM" and mt.combined_name("Tonalá") == "GoogleOpenBuildings+OSM"
for city, lat, lon in zip(mexican, (19.4007, 20.6419, 20.5930, 19.5096, 20.6390), (-98.9970, -103.2776, -100.3896, -99.2342, -103.3130)):
    assert at(lat, lon) == city, (city, at(lat, lon))
    row = next(b for b in mt.CITY_BUILDINGS if b["city"] == city)
    assert row["footprints"] is mt.osm_and_overture and row["credit"] == "GoogleOpenBuildings" and city in mt.COMBINE
# The Latin American cities where OSM draws few footprints (2026-12-18), on the same rows.
latam = ("Valparaíso", "Viña del Mar", "Montevideo", "Rosario", "Medellín", "Cali", "Curitiba", "Belo Horizonte",
         "Recife", "Campinas", "Callao", "Guayaquil", "La Plata",   # and South American cities since 2026-12-21
         "São Gonçalo", "Duque de Caxias", "São João de Meriti", "Nilópolis", "Nova Iguaçu", "Mesquita", "Belford Roxo",
         "Tlalnepantla de Baz", "Ecatepec de Morelos", "Huixquilucan", "Atizapán de Zaragoza", "Cuautitlán Izcalli",
         "Cuautitlán", "Coacalco de Berriozábal", "Tultitlán", "Chimalhuacán", "Los Reyes La Paz", "Chicoloapan",
         "Ixtapaluca", "Valle de Chalco Solidaridad", "Chalco")   # round Rio de Janeiro and Mexico City, 2026-12-31
assert all(next(b for b in mt.CITY_BUILDINGS if b["city"] == city)["footprints"] is mt.osm_and_overture for city in latam)
# Greater Sydney's rows (2026-12-31, test_neighbours_sydney.py) add them to Overture's estimates.
assert all(b["footprints"] is None or b["credit"] == "Overture" for b in mt.CITY_BUILDINGS if b["city"] not in mexican + latam)
print("ok")

# A Socrata reply with no features list raises: Oakland's floors read 0 on every CI block (2026-12-16).
import importlib, builder.apis
apis = importlib.reload(builder.apis)   # the tests above patched its socrata
apis.get_json = lambda *a, **k: {"code": "throttled", "message": "Too many requests"}
try: apis.socrata("data.oaklandca.gov", "iqfp-6kz5", "1=1", "nostory"); raise AssertionError("no raise")
except apis.SourceError as e: assert "throttled" in str(e) and "HTTP " in str(e), e   # its block alone, not the job
apis.get_json = lambda *a, **k: {"type": "FeatureCollection", "features": []}
assert apis.socrata("data.oaklandca.gov", "iqfp-6kz5", "1=1", "nostory") == []
print("ok (a Socrata error is not an empty area)")
