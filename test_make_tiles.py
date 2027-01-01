"""python3 test_make_tiles.py — stdlib asserts, no network."""
from make_tiles import smallest_region, cells_in, clip, rooftop, seating, open_past_midnight, drinks_late
from make_tiles import smallest_region, cells_in, clip, riga_venue_name, toronto_name, permit_items

def square(s, w, n, e): return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}
def region(id, parent, geometry): return {"properties": {"id": id, "parent": parent, "urls": {"pbf": id}}, "geometry": geometry}

# Two regions at the same depth hold the point: the smaller box wins, whatever the list order.
index = [region("world", None, square(-90, -180, 90, 180)),
         region("big", "world", square(0, 0, 10, 10)),
         region("small", "world", square(0, 0, 2, 2))]
assert smallest_region(index, 1, 1)["properties"]["id"] == "small"
assert smallest_region(index[::-1], 1, 1)["properties"]["id"] == "small"
# Depth still comes first: a deeper region beats a smaller shallower one.
index.append(region("deep", "big", square(0.5, 0.5, 5, 5)))
assert smallest_region(index, 1, 1)["properties"]["id"] == "deep"

# The boundary clip keeps the cells whose centre is inside, and a hole's cells are out.
box = (0, 0, 0.02, 0.02)
holed = {"type": "Polygon", "coordinates": [square(0, 0, 0.01, 0.02)["coordinates"][0],
                                             square(0, 0, 0.004, 0.004)["coordinates"][0]]}
all_cells = cells_in(*box)
kept = clip(all_cells, holed)
assert 0 < len(kept) < len(all_cells)
assert all(c.lat < 0.01 for c in kept) and not any(c.lat < 0.004 and c.lon < 0.004 for c in kept)
# clip scans a boundary once a row of cells, not once a cell: the same cells as contains() on each, on a real boundary.
import json as _json
from make_tiles import contains
_paris = _json.load(open("boundaries/paris.geojson"))
_paris = _paris.get("geometry", _paris)
_cells = cells_in(48.81, 2.22, 48.91, 2.47)
assert clip(_cells, _paris) == [c for c in _cells if contains(_paris, c.lat, c.lon)]
assert clip(_cells, None) == []

# Rooftop tags: the three that mean a roof, and the two that do not.
assert rooftop({"location": "roof"}) and rooftop({"roof_terrace": "yes"}) and rooftop({"terrace": "roof"})
assert rooftop({"terrace": "garden;roof"})
assert not rooftop({"rooftop": "yes"}) and not rooftop({"terrace": "roofed"}) and not rooftop({"roof_terrace": "no"})
assert not rooftop({})
assert seating(None, True) == "roof" and seating("yes", True) == "roof" and seating("no", True) == "roof"
assert seating("roof;terrace", True) == "roof;terrace" and seating("terrace", True) == "roof"
assert seating("yes") is True and seating("no") is False and seating(None) is False and seating("patio") == "patio"
# Riga's holder loses its legal form, either side; CaféTO's placeholders name nothing.
assert riga_venue_name("Muca Bistro Bar SIA") == "Muca Bistro Bar" and riga_venue_name("SIA Piga Avotu") == "Piga Avotu"
assert riga_venue_name("Kalve Coffee AS") == "Kalve Coffee" and riga_venue_name("Vira V SIA ") == "Vira V"
assert toronto_name("None") is None and toronto_name("PUBLIC PARKLET") is None and toronto_name("BARBURRITO") == "BARBURRITO"
# A one-point MultiPoint (CaféTO) lands on its point.
toronto = {"name": "OPERATOR_NAME", "kinds": [], "clean": "toronto"}
point = {"geometry": {"type": "MultiPoint", "coordinates": [[-79.41, 43.69]]}, "properties": {"OPERATOR_NAME": "None"}}
assert permit_items([point], toronto) == [{"kind": "TERRASSE", "coordinate": {"latitude": 43.69, "longitude": -79.41}}]

# San Sebastián's terraces (Donostia's MapServer, FID from 0): the paging must not skip FID 0.
import make_tiles, urllib.parse
from builder import patch
from make_tiles import gipuzkoa_buildings, permits, PERMIT_CITIES
# San Sebastián: the snapshot in permits/ (the city's host refuses GitHub's runners), one file read once per run.
asked = []
def fake_get(url, data=None, parse=None, **k):
    asked.append(url)
    return {"features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [-1.958171550804368, 43.312719267068616]},
                          "properties": {"name": "ADI TABERNA"}}]}
real_get = make_tiles.get; patch(get=fake_get)
donostia = next(c for c in PERMIT_CITIES if c["city"] == "San Sebastián")
assert permits(donostia, (43.31, -1.96, 43.32, -1.95)) == [
    {"kind": "TERRASSE", "coordinate": {"latitude": 43.312719267068616, "longitude": -1.958171550804368}, "name": "ADI TABERNA"}]
assert asked == ["https://raw.githubusercontent.com/Techneb/compromise-tiles/master/permits/san-sebastian.geojson"], asked
assert "donostia.eus" not in str(donostia), "www.donostia.eus resolves to 0.0.0.0 on GitHub's runners"
from builder.area_sources import AREA_SOURCES
# Its auzoak too: the copy in areas/ (the closure's URL read, as shapely is not needed here).
auzoak = next(a for a in AREA_SOURCES if a["city"] == "San Sebastián")["fetch"]
assert "https://raw.githubusercontent.com/Techneb/compromise-tiles/master/areas/san-sebastian.geojson" in \
    [c.cell_contents for c in auzoak.__closure__], auzoak.__closure__
patch(get=real_get)
# Gipuzkoa's INSPIRE GML (the feed's shape, trimmed): heightAboveGround, else floors × 3 m when it reads 0, else 15 m.
def member(height, floors, ring):
    return f"""<wfs:member><bu-ext2d:Building xmlns:bu-ext2d="http://inspire.ec.europa.eu/schemas/bu-ext2d/4.0">
<bu-base:heightAboveGround xmlns:bu-base="http://inspire.ec.europa.eu/schemas/bu-base/4.0"><bu-base:HeightAboveGround>
<bu-base:value uom="m">{height}</bu-base:value></bu-base:HeightAboveGround></bu-base:heightAboveGround>
<bu-base:numberOfFloorsAboveGround xmlns:bu-base="http://inspire.ec.europa.eu/schemas/bu-base/4.0">{floors}</bu-base:numberOfFloorsAboveGround>
<bu-core2d:geometry2D xmlns:bu-core2d="http://inspire.ec.europa.eu/schemas/bu-core2d/4.0"><gml:Polygon><gml:exterior><gml:LinearRing>
<gml:posList>{ring}</gml:posList></gml:LinearRing></gml:exterior><gml:interior><gml:LinearRing><gml:posList>0 0 0 1 1 1 0 0</gml:posList>
</gml:LinearRing></gml:interior></gml:Polygon></bu-core2d:geometry2D></bu-ext2d:Building></wfs:member>"""
ring = "43.323921 -1.986071 43.323889 -1.986158 43.323834 -1.986123 43.323921 -1.986071"
gml = ('<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:gml="http://www.opengis.net/gml/3.2">'
       + member(20, 5, ring) + member(0, 4, ring) + member(0, "", ring) + "</wfs:FeatureCollection>").encode()
built = gipuzkoa_buildings(gml)
assert [b["height"] for b in built] == [20.0, 12.0, 15.0]
assert [b.get("guessed") for b in built] == [None, None, True]   # only the 15 m guess carries the flag
assert built[0]["outline"][0] == {"latitude": 43.323921, "longitude": -1.986071} and len(built[0]["outline"]) == 4
# Johannesburg's ELEVATION is already metres above ground (Carlton Centre 204.1); San Sebastián's cells are Gipuzkoa's, not Catastro's.
from make_tiles import building_source, CITY_BUILDINGS
joburg = next(b for b in CITY_BUILDINGS if b["city"] == "Johannesburg")["fetch"]
real_arcgis = make_tiles.arcgis
patch(arcgis=lambda *a, **k: [{"geometry": {"type": "Polygon", "coordinates": [[[28.047, -26.206], [28.048, -26.206],
    [28.048, -26.205], [28.047, -26.206]]]}, "properties": {"ELEVATION": 204.1}}])
assert [b["height"] for b in joburg((0, 0, 1, 1))] == [204.1]
patch(arcgis=real_arcgis)
at = lambda lat, lon: building_source(cells_in(lat, lon, lat + 0.0002, lon + 0.0002)[0])
assert at(43.3236, -1.9849) == "San Sebastián" and at(-26.2058, 28.0471) == "Johannesburg" and at(-26.1063, 28.0542) == "Johannesburg"
# Málaga's and Alicante's Catastro boxes the whole municipalities' since 2026-10-11: Campanillas and Verdegás,
# outside the old cores, are Catastro's.
assert at(36.7200, -4.5600) == "Málaga" and at(38.4300, -0.5900) == "Alicante"
# Cape Town's and São Paulo's boxes their whole cities' since 2026-10-15: Somerset West and Parelheiros.
assert at(-34.0800, 18.8500) == "Cape Town" and at(-23.8300, -46.7300) == "São Paulo"
# Rotterdam's and Genoa's since 2026-10-15: Hoek van Holland and Voltri, outside the old cores, are in their rows.
assert at(51.9800, 4.1300) == "Rotterdam" and at(44.4280, 8.7500) == "Genoa"
# Batch 6's: Benrath, Langwasser, Almaden, Green Valley Ranch and Leśnica.
assert at(51.1630, 6.8750) == "Düsseldorf" and at(49.3900, 11.1300) == "Nuremberg" and at(37.2200, -121.8600) == "San Jose"
assert at(39.7900, -104.7600) == "Denver" and at(51.1400, 16.8700) == "Wrocław"
# Batch 7's Catastro boxes: Casetas (Zaragoza), Puente Duero (Valladolid) and Porceyo (Gijón).
assert at(41.7200, -1.0300) == "Zaragoza" and at(41.5600, -4.7500) == "Valladolid" and at(43.5050, -5.7500) == "Gijón"

# 2026-10-02 rows. UTM forward and back agree (Düsseldorf's Dreischeibenhaus).
from make_tiles import wgs84_to_utm, utm_to_wgs84, mercator_to_wgs84, citygml_buildings, citygml_tiles, beoland, liguria
x, y = wgs84_to_utm(51.2282, 6.7826, 32)
assert 345178 < x < 345179 and 5677538 < y < 5677539
assert all(abs(a - b) < 1e-7 for a, b in zip(utm_to_wgs84(x, y, 32), (51.2282, 6.7826)))
# NRW's CityGML (a real Altstadt building, trimmed): each part's ground surface with its own measuredHeight
# (0 → 15 m); the parent, made only of parts, adds nothing; an interior ring is not a building.
part = lambda h, ring: f"""<bldg:consistsOfBuildingPart><bldg:BuildingPart><bldg:measuredHeight uom="urn:adv:uom:m">{h}</bldg:measuredHeight>
<bldg:boundedBy><bldg:GroundSurface><bldg:lod2MultiSurface><gml:MultiSurface><gml:surfaceMember><gml:Polygon><gml:exterior><gml:LinearRing>
<gml:posList srsDimension="3">{ring}</gml:posList></gml:LinearRing></gml:exterior><gml:interior><gml:LinearRing><gml:posList srsDimension="3">0 0 0 1 1 1 2 2 2</gml:posList>
</gml:LinearRing></gml:interior></gml:Polygon></gml:surfaceMember></gml:MultiSurface></bldg:lod2MultiSurface></bldg:GroundSurface></bldg:boundedBy>
</bldg:BuildingPart></bldg:consistsOfBuildingPart>"""
ring = ("344635.253 5677213.394 35.455 344635.015 5677213.366 35.455 344631.737 5677212.759 35.455 344631.273 5677216.688 35.455 "
        "344631.103 5677218.188 35.455 344634.681 5677218.845 35.455 344635.253 5677213.394 35.455")
gml = ('<core:CityModel xmlns:core="http://www.opengis.net/citygml/1.0" xmlns:bldg="http://www.opengis.net/citygml/building/1.0" '
       'xmlns:gml="http://www.opengis.net/gml"><core:cityObjectMember><bldg:Building>'
       + part(8.934, ring) + part(0, ring) + "</bldg:Building></core:cityObjectMember></core:CityModel>").encode()
built = citygml_buildings(gml)
assert [b["height"] for b in built] == [8.9, 15.0] and len(built[0]["outline"]) == 7
assert [b.get("guessed") for b in built] == [None, True]
assert abs(built[0]["outline"][0]["latitude"] - 51.2251) < 0.0001 and abs(built[0]["outline"][0]["longitude"] - 6.7750) < 0.001
# swisstopo's swissBUILDINGS3D (Basel, a real building's ground ring, trimmed): LV95 positions; the ground surfaces are the
# parent's own and the heights its parts' (no surfaces of their own): the parent takes the tallest part's, the parts add nothing.
from builder.projections import lv95_to_wgs84
lat, lon = lv95_to_wgs84(2611220.0, 1267520.0)   # Basel's Marktplatz
assert abs(lat - 47.5582) < 0.001 and abs(lon - 7.5878) < 0.001, (lat, lon)
swiss_ring = "2611220 1267520 255 2611230 1267520 255 2611230 1267530 255 2611220 1267530 255 2611220 1267520 255"
swiss_part = lambda h: f"<bldg:consistsOfBuildingPart><bldg:BuildingPart><bldg:measuredHeight uom=\"meters\">{h}</bldg:measuredHeight></bldg:BuildingPart></bldg:consistsOfBuildingPart>"
swiss = ('<core:CityModel xmlns:core="http://www.opengis.net/citygml/2.0" xmlns:bldg="http://www.opengis.net/citygml/building/2.0" '
         'xmlns:gml="http://www.opengis.net/gml"><core:cityObjectMember><bldg:Building><bldg:boundedBy><bldg:GroundSurface>'
         '<bldg:lod2MultiSurface><gml:MultiSurface srsName="EPSG:2056" srsDimension="3"><gml:surfaceMember><gml:Polygon><gml:exterior>'
         f'<gml:LinearRing><gml:posList>{swiss_ring}</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon></gml:surfaceMember>'
         '</gml:MultiSurface></bldg:lod2MultiSurface></bldg:GroundSurface></bldg:boundedBy>'
         + swiss_part(16.59) + swiss_part(20.08) + "</bldg:Building></core:cityObjectMember></core:CityModel>").encode()
built = citygml_buildings(swiss, to_wgs84=lv95_to_wgs84)
assert [b["height"] for b in built] == [20.1] and len(built[0]["outline"]) == 5 and not built[0].get("guessed"), built
assert abs(built[0]["outline"][0]["latitude"] - 47.5582) < 0.001
# The tiles a box touches, by their south-west corner in km (Bavaria: 2 km, even); a missing tile (404) is empty.
asked = []
def fake_get(url, data=None, parse=None, **k):
    asked.append(url)
    if "654_" in url: raise make_tiles.SourceError("download1.bayernwolke.de: HTTP 404")
    return gml
patch(get=fake_get)
fetch = citygml_tiles("https://t/{e}_{n}.gml", 2)
assert fetch((49.4315, 11.119, 49.4345, 11.124)) == [] and sorted(asked) == ["https://t/652_5476.gml", "https://t/654_5476.gml"]
assert len(citygml_tiles("https://u/{e}_{n}.gml", 1)((51.2250, 6.7747, 51.2253, 6.7752))) == 2   # the fixture, inside
# A zipped tile (Baden-Württemberg's 2 km zips at odd eastings, Saxony's): every GML member read; the odd grid's tile
# for easting 344 km starts at 343.
import io, zipfile as _zf
buf = io.BytesIO()
with _zf.ZipFile(buf, "w") as z: z.writestr("a_1_BW.gml", gml); z.writestr("b_1_BW.gml", gml); z.writestr("licence.pdf", b"")
asked.clear()
patch(get=lambda url, **k: (asked.append(url), buf.getvalue())[1])
assert len(citygml_tiles("https://z/{e}_{n}.zip", 2, odd_e=True)((51.2250, 6.7747, 51.2253, 6.7752))) == 4
assert asked == ["https://z/343_5676.zip"]
# GUGiK's LoD1 CityGML (a real Lublin building, trimmed): the solid's bottom face is the outline, measuredHeight the
# height; CS92 (EPSG:2180) positions easting first, a wall's face skipped.
from make_tiles import lod1_buildings, cs92_to_wgs84
lat, lon = cs92_to_wgs84(741954.51, 382292.88)
assert 51.255 < lat < 51.257 and 22.468 < lon < 22.470
face = lambda v: f"<gml:surfaceMember><gml:Polygon><gml:exterior><gml:LinearRing><gml:posList>{v}</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon></gml:surfaceMember>"
solid = lambda h, faces: (f'<core:CityModel xmlns:core="http://www.opengis.net/citygml/2.0" xmlns:bldg="http://www.opengis.net/citygml/building/2.0" '
    f'xmlns:gml="http://www.opengis.net/gml"><core:cityObjectMember><bldg:Building><bldg:measuredHeight uom="meter">{h}</bldg:measuredHeight>'
    f'<bldg:lod1Solid><gml:Solid><gml:exterior><gml:CompositeSurface>{"".join(map(face, faces))}</gml:CompositeSurface></gml:exterior></gml:Solid>'
    '</bldg:lod1Solid></bldg:Building></core:cityObjectMember></core:CityModel>').encode()
wall = "741954.51 382292.88 219.47 741954.71 382304.89 219.47 741954.71 382304.89 223.95 741954.51 382292.88 223.95 741954.51 382292.88 219.47"
bottom = "741954.51 382292.88 219.47 741941.03 382293 219.47 741941.21 382305.1 219.47 741954.71 382304.89 219.47 741954.51 382292.88 219.47"
built = lod1_buildings(solid(4.48, [wall, bottom]))
assert len(built) == 1 and built[0]["height"] == 4.5 and len(built[0]["outline"]) == 5
assert lod1_buildings(solid(0, [bottom]))[0].get("guessed") is True
# Espoo's Tekla WFS (a real Tapiola building, trimmed): GK25 positions easting first, KERROSLUKU floors × 3 m; the
# forward and inverse GK25 agree (Tapiola metro station).
from make_tiles import espoo_buildings, wgs84_to_tm, tm_to_wgs84, GK25
x, y = wgs84_to_tm(60.1757, 24.8050, *GK25)
assert 25489176 < x < 25489178 and 6673663 < y < 6673665
assert all(abs(a - b) < 1e-7 for a, b in zip(tm_to_wgs84(x, y, *GK25), (60.1757, 24.8050)))
pos = "".join(f"<gml:pos>{p}</gml:pos>" for p in ("25488991.066 6673522.387", "25488994.599 6673509.689", "25489020.492 6673536.563", "25488991.066 6673522.387"))
espoo_gml = ('<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs" xmlns:gml="http://www.opengis.net/gml" '
             'xmlns:GIS="http://www.tekla.com/schemas/GIS"><gml:featureMember><GIS:Rakennukset><GIS:KERROSLUKU>5</GIS:KERROSLUKU>'
             f'<GIS:Geometry><gml:Polygon><gml:exterior><gml:LinearRing>{pos}</gml:LinearRing></gml:exterior></gml:Polygon></GIS:Geometry>'
             '</GIS:Rakennukset></gml:featureMember></wfs:FeatureCollection>').encode()
built = espoo_buildings(espoo_gml)
assert len(built) == 1 and built[0]["height"] == 15.0 and len(built[0]["outline"]) == 4
assert abs(built[0]["outline"][0]["latitude"] - 60.1749) < 0.001
# Estonia's LoD1: a footprint of two triangles is its square (the shared edge dropped), a lone wall face at a higher z
# ignored; L-EST97 as pyproj gives it (Tallinn, 2026-10-21).
from make_tiles import estonia_lod1_buildings, lcc3301_to_wgs84, triangles_outline
assert all(abs(a - b) < 1e-6 for a, b in zip(lcc3301_to_wgs84(542500, 6589000), (59.4367009, 24.748952)))
assert len(triangles_outline([[(0, 0), (1, 0), (1, 1), (0, 0)], [(0, 0), (1, 1), (0, 1), (0, 0)]])) == 5
tri = lambda z, pts: f"<gml:surfaceMember><gml:Polygon><gml:exterior><gml:LinearRing><gml:posList>{' '.join(f'{n} {e} {z}' for n, e in pts)}</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon></gml:surfaceMember>"
sq = [(6589000, 542500), (6589000, 542510), (6589010, 542510)], [(6589000, 542500), (6589010, 542510), (6589010, 542500)]
ee = ('<core:CityModel xmlns:core="http://www.opengis.net/citygml/2.0" xmlns:bldg="http://www.opengis.net/citygml/building/2.0" '
      'xmlns:gml="http://www.opengis.net/gml"><core:cityObjectMember><bldg:Building><bldg:measuredHeight uom="m">11.51</bldg:measuredHeight>'
      '<bldg:lod1MultiSurface><gml:MultiSurface><gml:surfaceMember><gml:CompositeSurface>'
      + "".join(tri(24.87, list(t) + [t[0]]) for t in sq) + tri(36.38, [(6589000, 542500), (6589000, 542510), (6589010, 542510), (6589000, 542500)])
      + '</gml:CompositeSurface></gml:surfaceMember></gml:MultiSurface></bldg:lod1MultiSurface></bldg:Building></core:cityObjectMember></core:CityModel>').encode()
built = estonia_lod1_buildings(ee)
assert len(built) == 1 and built[0]["height"] == 11.5 and len(built[0]["outline"]) == 5
# Belgrade's multipatch: the footprint's clockwise ring (a counter-clockwise one is a hole), height = extent top − bottom.
def fake_get(url, data=None, parse=None, **k):
    cw = [[20.4588, 44.8167], [20.4594, 44.8167], [20.4594, 44.8163], [20.4588, 44.8167]]
    if "multipatchOption=extent" in url:
        return {"features": [{"attributes": {"objectid": 41}, "geometry": {"rings": [[[20.45886, 44.81628, 113.75],
                [20.45944, 44.81669, 140.277], [20.45886, 44.81628, 113.75]]]}}]}
    return {"features": [{"attributes": {"objectid": 41}, "geometry": {"rings": [cw, cw[::-1]]}},
                         {"attributes": {"objectid": 42}, "geometry": {"rings": [cw]}}]}
patch(get=fake_get)
assert [(b["height"], b.get("guessed")) for b in beoland((44.81, 20.45, 44.82, 20.46))] == [(26.5, None), (15.0, True)]
# Genoa: eave elevation minus the nearest foot spot height (0301) within 40 m; an eave spot (0302) is no foot.
real_wfs = make_tiles.wfs
patch(wfs=lambda url, params, rect, **k: ([{"geometry": {"type": "Point", "coordinates": [8.93235, 44.40763, 18.11]},
        "properties": {"pt_quo_q": 18.11, "pt_quo_sed": "0301"}},
    {"geometry": {"type": "Point", "coordinates": [8.93236, 44.40763, 69.11]}, "properties": {"pt_quo_q": 69.11, "pt_quo_sed": "0302"}}]
    if params["TYPENAMES"] == "M2052:L6911" else
    [{"geometry": {"type": "Polygon", "coordinates": [[[8.9322, 44.4076, 69.11], [8.9324, 44.4076, 69.11], [8.9324, 44.4077, 69.11],
        [8.9322, 44.4076, 69.11]]]}}, {"geometry": {"type": "Polygon", "coordinates": [[[8.95, 44.42, 50], [8.951, 44.42, 50],
        [8.951, 44.421, 50], [8.95, 44.42, 50]]]}}]))
assert [(b["height"], b.get("guessed")) for b in liguria((44.40, 8.93, 44.41, 8.94))] == [(51.0, None), (15.0, True)]
patch(wfs=real_wfs)
# Thessaloníki's permits come in Web Mercator (its degrees are rounded to ~100 m), filtered on a permit number.
lat, lon = mercator_to_wgs84(2553970.46, 4958174.064)
assert abs(lat - 40.631739) < 1e-6 and abs(lon - 22.942707) < 1e-6
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    return {"features": [{"geometry": {"type": "MultiPoint", "coordinates": [[2553970.46, 4958174.064]]}, "properties": {"eponymia": "BUTLER"}}]}
patch(get=fake_get)
thess = next(c for c in PERMIT_CITIES if c["city"] == "Thessaloníki")
t, = permits(thess, (40.63, 22.94, 40.637, 22.948))
assert t["name"] == "BUTLER" and abs(t["coordinate"]["latitude"] - 40.631739) < 1e-6
assert "srsName=EPSG:3857" in asked[0] and "adeiestrap IS NOT NULL AND BBOX(geom,22.94,40.63,22.948,40.637" in asked[0]
patch(get=real_get)
# The ArcGIS rows' height rules: Zagreb metres, San José floors × 3.5 m on the ground-floor slab, San Jose feet.
rule = lambda city: [b["height"] for b in next(b for b in CITY_BUILDINGS if b["city"] == city)["fetch"]((0, 0, 1, 1))]
patch(arcgis=lambda url, r, fields, where="1=1", oid="OBJECTID": [{"geometry": {"type": "Polygon", "coordinates": [[[0, 0],
    [0, 1], [1, 1], [0, 0]]]}, "properties": {"Z_Delta": 103.5, "CantPisos": 19, "Building_H": 285.62}}])
assert rule("Zagreb") == [103.5] and rule("San José") == [66.5] and rule("San Jose") == [87.1]
patch(arcgis=real_arcgis)
assert at(51.2263, 6.7727) == "Düsseldorf" and at(49.4539, 11.0775) == "Nuremberg" and at(45.8131, 15.9772) == "Zagreb"
assert at(44.8160, 20.4600) == "Belgrade" and at(44.7900, 20.4600) == "OSM" and at(9.9334, -84.0770) == "San José"
assert at(37.3377, -121.8855) == "San Jose" and at(44.4072, 8.9339) == "Genoa"
assert at(37.3233, -122.0322) == "Cupertino" and at(37.3000, -122.0800) == "Cupertino"   # Cupertino before San Jose's box
# Sofia: sgr_text's leading number is floors × 3 m, none one floor (real codes: Park Hotel Moskva, the NDK,
# a massive building with no count, an underground one).
patch(arcgis=lambda url, r, fields, where="1=1", oid="OBJECTID": [{"geometry": {"type": "Polygon", "coordinates": [[[0, 0],
    [0, 1], [1, 1], [0, 0]]]}, "properties": {"sgr_text": t}} for t in ("26МСБЖ", "5МСБЖ", "МС", "-1МС", None)])
assert rule("Sofia") == [78.0, 15.0, 3.0, 3.0]   # -1МС, an underpass's one underground floor, is left out (2026-11-20)
flagged = lambda city: [b.get("guessed") for b in next(b for b in CITY_BUILDINGS if b["city"] == city)["fetch"]((0, 0, 1, 1))]
assert flagged("Sofia") == [None] * 4   # 5 floors is a measured 15 m; "none is one floor" is the row's rule, not the guess
assert [b["floors"] for b in next(b for b in CITY_BUILDINGS if b["city"] == "Sofia")["fetch"]((0, 0, 1, 1))] == [26, 5, 1, 1]
patch(arcgis=real_arcgis)
assert at(42.6967, 23.3215) == "Sofia" and at(48.1437, 17.1088) == "Bratislava" and at(48.3500, 17.1088) == "OSM"
assert at(37.8053, -122.2724) == "Oakland"   # its cells are credited "Oakland+OSM" or "OSM": test_combine.py
# Queensland and Jakarta (2026-12-08), on the layers' real values: Q1's outline (bsm_max 307.09, dtm_centre 4.66
# m AHD), Indonesia One's 58 floors. Each asks only the fields it reads: Jakarta's only the buildings with a floor count,
# Queensland's only current outlines. Bangkok is on OSM while the BMA's server is down.
asked.clear()
def fake_arcgis(url, r, fields, where="1=1", oid="OBJECTID"):
    asked.append((url.rsplit("/", 3)[-3], fields, where, oid))
    return [{"geometry": {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]]},
             "properties": {"bsm_max": 307.09, "dtm_centre": 4.66, "BL_HEIGHT": 313.94000244, "JMLLNT": 58}},
            {"geometry": {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]]},
             "properties": {"bsm_max": None, "dtm_centre": 4.66, "BL_HEIGHT": None, "JMLLNT": None}}]
patch(arcgis=fake_arcgis)
assert rule("Gold Coast") == rule("Brisbane") == rule("Logan City") == [302.4, 15.0]
assert rule("Jakarta") == [174.0]   # no count, no footprint: OSM's own height stays (a "floors" combine row)
assert asked[0] == ("BuildingsAndSettlements", ["bsm_max", "dtm_centre"], "status='Current'", "objectid")
assert ("Master_Bangunan_View", ["JMLLNT"], "JMLLNT>0", "OBJECTID") in asked
patch(arcgis=real_arcgis)
row = lambda city: next(b for b in CITY_BUILDINGS if b["city"] == city)
assert [row(c)["combine"] for c in ("Gold Coast", "Brisbane", "Logan City", "Jakarta")] == [None, None, None, "floors"]
assert at(-28.0063, 153.4295) == "Gold Coast" and at(-27.4698, 153.0251) == "Brisbane" and at(-27.6390, 153.1080) == "Logan City"
assert at(13.7234, 100.5283) == "OSM" and at(-6.1911, 106.8219) == "Jakarta"   # Q1, Brisbane's CBD, Logan Central, Mahanakhon, Indonesia One
assert at(-28.1000, 153.2500) == at(13.8600, 100.5100) == at(-6.1800, 106.7000) == "OSM"   # Gold Coast's hinterland; Nonthaburi; Tangerang

# sources/: each layer writes its own field and keeps the other's; a cell's building source is what answered.
import os, tempfile, make_tiles
from make_tiles import note_sources, read, path, do_buildings
with tempfile.TemporaryDirectory() as out:
    cell = cells_in(44.4268, 26.1025, 44.427, 26.1027)[0]  # Bucharest: no city feed, not France (Antwerp until it had one)
    note_sources(out, cell, permits=None)
    assert read(path(out, "sources", cell)) == [{"permits": None}]
    make_tiles.FETCH_BUILDINGS["OSM"] = lambda r: [{"height": 9, "outline": [{"latitude": cell.lat, "longitude": cell.lon}] * 3}]
    do_buildings([cell], out, [])
    from make_tiles import BUILDINGS_BUILD, built_stamp
    assert read(path(out, "sources", cell)) == [{"permits": None, "buildings": "OSM", "survey": False, "built": built_stamp(cell)}]
    note_sources(out, cell, permits="Paris")
    assert read(path(out, "sources", cell)) == [{"permits": "Paris", "buildings": "OSM", "survey": False, "built": built_stamp(cell)}]
    # A cell whose published sources/ says this build made its buildings is not asked again, so a run the cap cut
    # resumes past it (London, 2026-11-25: two passes went through the same 17,800 of 51,466 cells); an older stamp,
    # or none, is built again, and a sources-only pass (tiles=False) stamps nothing.
    with tempfile.TemporaryDirectory() as fresh:
        asked = []
        make_tiles.FETCH_BUILDINGS["OSM"] = lambda r: asked.append(r) or [{"height": 9, "outline": [{"latitude": cell.lat, "longitude": cell.lon}] * 3}]
        kept = {cell.key: {"buildings": "OSM", "permits": None, "built": built_stamp(cell)}}
        # The stamp alone skips nothing (Bergen, 2026-12-18): mix-1's job was cancelled in its upload with the stamps up,
        # so retry-mix-1 skipped all 528 cells and wrote no buildings-v2/ tile, and the feed counted 0 buildings. With
        # no listing, a listing without the cell's buildings-v2/ tile, or that tile unread or empty, the cell is built.
        published_tile = [[[0, 0, 5, 0, 0, 5], 9]]
        real_items, real_listed = make_tiles.published_items, make_tiles.store.LISTED
        make_tiles.published_items = lambda layer, key, bust=False: published_tile if (layer, key) == ("buildings-v2", cell.key) else []
        try:
            for listed, tile in ((None, published_tile), (set(), published_tile),
                                 ({f"tiles/buildings-v2/{cell.key}.json"}, make_tiles.SourceError("store: HTTP 500")),
                                 ({f"tiles/buildings-v2/{cell.key}.json"}, [])):
                make_tiles.store.LISTED, published_tile = listed, tile
                with tempfile.TemporaryDirectory() as again:
                    do_buildings([cell], again, [], kept)
                    assert asked, (listed, tile)
                asked.clear()
            make_tiles.store.LISTED, published_tile = {f"tiles/buildings-v2/{cell.key}.json"}, [[[0, 0, 5, 0, 0, 5], 9]]
            do_buildings([cell], fresh, [], kept)
        finally: make_tiles.published_items, make_tiles.store.LISTED = real_items, real_listed
        # Skipped: the store's buildings-v2/ tile copied to out, so the feed counts it (changed.py finds it unchanged
        # and leaves it out of the upload), and no sources/ file: the upload sends only out's files and --stale never
        # lists sources/ (test_changed.py), so the published entry, its credit and its stamp stay as they are.
        assert not asked and os.listdir(fresh) == ["buildings-v2"] and read(path(fresh, "buildings-v2", cell)) == published_tile
        os.remove(path(fresh, "buildings-v2", cell)); os.rmdir(os.path.join(fresh, "buildings-v2"))
        note_sources(fresh, cell, kept, permits="Paris")   # the same run's terraces, written over the published entry
        assert read(path(fresh, "sources", cell)) == [{"buildings": "OSM", "permits": "Paris", "built": built_stamp(cell)}]
        os.remove(path(fresh, "sources", cell))
        do_buildings([cell], fresh, [], {cell.key: {"buildings": "OSM", "built": "2026-01-01"}})
        assert asked
        asked.clear()
        do_buildings([cell], fresh + "/x", [], {cell.key: {"buildings": "Antwerp", "built": BUILDINGS_BUILD + " Antwerp"}})
        assert asked   # the stamp of another source: a city row added or moved since
        assert read(path(fresh, "sources", cell))[0]["built"] == built_stamp(cell) == BUILDINGS_BUILD + " OSM"
        asked.clear()
        os.environ["REBUILD_BEFORE"] = "2026-12-16"   # a rebuild re-cuts a cell whose stamp is today's
        try: do_buildings([cell], fresh + "/y", [], kept)
        finally: del os.environ["REBUILD_BEFORE"]
        assert asked
    with tempfile.TemporaryDirectory() as fresh:
        do_buildings([cell], fresh, [], {cell.key: {"permits": None}}, tiles=False)
        assert read(path(fresh, "sources", cell)) == [{"permits": None, "buildings": "OSM", "survey": False}]
    # "survey" (2026-12-08): whether the tile is a survey's word, for the buildings floor's waiver. A survey row's or
    # IGN's footprints: yes. OSM alone, and an estimated row's heights: no. A survey that answers nothing: yes where
    # OSM draws nothing either (open land), no where OSM draws buildings (the survey does not reach the cell).
    from make_tiles import from_survey, SURVEY
    assert from_survey("Berlin") and from_survey("IGN") and from_survey("London+OSM")
    assert not from_survey("OSM") and not from_survey("Overture+OSM") and not from_survey("GoogleOpenBuildings+OSM")
    assert "Canberra" not in SURVEY and "London" in SURVEY and "OSM" not in SURVEY
    berlin, paris, canberra = (cells_in(a, o, a + 0.0002, o + 0.0002)[0] for a, o in ((52.52, 13.405), (48.8719, 2.3316), (-35.2809, 149.13)))
    assert (make_tiles.building_source(berlin), make_tiles.building_source(paris), make_tiles.building_source(canberra)) == ("Berlin", "IGN", "Canberra")
    kept = dict(make_tiles.FETCH_BUILDINGS)
    def survey_of(c, **answers):
        wall = [{"height": 9, "outline": [{"latitude": c.lat, "longitude": c.lon}] * 3}]
        make_tiles.FETCH_BUILDINGS.update({k: (lambda r, v=v: wall if v else []) for k, v in answers.items()})
        with tempfile.TemporaryDirectory() as o:
            do_buildings([c], o, failures := [])
            entry = read(path(o, "sources", c))[0]
        assert failures == []
        return entry["buildings"], entry["survey"]
    assert survey_of(berlin, Berlin=True) == ("Berlin", True)
    assert survey_of(berlin, Berlin=False, OSM=False) == ("OSM", True)        # a survey's open land
    assert survey_of(berlin, Berlin=False, OSM=True) == ("OSM", False)     # OSM draws what the survey lacks
    assert survey_of(paris, IGN=True) == ("IGN", True)
    assert survey_of(paris, IGN=False, OSM=False) == ("OSM", True)
    assert survey_of(cell, OSM=False) == ("OSM", False)                    # OSM alone, empty or not
    make_tiles.FETCH_BUILDINGS["Canberra"] = lambda r: []               # an estimated row: its empty tile is no survey's
    assert survey_of(canberra) == ("OSM", False)
    make_tiles.FETCH_BUILDINGS.clear(); make_tiles.FETCH_BUILDINGS.update(kept)
    # The 15 m guess reaches the tile flagged, a measured height bare (2026-10-04); the key order is the tile's.
    from make_tiles import building, footprints, osm_height, DEFAULT_HEIGHT
    ring = [{"latitude": cell.lat, "longitude": cell.lon}] * 3
    assert building(ring) == {"outline": ring, "height": 15.0, "guessed": True} and DEFAULT_HEIGHT == 15.0
    assert building(ring, 15) == {"outline": ring, "height": 15.0}   # a measured 15 m is not a guess
    assert osm_height({}) is None and osm_height({"building:levels": "4"}) == 12.0 and osm_height({"height": "15 m"}) == 15.0
    make_tiles.FETCH_BUILDINGS["OSM"] = lambda r: [building(ring, 9), building(ring)]
    do_buildings([cell], out, [])
    assert read(path(out, "buildings", cell)) == [{"outline": ring, "height": 9.0}, {"outline": ring, "height": 15.0, "guessed": True}]
    # The local estimate (2026-11-19): a guessed footprint takes the median of the tile's measured heights once it holds
    # ESTIMATE_SAMPLES of them, else of the block's (the fetch's answer), else keeps 15 m; it stays flagged.
    from make_tiles import estimated, ESTIMATE_SAMPLES
    far = [{"latitude": cell.lat + 0.01, "longitude": cell.lon}] * 3   # in the block, out of the tile's reach
    near = [building(ring, 9)] * (ESTIMATE_SAMPLES - 1) + [building(ring, 12)]
    assert estimated(near + [building(ring)], near)[-1] == {"outline": ring, "height": 9.0, "guessed": True}
    assert estimated(near[1:] + [building(ring)], near[1:] + [building(far, 21)] * ESTIMATE_SAMPLES)[-1]["height"] == 21.0
    assert estimated(near[1:] + [building(ring)], near[1:])[-1] == building(ring)   # too few anywhere: the 15 m guess
    # A footprint of ONE_FLOOR_AREA m² or more whose 3 m came from a floor count of 1 (OSM's building:levels=1, a city's
    # floors × 3 m), in a tile whose other measured heights have a median of DENSE_MEDIAN m or more, is a block outline
    # with no real count (Prague's RÚIAN import, Sofia's uncounted codes): it is guessed and takes the estimate (2026-11-20).
    from make_tiles import from_floors, guessed_height, compact_building, ONE_FLOOR_AREA, DENSE_MEDIAN
    side = 25 / 111_320   # 25 m × 16 m at the cell's latitude: ~390 m²
    block_ring = [{"latitude": cell.lat + a, "longitude": cell.lon + o} for a, o in ((0, 0), (0, side), (side, side), (side, 0))]
    assert ONE_FLOOR_AREA == 300 and DENSE_MEDIAN == 9
    one = building(block_ring, osm_height({"building:levels": "1"}))
    assert one == {"outline": block_ring, "height": 3.0, "floors": 1} and building(ring, from_floors(4))["floors"] == 4
    assert from_floors(0) is None and from_floors(None) is None and from_floors(2, 3.5) == 7.0
    dense = [building(ring, 12)] * ESTIMATE_SAMPLES
    got = estimated(dense + [one], dense)[-1]
    assert got["height"] == 12.0 and got["guessed"] and guessed_height(compact_building(got, cell.key)[0])
    assert estimated(dense + [building(block_ring, 3)], dense)[-1] == building(block_ring, 3)          # a height tag stays
    assert estimated(dense + [building(ring, from_floors(1))], dense)[-1]["height"] == 3.0            # too small
    assert estimated(dense + [building(block_ring, from_floors(2))], dense)[-1]["height"] == 6.0      # two floors stay
    low = [building(ring, 6)] * ESTIMATE_SAMPLES
    assert estimated(low + [one], low)[-1] == one                                                     # a low area: a hall
    assert estimated(dense[1:] + [one, one], dense)[-1] == one   # the median is the tile's alone, without them: too few
    spot = lambda i, lat=cell.lat: [{"latitude": lat + i * 1e-5, "longitude": cell.lon}] * 3   # distinct: gather() drops repeats
    make_tiles.FETCH_BUILDINGS["OSM"] = lambda r: [building(spot(i), 9) for i in range(ESTIMATE_SAMPLES)] + [building(ring)] \
        + [building(spot(i, cell.lat + 0.01), 30) for i in range(50)]
    do_buildings([cell], out, [])
    assert read(path(out, "buildings", cell))[-1] == {"outline": ring, "height": 9.0, "guessed": True}
# footprints(): a feature its rule reads nothing from is the flagged guess, or left out with guess=False.
feature = lambda h: {"geometry": {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]]}, "properties": {"h": h}}
assert [(b["height"], b.get("guessed")) for b in footprints([feature(30), feature(None), feature(0)], lambda p: p.get("h"))] == \
    [(30.0, None), (15.0, True), (15.0, True)]
assert [b["height"] for b in footprints([feature(30), feature(None)], lambda p: p.get("h"), guess=False)] == [30.0]
# combined(): a guessed OSM footprint takes the city's height and drops the flag; one the city lacks keeps it.
from make_tiles import combined
sq = lambda s, w, n, e: [{"latitude": a / 1e4, "longitude": o / 1e4} for a, o in ((s, w), (s, e), (n, e), (n, w))]
osm_guess, osm_far = building(sq(0, 0, 1, 1)), building(sq(5, 5, 6, 6))
assert combined([osm_guess, osm_far], [building(sq(0, 0, 1, 1), 33)]) == \
    [{"outline": sq(0, 0, 1, 1), "height": 33.0, "city": True}, osm_far]
assert combined([osm_guess], [building(sq(0, 0, 1, 1), 33)], metres=True)[0].get("guessed") is None
# The floor count follows the height: OSM's levels=1 under a city's 4 floors × 3 m (a "floors" combine row) is 4 floors.
from make_tiles import from_floors
osm_one = dict(building(sq(0, 0, 1, 1), osm_height({"building:levels": "1"})), tagged="levels")
assert combined([osm_one], [building(sq(0, 0, 1, 1), 33)], metres=True)[0] == {"outline": sq(0, 0, 1, 1), "height": 33.0, "tagged": "levels", "city": True}
assert combined([osm_one], [building(sq(0, 0, 1, 1), from_floors(4))], metres=True)[0]["floors"] == 4

# A building source is held to its municipal boundary: Fitzroy sits in Melbourne's box but not in
# the City of Melbourne (it is Yarra's), Bitsaron (Tel Aviv) in Ramat Gan's box but not in Ramat Gan.
from make_tiles import building_source, hamburg, CITY_BUILDINGS
at = lambda lat, lon: building_source(cells_in(lat, lon, lat + 0.0002, lon + 0.0002)[0])
assert at(-37.8150, 144.9660) == "Melbourne" and at(-37.7990, 144.9790) == "Yarra" and at(-37.7700, 144.9610) == "Merri-bek"   # OSM until 2026-12-31
assert at(32.0830, 34.8130) == "Ramat Gan" and at(32.0760, 34.8000) == "Tel Aviv"
assert at(32.0150, 34.7800) == "Holon" and at(32.1650, 34.8400) == "Herzliya" and at(53.5500, 10.0000) == "Hamburg"
# Floors arrive as strings in Holon and Herzliya: × 3 m, blank → the 15 m default.
floors = next(b for b in CITY_BUILDINGS if b["city"] == "Holon")["fetch"]
ring = {"type": "Polygon", "coordinates": [[[34.78, 32.01], [34.781, 32.01], [34.781, 32.011], [34.78, 32.01]]]}
patch(arcgis=lambda *a, **k: [{"geometry": ring, "properties": {"NUM_FLOORS": "4"}}, {"geometry": ring, "properties": {"NUM_FLOORS": " "}}])
assert [(b["height"], b.get("guessed")) for b in floors((0, 0, 1, 1))] == [(12.0, None), (15.0, True)]
# Hamburg's CityJSON: the ground surface in UTM 32N, measuredHeight.
patch(get_json=lambda url: {"transform": {"scale": [1, 1, 1], "translate": [566000, 5935000, 0]},
    "vertices": [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 0, 20]],
    "CityObjects": {"a": {"attributes": {"measuredHeight": 20.5}, "geometry": [{"boundaries": [[[[0, 1, 2]], [[3, 1, 2]]]],
        "semantics": {"surfaces": [{"type": "GroundSurface"}, {"type": "RoofSurface"}], "values": [[0, 1]]}}]}}})
b, = hamburg((53.5, 10.0, 53.6, 10.1))
assert b["height"] == 20.5 and len(b["outline"]) == 3 and abs(b["outline"][0]["latitude"] - 53.55) < 0.01
# La Rochelle: one whole CSV (real rows, trimmed), the point its "lat,lon" column; only the three terrace kinds,
# furniture and untyped rows dropped, a terrace with no sign kept unnamed, a covered one kept as closed (no sun).
patch(get=lambda url, **k: open("fixtures/la-rochelle.csv", "rb").read())
rochelle = next(c for c in PERMIT_CITIES if c["city"] == "La Rochelle")
got = permits(rochelle, (46.14, -1.22, 46.18, -1.12))
assert [t["kind"] for t in got] == ["Terrasse - extension saisonnière", "TERRASSE FERMEE", "Terrasse", "Terrasse"]
assert [t.get("name") for t in got] == ["LE RECIF", "LE BISTROT DE MEME", "LA CORNICHE", None]
assert abs(got[0]["coordinate"]["latitude"] - 46.14127796782068) < 1e-9 and abs(got[0]["coordinate"]["longitude"] + 1.1708002829565918) < 1e-9
assert permits(rochelle, (46.15, -1.18, 46.16, -1.17)) == [got[2]]   # the file is read once, then cut to the cell
patch(get=real_get)
# San Diego: the same whole-CSV reader, the point a pair of columns; only the issued café approvals, every one an
# open-air TERRASSE with no name (the row reads no name column), a row with no point dropped.
patch(get=lambda url, **k: open("fixtures/san-diego.csv", "rb").read())
sd = next(c for c in PERMIT_CITIES if c["city"] == "San Diego")
got = permits(sd, (32.69, -117.28, 32.97, -117.10))
assert [t["coordinate"] for t in got] == [{"latitude": 32.720675, "longitude": -117.167837},
                                          {"latitude": 32.761526, "longitude": -117.146621}]
assert all(t["kind"] == "TERRASSE" and "name" not in t for t in got)
patch(get=real_get)
# Barcelona: the newest CSV resource (listed first) read through CKAN's datastore API, paged by offset to the
# total (its download URL answers a bot-detection page); a row without a point is dropped.
asked.clear()
def fake_get_json(url, **k):
    asked.append(url)
    if "package_show" in url:
        return {"result": {"resources": [{"id": "pdf", "format": "PDF"}, {"id": "new", "format": "CSV"}, {"id": "old", "format": "CSV"}]}}
    rows = [{"LATITUD": "41.4083712701906", "LONGITUD": "2.17453673339805"}, {"LATITUD": "", "LONGITUD": ""},
            {"LATITUD": "41.39", "LONGITUD": "2.16"}]
    offset = int(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["offset"][0])
    return {"result": {"total": 3, "records": rows[offset:offset + 2]}}
real_get_json = make_tiles.get_json; patch(get_json=fake_get_json)
bcn = next(c for c in PERMIT_CITIES if c["city"] == "Barcelona")
got = permits(bcn, (41.32, 2.05, 41.47, 2.23))
assert [t["coordinate"] for t in got] == [{"latitude": 41.4083712701906, "longitude": 2.17453673339805},
                                          {"latitude": 41.39, "longitude": 2.16}] and all(t["kind"] == "TERRASSE" for t in got)
assert [urllib.parse.parse_qs(urllib.parse.urlsplit(u).query).get("resource_id") for u in asked[1:]] == [["new"], ["new"]]
patch(get_json=real_get_json)

# 2026-10-03 rows. Vaughan: NRCan's GTA GeoPackage (three real rows at VMC, the tallest Transit City tower and two
# low buildings, with their R-tree), unzipped once and read through the R-tree: heightmax, metres, as the height.
import json, os, shutil
vaughan = next(b for b in CITY_BUILDINGS if b["city"] == "Vaughan")["fetch"]
fixture_zip, here, real_download, fetched = os.path.abspath("fixtures/vaughan-gpkg.zip"), os.getcwd(), make_tiles.download, []
def fake_download(url, folder, max_days=6):
    fetched.append(url)
    os.makedirs(folder, exist_ok=True)
    return shutil.copy(fixture_zip, os.path.join(folder, url.rsplit("/", 1)[1]))
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    patch(download=fake_download)
    try:
        got = vaughan((43.7965, -79.5305, 43.7990, -79.5265))
        assert sorted(b["height"] for b in got) == [6.2, 8.4, 183.6]
        assert max(got, key=lambda b: b["height"])["outline"][0] == {"latitude": 43.797692, "longitude": -79.528824}
        assert len(vaughan((43.7972, -79.5286, 43.7973, -79.5285))) == 1 and vaughan((43.70, -79.40, 43.71, -79.39)) == []
        assert fetched == [make_tiles.NRCAN_GTA]   # downloaded once a run
    finally:
        os.chdir(here)
        patch(download=real_download)
        for db, *_ in make_tiles._geopackages.values(): db.close()
        make_tiles._geopackages.clear()
# A GeoPackage whose table name holds a `"` is read as that name, not as SQL (Strix, 2026-10-26).
import sqlite3
with tempfile.TemporaryDirectory() as d:
    gpkg = os.path.join(d, "odd.gpkg")
    db = sqlite3.connect(gpkg)
    db.executescript('''CREATE TABLE gpkg_geometry_columns (table_name TEXT, column_name TEXT);
        INSERT INTO gpkg_geometry_columns VALUES ('b"x', 'geom');
        CREATE TABLE "b""x" (geom BLOB, h REAL);
        CREATE VIRTUAL TABLE "rtree_b""x_geom" USING rtree(id, minx, maxx, miny, maxy);''')
    db.commit(); db.close()
    with _zf.ZipFile(os.path.join(d, "odd.zip"), "w") as z: z.write(gpkg, "odd.gpkg")
    os.remove(gpkg)
    fixture_zip, fetched[:] = os.path.join(d, "odd.zip"), []
    os.chdir(d)
    patch(download=fake_download)
    try:
        assert make_tiles.geopackage("https://example.org/odd.zip", "h")((0, 0, 1, 1)) == []
    finally:
        os.chdir(here)
        patch(download=real_download)
        for db, *_ in make_tiles._geopackages.values(): db.close()
        make_tiles._geopackages.clear()
# Edmonton: Rooflines (real Socrata features, numbers as strings: the 146.84 m roof and two low ones), asked by intersects.
asked.clear()
def fake_get_json(url, data=None, waits=None):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/edmonton.json") as f: return {"features": json.load(f)["features"]}
patch(get_json=fake_get_json)
got = next(b for b in CITY_BUILDINGS if b["city"] == "Edmonton")["fetch"]((53.54, -113.50, 53.55, -113.48))
assert [b["height"] for b in got] == [146.8, 8.4, 8.2]
assert got[0]["outline"][0] == {"latitude": 53.541894, "longitude": -113.493936}
assert asked[0].startswith("https://data.edmonton.ca/resource/jpxi-a9a5.geojson?") and "intersects(the_geom, 'POLYGON((-113.5 53.54" in asked[0]
# Each held to its boundary: York University (Toronto, its own row since 2026-10-05) and Brampton sit in Vaughan's
# box, St. Albert and Sherwood Park in Edmonton's.
assert at(43.8540, -79.5084) == "Vaughan" and at(43.7970, -79.5290) == "Vaughan"
assert at(43.7735, -79.5019) == "Toronto" and at(43.7600, -79.6900) == "OSM"
assert at(53.5444, -113.4909) == "Edmonton" and at(53.6305, -113.6256) == "OSM" and at(53.5400, -113.2950) == "OSM"

# 2026-10-03: Berlin, New York and Istanbul tile the whole city (Istanbul its built-up area). Each
# cities.json box holds its boundary, and Berlin's and New York's own feeds reach the boundary's every
# vertex, so no outer cell falls back to OSM: Spandau and Marzahn; Staten Island, the Bronx, eastern Queens.
from make_tiles import bounds, in_box, permit_city
areas = {e["city"]: e for e in json.load(open("cities.json")) if e["city"] in ("Berlin", "New York", "Istanbul")}
for city, e in areas.items():
    with open(e["boundary"]) as f: shape = json.load(f)
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    vertices = [v for p in ([shape["coordinates"]] if shape["type"] == "Polygon" else shape["coordinates"]) for r in p for v in r]
    feeds = [b for b in CITY_BUILDINGS if b["city"] == city] + [c for c in PERMIT_CITIES if c["city"] == city]
    assert len(feeds) == {"Berlin": 1, "New York": 2, "Istanbul": 0}[city], city
    assert all(in_box(b, lat, lon) for b in feeds for lon, lat in vertices), city
spot = lambda lat, lon: cells_in(lat, lon, lat + 0.0002, lon + 0.0002)[0]
assert at(52.5365, 13.2040) == "Berlin" and at(52.5445, 13.5655) == "Berlin"
for lat, lon in ((40.5110, -74.2470), (40.8610, -73.8900), (40.7440, -73.7140)):
    assert at(lat, lon) == "New York" and permit_city(spot(lat, lon), None)["city"] == "New York"
assert at(41.0080, 28.9780) == "OSM" and permit_city(spot(41.0080, 28.9780), None) is None
# 2026-12-04: Atlanta (Midtown, Little Five Points) and Kinshasa (Gombe, Lemba) one entry each, the whole city: the box
# holds the boundary, every cell of the old district boxes stays in, and Buckhead and Masina, outside them, are in too.
from make_tiles import contains
old = {"Atlanta": [(33.7746, -84.3919, 33.7886, -84.3751), (33.7576, -84.3578, 33.7716, -84.341)],
       "Kinshasa": [(-4.3127, 15.295, -4.2987, 15.309), (-4.397, 15.3083, -4.383, 15.3223)]}
for city, (lat, lon) in (("Atlanta", (33.8480, -84.3730)), ("Kinshasa", (-4.3830, 15.3900))):
    [e] = [x for x in json.load(open("cities.json")) if x["city"] == city]
    with open(e["boundary"]) as f: shape = json.load(f)
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    assert all(contains(shape, c.lat, c.lon) for b in old[city] for c in cells_in(*b)), city
    assert contains(shape, lat, lon) and "whole" in e["district"] and e["streets"] is True, city
# 2026-12-04, second batch: Mumbai, Bangalore, Jakarta, Lima, Rio de Janeiro, Bangkok, Kolkata and Luanda the same way; a point
# outside the old boxes is in (Andheri, Malleshwaram, Kelapa Gading, Los Olivos, Madureira, Bang Kapi, Behala, Maianga);
# Lima's dropped beach district (Punta Hermosa) and Bangkok's sea are out.
old = {
    "Mumbai": [(19.048, 72.8256, 19.062, 72.8404), (18.908, 72.8189, 18.922, 72.8337)],
    "Bangalore": [(12.9742, 77.6336, 12.9882, 77.648), (12.928, 77.6049, 12.942, 77.6193), (12.9686, 77.5955, 12.9826, 77.6099), (12.9196, 77.5763, 12.9336, 77.5907)],
    "Jakarta": [(-6.2747, 106.8088, -6.2607, 106.8228), (-6.2364, 106.7965, -6.2224, 106.8105), (-6.2064, 106.8256, -6.1924, 106.8396), (-6.1417, 106.8062, -6.1277, 106.8202)],
    "Lima": [(-12.1288, -77.0376, -12.1148, -77.0232), (-12.1562, -77.0298, -12.1422, -77.0154), (-12.1082, -77.042, -12.0942, -77.0276), (-12.0587, -77.0418, -12.0447, -77.0274)],
    "Rio de Janeiro": [(-22.92, -43.1876, -22.906, -43.1724), (-22.9919, -43.2311, -22.9779, -43.2159), (-22.962, -43.2044, -22.948, -43.1892), (-22.9922, -43.2054, -22.9782, -43.1902)],
    "Bangkok": [(13.7172, 100.5713, 13.7312, 100.5857), (13.7519, 100.4901, 13.7659, 100.5045), (13.7216, 100.5271, 13.7356, 100.5415), (13.7727, 100.5374, 13.7867, 100.5518)],
    "Kolkata": [(22.5482, 88.3425, 22.5622, 88.3577), (22.5128, 88.3578, 22.5268, 88.373)],
    "Luanda": [(-8.8166, 13.2219, -8.8026, 13.2361), (-8.7855, 13.2366, -8.7715, 13.2508)],
}
for city, (lat, lon) in (("Mumbai", (19.119, 72.847)), ("Bangalore", (13.003, 77.571)), ("Jakarta", (-6.158, 106.905)), ("Lima", (-11.99, -77.07)), ("Rio de Janeiro", (-22.873, -43.338)), ("Bangkok", (13.765, 100.647)), ("Kolkata", (22.5, 88.31)), ("Luanda", (-8.835, 13.24))):
    [e] = [x for x in json.load(open("cities.json")) if x["city"] == city]
    with open(e["boundary"]) as f: shape = json.load(f)
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    assert all(contains(shape, c.lat, c.lon) for b in old[city] for c in cells_in(*b)), city
    assert contains(shape, lat, lon) and "whole" in e["district"] and e["streets"] is True, city
with open("boundaries/lima.geojson") as f: assert not contains(json.load(f), -12.33, -76.82)
with open("boundaries/bangkok.geojson") as f: assert not contains(json.load(f), 13.45, 100.43)
# 2026-12-04, third batch: Bucharest, Manchester and Porto the same way; Titan, Fallowfield and Boavista, outside the old
# boxes, are in.
old = {
    "Bucharest": [(44.4236, 26.0906, 44.4376, 26.1102), (44.44, 26.0868, 44.454, 26.1064)],
    "Manchester": [(53.4752, -2.2511, 53.4892, -2.2275)],
    "Porto": [(41.1374, -8.6219, 41.1514, -8.6033)],
}
for city, (lat, lon) in (("Bucharest", (44.41, 26.17)), ("Manchester", (53.445, -2.23)), ("Porto", (41.161, -8.66))):
    [e] = [x for x in json.load(open("cities.json")) if x["city"] == city]
    with open(e["boundary"]) as f: shape = json.load(f)
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    assert all(contains(shape, c.lat, c.lon) for b in old[city] for c in cells_in(*b)), city
    assert contains(shape, lat, lon) and "whole" in e["district"] and e["streets"] is True, city
# 2026-12-07, whole-city batch 1: twenty cores become one entry each, the official municipality (OCHA COD-AB: Kartographia,
# INEGI, CONRED, ONE, OSGOF, PBS) united with every cell of the old district boxes; a point outside the old boxes is in.
old = {
    "Kharkiv": [(49.9953, 36.2209, 50.0093, 36.2427)],
    "Odesa": [(46.48, 30.7313, 46.494, 30.7517), (46.425, 30.7498, 46.439, 30.7702)],
    "Dnipro": [(48.4567, 35.0425, 48.4707, 35.0637), (48.452, 35.0534, 48.466, 35.0746)],
    "Zaporizhzhia": [(47.843, 35.1071, 47.857, 35.1279)],
    "Lviv": [(49.8349, 24.0205, 49.8489, 24.0423)],
    "Kryvyi Rih": [(47.903, 33.3796, 47.917, 33.4004)],
    "Vinnytsia": [(49.227, 28.4581, 49.241, 28.4795)],
    "Ciudad Nezahualcoyotl": [(19.3937, -99.0044, 19.4077, -98.9896)],
    "Puebla": [(19.0362, -98.2057, 19.0502, -98.1909)],
    "Monterrey": [(25.6607, -100.3177, 25.6747, -100.3021), (25.6573, -100.4101, 25.6713, -100.3945)],
    "Naucalpan de Juárez": [(19.5026, -99.2416, 19.5166, -99.2268), (19.4474, -99.2245, 19.4614, -99.2097)],
    "Tonalá": [(20.6349, -103.2851, 20.6489, -103.2701)],
    "Toluca": [(19.2858, -99.6625, 19.2998, -99.6477), (19.2322, -99.5968, 19.2462, -99.582)],
    "Xalapa de Enríquez": [(19.5211, -96.9306, 19.5351, -96.9158)],
    "Veracruz": [(19.1932, -96.1455, 19.2072, -96.1307), (19.1039, -96.1288, 19.1179, -96.114)],
    "Guatemala City": [(14.6353, -90.5202, 14.6493, -90.5058), (14.591, -90.5202, 14.605, -90.5058)],
    "Villa Nueva": [(14.5244, -90.6036, 14.5384, -90.5892)],
    "Santo Domingo": [(18.4682, -69.8908, 18.4822, -69.876), (18.465, -69.9469, 18.479, -69.9321)],
    "Lagos": [(6.4314, 3.4313, 6.4454, 3.4453), (6.5944, 3.3451, 6.6084, 3.3591)],
    "Lahore": [(31.5004, 74.3417, 31.5144, 74.3581), (31.5172, 74.3379, 31.5312, 74.3543), (31.5802, 74.3034, 31.5942, 74.3198), (31.5485, 74.3242, 31.5625, 74.3406)],
}
inside = {"Kharkiv": (50.03, 36.33), "Odesa": (46.4, 30.72), "Dnipro": (48.42, 35.05), "Zaporizhzhia": (47.8, 35.17), "Lviv": (49.8, 24.05), "Kryvyi Rih": (48.0, 33.47), "Vinnytsia": (49.21, 28.42), "Ciudad Nezahualcoyotl": (19.41, -99.02), "Puebla": (19.03, -98.23), "Monterrey": (25.73, -100.36), "Naucalpan de Juárez": (19.49, -99.27), "Tonalá": (20.62, -103.24), "Toluca": (19.32, -99.62), "Xalapa de Enríquez": (19.51, -96.87), "Veracruz": (19.17, -96.18), "Guatemala City": (14.66, -90.47), "Villa Nueva": (14.51, -90.6), "Santo Domingo": (18.48, -69.96), "Lagos": (6.55, 3.27), "Lahore": (31.48, 74.32)}
for city, (lat, lon) in inside.items():
    [e] = [x for x in json.load(open("cities.json")) if x["city"] == city]
    with open(e["boundary"]) as f: shape = json.load(f)
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    assert all(contains(shape, c.lat, c.lon) for b in old[city] for c in cells_in(*b)), city
    assert contains(shape, lat, lon) and "whole" in e["district"], city
assert not contains(json.load(open("boundaries/lagos.geojson")), 6.62, 3.51)   # Ikorodu, outside the 16 metropolitan LGAs
# 2026-12-08, whole-city batch 2: fourteen cores become one entry each, the municipality (official outlines: CAPMAS, FGU,
# OCHA, ANCPI, ISTAT, SCB, ONS, ABS, INEGI; Tehran and Havana OpenStreetMap's, owner 2026-12-08) cut to land and united with
# every cell of the old district boxes; a point outside the old boxes is in, Havana's sea is out, and Cairo's heights row
# (Google Open Buildings) reaches the whole city.
old = {
    "Cairo": [(30.0556, 31.2116, 30.0696, 31.2278), (30.0419, 31.2319, 30.0559, 31.2481)],
    "Sarajevo": [(43.8524, 18.4204, 43.8664, 18.4398)],
    "Chisinau": [(47.0176, 28.8216, 47.0316, 28.8422)],
    "Plovdiv": [(42.1402, 24.7401, 42.1542, 24.7589)],
    "Varna": [(43.1978, 27.9021, 43.2118, 27.9213)],
    "Constan\u021ba": [(44.165, 28.6516, 44.179, 28.6712), (44.2394, 28.613, 44.2534, 28.6326)],
    "Ia\u0219i": [(47.1527, 27.5743, 47.1667, 27.5949), (47.1717, 27.5569, 47.1857, 27.5775)],
    "Bari": [(41.1223, 16.8604, 41.1363, 16.879)],
    "Malm\u00f6": [(55.5993, 12.9899, 55.6133, 13.0147), (55.5844, 12.9957, 55.5984, 13.0205)],
    "Belfast": [(54.5926, -5.9415, 54.6066, -5.9173), (54.575, -5.9471, 54.589, -5.9229)],
    "Newcastle": [(-32.936, 151.7727, -32.922, 151.7893)],
    "Santiago de Quer\u00e9taro": [(20.586, -100.3971, 20.6, -100.3821)],
    "Tehran": [(35.8002, 51.4202, 35.8142, 51.4374), (35.7711, 51.4014, 35.7851, 51.4186), (35.7747, 51.3667, 35.7887, 51.3839), (35.7027, 51.4124, 35.7167, 51.4296)],
    "Havana": [(23.1335, -82.3581, 23.1475, -82.3429), (23.1361, -82.3882, 23.1501, -82.373)],
}
inside = {"Cairo": (30.06, 31.33), "Sarajevo": (43.845, 18.36), "Chisinau": (46.98, 28.86), "Plovdiv": (42.14, 24.78), "Varna": (43.23, 27.87), "Constan\u021ba": (44.18, 28.6), "Ia\u0219i": (47.15, 27.62), "Bari": (41.08, 16.85), "Malm\u00f6": (55.56, 13.02), "Belfast": (54.6, -5.88), "Newcastle": (-32.9, 151.7), "Santiago de Quer\u00e9taro": (20.65, -100.43), "Tehran": (35.7, 51.5), "Havana": (23.07, -82.35)}
for city, (lat, lon) in inside.items():
    [e] = [x for x in json.load(open("cities.json")) if x["city"] == city]
    with open(e["boundary"]) as f: shape = json.load(f)
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    assert all(contains(shape, c.lat, c.lon) for b in old[city] for c in cells_in(*b)), city
    assert contains(shape, lat, lon) and "whole" in e["district"], city
assert not contains(json.load(open("boundaries/havana.geojson")), 23.20, -82.35)   # the Straits of Florida
[cairo] = [b for b in CITY_BUILDINGS if b["city"] == "Cairo"]
assert in_box(cairo, 30.06, 31.33) and cairo["boundary"] == json.load(open("boundaries/cairo.geojson"))   # Nasr City, past the old core
# 2026-12-08, whole-city batch 3: 23 US cores become one entry each, the Census TIGER place (Indianapolis the consolidated
# city, San Juan the municipio) without lakes, bays and sea of 1 km² or more (TIGER areal hydrography; rivers kept), united
# with every cell of the old district boxes; a point outside the old boxes is in. The USA Structures rows reach the whole
# city; the 3DEP point-cloud rows stay on their cores until their first run's timings are known.
old = {
    "Aurora": [(39.7018, -104.8336, 39.7158, -104.8154)],
    "Milwaukee": [(43.0306, -87.9122, 43.0446, -87.893), (43.0466, -87.9128, 43.0606, -87.8936)],
    "Cleveland": [(41.4901, -81.6989, 41.5041, -81.6803), (41.4774, -81.7124, 41.4914, -81.6938)],
    "Mesa": [(33.4084, -111.8403, 33.4224, -111.8235), (33.3828, -111.8694, 33.3968, -111.8526)],
    "Charlotte": [(35.2204, -80.8538, 35.2344, -80.8366), (35.2029, -80.8693, 35.2169, -80.8521)],
    "Dallas": [(32.7735, -96.7934, 32.7875, -96.7768), (32.7825, -96.8099, 32.7965, -96.7933)],
    "Saint Paul": [(44.9422, -93.0958, 44.9562, -93.076), (44.9399, -93.1188, 44.9539, -93.099)],
    "Sacramento": [(38.574, -121.5057, 38.588, -121.4877), (38.5652, -121.479, 38.5792, -121.461)],
    "Kansas City": [(39.0886, -94.5926, 39.1026, -94.5746), (39.0463, -94.6009, 39.0603, -94.5829)],
    "Tampa": [(27.9537, -82.4479, 27.9677, -82.4321), (27.9377, -82.4667, 27.9517, -82.4509)],
    "Raleigh": [(35.7699, -78.6488, 35.7839, -78.6316)],
    "Colorado Springs": [(38.8263, -104.8312, 38.8403, -104.8132), (38.8411, -104.8732, 38.8551, -104.8552)],
    "Albuquerque": [(35.0901, -106.6775, 35.1041, -106.6603), (35.0727, -106.6126, 35.0867, -106.5954)],
    "Fresno": [(36.7502, -119.8072, 36.7642, -119.7898), (36.7251, -119.7992, 36.7391, -119.7818)],
    "Indianapolis": [(39.7615, -86.1694, 39.7755, -86.1512), (39.8597, -86.1508, 39.8737, -86.1326)],
    "Tulsa": [(36.1491, -96.0017, 36.1631, -95.9843), (36.132, -95.9747, 36.146, -95.9573)],
    "Lexington": [(38.0419, -84.5094, 38.0559, -84.4916), (38.0225, -84.4994, 38.0365, -84.4816)],
    "Jacksonville": [(30.3103, -81.6931, 30.3243, -81.6769), (30.299, -81.6621, 30.313, -81.6459)],
    "San Antonio": [(29.4179, -98.4981, 29.4319, -98.4821)],
    "Fort Worth": [(32.751, -97.3383, 32.765, -97.3217), (32.7819, -97.355, 32.7959, -97.3384)],
    "Oklahoma City": [(35.4572, -97.5201, 35.4712, -97.5029)],
    "New Orleans": [(29.9507, -90.0714, 29.9647, -90.0552), (29.9889, -90.0685, 30.0029, -90.0523)],
    "San Juan": [(18.4615, -66.1285, 18.4755, -66.1137), (18.4494, -66.0785, 18.4634, -66.0637)],
}
inside = {"Aurora": (39.687, -104.7214), "Milwaukee": (43.0536, -87.9601), "Cleveland": (41.4942, -81.6298), "Mesa": (33.395, -111.7579), "Charlotte": (35.2056, -80.7533), "Dallas": (32.8181, -96.8154), "Saint Paul": (44.9391, -93.1695), "Sacramento": (38.5619, -121.4114), "Kansas City": (39.094, -94.5208), "Tampa": (27.9929, -82.4679), "Raleigh": (35.8388, -78.6601), "Colorado Springs": (38.8758, -104.8066), "Albuquerque": (35.0753, -106.5254), "Fresno": (36.791, -119.7588), "Indianapolis": (39.7797, -86.042), "Tulsa": (36.1525, -95.8413), "Lexington": (38.0281, -84.3753), "Jacksonville": (30.3449, -81.7127), "San Antonio": (29.4582, -98.5577), "Fort Worth": (32.8, -97.1765), "Oklahoma City": (35.4829, -97.6305), "New Orleans": (30.02, -90.06), "San Juan": (18.3663, -66.0624)}
for city, (lat, lon) in inside.items():
    [e] = [x for x in json.load(open("cities.json")) if x["city"] == city]
    with open(e["boundary"]) as f: shape = json.load(f)
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    assert all(contains(shape, c.lat, c.lon) for b in old[city] for c in cells_in(*b)), city
    assert contains(shape, lat, lon) and "whole" in e["district"], city
    assert at(lat, lon) == (city if city in ["Aurora", "San Antonio", "Dallas", "Jacksonville", "Fort Worth", "Charlotte", "Indianapolis", "Oklahoma City", "Raleigh", "Kansas City", "Tampa", "Tulsa", "Cleveland", "New Orleans", "Colorado Springs"] else "OSM"), (city, at(lat, lon))
assert not contains(json.load(open("boundaries/new-orleans.geojson")), 30.10, -90.05)   # Lake Pontchartrain
# 2026-12-08, whole-city batch 6: the large B cities were whole already (cities.json); four Catastro rows still held only
# their old going-out boxes. Each now spans the whole municipality's box, held to the city's outline: a point past the old
# box reads the city's row and a neighbour's point in the box reads OSM.
old6 = {"Madrid": ((40.31, 40.56), (-3.84, -3.52)), "Valencia": ((39.40, 39.52), (-0.43, -0.30)),
        "Las Palmas": ((28.05, 28.18), (-15.47, -15.40)), "Vigo": ((42.19, 42.26), (-8.78, -8.67))}
inside6 = {"Madrid": (40.607, -3.623), "Valencia": (39.327, -0.303), "Las Palmas": (28.103, -15.493), "Vigo": (42.159, -8.709)}
outside6 = {"Madrid": (40.435, -3.813), "Valencia": (39.515, -0.415), "Las Palmas": (28.043, -15.487), "Vigo": (42.145, -8.701)}
for city, (lat, lon) in inside6.items():
    [e] = [x for x in json.load(open("cities.json")) if x["city"] == city]
    with open(e["boundary"]) as f: shape = json.load(f)
    row = next(b for b in CITY_BUILDINGS if b["city"] == city)
    assert row["boundary"] == shape and row["fetch"] is make_tiles.catastro, city
    s, w, n, e_ = bounds(shape)
    assert row["lat"][0] <= s and row["lon"][0] <= w and n <= row["lat"][1] and e_ <= row["lon"][1], city
    (os_, on), (ow, oe) = old6[city]
    assert not (os_ <= lat <= on and ow <= lon <= oe) and contains(shape, lat, lon) and at(lat, lon) == city, (city, at(lat, lon))
    olat, olon = outside6[city]
    # Madrid's point is Pozuelo de Alarcón's, tiled on its own Catastro row since 2026-12-21
    assert in_box(row, olat, olon) and not contains(shape, olat, olon) and at(olat, olon) == {"Madrid": "Pozuelo de Alarcón"}.get(city, "OSM"), (city, at(olat, olon))
# 2026-12-08, whole-city batch 5: ten cities whose heights rows already spanned the whole city become one entry each,
# held to the row's own outline (ONS LAD December 2025 BFC; Virginia Beach the Census TIGER place without water of 1 km²
# or more), Hull's and Swansea's united with the old cells the coastline leaves out; a point outside the old boxes is in
# and reads the city's row.
old5 = {
    "Bradford": [(53.7855, -1.7644, 53.7995, -1.7406), (53.7895, -1.7659, 53.8035, -1.7421)],
    "Nottingham": [(52.9452, -1.1587, 52.9592, -1.1355)],
    "Leicester": [(52.6286, -1.147, 52.6426, -1.124)],
    "Kingston upon Hull": [(53.7358, -0.3482, 53.7498, -0.3246)],
    "Reading": [(51.4499, -0.9798, 51.4639, -0.9574)],
    "Preston": [(53.753, -2.7089, 53.767, -2.6853)],
    "Coventry": [(52.4008, -1.5182, 52.4148, -1.4952)],
    "Cardiff": [(51.4732, -3.193, 51.4872, -3.1706), (51.458, -3.1747, 51.472, -3.1523)],
    "Swansea": [(51.6121, -3.9509, 51.6261, -3.9283)],
    "Virginia Beach": [(36.841, -75.9836, 36.855, -75.9662), (36.8331, -76.1428, 36.8471, -76.1254)],
}
inside5 = {"Bradford": (53.8437, -1.8739), "Nottingham": (52.954, -1.2127), "Leicester": (52.6361, -1.076), "Kingston upon Hull": (53.7731, -0.2982), "Reading": (51.4516, -1.0163), "Preston": (53.8224, -2.716), "Coventry": (52.4145, -1.5713), "Cardiff": (51.5125, -3.2097), "Swansea": (51.6556, -3.962), "Virginia Beach": (36.7491, -76.0396)}
for city, (lat, lon) in inside5.items():
    [e] = [x for x in json.load(open("cities.json")) if x["city"] == city]
    with open(e["boundary"]) as f: shape = json.load(f)
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    assert all(contains(shape, c.lat, c.lon) for b in old5[city] for c in cells_in(*b)), city
    assert contains(shape, lat, lon) and "whole" in e["district"] and at(lat, lon) == city, (city, at(lat, lon))
    row = next(b for b in CITY_BUILDINGS if b["city"] == city)   # the row's box holds the city's
    assert row["lat"][0] <= e["box"][0] and row["lon"][0] <= e["box"][1] and e["box"][2] <= row["lat"][1] and e["box"][3] <= row["lon"][1], city
# 2026-12-08, whole-city batch 4: 22 cores become their whole built-up area, one entry each: the JRC's GHS-SMOD 2025
# urban-cluster cells (classes 21 to 30) inside the municipality where an official outline is at hand, else the cluster
# that holds the city's GHS-UCDB urban centre, parts of 2 km² or more, cut to land, united with every cell of the old
# district boxes; a point outside the old boxes is in. The ten Google rows and the two Overture rows of these cities
# reach the whole built-up area, held to it.
old4 = {
    "Ho Chi Minh City": [(10.7695, 106.6948, 10.7835, 106.709)],
    "Karachi": [(24.8144, 67.0106, 24.8284, 67.026), (24.7861, 67.0559, 24.8001, 67.0713)],
    "Mexico City": [(19.4129, -99.1674, 19.4269, -99.1526), (19.4052, -99.1766, 19.4192, -99.1618)],
    "Dubai": [(25.1908, 55.2693, 25.2048, 55.2847), (25.071, 55.1258, 25.085, 55.1412)],
    "Tijuana": [(32.5226, -117.0358, 32.5366, -117.0192)],
    "Zapopan": [(20.7123, -103.397, 20.7263, -103.382), (20.7044, -103.4205, 20.7184, -103.4055)],
    "Mérida": [(20.96, -89.6309, 20.974, -89.6159), (20.9753, -89.6256, 20.9893, -89.6106)],
    "Cancún": [(21.1535, -86.8347, 21.1675, -86.8197), (21.127, -86.7545, 21.141, -86.7395)],
    "San Luis Potosí": [(22.1447, -100.9841, 22.1587, -100.9689), (22.1461, -100.9963, 22.1601, -100.9811)],
    "Mazatlán": [(23.1918, -106.4313, 23.2058, -106.4161), (23.2364, -106.4577, 23.2504, -106.4425)],
    "Tegucigalpa": [(14.0988, -87.2134, 14.1128, -87.199), (14.089, -87.2022, 14.103, -87.1878)],
    "San Pedro Sula": [(15.4983, -88.0319, 15.5123, -88.0173)],
    "Gold Coast": [(-28.011, 153.4219, -27.997, 153.4377), (-28.0386, 153.4211, -28.0246, 153.4369)],
    "Logan City": [(-27.6501, 153.1056, -27.6361, 153.1214), (-27.6237, 153.1251, -27.6097, 153.1409)],
    "Canberra": [(-35.2884, 149.1261, -35.2744, 149.1433)],
    "Panama City": [(8.9441, -79.5406, 8.9581, -79.5264), (8.973, -79.5311, 8.987, -79.5169)],
    "Santiago de Cuba": [(20.0143, -75.837, 20.0283, -75.822)],
    "Holguín": [(20.875, -76.2704, 20.889, -76.2554)],
    "Tirana": [(41.3208, 19.8097, 41.3348, 19.8283)],
    "Pristina": [(42.6515, 21.1493, 42.6655, 21.1683)],
    "Skopje": [(41.9901, 21.4227, 42.0041, 21.4415)],
    "Halifax": [(44.62, -63.63, 44.705, -63.53)],
}
inside4 = {"Ho Chi Minh City": (10.835, 106.674), "Karachi": (24.9371, 67.0796), "Mexico City": (19.3743, -99.1471), "Dubai": (25.1121, 55.203), "Tijuana": (32.4704, -116.9288), "Zapopan": (20.7086, -103.4525), "Mérida": (20.9701, -89.6702), "Cancún": (21.1438, -86.885), "San Luis Potosí": (22.1371, -100.9268), "Mazatlán": (23.2454, -106.3952), "Tegucigalpa": (14.0704, -87.1996), "San Pedro Sula": (15.5101, -87.9909), "Gold Coast": (-28.0057, 153.3562), "Logan City": (-27.6958, 153.1837), "Canberra": (-35.3796, 149.0796), "Panama City": (9.0704, -79.4663), "Santiago de Cuba": (20.0369, -75.7916), "Holguín": (20.8707, -76.2313), "Tirana": (41.3787, 19.7379), "Pristina": (42.6664, 21.1282), "Skopje": (41.9954, 21.3566), "Halifax": (44.6746, -63.4973)}
for city, (lat, lon) in inside4.items():
    [e] = [x for x in json.load(open("cities.json")) if x["city"] == city]
    with open(e["boundary"]) as f: shape = json.load(f)
    s, w, n, e_ = bounds(shape)
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
    assert all(contains(shape, c.lat, c.lon) for b in old4[city] for c in cells_in(*b)), city
    assert contains(shape, lat, lon) and "whole" in e["district"], city
    assert at(lat, lon) == (city if city in ["Mexico City", "Ho Chi Minh City", "San Luis Potosí", "Panama City", "Zapopan", "Tijuana", "Mérida", "Tegucigalpa", "Cancún", "Mazatlán", "Gold Coast", "Logan City", "Canberra"] else "OSM"), (city, at(lat, lon))
assert not contains(json.load(open("boundaries/mexico-city.geojson")), 19.5500, -99.0000)   # Ecatepec, State of Mexico
assert not any(contains(json.load(open("boundaries/ho-chi-minh-city.geojson")), *p) for p in ((10.9800, 106.6500), (10.3460, 107.0840)))   # Thủ Dầu Một, Vũng Tàu: the city of 2024 only (owner, 2026-12-08)
# A permit feed is held to its boundary too (2026-10-03): a Vaughan cell (the one at 43.857, -79.515, credited
# "Toronto" before) sits in Toronto's box but not in the City of Toronto; York University and the Islands are in
# it. Marylebone (Westminster's own feed since 2026-11-07) and Highbury and Angel (Islington) sit in Camden's box but not in the borough;
# Camden Town, Bloomsbury and Kilburn are in it. A row without a boundary is still picked by box alone.
from make_tiles import permit_city
feed = lambda lat, lon: (permit_city(cells_in(lat, lon, lat + 0.0002, lon + 0.0002)[0], None) or {}).get("city")
assert feed(43.6500, -79.3800) == "Toronto" and feed(43.7735, -79.5019) == "Toronto" and feed(43.6200, -79.3800) == "Toronto"
assert feed(43.8570, -79.5150) is None and feed(43.8000, -79.4200) is None
assert feed(51.5390, -0.1430) == "Camden" and feed(51.5220, -0.1250) == "Camden" and feed(51.5470, -0.1950) == "Camden"
assert feed(51.5226, -0.1571) == "Westminster" and feed(51.5460, -0.1040) == "Islington" and feed(51.5322, -0.1058) == "Islington"
assert feed(40.7580, -73.9855) == "New York" and feed(43.3127, -1.9582) == "San Sebastián"
# 2026-10-04 rows: the terrace re-survey's six registers, each on a trimmed real answer. Helsinki: the kind filter folds
# into BBOX() on singlegeom; each polygon lands on its mean vertex, the name less "Terassialue" and a size, a bare
# "Talviterassi" unnamed (door rule).
from make_tiles import arcgis_filter, helsinki_venue_name, seattle_venue_name, not_applicable, unique
import datetime
# Hamburg's and Edmonton's get_json fakes above were left in place (and real_get_json is Hamburg's): the real one again.
patch(get_json=lambda url, data=None, waits=make_tiles.WAITS: make_tiles.get(url, data, parse=json.loads, waits=waits))
patch(arcgis=real_arcgis)   # Holon's fake above was left in place too
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/helsinki.json") as f: return json.load(f)
patch(get=fake_get)
helsinki = next(c for c in PERMIT_CITIES if c["city"] == "Helsinki")
got = permits(helsinki, (60.16, 24.93, 60.19, 24.99))
assert [t.get("name") for t in got] == ["On The Rocks", "Chaos Bar", "Oluthuone Haavi", None] and all(t["kind"] == "TERRASSE" for t in got)
assert abs(got[0]["coordinate"]["latitude"] - 60.17109383) < 1e-6 and abs(got[0]["coordinate"]["longitude"] - 24.9453338) < 1e-6
assert "hakemuksen_laji IN ('Kesäterassi','Talviterassi') AND BBOX(singlegeom,24.93,60.16,24.99,60.19,'EPSG:4326')" in asked[0]
assert "srsName=EPSG:4326" in asked[0] and "typeName=avoindata:Lyhyt_maanvuokraus_alue" in asked[0]
assert helsinki_venue_name("Kesäterassi 12 m2 Milli Miglia -ravintolan edustalla") == "Milli Miglia -ravintolan edustalla"
assert helsinki_venue_name("Terassi alue Cafe Berry") == "Cafe Berry" and helsinki_venue_name("Bar Llamas") == "Bar Llamas"
assert helsinki_venue_name('Terassialue "Mon Vietnam"') == "Mon Vietnam" and helsinki_venue_name("Kesäterassi") is None
# Stockholm: a WFS behind a key in the URL path, on a fixture shaped by hand (not the live feed: no key here). The
# uteservering kind of ärendekategori, unexpired, kept; a latitude-first point turned round; Bangolf, a building site
# and last summer's lease dropped. Without the key the row is left out (OSM only) and nothing is asked; the key never
# reaches a log.
import os
from make_tiles import Cell, permit_city, redact
stockholm = next(c for c in PERMIT_CITIES if c["city"] == "Stockholm")
os.environ.pop("STOCKHOLM_API_KEY", None)
asked.clear()
assert permit_city(Cell(29667, 9037), None) is None and asked == []
os.environ["STOCKHOLM_API_KEY"] = "s3cr3t-key"
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/stockholm.json") as f: return json.load(f)
patch(get=fake_get)
assert permit_city(Cell(29667, 9037), None) is stockholm
got = make_tiles.stockholm(stockholm, (59.33, 18.06, 59.34, 18.08), today="2026-10-05")
assert [t["kind"] for t in got] == ["TERRASSE"] * 3 and not any("name" in t for t in got)
assert [round(t["coordinate"]["latitude"], 4) for t in got] == [59.3356, 59.3349, 59.3358]
assert [round(t["coordinate"]["longitude"], 4) for t in got] == [18.0742, 18.0731, 18.0738]
assert asked[0].startswith("https://openstreetgs.stockholm.se/geoservice/api/s3cr3t-key/wfs?")
assert "typeName=od_gis:Markupplatelse_Punkt" in asked[0] and "bbox=18.06,59.33,18.08,59.34,EPSG:4326" in asked[0]
assert redact("GET https://openstreetgs.stockholm.se/geoservice/api/s3cr3t-key/wfs") == \
    "GET https://openstreetgs.stockholm.se/geoservice/api/***/wfs"
os.environ.pop("STOCKHOLM_API_KEY")
# Vienna: the Schanigärten WFS read whole (no bbox, one request for the run), then cut to each rect; on a trimmed real
# answer. Asked per block and cell by cell, it held the whole municipality past the 290-minute cap (2026-10-11).
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/vienna.json") as f: return json.load(f)
patch(get=fake_get)
vienna = next(c for c in PERMIT_CITIES if c["city"] == "Vienna")
got = permits(vienna, (48.207, 16.370, 48.210, 16.374))
assert len(got) == 3 and all(t["kind"] == "TERRASSE" and "name" not in t for t in got)
assert permits(vienna, (48.226, 16.392, 48.227, 16.393))[0]["coordinate"] == {"latitude": 48.22605105, "longitude": 16.39227343}
assert permits(vienna, (48.30, 16.20, 48.31, 16.21)) == [] and len(asked) == 1   # read once, cut to the cell
assert "typeName=ogdwien:SCHANIGARTENOGD" in asked[0] and "bbox" not in asked[0] and "BBOX" not in asked[0]
# Lisbon: the city's kiosks layer, food kiosks only (the where clause), unnamed, a polygon at its mean vertex.
asked = []
def lisbon_get(url, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    return {"features": [] if asked[1:] else [{"type": "Feature", "properties": {"OBJECTID": 7}, "geometry": {"type": "Polygon",
            "coordinates": [[[-9.1451, 38.7161], [-9.1449, 38.7161], [-9.1449, 38.7163], [-9.1451, 38.7163]]]}}]}
patch(get=lisbon_get)
lisbon = next(c for c in PERMIT_CITIES if c["city"] == "Lisbon")
got = permits(lisbon, (38.716, -9.146, 38.718, -9.144))
assert len(got) == 1 and got[0]["kind"] == "TERRASSE" and "name" not in got[0], got
assert abs(got[0]["coordinate"]["latitude"] - 38.7162) < 1e-6 and abs(got[0]["coordinate"]["longitude"] + 9.145) < 1e-6, got
assert "Equipamentos_EspacoPublico/FeatureServer/4/query" in asked[0] and "ACTIV_AUTORIZADA = 'Alimentar'" in asked[0], asked
# Gothenburg: one ';' CSV with a BOM, read whole; a terrace where Serveringstyper lists Uteservering (alone or among
# catering and tastings) and the public is served (alone or with closed companies); no outdoor serving, a closed
# company and a row without a point dropped.
patch(get=lambda url, **k: open("fixtures/gothenburg.csv", "rb").read())
gothenburg = next(c for c in PERMIT_CITIES if c["city"] == "Gothenburg")
got = permits(gothenburg, (57.57, 11.76, 57.80, 12.06))
assert [t["name"] for t in got] == ["Werners Bistro", "DINÉ Burgers Drottninggatan", "Beerbliotek Brewery"]
assert all(t["kind"] == "TERRASSE" for t in got) and abs(got[0]["coordinate"]["latitude"] - 57.70404059127321) < 1e-9
assert permits(gothenburg, (57.70, 11.97, 57.71, 11.98)) == [got[0]]   # read once, cut to the cell
# Washington DC: issued sidewalk cafés and streateries, enclosed as TERRASSE FERMEE; only OBJECTID, ApplicantCompany and
# EventTypeDescription are asked for — never OwnerName or PermitteeName, which hold people's names — and "N/A" names
# nobody. A renewal repeats its point: unique() (gather's) keeps one.
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/washington-dc.json") as f: return json.load(f)
patch(get=fake_get)
dc = next(c for c in PERMIT_CITIES if c["city"] == "Washington DC")
got = permits(dc, (38.89, -77.03, 38.91, -77.00))
assert [t["kind"] for t in got] == ["TERRASSE OUVERTE", "TERRASSE OUVERTE", "TERRASSE FERMEE", "TERRASSE OUVERTE"]
assert [t.get("name") for t in got] == [None, None, "Gobind LLC", None] and len(unique(got)) == 3
assert "outFields=OBJECTID,ApplicantCompany,EventTypeDescription" in asked[0] and "OwnerName" not in asked[0] and "PermitteeName" not in asked[0]
assert "(EventTypeDescription LIKE 'New Sidewalk Cafe%' OR EventTypeDescription LIKE 'Streatery%') AND Status = 'ISSUED'" in asked[0]
with open("fixtures/washington-dc.json") as f: assert "OwnerName" not in f.read()
assert not_applicable("N/A") is None and not_applicable("521597097") is None and not_applicable(" Compass Coffee ") == "Compass Coffee"
# Boston: the OID field is ObjectId (a FeatureServer's), both licence types open air.
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/boston.json") as f: return json.load(f)
patch(get=fake_get)
boston = next(c for c in PERMIT_CITIES if c["city"] == "Boston")
got = permits(boston, (42.35, -71.08, 42.36, -71.05))
assert [t["name"] for t in got] == ["Lily's Pizza", "75 Chestnut"] and all(t["kind"] == "TERRASSE" for t in got)
assert "ObjectId>-1" in asked[0] and "outFields=ObjectId,doing_business_as" in asked[0] and "orderByFields=ObjectId" in asked[0]
# Seattle: the description searched, issued in the last fifteen months (the date resolved at run time); the name only
# from the "Venue | kind | street" form, a kind-first or free-text name dropped.
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/seattle.json") as f: return json.load(f)
patch(get=fake_get)
seattle = next(c for c in PERMIT_CITIES if c["city"] == "Seattle")
got = permits(seattle, (47.60, -122.36, 47.68, -122.31))
assert [t.get("name") for t in got] == ["Mecca", None, None, None] and all(t["kind"] == "TERRASSE" for t in got)
ago = (datetime.datetime.now(datetime.timezone.utc).date() - datetime.timedelta(days=457)).isoformat()
assert f"PERMIT_STATUS = 'Issued' AND LAST_ISSUED_DATE >= DATE '{ago}'" in asked[0] and "{fifteenMonthsAgo}" not in asked[0]
assert arcgis_filter("a >= DATE '{today}'") == f"a >= DATE '{datetime.datetime.now(datetime.timezone.utc).date().isoformat()}'"
assert seattle_venue_name("Till Dawn | Sidewalk Cafe | On California Ave SW") == "Till Dawn"
assert seattle_venue_name("Fenced Sidewalk Cafe transfer ownership | 1st Ave") is None and seattle_venue_name("SIDEWALK CAFE") is None
# Kensington and Chelsea: unexpired licences only, held to the borough — Abingdon Road, Earl's Court and Portobello are
# in it, Hyde Park (Westminster), Shepherd's Bush (Hammersmith and Fulham) and Marylebone sit in the box and are not.
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/kensington-and-chelsea.json") as f: return json.load(f)
patch(get=fake_get)
rbkc = next(c for c in PERMIT_CITIES if c["city"] == "Kensington and Chelsea")
got = permits(rbkc, (51.49, -0.20, 51.51, -0.19))
assert [t["name"] for t in got] == ["Nouvelle Delicatessen", "The Abingdon", "Amorino"] and all(t["kind"] == "TERRASSE" for t in got)
assert "(ExpiryDate >= CURRENT_TIMESTAMP) AND OBJECTID>-1" in asked[0] and "outFields=OBJECTID,TradingName" in asked[0]
# Hong Kong: FEHD's restaurant licences on CSDI, outside seating (#A) only, each at the licence's own point (four real
# rows at Sai Kung's waterfront, 2026-10-11).
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/hong-kong.json") as f: return json.load(f)
patch(get=fake_get)
hk = next(c for c in PERMIT_CITIES if c["city"] == "Hong Kong")
got = permits(hk, (22.380, 114.270, 22.384, 114.276))
assert [t["name"] for t in got] == ["Schragels Delicatessen", "LA VERDE", "JASPAS BAR & GRILL", "CENA"] and all(t["kind"] == "TERRASSE" for t in got)
assert got[0]["coordinate"] == {"latitude": 22.380985997573212, "longitude": 114.27342300252502}
assert "(NSEARCH04_EN LIKE '%#A%') AND OBJECTID>-1" in asked[0] and "outFields=OBJECTID,NSEARCH03_EN" in asked[0]
patch(get=real_get)
# Orlando: the whole-CSV reader with a projected pair (Florida East State Plane feet), only the cafés whose milestone
# reads Active or Waiting for Renewal, "(formerly …)" cut from the name (four real rows, 2026-11-04).
patch(get=lambda url, **k: open("fixtures/orlando.csv", "rb").read())
orlando = next(c for c in PERMIT_CITIES if c["city"] == "Orlando")
got = permits(orlando, (28.348, -81.5076, 28.6143, -81.1241))
assert [t["name"] for t in got] == ["SLYFOX PUB", "The Cask", "Downtown Entertainment (EMBER)"] and all(t["kind"] == "TERRASSE" for t in got)
assert abs(got[0]["coordinate"]["latitude"] - 28.54332) < 1e-4 and abs(got[0]["coordinate"]["longitude"] + 81.37887) < 1e-4
patch(get=real_get)
assert "gpsx" in orlando["dataset"] and "contact" not in orlando["dataset"]   # never the contacts' columns
# Houston: the geocoded snapshot, every patio named, kept only under a venue of today's name.
houston = next(c for c in PERMIT_CITIES if c["city"] == "Houston")
with open("permits/houston.geojson") as f: patios = permit_items(json.load(f)["features"], houston)
assert len(patios) == 37 and all(t.get("name") for t in patios) and houston["match"] == "venues"
# Winnipeg: the seasonal patios placed on the City's address points, every one named and inside the City's box.
winnipeg = next(c for c in PERMIT_CITIES if c["city"] == "Winnipeg")
with open("permits/winnipeg.geojson") as f: wpg = permit_items(json.load(f)["features"], winnipeg)
assert len(wpg) == 92 and all(t.get("name") for t in wpg) and winnipeg["match"] == "venues"
assert feed(49.8950, -97.1400) == "Winnipeg"
assert feed(39.2860, -76.6080) == "Baltimore" and feed(28.5420, -81.3790) == "Orlando" and feed(29.7600, -95.3630) == "Houston"
assert feed(39.4000, -76.6000) is None   # Towson, Baltimore County: in no city's box
# Vienna: only the Baukörpermodell's Gebäude parts, roof minus ground; a portal and a part with no roof level are left out.
square = {"type": "Polygon", "coordinates": [[[16.372, 48.208], [16.373, 48.208], [16.373, 48.209], [16.372, 48.208]]]}
parts = [{"properties": {"LAYER": "Gebäude", "O_KOTE": 151.7, "T_KOTE": 15.4}, "geometry": square},
         {"properties": {"LAYER": "Portal", "O_KOTE": 20.0, "T_KOTE": 15.4}, "geometry": square},
         {"properties": {"LAYER": "Gebäude", "O_KOTE": None, "T_KOTE": 15.4}, "geometry": square}]
real_get_json = make_tiles.get_json; patch(get_json=lambda url, **k: {"features": parts})
vienna_b = next(b for b in CITY_BUILDINGS if b["city"] == "Vienna")["fetch"]((48.20, 16.37, 48.21, 16.38))
assert [b["height"] for b in vienna_b] == [136.3] and not vienna_b[0].get("guessed")
patch(get_json=real_get_json)
assert make_tiles.difference({"TopHeight": 75.2, "BaseHeight": 4.1}, "TopHeight", "BaseHeight") == 75.2 - 4.1
assert make_tiles.difference({"TopHeight": None, "BaseHeight": 4.1}, "TopHeight", "BaseHeight") is None
# Brussels: Lambert 72 (EPSG:31370) both ways, against PROJ's BD72 → WGS84 (pyproj 3.7, 2026-11-04): within 1e-5°, ~1 m.
for (x, y), (lat, lon) in {(150000, 170000): (50.84041128, 4.36875214), (140000, 160000): (50.75042998, 4.22704759),
                           (155000, 180000): (50.93028346, 4.43987661)}.items():
    got = make_tiles.lambert72_to_wgs84(x, y)
    assert abs(got[0] - lat) < 1e-5 and abs(got[1] - lon) < 1e-5, got
    back = make_tiles.wgs84_to_lambert72(lat, lon)
    assert abs(back[0] - x) < 1 and abs(back[1] - y) < 1, back
# One real UrbIS-Buildings3D solid (tile 148170, 2026-10-03, by the Grand-Place): its flat bottom ring the outline, its
# z range (30.17 to 46.59 m) the height.
with open("fixtures/brussels-solid.shp", "rb") as f: solids = make_tiles.urbis_solids(f.read())
assert len(solids) == 1 and solids[0]["height"] == 16.4 and not solids[0].get("guessed")
assert len(solids[0]["outline"]) == 7 and solids[0]["outline"][0] == solids[0]["outline"][-1]
assert all(abs(p["latitude"] - 50.84404) < 1e-4 and abs(p["longitude"] - 4.35238) < 2e-4 for p in solids[0]["outline"])
assert at(50.8467, 4.3525) == "Brussels" and at(50.8950, 4.3410) == "Brussels"   # Grand-Place; Laeken
# Seattle: Building Outlines 2015's roof apex (BP99_APEX, feet above NAVD88) less the 3DEP ground under the outline's
# centre (a real 80×60 export of downtown, 2026-11-04): Columbia Center's tower, apex 1,053 ft, reads ~280 m (its roof
# is 284 m). An apex under 2 m above the ground, or none, is left out (OSM's own height stays: a combine row).
with open("fixtures/seattle-dem.tif", "rb") as f: dem = make_tiles.geotiff(f.read())
ground = make_tiles.sampler(dem, (47.602, -122.336, 47.608, -122.328))
assert 41 < ground(47.60445, -122.33078) < 42 and ground(47.61, -122.33) is None
tower = {"type": "Polygon", "coordinates": [[[-122.3310, 47.6043], [-122.3305, 47.6043], [-122.3305, 47.6046], [-122.3310, 47.6043]]]}
got = make_tiles.apex_heights([{"properties": {"BP99_APEX": 1053}, "geometry": tower},
                               {"properties": {"BP99_APEX": 136}, "geometry": tower},
                               {"properties": {"BP99_APEX": None}, "geometry": tower}], ground)
assert len(got) == 1 and 278 < got[0]["height"] < 284, got
assert at(47.6045, -122.3308) == "Seattle" and at(47.6600, -122.3130) == "Seattle"
assert next(b for b in CITY_BUILDINGS if b["city"] == "Seattle")["combine"] == "metres"
# Virginia Beach: HEIGHT_HIGHEST (feet above NAVD88, real values of 2026-11-05) less the ground (4 m here): the Westin's
# outline (437.86 ft) ~129 m, the Armada Hoffler Tower (321.98 ft) ~94 m; an apex typed as a year (2020) is left out;
# a building with no height keeps the 15 m guess (the reader asks only buildings and measured structures for none).
vb = make_tiles.apex_heights([{"properties": {"HEIGHT_HIGHEST": h}, "geometry": tower} for h in (437.86, 321.98, 2020.0, None)],
                             lambda lat, lon: 4.0, field="HEIGHT_HIGHEST", guess=True)
assert [b["height"] for b in vb] == [129.5, 94.1, 15] and vb[2]["guessed"] and not vb[0].get("guessed"), vb
vb_row = next(b for b in CITY_BUILDINGS if b["city"] == "Virginia Beach")
assert vb_row["fetch"] is make_tiles.virginia_beach and not vb_row["combine"]
assert at(36.8434, -76.1348) == "Virginia Beach" and at(36.8530, -75.9780) == "Virginia Beach"   # Town Center; Oceanfront
assert feed(22.2810, 114.1580) == "Hong Kong" and feed(22.3820, 114.2720) == "Hong Kong" and feed(22.5430, 114.0580) is None
assert feed(51.4977, -0.1958) == "Kensington and Chelsea" and feed(51.4913, -0.1950) == "Kensington and Chelsea" and feed(51.5150, -0.2050) == "Kensington and Chelsea"
assert feed(51.5074, -0.1657) == "Westminster" and feed(51.5046, -0.2187) == "Hammersmith and Fulham" and feed(51.5226, -0.1571) == "Westminster"
assert feed(60.1711, 24.9453) == "Helsinki" and feed(57.7040, 11.9782) == "Gothenburg" and feed(38.9016, -77.0204) == "Washington DC"
assert feed(42.3574, -71.0541) == "Boston" and feed(47.6241, -122.3564) == "Seattle"
print("ok")
# 2026-10-05 rows. Toronto: the GTA GeoPackage Vaughan reads, downloaded once for both rows (four real rows: the CN Tower,
# the tallest King West footprint and two low ones); Montréal: NRCan's VILLE_MONTREAL file (three real rows at Berri-UQAM
# and one of its 17 footprints at heightmax -1, the flagged guess).
toronto, montreal = (next(b for b in CITY_BUILDINGS if b["city"] == c)["fetch"] for c in ("Toronto", "Montréal"))
fixtures = {make_tiles.NRCAN_GTA: os.path.abspath("fixtures/toronto-gpkg.zip"), make_tiles.NRCAN_MONTREAL: os.path.abspath("fixtures/montreal-gpkg.zip")}
def fake_download(url, folder, max_days=6):
    fetched.append(url)
    os.makedirs(folder, exist_ok=True)
    return shutil.copy(fixtures[url], os.path.join(folder, url.rsplit("/", 1)[1]))
fetched.clear()
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    patch(download=fake_download)
    try:
        got = toronto((43.644, -79.396, 43.646, -79.394))
        assert sorted(b["height"] for b in got) == [5.5, 17.5, 125.8] and not any("guessed" in b for b in got)
        assert [b["height"] for b in toronto((43.642, -79.389, 43.643, -79.388))] == [537.0]   # the CN Tower, lidar to its tip
        assert vaughan((43.7965, -79.5305, 43.7990, -79.5265)) == [] and fetched == [make_tiles.NRCAN_GTA]   # one file, one download
        got = montreal((45.514, -73.566, 45.516, -73.564))
        assert sorted(b["height"] for b in got) == [5.8, 17.4, 39.5] and not any("guessed" in b for b in got)
        assert [(b["height"], b.get("guessed")) for b in montreal((45.533, -73.699, 45.534, -73.698))] == [(15.0, True)]
        assert fetched == [make_tiles.NRCAN_GTA, make_tiles.NRCAN_MONTREAL]
    finally:
        os.chdir(here)
        patch(download=real_download)
        for db, *_ in make_tiles._geopackages.values(): db.close()
        make_tiles._geopackages.clear()
# Bogotá: IDECA's Construcción (three real footprints at Zona T), CONNPISOS × 3 m, 0 floors the flagged guess; paged on OBJECTID.
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/bogota.json") as f: return {"type": "FeatureCollection", "features": json.load(f)["features"]}
patch(get=fake_get)
got = next(b for b in CITY_BUILDINGS if b["city"] == "Bogotá")["fetch"]((4.666, -74.056, 4.668, -74.054))
assert [(b["height"], b.get("guessed")) for b in got] == [(21.0, None), (3.0, None), (15.0, True)]
assert got[0]["outline"][0] == {"latitude": 4.667134, "longitude": -74.055497}
assert asked[0].startswith("https://serviciosgis.catastrobogota.gov.co/arcgis/rest/services/catastro/construccion/MapServer/0/query?")
assert "OBJECTID>-1" in asked[0] and "outFields=OBJECTID,CONNPISOS" in asked[0] and "geometry=-74.056,4.666,-74.054,4.668" in asked[0]
patch(get=real_get)
# Each held to its boundary. Toronto: King West and York University are in, Mississauga sits in the box and is not (it
# is its own row's, Square One), the VMC stays Vaughan's (its row comes first); Brampton, in Mississauga's box, is OSM. Montréal: Berri-UQAM and Westmount (a ville liée the file covers) are in,
# Pont-Viau (Laval, in the file and the box) and Longueuil are not: Pont-Viau is Laval's own row since 2026-12-10, Longueuil its own since 2026-12-31. Bogotá: Zona T.
assert at(43.6450, -79.3950) == "Toronto" and at(43.7735, -79.5019) == "Toronto" and at(43.5940, -79.6430) == "Mississauga"
assert at(43.7300, -79.7600) == "OSM" and at(43.5520, -79.5870) == "Mississauga"   # Brampton; Port Credit
assert at(38.1200, 13.3571) == "Palermo" and at(38.0819, 13.2894) == "OSM"   # Teatro Massimo; Monreale
assert at(43.7970, -79.5290) == "Vaughan"
assert at(45.5150, -73.5650) == "Montréal" and at(45.4840, -73.5960) == "Montréal"
assert at(45.5670, -73.6750) == "Laval" and at(45.5350, -73.5100) == "Longueuil"
assert at(4.6670, -74.0550) == "Bogotá"
print("ok (2026-10-05 rows)")
# Edinburgh: the council's permits, geocoded once into permits/edinburgh.geojson (a trimmed copy in fixtures/), read
# whole through the geojson shape — the build never calls a geocoder. Three Old Town permits in the rect, Artisan Roast
# (Broughton Street, at its postcode's centre) outside it; the box holds Leith, not Dalkeith.
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(url)
    with open("fixtures/edinburgh.geojson") as f: return json.load(f)
patch(get=fake_get)
edinburgh = next(c for c in PERMIT_CITIES if c["city"] == "Edinburgh")
got = permits(edinburgh, (55.945, -3.20, 55.952, -3.18))
assert sorted(t["name"] for t in got) == ["1505 Cafe", "Alba Bistro", "Albanach"] and all(t["kind"] == "TERRASSE" for t in got)
assert asked == ["https://raw.githubusercontent.com/Techneb/compromise-tiles/master/permits/edinburgh.geojson"]
assert [t["name"] for t in permits(edinburgh, (55.95, -3.22, 55.96, -3.21))] == ["Artisan Roast"] and len(asked) == 1
patch(get=real_get)
assert feed(55.9520, -3.2000) == "Edinburgh" and feed(55.9750, -3.1700) == "Edinburgh" and feed(55.8940, -3.0700) is None
with open("permits/edinburgh.geojson") as f: snapshot = json.load(f)
assert len(snapshot["features"]) > 300 and all(f["properties"].get("name") for f in snapshot["features"])
print("ok (Edinburgh)")
# Waltham Forest and Redbridge: each borough's granted pavement licences, geocoded once (permits/geocode_london.py) and
# read whole through the geojson shape. Orford Road's three in the rect, Wake Cup (Chingford) outside it; each row held to
# its borough: Walthamstow and Wanstead each pick their own, Stratford (Newham) neither, and Hackney Central not Waltham Forest's.
for slug, rect, inside, other in (("waltham-forest", (51.580, -0.016, 51.585, -0.010), ["Eat17", "Gails", "Queens Arms"], (51.632, 0.005, 51.633, 0.007)),
                                  ("redbridge", (51.578, 0.023, 51.581, 0.027), ["The Cuckfield"], (51.596, 0.020, 51.597, 0.022))):
    asked.clear()
    def fake_get(url, data=None, parse=None, slug=slug, **k):
        asked.append(url)
        with open(f"fixtures/{slug}.geojson") as f: return json.load(f)
    patch(get=fake_get)
    c = next(c for c in PERMIT_CITIES if c["city"] == {"waltham-forest": "Waltham Forest", "redbridge": "Redbridge"}[slug])
    assert sorted(t["name"] for t in permits(c, rect)) == inside and all(t["kind"] == "TERRASSE" for t in permits(c, rect))
    assert len(permits(c, other)) == 1 and asked == [f"https://raw.githubusercontent.com/Techneb/compromise-tiles/master/permits/{slug}.geojson"]
    with open(f"permits/{slug}.geojson") as f: snapshot = json.load(f)
    assert len(snapshot["features"]) > 40 and all(f["properties"].get("name") for f in snapshot["features"])
patch(get=real_get)
assert feed(51.5825, -0.0135) == "Waltham Forest" and feed(51.5793, 0.0250) == "Redbridge"
assert feed(51.5430, -0.0030) is None and feed(51.5450, -0.0550) != "Waltham Forest"
print("ok (Waltham Forest, Redbridge)")
# Southwark: the council's "sf/control" register, read live. The page's ;jsessionid and CSRF token go with the search;
# the fixture is real rows (address and applicant left out) around Borough Market and one in Peckham: on 2026-11-07,
# 7 distinct points of the unexpired approved rows (Borough Market's traders share one), 6 of them in the rect;
# an expired row, an approved one past its end date and one without coordinates are left out.
from make_tiles import southwark_all
asked.clear()
def fake_get(url, data=None, parse=None, headers=None, **k):
    asked.append((url, data, headers))
    if url.endswith("/publicregister"): return b'<meta name="csrf-token" content="T0k"/><a href="/sf/control/main;jsessionid=AB12.jvm1">'
    with open("fixtures/southwark.json", "rb") as f: return parse(f.read())
patch(get=fake_get)
c = next(c for c in PERMIT_CITIES if c["city"] == "Southwark")
kept = southwark_all(c, datetime.date(2026, 11, 7))
assert len(kept) == 7 and sum(1 for t in kept if 51.503 <= t["coordinate"]["latitude"] <= 51.506) == 6
assert all(t == {"kind": "TERRASSE", "coordinate": t["coordinate"]} for t in kept)
assert len(southwark_all(c, datetime.date(2027, 1, 1))) == 5 and southwark_all(c, datetime.date(2028, 1, 1)) == []
assert asked[1] == ("https://licencesandservices.southwark.gov.uk/sf/control/searchPublicRegister;jsessionid=AB12.jvm1",
                    b"licenceType=Pavement&licenceStatus=licence&keyword=+&type=licence", {"X-CSRF-Token": "T0k"})
patch(get=real_get)
# Borough and Bermondsey are Southwark's; Waterloo (Lambeth) sits in its box and Westminster's, in neither of those.
assert feed(51.5055, -0.0910) == "Southwark" and feed(51.4980, -0.0640) == "Southwark" and feed(51.5031, -0.1132) != "Southwark"
print("ok (Southwark)")
# Tower Hamlets, Merton, Richmond upon Thames, Westminster: points only (no name, no address), geocoded once by
# permits/geocode_london.py. Each fixture is six real points of its snapshot in a rect (Brick Lane, Wimbledon's Broadway,
# Twickenham, Soho) and one outside it; each row held to its borough: Wapping, Morden and Teddington pick their own; Hoxton
# (Hackney, in Tower Hamlets' box) and Kingston town centre (in Richmond's) none.
LONDON_POINTS = {"Tower Hamlets": ("tower-hamlets", (51.519, -0.073, 51.524, -0.070), 150),
                 "Merton": ("merton", (51.419, -0.210, 51.423, -0.200), 40),
                 "Richmond upon Thames": ("richmond-upon-thames", (51.445, -0.335, 51.450, -0.320), 70),
                 "Westminster": ("westminster", (51.512, -0.134, 51.514, -0.131), 800),
                 "Harrow": ("harrow", (51.5925, -0.384, 51.595, -0.379), 45),
                 "City of London": ("city-of-london", (51.513, -0.098, 51.516, -0.095), 150)}
for city, (slug, rect, least) in LONDON_POINTS.items():
    asked.clear()
    def fake_get(url, data=None, parse=None, slug=slug, **k):
        asked.append(url)
        with open(f"fixtures/{slug}.geojson") as f: return json.load(f)
    patch(get=fake_get)
    c = next(c for c in PERMIT_CITIES if c["city"] == city)
    inside = permits(c, rect)
    assert len(inside) == 6 and all(t == {"kind": "TERRASSE", "coordinate": t["coordinate"]} for t in inside), city
    assert asked == [f"https://raw.githubusercontent.com/Techneb/compromise-tiles/master/permits/{slug}.geojson"]
    with open(f"permits/{slug}.geojson") as f: snapshot = json.load(f)
    assert len(snapshot["features"]) >= least and all(set(f["properties"]) == {"kind", "placed"} for f in snapshot["features"])
patch(get=real_get)
assert feed(51.5070, -0.0590) == "Tower Hamlets" and feed(51.4020, -0.1950) == "Merton" and feed(51.4270, -0.3330) == "Richmond upon Thames"
assert feed(51.5300, -0.0790) != "Tower Hamlets" and feed(51.4100, -0.3000) is None
# Harrow (2026-11-07, its NEC register read in Chrome; the fixture's rect is Pinner's High Street): Harrow town centre
# and Stanmore pick it; Wembley (Brent) and Eastcote (Hillingdon), both in its box, do not.
assert feed(51.5800, -0.3350) == "Harrow" and feed(51.6170, -0.3110) == "Harrow"
assert feed(51.5560, -0.2800) is None and feed(51.5730, -0.4000) is None
# Barnet (2026-12-31, its Idox register read in Chrome), named in full, the credit an older app shows: North Finchley and
# Golders Green pick it; Muswell Hill (Haringey) and Stanmore (Harrow), both in its box, do not. Points only.
assert feed(51.6140, -0.1765) == "London Borough of Barnet" and feed(51.5725, -0.1945) == "London Borough of Barnet"
assert feed(51.5905, -0.1435) is None and feed(51.6170, -0.3050) == "Harrow"
with open("permits/barnet.geojson") as f: snapshot = json.load(f)
assert len(snapshot["features"]) >= 80 and all(set(f["properties"]) == {"kind", "placed"} for f in snapshot["features"])
# City of London (2026-12-08, its Idox register read by a script; the fixture's rect is by St Paul's): Bank and
# Liverpool Street pick it; north of the Barbican is Islington's and Blackfriars Road Southwark's.
assert feed(51.5134, -0.0890) == "City of London" and feed(51.5175, -0.0825) == "City of London"
assert feed(51.5250, -0.0990) == "Islington" and feed(51.5040, -0.1045) == "Southwark"
print("ok (Tower Hamlets, Merton, Richmond upon Thames, Westminster, Harrow, City of London)")
# Hackney and Hammersmith and Fulham (2026-12-08): two thin lists, each fixture its whole snapshot. Hackney's keeps the
# business names of its sheet, Hammersmith and Fulham's points only; each held to its borough: Dalston and Hackney
# Central pick Hackney, Fulham Broadway and Shepherd's Bush pick Hammersmith and Fulham; Stoke Newington's far side of
# Green Lanes (Haringey) and Chiswick (Hounslow) pick neither.
for city, slug, rect, named in (("Hackney", "hackney", (51.51, -0.11, 51.58, -0.01), True),
                                ("Hammersmith and Fulham", "hammersmith-and-fulham", (51.46, -0.26, 51.54, -0.17), False)):
    asked.clear()
    def fake_get(url, data=None, parse=None, slug=slug, **k):
        asked.append(url)
        with open(f"fixtures/{slug}.geojson") as f: return json.load(f)
    patch(get=fake_get)
    c = next(c for c in PERMIT_CITIES if c["city"] == city)
    with open(f"permits/{slug}.geojson") as f: snapshot = json.load(f)
    found = permits(c, rect)
    assert len(found) == len(snapshot["features"]) >= 8 and all(t["kind"] == "TERRASSE" for t in found), city
    assert all(bool(t.get("name")) == named for t in found), city
    assert asked == [f"https://raw.githubusercontent.com/Techneb/compromise-tiles/master/permits/{slug}.geojson"]
    assert all(set(f["properties"]) == ({"name", "kind", "placed"} if named else {"kind", "placed"}) for f in snapshot["features"])
patch(get=real_get)
assert feed(51.5460, -0.0750) == "Hackney" and feed(51.5450, -0.0550) == "Hackney"
assert feed(51.4800, -0.1950) == "Hammersmith and Fulham" and feed(51.5045, -0.2250) == "Hammersmith and Fulham"
assert feed(51.5850, -0.1000) is None and feed(51.4920, -0.2650) is None
print("ok (Hackney, Hammersmith and Fulham)")
# Islington and Lambeth (2026-12-08): applications under consultation, points only. Islington's fixture is twelve points
# of its snapshot, Lambeth's its whole snapshot, whose features carry the day each was first seen. Angel and Highbury
# pick Islington, Brixton and Clapham High Street pick Lambeth; Waterloo is Lambeth's now, Battersea Park
# (Wandsworth, in Lambeth's box) picks none.
for city, slug, rect, least, keys in (("Islington", "islington", (51.51, -0.15, 51.58, -0.07), 12, {"kind", "placed"}),
                                      ("Lambeth", "lambeth", (51.41, -0.16, 51.51, -0.07), 9, {"kind", "placed", "seen"})):
    asked.clear()
    def fake_get(url, data=None, parse=None, slug=slug, **k):
        asked.append(url)
        with open(f"fixtures/{slug}.geojson") as f: return json.load(f)
    patch(get=fake_get)
    c = next(c for c in PERMIT_CITIES if c["city"] == city)
    found = permits(c, rect)
    assert len(found) == least and all(t == {"kind": "TERRASSE", "coordinate": t["coordinate"]} for t in found), city
    assert asked == [f"https://raw.githubusercontent.com/Techneb/compromise-tiles/master/permits/{slug}.geojson"]
    with open(f"permits/{slug}.geojson") as f: snapshot = json.load(f)
    assert len(snapshot["features"]) >= least and all(set(f["properties"]) == keys for f in snapshot["features"]), city
patch(get=real_get)
assert feed(51.5325, -0.1058) == "Islington" and feed(51.5465, -0.1035) == "Islington"
assert feed(51.4625, -0.1145) == "Lambeth" and feed(51.4640, -0.1300) == "Lambeth" and feed(51.5031, -0.1132) == "Lambeth"
assert feed(51.4790, -0.1560) is None
print("ok (Islington, Lambeth)")

# Los Angeles: the 2021 Al Fresco snapshot, kept only where a venue of today (the published venues/ tiles) stands within
# 60 m under a matching name. The fixture is nine real rows of the feed over seven real tile cuts (2026-10-05): Dino's
# Burgers (a curly apostrophe against OSM's straight one), California Kabob Kitchen (the same name) and Little Joy
# Cocktails LLC (OSM's "Little Joy": the core words) survive; Cafe Esquinita has no venue within 60 m, Tilda's neighbour
# is "Tila" (another name), Spring Street Smokehouse's is "Thai", and the unnamed row cannot be matched. The feed repeats
# Tilda and Spring Street Smokehouse: unique() drops a repeat, as a build does.
from make_tiles import normalised_name, names_match, venue_tiles_around, surviving
asked.clear()
def fake_get(url, data=None, parse=None, **k):
    asked.append(urllib.parse.unquote_plus(url))
    with open("fixtures/los-angeles.json") as f: return json.load(f)
with open("fixtures/los-angeles-venues.json") as f: venue_fixture = json.load(f)
read_tiles = []
def fake_published_items(layer, key, bust=False):
    read_tiles.append((layer, key, bust))
    return venue_fixture.get(key, [])
real_published_items = make_tiles.published_items; patch(get=fake_get, published_items=fake_published_items)
make_tiles._venue_tiles.clear()
los_angeles = next(c for c in PERMIT_CITIES if c["city"] == "Los Angeles")
got = unique(permits(los_angeles, (34.03, -118.29, 34.09, -118.21)))
assert [t["name"] for t in got] == ["Dino’s Burgers", "California Kabob Kitchen", "Little Joy Cocktails LLC"], got
assert all(t["kind"] == "TERRASSE" for t in got)
assert "OBJECTID>-1" in asked[0] and "outFields=OBJECTID,Business_Name" in asked[0]
assert read_tiles and all(layer == "venues" and bust for layer, _, bust in read_tiles)
assert len(unique(make_tiles.fetched_permits(los_angeles, (34.03, -118.29, 34.09, -118.21)))) == 7   # 9 rows, 2 repeats, before the match
# A venue tile the store did not give fails the feed rather than dropping its permits silently.
make_tiles._venue_tiles.clear()
patch(published_items=lambda layer, key, bust=False: make_tiles.SourceError("store: HTTP 503"))
try: surviving([{"kind": "TERRASSE", "name": "Tilda", "coordinate": {"latitude": 34.08, "longitude": -118.255}}], "Los Angeles"); raise AssertionError
except make_tiles.SourceError as e: assert "Los Angeles: venues/" in str(e) and "HTTP 503" in str(e), e
patch(published_items=real_published_items)
make_tiles._venue_tiles.clear()
# Riga's permits name the company: the venue at the permit's spot lends its name (match="trading"). The pairs are the
# feed's and OpenStreetMap's at the same doors (2026-11-11), the distances theirs, rounded.
from make_tiles import trading_name, trading_names
def door(name, north_m):  # a venue (or permit) north_m metres north of the permit's point
    return {"name": name, "coordinate": {"latitude": 56.9476 + north_m / 111320, "longitude": 24.1080}}
fox = dict(door("Funny Fox", 0), kind="TERRASSE")
assert trading_name(fox, [door("Kebab Town", 14), door("Jautrā lapsa", 4), door("Niklāvs", 17)])["name"] == "Jautrā lapsa"
assert trading_name(fox, [door("Jautrā lapsa", 4)]) == dict(fox, name="Jautrā lapsa") and fox["name"] == "Funny Fox"
assert trading_name(fox, [door("Funny Fox Bar", 25), door("Jautrā lapsa", 4)]) is fox                   # its own name, kept
assert trading_name(fox, [door("Sonder", 10), door("Atspulgs", -10)]) is fox                            # two doors: unclear
assert trading_name(fox, [door("Tinto", 42)]) is fox and trading_name(fox, []) is fox                  # nobody at the spot
assert trading_name(dict(fox, name=None), [door("Cuba Cafe", 2), door("Lapsa", 12)])["name"] == "Cuba Cafe"
assert trading_name(fox, [{"coordinate": door("", 1)["coordinate"]}, door("Jautrā lapsa", 4)])["name"] == "Jautrā lapsa"
riga = next(c for c in PERMIT_CITIES if c["city"] == "Riga")
assert riga["match"] == "trading" and riga["clean"] == "riga"
make_tiles._venue_tiles.clear()
patch(published_items=lambda layer, key, bust=False: [door("Jautrā lapsa", 4)] if layer == "venues" else [])
assert [t["name"] for t in trading_names([fox], "Riga")] == ["Jautrā lapsa"]
patch(published_items=real_published_items)
make_tiles._venue_tiles.clear()
# The name rule is the app's (TerraceNames.swift): accents and punctuation set aside, one name in the other, the first
# two words shared, or the shorter's core words in the longer — one short shared word is not a match.
assert normalised_name("Dino’s Burgers") == "DINO S BURGERS" and normalised_name("Café Oz - The Australian Bar") == "CAFE OZ THE AUSTRALIAN BAR"
assert normalised_name(None) == "" and normalised_name("  ") == ""
assert names_match(normalised_name("Bar Ama"), normalised_name("Bar Amá")) and names_match("CAFE OZ", "CAFE OZ THE AUSTRALIAN BAR")
assert names_match(normalised_name("Little Joy Cocktails LLC"), "LITTLE JOY") and names_match("LA FONTANA", "LA FONTANA DE ORO")
assert names_match(normalised_name("The Window; Lowboy; Bar Flores"), "LOWBOY") and names_match("BAR POSTAS", "POSTAS 15")
assert not names_match("TILDA", "TILA") and not names_match("SOL 12", "BAR SOL Y SOMBRA") and not names_match("", "TILDA")
# A permit's venue can sit in the next tile: the keys of the tiles its 60 m reach touches, one to four.
assert venue_tiles_around(34.0660, -118.2122) == ["1703,-5910"]
assert venue_tiles_around(34.0801, -118.2554) == ["1703,-5912", "1704,-5912"]   # Tilda, 11 m above a tile edge
print("ok (Los Angeles)")
# 2026-10-05 rows, PLATEAU (Tokyo, Osaka): a few real buildings cut from three 2025 mesh files, gzipped as the store serves
# them. Shibuya's 53394505 (LoD1: the roof edge is the outline; a 66.2 m tower, a 14.2 m house, one at -9999: the flagged
# guess), Chiyoda's 53394509 (LoD2: the ground surface; 6 m, and -9999), Osaka's 51357309 (the LoD0 footprint; 9.3, 6.5, -9999).
from make_tiles import mesh_code, mesh_codes, plateau_buildings
assert mesh_code(35.6684, 139.6889) == "53394505" and mesh_code(35.6742, 139.7406) == "53394509" and mesh_code(34.5915, 135.4991) == "51357309"
assert mesh_code(35.6895, 139.6917) == "53394525"   # the Tokyo Metropolitan Government Building
assert mesh_codes((35.6684, 139.6889, 35.6684, 139.6889)) == ["53394505"]
assert mesh_codes((35.6745, 139.6995, 35.6752, 139.7005)) == ["53394505", "53394506", "53394515", "53394516"]   # a mesh corner
# The outline's precedence: the ground surface, else the footprint, else the roof edge; a part's own.
gml = lambda inner: f'<core:CityModel xmlns:core="http://www.opengis.net/citygml/2.0" xmlns:bldg="http://www.opengis.net/citygml/building/2.0" xmlns:gml="http://www.opengis.net/gml"><core:cityObjectMember>{inner}</core:cityObjectMember></core:CityModel>'.encode()
ring = lambda tag, lat: f"<bldg:{tag}><gml:MultiSurface><gml:surfaceMember><gml:Polygon><gml:exterior><gml:LinearRing><gml:posList>{lat} 139.7 0 {lat} 139.701 0 {lat + 0.001} 139.701 0 {lat} 139.7 0</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon></gml:surfaceMember></gml:MultiSurface></bldg:{tag}>"
ground = lambda lat: f"<bldg:boundedBy><bldg:GroundSurface>{ring('lod2MultiSurface', lat)}</bldg:GroundSurface></bldg:boundedBy>"
got = plateau_buildings(gml(f'<bldg:Building><bldg:measuredHeight uom="m">12.5</bldg:measuredHeight>{ring("lod0RoofEdge", 35.1)}{ring("lod0FootPrint", 35.2)}{ground(35.3)}</bldg:Building>'))
assert [(b["height"], b["outline"][0]["latitude"]) for b in got] == [(12.5, 35.3)]
got = plateau_buildings(gml(f'<bldg:Building><bldg:measuredHeight uom="m">12.5</bldg:measuredHeight>{ring("lod0RoofEdge", 35.1)}{ring("lod0FootPrint", 35.2)}</bldg:Building>'))
assert [(b["height"], b["outline"][0]["latitude"]) for b in got] == [(12.5, 35.2)]
got = plateau_buildings(gml(f'<bldg:Building><bldg:measuredHeight uom="m">0</bldg:measuredHeight>{ring("lod0RoofEdge", 35.1)}'
                            f'<bldg:consistsOfBuildingPart><bldg:BuildingPart><bldg:measuredHeight uom="m">30</bldg:measuredHeight>{ring("lod0RoofEdge", 35.4)}</bldg:BuildingPart></bldg:consistsOfBuildingPart></bldg:Building>'))
assert [(b["height"], b.get("guessed"), b["outline"][0]["latitude"]) for b in got] == [(15.0, True, 35.1), (30.0, None, 35.4)]
# The rows: the catalogue read once a run per city code (Tokyo's 23 wards, Osaka's one), each mesh file downloaded once
# (gzip asked for, kept a year under its city code), a mesh no city lists empty.
tokyo, osaka = (next(b for b in CITY_BUILDINGS if b["city"] == c)["fetch"] for c in ("Tokyo", "Osaka"))
plateau_files = {"13113": {"53394505": "https://assets.example/13113/udx/bldg/53394505_bldg_6697_op.gml"},
                 "13101": {"53394509": "https://assets.example/13101/udx/bldg/53394509_bldg_6697_op.gml"},
                 "27100": {"51357309": "https://assets.example/27100/udx/bldg/51357309_bldg_6697_op.gml"}}
fixtures = {url: os.path.abspath(f"fixtures/plateau-{'osaka' if code == '27100' else 'tokyo'}-{mesh}.gml.gz")
            for code, files in plateau_files.items() for mesh, url in files.items()}
asked.clear(); fetched.clear()
def fake_get_json(url, data=None, waits=None):
    asked.append(url)
    code = url.rsplit("/", 1)[1]
    return {"cities": [{"cityCode": code, "year": 2025, "files": {"bldg": [{"code": m, "url": u} for m, u in plateau_files.get(code, {}).items()]}}]}
def fake_download(url, folder, max_days=6, headers=None):
    fetched.append((url, folder, max_days, (headers or {}).get("Accept-Encoding")))
    os.makedirs(folder, exist_ok=True)
    return shutil.copy(fixtures[url], os.path.join(folder, url.rsplit("/", 1)[1]))
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    patch(get_json=fake_get_json, download=fake_download)
    try:
        got = tokyo((35.668, 139.688, 35.6685, 139.6885))
        assert [(b["height"], len(b["outline"]), b["outline"][0]) for b in got] == [(66.2, 18, {"latitude": 35.668379, "longitude": 139.688166})]
        assert asked == [make_tiles.PLATEAU_INDEX.format(f"131{k:02d}") for k in range(1, 24)]
        assert fetched == [(plateau_files["13113"]["53394505"], os.path.join("extracts", "plateau", "13113"), 365, "gzip")]
        assert [(b["height"], b.get("guessed")) for b in tokyo((35.6745, 139.695, 35.6752, 139.697))] == [(14.2, None), (15.0, True)]
        assert [(b["height"], b.get("guessed"), len(b["outline"])) for b in tokyo((35.667, 139.738, 35.6745, 139.741))] == [(6.0, None, 4), (15.0, True, 5)]
        assert tokyo((35.70, 139.77, 35.701, 139.771)) == []   # a mesh no ward lists
        assert len(asked) == 23 and [f[0].rsplit("/", 1)[1][:8] for f in fetched] == ["53394505", "53394509"]   # once a run each
        got = osaka((34.5915, 135.4989, 34.5916, 135.4992))
        assert [(b["height"], b["outline"][0]) for b in got] == [(9.3, {"latitude": 34.591532, "longitude": 135.499073})]
        assert [(b["height"], b.get("guessed")) for b in osaka((34.5912, 135.4997, 34.5914, 135.4999))] == [(6.5, None), (15.0, True)]
        assert asked[23:] == [make_tiles.PLATEAU_INDEX.format("27100")] and fetched[2][1:] == (os.path.join("extracts", "plateau", "27100"), 365, "gzip")
    finally:
        os.chdir(here)
        patch(get_json=real_get_json, download=real_download)
        make_tiles._plateau.clear(); make_tiles._plateau_index.clear()
# Each box is its city's tiled area, the whole city since 2026-10-11 (Itabashi, outside the old core, is Tokyo's); past
# the 23 wards (Mitaka) and east of Osaka's city line (Higashiōsaka) the row answers nothing and the cell falls to OSM.
assert at(35.7015, 139.7395) == "Tokyo" and at(35.6938, 139.7034) == "Tokyo" and at(35.75, 139.70) == "Tokyo" and at(35.68, 139.55) == "OSM"
assert at(34.7050, 135.4970) == "Osaka" and at(34.6664, 135.5003) == "Osaka" and at(34.70, 135.62) == "OSM"
print("ok (PLATEAU rows)")
# 2026-10-05 rows, zipped Shapefiles (Buenos Aires, Milan, Rome). The projection, against PROJ (EPSG:7791 and 25833, to a mm):
# the Duomo and the Colosseum; a datum other than WGS84's realisations (Monte Mario, Gauss-Boaga) is refused.
import zipfile
from make_tiles import wkt_projection, to_tm, from_tm, SourceError, Shapefile
prj = lambda name: zipfile.ZipFile(f"fixtures/{name}").read(next(m for m in zipfile.ZipFile(f"fixtures/{name}").namelist() if m.endswith("UN_VOL.prj"))).decode()
milan_tm, rome_tm = wkt_projection(prj("milan-dbt.zip")), wkt_projection(prj("rome-dbgt.zip"))
assert all(abs(a - b) < 0.001 for a, b in zip(to_tm(milan_tm, 45.4642, 9.19), (514853.496, 5034536.796)))
assert all(abs(a - b) < 0.001 for a, b in zip(to_tm(rome_tm, 41.8902, 12.4922), (291945.994, 4640626.597)))
assert all(abs(a - b) < 1e-8 for a, b in zip(from_tm(rome_tm, 291945.994, 4640626.597), (41.8902, 12.4922)))
assert wkt_projection('GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]]]') is None
try:
    wkt_projection('PROJCS["Monte_Mario_Italy_1",GEOGCS["GCS_Monte_Mario",DATUM["D_Monte_Mario",SPHEROID["International_1924",6378388.0,297.0]]],'
                   'PROJECTION["Transverse_Mercator"],PARAMETER["Central_Meridian",9.0],UNIT["Meter",1.0]]')
    assert False
except SourceError: pass
# The rows, on a few real records of each file, zipped as served (the members in the zip's own folder, beside others):
# Milan's DBT, the Pirelli Tower (its main volume 125.5 m; a portico volume of 122.957 m from a raised base, 127.8 m from
# its building's ground; an underpass volume) and an underground volume far off, left out; Rome's DBGT, the Pantheon (46.1 m,
# one volume with a hole, which is left out) and an underpass volume whose building has no ground volume in the fixture
# (UN_VOL_AV stays); Buenos Aires' Tejido Urbano, two Retiro volumes, a sliver under 1 m², the Alvear Tower and the 830 m
# outlier (the guess).
# Palermo's Unità volumetriche, the Teatro Massimo's main volume, the Palazzo dei Normanni's tower and the 204.1 m outlier
# (the guess). Mississauga's Tile 72: Absolute World's towers (one solid each, on podiums), a solid with a vertex at
# z 0 (its base is BASEELEV), a gabled house (no flat roof: its outline at its ridge) and a Proposed one, left out.
MISSISSAUGA_72 = f"https://www.arcgis.com/sharing/rest/content/items/{make_tiles.MISSISSAUGA_ITEMS[72]}/data"
served = {make_tiles.MILAN_DBT: "milan-dbt.zip", make_tiles.LAZIO_DBGT: "rome-dbgt.zip", make_tiles.BUENOS_AIRES_TEJIDO: "buenos-aires-tejido.zip",
          make_tiles.PALERMO_CTC: "palermo-ctc.zip", MISSISSAUGA_72: "mississauga-tile72.zip"}
served = {url: open(f"fixtures/{name}", "rb").read() for url, name in served.items()}
ranges, tokens = [], []
def fake_request(self, start, end):
    ranges.append((self.url, self.headers.get("X-Auth")))
    body = served[self.url]
    return body[start:end + 1], f"bytes {start}-{min(end, len(body) - 1)}/{len(body)}"
def fake_get(url, data=None, parse=None, **k):
    if url.startswith(make_tiles.MISSISSAUGA_INDEX):   # tile 72's box, the only tile
        ring = [[-79.66, 43.58], [-79.60, 43.58], [-79.60, 43.61], [-79.66, 43.61], [-79.66, 43.58]]
        return parse(json.dumps({"features": [{"properties": {"OBJECTID_1": 10, "TileNum": 72},
                                               "geometry": {"type": "Polygon", "coordinates": [ring]}}]}).encode())
    tokens.append((url, data))
    return b"eyJ.eyJ.sig\n"
real_request, real_get = make_tiles.Ranged.request, make_tiles.get
rows = {b["city"]: b["fetch"] for b in CITY_BUILDINGS}
heights = lambda got: sorted((b["height"], b.get("guessed")) for b in got)
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    make_tiles.Ranged.request = fake_request; patch(get=fake_get)
    try:
        got = rows["Milan"]((45.4844, 9.2006, 45.4853, 9.2018))
        assert heights(got) == [(10.8, None), (10.8, None), (12.6, None), (125.5, None), (127.8, None)]
        assert max(got, key=lambda b: b["height"])["outline"][0] == {"latitude": 45.484538, "longitude": 9.200954}
        assert rows["Milan"]((45.4555, 9.1922, 45.4562, 9.1930)) == [] and rows["Milan"]((45.50, 9.10, 45.51, 9.11)) == []
        assert {u for u, _ in ranges} == {make_tiles.MILAN_DBT} and sorted(os.listdir("extracts/shapefile/milan")) == \
            ["UN_VOL.dbf", "UN_VOL.prj", "UN_VOL.shp", "UN_VOL.shx"]   # the layer's members only, once a run
        got = rows["Rome"]((41.8964, 12.4752, 41.8992, 12.4776))
        assert heights(got) == [(18.4, None), (19.5, None), (32.2, None), (46.1, None)]   # four volumes, four outlines: no hole
        assert tokens == [("https://geoportale.regione.lazio.it/cartografia/api/login", b"{}")]
        assert {h for u, h in ranges if u == make_tiles.LAZIO_DBGT} == {"eyJ.eyJ.sig"}   # every range request carries the token
        assert heights(rows["Buenos Aires"]((-34.5856, -58.3794, -34.5850, -58.3786))) == [(2.3, None), (14.2, None)]
        assert rows["Buenos Aires"]((-34.584935, -58.378910, -34.584905, -58.378885)) == []   # a 5.5 m sliver of 0.1 m², left out
        assert heights(rows["Buenos Aires"]((-34.6560, -58.3958, -34.6553, -58.3950))) == [(15.0, True)]   # 830 m: the guess
        assert heights(rows["Buenos Aires"]((-34.6126, -58.3606, -34.6122, -58.3600))) == [(221.4, None)]
        assert heights(rows["Palermo"]((38.1198, 13.3569, 38.1202, 13.3573))) == [(46.6, None)]   # Teatro Massimo
        assert heights(rows["Palermo"]((38.1112, 13.3530, 38.1115, 13.3533))) == [(41.0, None)]   # Palazzo dei Normanni
        assert heights(rows["Palermo"]((38.1503, 13.3702, 38.1506, 13.3706))) == [(15.0, True)]   # 204.1 m: the guess
        # Absolute World: 60 Absolute Ave's two flat roofs, 4033 Hurontario St's tower and its podium's two levels.
        assert heights(rows["Mississauga"]((43.5935, -79.6375, 43.5955, -79.6340))) == \
            [(10.1, None), (14.1, None), (162.1, None), (169.3, None), (179.3, None)]
        assert heights(rows["Mississauga"]((43.5836, -79.6190, 43.5839, -79.6186))) == [(15.2, None)]   # a z 0 vertex
        assert heights(rows["Mississauga"]((43.5972, -79.6115, 43.5975, -79.6111))) == [(4.8, None)]    # gabled
        assert rows["Mississauga"]((43.5857, -79.6201, 43.5861, -79.6197)) == []                        # Proposed
        assert sorted(os.listdir("extracts/shapefile/mississauga")) == ["Tile72.dbf", "Tile72.prj", "Tile72.shp", "Tile72.shx"]
        asked = len(ranges)
        make_tiles._shapefiles.clear()   # a new run: the members kept on disk are read again, not fetched
        assert heights(rows["Buenos Aires"]((-34.5856, -58.3794, -34.5850, -58.3786))) == [(2.3, None), (14.2, None)] and len(ranges) == asked
    finally:
        os.chdir(here)
        make_tiles.Ranged.request = real_request; patch(get=real_get)
        make_tiles._shapefiles.clear(); make_tiles._mississauga.clear()
# A server answering a range with the whole file is refused, not read as the zip's tail.
class Whole:
    status, headers = 200, {}
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return b""
real_urlopen = make_tiles.urllib.request.urlopen
make_tiles.urllib.request.urlopen = lambda *a, **k: Whole()
try:
    make_tiles.Ranged("https://example.org/a.zip", {})
    assert False
except SourceError as e: assert "no range support" in str(e)
finally: make_tiles.urllib.request.urlopen = real_urlopen
# Each row held to its municipality: past General Paz (Vicente López), Sesto San Giovanni and Corsico, the Vatican.
assert at(-34.5851, -58.3792) == "Buenos Aires" and at(-34.5400, -58.4900) == "OSM"
assert at(45.4848, 9.2016) == "Milan" and at(45.5400, 9.2300) != "Milan" and at(45.4400, 9.1000) != "Milan"
# Each box the whole city since 2026-10-11: Villa Lugano and Gratosoglio, outside the old cores, are the cities' own.
assert at(-34.6800, -58.4700) == "Buenos Aires" and at(45.4100, 9.1750) == "Milan"
assert at(41.8986, 12.4769) == "Rome" and at(41.9029, 12.4534) == "OSM"
# Rome whole since 2026-10-15: Ostia, outside the old core, is Rome's own.
assert at(41.7350, 12.2900) == "Rome"
print("ok (Shapefile rows)")
# Streets: the kept ways, simplified, cut at the cells' edges, written in 1e-5° steps.
from make_tiles import street_kind, simplified, clipped, street_line, street_tiles, entry_layers, Cell
assert street_kind({"highway": "primary"}) == 1 and street_kind({"highway": "residential"}) == 2
assert street_kind({"highway": "pedestrian"}) == 3 and street_kind({"highway": "living_street"}) == 3
assert street_kind({"highway": "service"}) == 2 and street_kind({"highway": "service", "service": "alley"}) == 2
for out in ({"highway": "motorway"}, {"highway": "motorway_link"}, {"highway": "trunk_link"}, {"highway": "footway"},
            {"highway": "path"}, {"highway": "track"}, {"highway": "cycleway"}, {"highway": "steps"}, {"amenity": "bar"},
            {"highway": "primary", "tunnel": "yes"}, {"highway": "secondary", "tunnel": "building_passage"},
            {"highway": "trunk", "motorroad": "yes"}, {"highway": "pedestrian", "area": "yes"},
            {"highway": "service", "access": "private"}, {"highway": "residential", "access": "no"},
            {"highway": "service", "service": "driveway"}, {"highway": "service", "service": "parking_aisle"}):
    assert street_kind(out) is None, out
assert street_kind({"highway": "primary", "tunnel": "no"}) == 1 and street_kind({"highway": "residential", "bridge": "yes"}) == 2
assert street_kind({"highway": "residential", "access": "private", "foot": "yes"}) == 2   # a gated street open on foot
# Douglas–Peucker: a 1 m kink goes, a 10 m one stays, the ends always stay.
import math
dlon = 1 / (111_320 * math.cos(math.radians(48.87)))
line = [(48.87, 2.33), (48.87 + 1 / 111_320, 2.33 + 50 * dlon), (48.87, 2.33 + 100 * dlon)]
assert simplified(line) == [line[0], line[2]]
line[1] = (48.87 + 10 / 111_320, line[1][1])
assert simplified(line) == line and simplified(line[:2]) == line[:2]
# Liang–Barsky: a line in and out of a rect comes back as the pieces inside, cut on the edges.
rect = (0, 0, 1, 1)
assert clipped([(0.5, -1), (0.5, 2)], rect) == [[(0.5, 0), (0.5, 1)]]
assert clipped([(0.5, 0.5), (0.5, 0.8)], rect) == [[(0.5, 0.5), (0.5, 0.8)]]
assert clipped([(2, 2), (3, 3)], rect) == []
assert clipped([(0.5, 0.5), (0.5, 1.5), (0.6, 1.5), (0.6, 0.5)], rect) == [[(0.5, 0.5), (0.5, 1)], [(0.6, 1), (0.6, 0.5)]]   # out and back in
assert clipped([(0.2, 0.2), (0.4, 0.4), (0.6, 0.2)], rect) == [[(0.2, 0.2), (0.4, 0.4), (0.6, 0.2)]]   # one piece while inside
# A street's array: the first point from the key's corner, then deltas; a piece that rounds to one point is dropped.
assert street_line(2, [(48.87, 2.32656), (48.86967, 2.32644)], "24434,1163") == [2, 200, 56, -33, -12]
assert street_line(1, [(48.869, 2.327), (48.869000001, 2.327000001)], "24434,1163") is None
assert street_line(2, [(-0.001, -0.001), (-0.0015, -0.001)], "0,0") == [2, -100, -100, -50, 0]   # key 0 spans both sides
# Two cells cut a street at the same rounded point, each from its own corner, so the reader joins them exactly.
west, east = Cell(24434, 1163), Cell(24434, 1164)
tiles = street_tiles([west, east], [(1, [(48.8690, 2.3270), (48.8692, 2.3290)], "")])
(w,), (e,) = tiles[west.key], tiles[east.key]
def absolute(row, key):
    ky, kx = map(int, key.split(","))
    y, x, out = row[1] + ky * 200, row[2] + kx * 200, []
    out.append((y, x))
    for i in range(3, len(row), 2):
        y += row[i]; x += row[i + 1]; out.append((y, x))
    return out
assert absolute(w, west.key)[-1] == absolute(e, east.key)[0] == (4886910, 232800), (w, e)
assert absolute(w, west.key)[0] == (4886900, 232700) and absolute(e, east.key)[-1] == (4886920, 232900)
assert street_tiles([west], []) == {west.key: []}   # a cell with no street is an empty tile, not a missing one
# A named way carries its name after the kind, in every cell it crosses; an unnamed one is written as before.
tiles = street_tiles([west, east], [(2, [(48.8690, 2.3270), (48.8692, 2.3290)], "Rue de Grenelle")])
assert [row[:2] for row in tiles[west.key] + tiles[east.key]] == [[2, "Rue de Grenelle"]] * 2
assert street_line(2, [(48.87, 2.32656), (48.86967, 2.32644)], "24434,1163", name="Rue X") == [2, "Rue X", 200, 56, -33, -12]
# numbers/: per named street of a cell, [name, lowest, highest] from the addresses inside it, sorted by name.
from make_tiles import street_key, house_numbers, interpolation, interpolated, number_rows
assert street_key("Rue de l’Échaudé") == street_key("RUE DE L'ECHAUDE") == street_key("rue  de l'échaudé ") == "rue de lechaude"
assert street_key("St Mary's Road") == street_key("St Marys Road") and street_key("Straße") == "strasse"
assert street_key("Rue Dupont") != street_key("Rue Dupond")
assert house_numbers("12") == [12] and house_numbers("12bis") == [12] and house_numbers("12 ter") == [12] and house_numbers("7B") == [7]
assert house_numbers("12-14") == [12] and house_numbers("12;14") == [12, 14] and house_numbers("3, 5") == [3, 5]
assert house_numbers("A3") == house_numbers("Flat 2") == house_numbers("") == house_numbers("0") == house_numbers("123456") == []
grenelle = [(2, [(48.8690, 2.3270), (48.8692, 2.3290)], "Rue de Grenelle"), (2, [(48.8691, 2.3271), (48.8691, 2.3279)], "Rue Vide")]
tiles = street_tiles([west, east], grenelle)
points = [(48.8691, 2.3272, "rue de GRENELLE", 105), (48.8691, 2.3275, "Rue de Grenelle", 121),   # west cell, matched across case
          (48.8691, 2.3276, "Rue de Grenelle", 112), (48.8691, 2.3277, "Rue de Grenelle", 112),
          (48.8691, 2.3285, "Rue de Grenelle", 7),     # east cell: one number only, no row
          (48.8691, 2.3273, "Rue Vide", 3), (48.8691, 2.3274, "Rue Vide", 3),   # the same number twice is one: no row
          (48.8691, 2.3278, "Rue Ailleurs", 1), (48.8691, 2.3278, "Rue Ailleurs", 9),   # no way of that name in the cell
          (48.8800, 2.3272, "Rue de Grenelle", 999)]   # another cell's, outside the block
rows = number_rows(tiles, points, [])
assert rows == {west.key: [["Rue de Grenelle", 105, 121]], east.key: []}, rows
assert number_rows(tiles, [], []) == {west.key: [], east.key: []}
assert number_rows(street_tiles([west], [(2, [(48.8690, 2.3270), (48.8692, 2.3290)], "")]), points, []) == {west.key: []}   # unnamed ways get none
# "12bis" and "12 ter" are 12: with 14, a range; alone, one number and no row.
bis = [(48.8691, 2.3272, "Rue de Grenelle", x) for v in ("12bis", "12 ter", "14") for x in house_numbers(v)]
assert number_rows(tiles, bis, [])[west.key] == [["Rue de Grenelle", 12, 14]]
assert number_rows(tiles, bis[:2], [])[west.key] == []
# France's associatedStreet relations: each "house" member (node, building way) takes the relation's name.
from make_tiles import associated_streets
xml = """<osm><relation id="1"><member type="node" ref="10" role="house"/><member type="way" ref="20" role="house"/>
<member type="way" ref="30" role="street"/><tag k="type" v="associatedStreet"/><tag k="name" v="Rue de Grenelle"/></relation>
<relation id="2"><member type="node" ref="11" role="house"/><tag k="type" v="associatedStreet"/><tag k="addr:street" v="Rue X"/></relation>
<relation id="3"><member type="node" ref="12" role="house"/><tag k="type" v="multipolygon"/><tag k="name" v="Pas une rue"/></relation></osm>"""
assert associated_streets(xml) == {"n10": "Rue de Grenelle", "w20": "Rue de Grenelle", "n11": "Rue X"}
assert associated_streets("<osm/>") == {}
# An interpolation way: its two end nodes' numbers, its step, its street; the numbers between spaced along it.
ends = {(2.3272, 48.8691): ("Rue de Grenelle", [2]), (2.3284, 48.8691): ("Rue de Grenelle", [26]), (2.3, 48.8): ("", [])}
way = interpolation({"addr:interpolation": "even"}, [[2.3272, 48.8691], [2.3284, 48.8691]], ends)
assert way == ("Rue de Grenelle", [(48.8691, 2.3272), (48.8691, 2.3284)], 2, 26, 2), way
assert interpolation({"addr:interpolation": "alphabetic"}, [[2.3272, 48.8691], [2.3284, 48.8691]], ends) is None
assert interpolation({"addr:interpolation": "odd"}, [[2.3272, 48.8691], [2.3, 48.8]], ends) is None   # an end without a number
assert interpolation({"addr:interpolation": "3", "addr:street": "Rue X"}, [[2.3272, 48.8691], [2.3284, 48.8691]], ends)[::4] == ("Rue X", 3)
along = interpolated(*way[1:])
assert [n for _, _, n in along] == list(range(2, 27, 2)) and along[0][:2] == (48.8691, 2.3272) and abs(along[-1][1] - 2.3284) < 1e-9
assert abs(along[6][1] - 2.3278) < 1e-9   # 14, halfway
assert [n for _, _, n in interpolated(way[1][::-1], 26, 2, 2)][:2] == [26, 24]
# The way crosses 2.328: 2–16 in the west cell (16 at 2.3279), 18–26 in the east one.
rows = number_rows(tiles, [], [way])
assert rows == {west.key: [["Rue de Grenelle", 2, 16]], east.key: [["Rue de Grenelle", 18, 26]]}, rows
# Sorted by name, whatever the order of the ways in the tile.
two = street_tiles([west], [(2, [(48.8691, 2.3271), (48.8691, 2.3279)], "Rue Zola"), (2, [(48.8692, 2.3271), (48.8692, 2.3279)], "Avenue Bosquet")])
rows = number_rows(two, [(48.8691, 2.3272, "Rue Zola", 1), (48.8691, 2.3273, "Rue Zola", 9),
                         (48.8692, 2.3272, "Avenue Bosquet", 4), (48.8692, 2.3273, "Avenue Bosquet", 2)], [])
assert rows[west.key] == [["Avenue Bosquet", 2, 4], ["Rue Zola", 1, 9]], rows
# A stray top (a flat number as the house number) is cut; a real spread is kept, and so is a short street.
from make_tiles import trimmed_high
assert trimmed_high({48, 52, 60, 2213}) == [48, 52, 60] and trimmed_high([1, 3, 2213, 9000]) == [1, 3]
assert trimmed_high([3, 40]) == [3, 40] and trimmed_high([1, 4]) == [1, 4] and trimmed_high([150, 420]) == [150, 420]
assert trimmed_high([7, 7]) == [7] and trimmed_high([]) == []
# A grid city's cell across its numbering origin: the 100 block's door is real (#76).
assert trimmed_high([40, 150]) == [40, 150] and trimmed_high([20, 40, 150]) == [20, 40, 150]
camden = [(48.8691, 2.3272, "Rue de Grenelle", x) for x in (48, 62, 2213)]
assert number_rows(tiles, camden, [])[west.key] == [["Rue de Grenelle", 48, 62]]
assert number_rows(tiles, camden[::2], [])[west.key] == [], "48 and 2213 alone: one number left, no row"
# do_streets: streets/ exactly as before (no range in it), numbers/ beside it, no numbers/ file for a cell with none.
import os, tempfile, make_tiles
from make_tiles import do_streets
saved = make_tiles.osm_streets, make_tiles.osm_addresses
patch(osm_streets=lambda rect: grenelle, osm_addresses=lambda rect: (points, []))
with tempfile.TemporaryDirectory() as out:
    os.makedirs(os.path.join(out, "numbers")); open(os.path.join(out, "numbers", east.key + ".json"), "w").write("[]")   # an earlier run's
    failures = []
    do_streets([west, east], out, failures)
    read_json = lambda *p: json.load(open(os.path.join(out, *p)))
    assert failures == [] and read_json("streets", west.key + ".json") == street_tiles([west], grenelle)[west.key]
    assert read_json("streets", east.key + ".json") == street_tiles([east], grenelle)[east.key]
    assert read_json("numbers", west.key + ".json") == [["Rue de Grenelle", 105, 121]]
    assert not os.path.exists(os.path.join(out, "numbers", east.key + ".json"))
patch(osm_streets=saved[0], osm_addresses=saved[1])
from storage import LAYER_SCALE
assert LAYER_SCALE["numbers"] == LAYER_SCALE["streets"]
# streets/ only for the areas flagged "streets": true; every other layer as asked.
assert entry_layers({"city": "Paris", "streets": True}, ["venues", "streets"]) == ["venues", "streets"]
assert entry_layers({"city": "Rouen"}, ["venues", "streets"]) == ["venues"]
assert entry_layers({"city": "Rouen", "streets": "yes"}, ["streets"]) == []
print("ok (streets)")
# streets-main/: the same arrays on ~4 km cells, 1e-4° steps from key / 25; the main kinds only.
from make_tiles import MAIN, MAIN_UNIT, MAIN_STREETS, distinct_places, osm_places
assert street_line(1, [(48.88, 2.32), (48.8812, 2.3234)], "1222,58", MAIN, MAIN_UNIT) == [1, 0, 0, 12, 34]
west, east = Cell(1221, 57, MAIN), Cell(1221, 58, MAIN)
tiles = street_tiles([west, east], [(1, [(48.86, 2.31), (48.862, 2.33)], "Boulevard")], MAIN, MAIN_UNIT, named=False)
(w,), (e,) = tiles[west.key], tiles[east.key]
assert w == [1, 200, 300, 10, 100] and e == [1, 210, 0, 10, 100]   # streets-main/ unnamed   # they meet at 48.861°, 2.32°: the west cell's 400, the east's 0
assert set(MAIN_STREETS) == {"trunk", "primary", "secondary", "tertiary"}
# places/: each place once (a node and its area), by the key of its ~4 km cell.
twins = [{"name": "Le Marais", "kind": "suburb", "coordinate": {"latitude": 48.859, "longitude": 2.360}},
         {"name": "Le Marais", "kind": "suburb", "coordinate": {"latitude": 48.858, "longitude": 2.362}},
         {"name": "Le Marais", "kind": "neighbourhood", "coordinate": {"latitude": 45.0, "longitude": 5.0}},   # a namesake far off
         {"name": "Belleville", "kind": "quarter", "coordinate": {"latitude": 48.872, "longitude": 2.384}}]
assert distinct_places(twins) == [twins[0], twins[2], twins[3]]
class FakeOSM:
    def places(self): return twins
import builder.extract; real_osm = builder.extract._osm; patch(_osm=FakeOSM())
assert [p["name"] for p in osm_places(Cell(1221, 59, MAIN))] == ["Le Marais", "Le Marais", "Belleville"]
assert osm_places(Cell(1221, 58, MAIN)) == []
patch(_osm=real_osm)
# places/ levels: each place with the admin_level of the boundary relation it is or stands for (2026-10-06).
from make_tiles import place_key, place_levels, OSM
assert place_key("Quartier de la Goutte-d'Or") == place_key("La Goutte d’Or") == "GOUTTE D OR"
assert place_key("Quartier du Mail") == "MAIL" and place_key("Les Halles") == "HALLES" and place_key("Le Marais") == "MARAIS"
assert place_key("La Défense") == "DEFENSE" and place_key("Les") == "LES"   # nothing but a lead word: kept whole
def ring(s, w, n, e): return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}
def place(osm, name, kind, lat, lon): return {"name": name, "kind": kind, "coordinate": {"latitude": lat, "longitude": lon}, "osm": osm}
def bound(id, name, level, geometry=None, labels=(), centres=(), place=None):
    return {"id": id, "name": name, "admin_level": level, "place": place, "labels": set(labels), "centres": set(centres), "geometry": geometry}
seventeenth = bound("r9519", "Paris 17e Arrondissement", 9, ring(48.87, 2.28, 48.90, 2.33), centres={"n1"})
batignolles = bound("r2", "Quartier des Batignolles", 10, ring(48.88, 2.31, 48.89, 2.33))
places = [place("n1", "17e Arrondissement", "suburb", 48.887, 2.306),          # the arrondissement's admin_centre, its name inside the relation's
          place("n2", "Batignolles", "suburb", 48.885, 2.320),                 # inside the quartier under its name, "Quartier des" aside
          place("n3", "Batignolles", "suburb", 45.0, 5.0),                     # the same name outside it: no level
          place("n4", "Square des Batignolles", "neighbourhood", 48.884, 2.318)]
out = place_levels(places, [seventeenth, batignolles])
assert [p.get("admin_level") for p in out] == [9, 10, None, None], out
assert all("osm" not in p for p in out) and out[0] == {"name": "17e Arrondissement", "kind": "suburb",
                                                     "coordinate": {"latitude": 48.887, "longitude": 2.306}, "admin_level": 9}
# An admin_centre whose name the relation's does not hold is the seat, not the unit; a label node is the unit whatever its name.
seat = bound("r3", "Quartier X", 10, ring(0, 0, 1, 1), centres={"n5"})
labelled = bound("r4", "Quartier du Faubourg-du-Roule", 10, ring(0, 0, 1, 1), labels={"n6"})
out = place_levels([place("n5", "Old Town", "suburb", 0.5, 0.5), place("n6", "Faubourg Saint-Honoré", "quarter", 0.5, 0.5)], [seat, labelled])
assert [(p["name"], p.get("admin_level")) for p in out] == [("Old Town", None), ("Faubourg Saint-Honoré", 10), ("Quartier X", 10)], out   # r4 has its place, r3 none
# A municipality's admin_centre is its seat whatever the names: London's suburb Hackney is not the borough.
hackney = bound("r5", "London Borough of Hackney", 8, ring(51.5, -0.1, 51.6, 0), centres={"n9"})
assert "admin_level" not in place_levels([place("n9", "Hackney", "suburb", 51.545, -0.055)], [hackney])[0]
# The deepest level wins when a place stands for two boundaries.
out = place_levels([place("n7", "Centre", "suburb", 0.5, 0.5)], [bound("r5", "Centre", 9, ring(0, 0, 1, 1)), bound("r6", "Centre", 10, ring(0, 0, 1, 1))])
assert [p["admin_level"] for p in out] == [10], out
# A relation that is a place itself takes its own level; it gives way to its admin_centre node when that is a place too.
r13 = bound("r9530", "Paris 13e Arrondissement", 9, ring(48.81, 2.34, 48.84, 2.39), centres={"n8"}, place="suburb")
gaillon = bound("r2189366", "Gaillon", 10, ring(48.867, 2.332, 48.871, 2.337), place="quarter")
out = place_levels([place("n8", "13e Arrondissement", "suburb", 48.83, 2.36), place("r9530", "Paris 13e Arrondissement", "suburb", 48.828, 2.362),
                    place("r2189366", "Gaillon", "quarter", 48.869, 2.335)], [r13, gaillon])
assert [(p["name"], p["admin_level"]) for p in out] == [("13e Arrondissement", 9), ("Gaillon", 10)], out
# name:en rides along as "name_en" where it exists and differs from the name; a boundary added as a place carries its own (2026-10-09).
from make_tiles import english
assert english({"name": "恵比寿"}, " Ebisu ") == {"name": "恵比寿", "name_en": "Ebisu"}
assert english({"name": "Soho"}, "Soho") == {"name": "Soho"} and english({"name": "Soho"}, None) == {"name": "Soho"}
ebisu = english(place("n10", "恵比寿", "quarter", 35.646, 139.710), "Ebisu")
daiba = dict(bound("r12", "台場一丁目", 10, ring(35.62, 139.77, 35.63, 139.78)), name_en="Daiba 1-chome")
out = place_levels([ebisu], [daiba])
assert [(p["name"], p.get("name_en")) for p in out] == [("恵比寿", "Ebisu"), ("台場一丁目", "Daiba 1-chome")], out
# A boundary at admin_level 9 or 10 that no place matched is added at its ring's mean vertex, of the kind its level stands for
# (its own place tag when it has one); not one at another level, nor one whose ring is not whole in the extract.
out = place_levels([], [bound("r7", "Quartier de la Muette", 10, ring(48.85, 2.26, 48.87, 2.28)),
                        bound("r8", "Paris 16e Arrondissement", 9, ring(48.83, 2.22, 48.88, 2.30)),
                        bound("r9", "Petit Quartier", 10, ring(0, 0, 0.002, 0.002), place="neighbourhood"),
                        bound("r10", "City of Westminster", 8, ring(51.49, -0.19, 51.53, -0.11)),
                        bound("r11", "Quartier Notre-Dame", 10, None)])
assert [(p["name"], p["kind"], p["admin_level"]) for p in out] == \
    [("Quartier de la Muette", "quarter", 10), ("Paris 16e Arrondissement", "suburb", 9), ("Petit Quartier", "neighbourhood", 10)], out
assert out[0]["coordinate"] == {"latitude": 48.858, "longitude": 2.268}   # the mean of the ring's 5 vertices, the closing one counted, as for a place's area
# OSM.boundaries(): the relations osmium prints, their label and admin_centre nodes by role, their rings by relation id.
real_osmium, real_features = make_tiles.osmium, make_tiles.features
patch(osmium=lambda *a: """<osm><relation id="9519"><member type="node" ref="1" role="admin_centre"/><member type="node" ref="2" role="label"/>
  <member type="way" ref="3" role="outer"/><member type="node" ref="4" role="subarea"/>
  <tag k="boundary" v="administrative"/><tag k="admin_level" v="9"/><tag k="name" v="Paris 17e Arrondissement"/></relation>
  <relation id="5"><tag k="boundary" v="administrative"/><tag k="admin_level" v="9"/></relation>
  <relation id="6"><tag k="boundary" v="administrative"/><tag k="admin_level" v="yes"/><tag k="name" v="X"/></relation>
  <relation id="7"><tag k="boundary" v="political"/><tag k="admin_level" v="10"/><tag k="name" v="Ward"/></relation></osm>""")
patch(features=lambda pbf, kinds="point,polygon", ids=False: iter([{"properties": {"@type": "relation", "@id": 9519}, "geometry": ring(0, 0, 1, 1)},
                                                                         {"properties": {"@type": "way", "@id": 9519}, "geometry": ring(5, 5, 6, 6)}]))
fake = OSM.__new__(OSM); fake.admin = "admin.pbf"
assert fake.boundaries() == [{"id": "r9519", "name": "Paris 17e Arrondissement", "name_en": None, "admin_level": 9, "place": None,
                              "labels": {"n2"}, "centres": {"n1"}, "geometry": ring(0, 0, 1, 1)}], fake.boundaries()
patch(osmium=real_osmium, features=real_features)
# The three layers follow the same flag.
assert entry_layers({"city": "Rouen"}, ["venues", "streets-main", "places"]) == ["venues"]
assert entry_layers({"city": "Paris", "streets": True}, ["streets-main", "places"]) == ["streets-main", "places"]
print("ok (streets-main, places)")
# buildings-v2/ (--buildings-v2): integer deltas in 1e-5° steps from the key's corner, heights in 0.5 m steps, null for the guess.
import gzip, json, os, tempfile
from make_tiles import compact_building, compact_buildings, BUILDING_UNIT, building, Cell
def expand(row, key):
    """The reader's side: [height, y0, x0, dy, dx, …] back to (height, [(lat, lon)]), the ring open."""
    ky, kx = map(int, key.split(","))
    y, x = row[1] + ky * 200, row[2] + kx * 200
    ring = [(y, x)]
    for i in range(3, len(row), 2):
        y += row[i]; x += row[i + 1]; ring.append((y, x))
    return row[0], [(a / BUILDING_UNIT, o / BUILDING_UNIT) for a, o in ring]
pt = lambda lat, lon: {"latitude": lat, "longitude": lon}
square = [pt(48.871, 2.331), pt(48.871, 2.33112), pt(48.87108, 2.33112), pt(48.87108, 2.331), pt(48.871, 2.331)]
assert compact_building(building(square, 22.4), "24435,1165") == [22.5, 100, 100, 0, 12, 8, 0, 0, -12]   # closing vertex dropped
assert compact_building(building(square), "24435,1165")[0] is None                                       # the 15 m guess
# A local estimate is written in quarter steps (x.25, x.75), which no measured height (whole half metres) takes; the reader
# tells it from a measurement by that alone (guessed_height); the 15 m guess stays null, so older tiles read as they did.
from make_tiles import guessed_height
assert [compact_building(dict(building(square), height=h), "24435,1165")[0] for h in (9.0, 9.4, 9.6, 15.0)] == [9.25, 9.25, 9.75, None]
assert [guessed_height(h) for h in (None, 9.25, 9.75, 9, 9.5, 15)] == [True, True, True, False, False, False]
assert compact_building(building(square, 22.2), "24435,1165")[0] == 22 and compact_building(building(square, 22.3), "24435,1165")[0] == 22.5
assert compact_building(building([pt(48.871, 2.331), pt(48.871000001, 2.331), pt(48.871, 2.3310004)]), "24435,1165") is None   # under a step: gone
assert compact_building(building([pt(-33.871, 151.2), pt(-33.871, 151.2001), pt(-33.8711, 151.2001)], 9), "-16935,75600")[1:3] == [-100, 0]   # from key / 500, so a negative key's cell lies below it
# Two buildings sharing a wall keep sharing it: absolute coordinates are rounded before the deltas.
left = building([pt(48.8710031, 2.3310049), pt(48.8710031, 2.3311), pt(48.871077, 2.3311), pt(48.871077, 2.3310049)], 10)
right = building([pt(48.8710031, 2.3311), pt(48.8710031, 2.33121), pt(48.871077, 2.33121), pt(48.871077, 2.3311)], 12)
(_, l), (_, r) = (expand(compact_building(b, "24435,1165"), "24435,1165") for b in (left, right))
assert {l[1], l[2]} == {r[0], r[3]}, (l, r)
# A real tile (committed, built off GitHub): every vertex within half a step, every height within 0.25 m, under half the gzipped bytes.
key = sorted(os.listdir("tiles/buildings"), key=lambda k: -os.path.getsize(os.path.join("tiles/buildings", k)))[0][:-5]
items = json.load(open(f"tiles/buildings/{key}.json"))
rows = compact_buildings(items, key)
assert len(rows) >= 0.99 * len(items), (len(rows), len(items))   # Palma's cadastre slivers under a step: 0.3% of footprints, 0.002% of their area
kept = [b for b in items if compact_building(b, key)]
for b, row in zip(kept, rows):
    h, ring = expand(row, key)
    assert guessed_height(h) == bool(b.get("guessed")) and (h is None or abs(h - b["height"]) <= 0.25)
    original = b["outline"][:-1] if b["outline"][0] == b["outline"][-1] else b["outline"]
    assert len(ring) <= len(original)
    for lat, lon in ring:
        assert any(abs(lat - p["latitude"]) <= 0.5 / BUILDING_UNIT + 1e-9 and abs(lon - p["longitude"]) <= 0.5 / BUILDING_UNIT + 1e-9 for p in original)
dump = lambda x: gzip.compress(json.dumps(x, separators=(",", ":")).encode(), 9, mtime=0)
assert len(dump(rows)) < len(dump(items)) / 2, (len(dump(rows)), len(dump(items)))
# buildings-v2/ beside buildings/, from the same items.
with tempfile.TemporaryDirectory() as out:
    cell = Cell(22213, 13051)   # Bucharest: OSM
    make_tiles.FETCH_BUILDINGS["OSM"] = lambda r: [building([pt(cell.lat, cell.lon), pt(cell.lat, cell.lon + 1e-4), pt(cell.lat + 1e-4, cell.lon)], 9)]
    do_buildings([cell], out, [])
    assert read(path(out, "buildings-v2", cell)) == compact_buildings(read(path(out, "buildings", cell)), cell.key) and read(path(out, "buildings-v2", cell))
print("ok (buildings-v2)")
# repo_upload's converter (buildings_v2.py): committed Tel Aviv tiles, written as the generator writes them, every
# footprint back within half a step; a tile that does not read is skipped, not written empty.
import shutil
from buildings_v2 import convert
with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as dst:
    tel_aviv = [n for n in sorted(os.listdir("tiles/buildings")) if n.startswith("1604")][:2]
    assert len(tel_aviv) == 2, tel_aviv
    for name in tel_aviv: shutil.copy(os.path.join("tiles/buildings", name), src)
    open(os.path.join(src, "1,1.json"), "w").write("{broken")
    assert convert(src, dst) == 2 and sorted(os.listdir(dst)) == tel_aviv
    for name in tel_aviv:
        key, items = name[:-5], read(os.path.join(src, name))
        rows = read(os.path.join(dst, name))
        assert rows == compact_buildings(items, key) and len(rows) >= 0.99 * len(items), (key, len(rows), len(items))
        for b, row in zip([b for b in items if compact_building(b, key)], rows):
            h, ring = expand(row, key)
            assert (h is None) == bool(b.get("guessed")) and (h is None or abs(h - b["height"]) <= 0.25)
            for lat, lon in ring:
                assert any(abs(lat - p["latitude"]) <= 1e-5 and abs(lon - p["longitude"]) <= 1e-5 for p in b["outline"])
print("ok (buildings-v2, committed tiles)")

# A body cut short (http.client ends it without an error) is retried, not kept: Gijón's extract, 2026-10-07.
import io, tempfile, urllib.request, make_tiles
class Answer(io.BytesIO):
    def __init__(self, body, length): super().__init__(body); self.headers = {"Content-Length": str(length)}
answers, real_urlopen, real_sleep = [Answer(b"PBF", 6), Answer(b"PBFPBF", 6)], urllib.request.urlopen, make_tiles.time.sleep
urllib.request.urlopen, make_tiles.time.sleep = lambda request, timeout: answers.pop(0), lambda s: None
try:
    with tempfile.TemporaryDirectory() as folder:
        with open(make_tiles.download("https://example.org/x.osm.pbf", folder), "rb") as f: assert f.read() == b"PBFPBF"
        assert not answers
finally:
    urllib.request.urlopen, make_tiles.time.sleep = real_urlopen, real_sleep
print("ok (download, short body)")

# With the store's listing, the blocks it lacks are built first (London, 2026-10-07: a rerun cut at the same
# 290 minutes reaches the 13,904 cells the first run did not); without one, key order as before.
from make_tiles import Cell, blocks, build_order
cells = [Cell(y, x) for y in range(10) for x in range(10)]
ordered = blocks(cells, 5)
assert build_order(cells, 5, ["buildings"]) == ordered
patch(LISTED={f"tiles/buildings-v2/{c.key}.json" for c in cells} - {"tiles/buildings-v2/9,9.json"})   # the store holds no buildings/ since 2026-10-08
assert build_order(cells, 5, ["buildings"]) == [ordered[-1]] + ordered[:-1]
assert build_order(cells, 5, ["terraces-v2"]) == ordered   # no terraces-v2/ listed at all: every block, key order
patch(LISTED=None)
print("ok (build order)")

# A run fails past 5 % of its cells failed (Genoa's 2,472 of 3,204 and Gijón's 1,536 of 1,536 on 2026-10-07); five in a
# hundred do not, nor does a run with no cell.
from make_tiles import short
assert short(2472, 3204) and short(1536, 1536) and short(6, 100)
assert not short(5, 100) and not short(1, 100) and not short(0, 0)
print("ok (short run)")

# The buildings gate judges the cells that needed buildings (Sefton, 2026-12-11: 45 of 5,305 cells asked, all 45 lost,
# green under short() alone); every one lost fails however few, five in a hundred do not, none asked never does.
from make_tiles import buildings_short
assert not short(45, 5305) and buildings_short(45, 45)
assert buildings_short(1, 1) and buildings_short(6, 100)
assert not buildings_short(5, 100) and not buildings_short(0, 45) and not buildings_short(0, 0)
# And the job turns red with Sefton's numbers: run() fakes them, main() exits 1.
import sys, tempfile
import make_tiles
_run, make_tiles.run = make_tiles.run, lambda label, *a, **k: (5305, [(f"0,{i}", "buildings", "environment.data.gov.uk: HTTP 429") for i in range(45)], (45, 45))
_argv, sys.argv = sys.argv, ["make_tiles.py", "--city", "Sefton", "--lat", "53.5", "--lon", "-3.0", "--out", tempfile.mkdtemp()]
try:
    make_tiles.main(); raise AssertionError("Sefton's run stayed green")
except SystemExit as e:
    assert e.code == 1
finally:
    make_tiles.run, sys.argv = _run, _argv
# Without OpenStreetMap run() still answers the three values main() reads (Alexandria, 2026-12-11: a ValueError).
# Offline: extract_of (the Sefton fix, 8f84958) reads Geofabrik's index before geofabrik(), so it is stubbed too,
# or the test waits on Geofabrik's retries and the job's 300 s limit (2026-12-13: every Tiles run failed its tests).
_geofabrik, make_tiles.geofabrik = make_tiles.geofabrik, lambda *a, **k: (_ for _ in ()).throw(make_tiles.SourceError("refused"))
_extract_of, make_tiles.extract_of = make_tiles.extract_of, lambda *a, **k: "https://example.invalid/nowhere.osm.pbf"
try:
    n, failed, gate = make_tiles.run("Nowhere", (48.85, 2.34, 48.851, 2.341), tempfile.mkdtemp(), 4, ["buildings"], tempfile.mkdtemp())
    assert n == len(failed) > 0 and gate == (0, 0), (n, len(failed), gate)
finally:
    make_tiles.geofabrik, make_tiles.extract_of = _geofabrik, _extract_of
print("ok (buildings gate)")

# boundaries/ (2026-10-10): neighbourhood outlines on places/'s 1/25° cells, rings as buildings-v2/'s from key / 25.
import shapely
from make_tiles import area_rings, area_tiles, simplified_coverage, titled, roman_part, logical_hebrew, BOUNDARY_UNIT, MAIN

def decoded(polygons, key):
    """area_rings() undone: [[[(lat, lon), …] per ring] per polygon]."""
    ky, kx = map(int, key.split(","))
    out = []
    for polygon in polygons:
        rings = []
        for flat in polygon:
            y, x = flat[0] + ky * (BOUNDARY_UNIT // MAIN), flat[1] + kx * (BOUNDARY_UNIT // MAIN)
            ring = [(y, x)]
            for k in range(2, len(flat), 2):
                y, x = y + flat[k], x + flat[k + 1]
                ring.append((y, x))
            rings.append([(a / BOUNDARY_UNIT, b / BOUNDARY_UNIT) for a, b in ring])
        out.append(rings)
    return out

# Delta encoding round trip: the open ring, every vertex rounded to 1e-5°, from the cell's corner (key / 25),
# even for a vertex below or left of it (a polygon reaching out of its cell).
square = shapely.Polygon([(2.35, 48.85), (2.3612345, 48.85), (2.3612345, 48.8601), (2.35, 48.8601)])
rings = area_rings(square, "1221,58")
assert len(rings) == 1 and len(rings[0]) == 1 and len(rings[0][0]) == 8   # one polygon, one ring, 4 vertices, not closed
assert all(isinstance(v, int) for v in rings[0][0])
assert rings[0][0][:2] == [round(48.85 * BOUNDARY_UNIT) - 1221 * 4000, round(2.35 * BOUNDARY_UNIT) - 58 * 4000]
back = decoded(rings, "1221,58")[0][0]
assert sorted(back) == sorted((round(lat, 5), round(lon, 5)) for lon, lat in list(square.exterior.coords)[:-1])
south = area_rings(shapely.Polygon([(2.35, 48.70), (2.36, 48.70), (2.36, 48.71)]), "1221,58")
assert south[0][0][0] < 0 and decoded(south, "1221,58")[0][0][0] == (48.70, 2.35)
# Southern and western hemispheres: negative keys, the same rule (Buenos Aires).
ba = shapely.Polygon([(-58.40, -34.60), (-58.39, -34.60), (-58.39, -34.59)])
assert decoded(area_rings(ba, "-865,-1459"), "-865,-1459")[0][0][0] == (-34.60, -58.40)
# A ring rounding to under 3 vertices is left out.
assert area_rings(shapely.Polygon([(2.35, 48.85), (2.350001, 48.85), (2.350001, 48.850001)]), "1221,58") == []
print("ok (boundaries, delta encoding)")

# A multipolygon with a hole: each polygon its outer ring first (counter-clockwise), then its hole (clockwise).
outer = [(2.30, 48.80), (2.34, 48.80), (2.34, 48.84), (2.30, 48.84)]
hole = [(2.31, 48.81), (2.32, 48.81), (2.32, 48.82), (2.31, 48.82)]
island = [(2.36, 48.80), (2.37, 48.80), (2.37, 48.81)]
multi = shapely.MultiPolygon([shapely.Polygon(outer[::-1], [hole]), shapely.Polygon(island[::-1])])   # given clockwise, hole counter-clockwise
rings = area_rings(multi, "1220,57")
assert [len(p) for p in rings] == [2, 1]
signed = lambda ring: sum(a[1] * b[0] - b[1] * a[0] for a, b in zip(ring, ring[1:] + ring[:1])) / 2   # (lat, lon): x is lon
polygons = decoded(rings, "1220,57")
assert signed(polygons[0][0]) > 0 and signed(polygons[0][1]) < 0 and signed(polygons[1][0]) > 0
rebuilt = shapely.MultiPolygon([shapely.Polygon([(x, y) for y, x in p[0]], [[(x, y) for y, x in r] for r in p[1:]]) for p in polygons])
assert abs(rebuilt.area - multi.area) < 1e-12 and rebuilt.equals(multi)
print("ok (boundaries, multipolygon with a hole)")

# Each polygon whole in its label point's cell: the places/ place of the same name inside it (its name and point
# win: "Quartier de la Goutte-d'Or" is "La Goutte d'Or" there), else a point inside it, in title case if in capitals.
long_one = shapely.Polygon([(2.30, 48.83), (2.50, 48.83), (2.50, 48.84), (2.30, 48.84)])   # across 1/25° cells 57 to 62
features = [{"name": "GOUTTE D'OR", "level": "quartier", "source": "Paris", "geometry": long_one},
            {"name": "LA CREU COBERTA", "level": "barri", "source": "Valencia", "geometry": shapely.Polygon([(-0.38, 39.45), (-0.37, 39.45), (-0.37, 39.46)])}]
places = [{"name": "La Goutte d'Or", "kind": "quarter", "coordinate": {"latitude": 48.835, "longitude": 2.45}},
          {"name": "Goutte d'Or", "kind": "quarter", "coordinate": {"latitude": 48.90, "longitude": 2.45}}]   # same name, outside: not used
tiles = area_tiles(features, places)
assert set(tiles) == {f"{int(48.835 * 25)},{int(2.45 * 25)}", f"{int(39.4567 * 25)},{int(-0.3733 * 25)}"}
item = tiles["1220,61"][0]
assert item["name"] == "La Goutte d'Or" and item["level"] == "quartier" and item["source"] == "Paris"
assert decoded(item["polygons"], "1220,61")[0][0][0] == (48.83, 2.30)   # whole, not cut at the cell's edge: starts 4 cells west
assert tiles["986,-9"][0]["name"] == "La Creu Coberta"
assert list(area_tiles(features[:1], []))[0] == f"{int(long_one.representative_point().y * 25)},{int(long_one.representative_point().x * 25)}"
assert titled("BOIS DE LA CAMBRE") == "Bois de la Cambre" and titled("AVENUE LEOPOLD III") == "Avenue Leopold III" and titled("Saint-Germain") == "Saint-Germain"
assert roman_part("ΠΑΓΚΡΑΤΙ ΙΙ") == "ΠΑΓΚΡΑΤΙ" and roman_part("ΚΑΤΩ ΠΑΤΗΣΙΑ II") == "ΚΑΤΩ ΠΑΤΗΣΙΑ" and roman_part("ΠΡΟΜΠΟΝΑ2") == "ΠΡΟΜΠΟΝΑ"
assert logical_hebrew("'נאות אפקה א") == "נאות אפקה א'" and logical_hebrew("(יפו ד' (גבעת התמרים") == "יפו ד' (גבעת התמרים)"
print("ok (boundaries, cell by label point)")

# Nice's IRIS grouped into quartiers: a head two IRIS share (the bare "Cimiez" counts) names them; a lone head does not.
assert make_tiles.iris_head("Ariane-Monzie") == "Ariane" and make_tiles.iris_head("Saint-Roch-Ricolfi") == "Saint-Roch"
assert make_tiles.iris_head("Saint-Augustin") == "Saint-Augustin" and make_tiles.iris_head("Madeleine Robiony") == "Madeleine Robiony"
# Aix's: numbered and "partie" pieces are their whole; a compass compound or "Notre-" is never cut.
assert make_tiles.iris_head("Encagnane 2") == "Encagnane" and make_tiles.iris_head("Couronne Ouest partie nord") == "Couronne Ouest"
assert make_tiles.iris_head("Arbois Partie Est") == "Arbois" and make_tiles.iris_head("Sud-Est Plateau Puyricard") == "Sud-Est Plateau Puyricard"
assert make_tiles.iris_head("Plateau Nord-Puyricard") == "Plateau Nord-Puyricard" and make_tiles.iris_head("Notre-Dame 1") == "Notre-Dame"
# Reims's: a compass tail is dropped, after a hyphen too, but not where it ends a name ("Croix du Sud").
assert [make_tiles.iris_head(n) for n in ("Murigny Nord-Nord-Ouest", "Saint-Rémi Nord Est et Sud", "Cernay-Centre", "Croix du Sud Nord-Est",
        "Meythet Nord-Est", "Zone Portuaire Sud")] == ["Murigny", "Saint-Rémi", "Cernay", "Croix du Sud", "Meythet", "Zone Portuaire"]
square = lambda x: {"type": "Polygon", "coordinates": [[[x, 43.7], [x + 0.01, 43.7], [x + 0.01, 43.71], [x, 43.7]]]}
iris = ["Cimiez", "Cimiez-Valrose", "France-Negresco", "Saint-Roch-Ricolfi", "Saint-Roch-Jean XXIII", "Saint-Augustin"]
real_get_json = make_tiles.get_json; patch(get_json=lambda url: {"features": [{"properties": {"nom_iris": n}, "geometry": square(7.2 + i / 100)}
                                                               for i, n in enumerate(iris)]})
grouped = make_tiles.area_features(make_tiles.area_row("Nice", "Nice", make_tiles.iris_source("06088"), "quartier", "IRIS", dissolve=True), None)
patch(get_json=real_get_json)
assert [f["name"] for f in grouped] == ["Cimiez", "France-Negresco", "Saint-Roch", "Saint-Augustin"], [f["name"] for f in grouped]
assert abs(grouped[0]["geometry"].area - 2 * shapely.Polygon(square(7.2)["coordinates"][0]).area) < 1e-12   # two IRIS dissolved
print("ok (boundaries, IRIS grouped into quartiers)")

# Grenoble's CSV: each row's geo_shape is its GeoJSON geometry; a row without one is left out.
shape = json.dumps(square(5.72)).replace('"', '""')
real_get = make_tiles.get; patch(get=lambda url: f'﻿sdec_libel,geo_shape\nMalherbe,"{shape}"\nVide,\n'.encode())
found = make_tiles.csv_geojson_source("https://example.org/u.csv")(None)
patch(get=real_get)
assert [(p["sdec_libel"], g.geom_type) for p, g in found] == [("Malherbe", "Polygon")], found
print("ok (boundaries, a CSV of GeoJSON geometries)")
# A Shapefile without its .prj (Palermo's quartieri, Gauss-Boaga fuso Est) is read in the row's crs.
import io, shapefile
shp, shx, dbf = io.BytesIO(), io.BytesIO(), io.BytesIO()
with shapefile.Writer(shp=shp, shx=shx, dbf=dbf, shapeType=shapefile.POLYGON) as w:
    w.field("DENOMINAZI", "C"); w.poly([[(2378000, 4219000), (2378000, 4220000), (2379000, 4220000), (2379000, 4219000), (2378000, 4219000)]]); w.record("ZISA")
members = {"Quartieri.shp": shp.getvalue(), "Quartieri.shx": shx.getvalue(), "Quartieri.dbf": dbf.getvalue()}
[(props, geometry)] = make_tiles._shapefile_features(members, crs="EPSG:3004")
assert props["DENOMINAZI"] == "ZISA" and 13.3 < geometry.centroid.x < 13.4 and 38.1 < geometry.centroid.y < 38.2, geometry.centroid
print("ok (boundaries, Shapefile without .prj)")

# A shared edge stays shared after the 5 m simplification: two neighbours along a wiggly street (2 m off a straight
# line, every 10 m), simplified together; the edge's vertices are the same in both and no gap or overlap opens.
lon0, lat0 = 13.40, 52.50
step = 10 / (111_320 * math.cos(math.radians(lat0)))
edge = [(lon0 + k * step, lat0 + (2 / 111_320) * (k % 2)) for k in range(101)]
top, bottom = lat0 + 0.005, lat0 - 0.005
north = shapely.Polygon(edge + [(edge[-1][0], top), (edge[0][0], top)])
south = shapely.Polygon(edge[::-1] + [(edge[0][0], bottom), (edge[-1][0], bottom)])
a, b = simplified_coverage([north, south])
vertices = lambda g: {(round(x * BOUNDARY_UNIT), round(y * BOUNDARY_UNIT)) for x, y in g.exterior.coords}
shared = vertices(a) & vertices(b)
assert 2 <= len(shared) < 101   # simplified, and still both sides of one line
assert all(v in vertices(b) for v in vertices(a) if bottom + 0.001 < v[1] / BOUNDARY_UNIT < top - 0.001)   # every vertex of the edge, in both
assert abs(shapely.union(a, b).area - (a.area + b.area)) < 1e-12   # no overlap
assert shapely.union(a, b).geom_type == "Polygon" and len(shapely.union(a, b).interiors) == 0   # no gap
print("ok (boundaries, shared edge)")
# Open past midnight: wrapping and past-24:00 ranges, a whole day, 24/7; "off" rules and holidays
# alone open nothing; what the strict reading cannot parse is False. La Perle's and Le Progrès's
# values (Marais, 2026-10-10) are the first two.
assert open_past_midnight("Mo-Fr 06:00-02:00, Sa-Su 08:00-02:00")
assert open_past_midnight("Mo-Sa 07:30-02:00; Su 08:00-02:00")
assert open_past_midnight("Tu-Sa 12:00-14:30, 19:00-01:00") and open_past_midnight("Mo-Su 18:00-26:00")
assert open_past_midnight("24/7") and open_past_midnight("24/7; PH off") and open_past_midnight("Mo 00:00-24:00")
assert not open_past_midnight("Mo-Sa 18:00-00:00"), "closing at midnight is not past it"
assert not open_past_midnight("Mo-Fr 12:00-14:30,19:00-23:30")
assert not open_past_midnight("Fr-Sa 22:00-05:00 off") and open_past_midnight("Mo-Fr 18:00-03:00; PH off")
assert not open_past_midnight("PH 18:00-03:00") and not open_past_midnight("PH,SH 20:00-02:00")
for malformed in ("Mo-Su sunset-02:00", "Mo-Fr 18:00+", "Lu-Ve 10:00-02:00", "Mo-Fr 25:00-02:00", "Mo-Fr 10:00-02:00 xyz", "", None):
    assert not open_past_midnight(malformed), malformed
assert drinks_late({"amenity": "restaurant", "opening_hours": "Mo-Su 08:00-02:00"}) and drinks_late({"amenity": "cafe", "bar": "yes"})
assert not drinks_late({"amenity": "cafe", "opening_hours": "Mo-Su 08:00-19:00"})
assert not drinks_late({"amenity": "bar", "opening_hours": "Mo-Su 18:00-02:00"}), "a bar is under Bar already"
# opening_hours rides raw in venues/ tiles: trimmed, left out when absent, blank or longer than 255 characters.
from make_tiles import opening_hours
assert opening_hours({"opening_hours": " Mo-Fr 18:00-02:00; PH off "}) == "Mo-Fr 18:00-02:00; PH off"
assert opening_hours({}) is None and opening_hours({"opening_hours": "  "}) is None
assert opening_hours({"opening_hours": "x" * 255}) == "x" * 255 and opening_hours({"opening_hours": "x" * 256}) is None
# booking: the venue's own booking page, else its website when that is a booking site's; reservation as OSM has it.
from make_tiles import booking
assert booking({"reservation:website": " https://example.com/book ; https://other.example", "website": "https://www.thefork.fr/restaurant/x-r1"}) == {"booking": "https://example.com/book"}
assert booking({"website:booking": "example.com/reserver", "reservation": "recommended"}) == {"booking": "https://example.com/reserver", "reservation": "recommended"}
assert booking({"website:reservation": "http://example.com/r"}) == {"booking": "http://example.com/r"}
for site in ("https://www.thefork.fr/restaurant/x-r1", "https://www.lafourchette.com/restaurant/x/1", "https://www.opentable.co.uk/r/x", "https://bookings.zenchef.com/results?rid=1"):
    assert booking({"contact:website": site}) == {"booking": site}, site
assert booking({"website": "https://example.com", "reservation": "no"}) == {"reservation": "no"}, "a plain website is no booking page"
assert booking({"website": "https://notopentable.com/", "reservation": "members_only"}) == {}
for bad in ("yes", "+33 1 23 45 67 89", "https://", "ftp://example.com/x", "https://user@example.com/", "https://example.com/" + "x" * 250, "mailto:a@example.com", "https://localhost/book"):
    assert booking({"reservation:website": bad}) == {}, bad
# The subtitle's tags ride short in venues/ tiles, left out when absent or not a yes.
from make_tiles import details
assert details({"cuisine": " Italian; pizza ;;burger;kebab", "sport": "soccer;rugby", "microbrewery": "yes", "live_music": "yes",
                "cocktails": "yes", "drink:wine": "served", "drink:beer": "yes",
                "diet:vegan": "only", "diet:vegetarian": "yes", "diet:gluten_free": "limited"}) == {
    "cuisine": "italian;pizza;burger", "sport": "soccer", "microbrewery": True, "live_music": True, "cocktails": True,
    "drink:wine": True, "drink:beer": True, "diet:vegan": "only", "diet:vegetarian": "yes"}
assert details({}) == {} and details({"cuisine": " ; ", "microbrewery": "no", "live_music": "sometimes", "drink:wine": "retail"}) == {}
# A venue's character: flags only when meant, food both ways, a brewery's display name (never a tap list or an id), Wi-Fi, specialty coffee.
assert details({"real_ale": "yes", "beer_garden": "yes", "karaoke": "yes", "brunch": "yes", "real_fire": "fireplace", "quiz": "Tu 20:00",
                "food": "no", "brewery": " Fuller's ", "internet_access": "wlan", "cuisine": "coffee_shop;cake;sandwich;Specialty_Coffee",
                "brand": " Nicholson's "}) == {
    "cuisine": "coffee_shop;cake;sandwich", "real_ale": True, "beer_garden": True, "karaoke": True, "brunch": True, "real_fire": True,
    "quiz": True, "food": False, "brewery": "Fuller's", "internet_access": True, "specialty_coffee": True, "brand": "Nicholson's"}
assert details({"real_fire": "no", "quiz": "no", "food": "snacks", "brewery": "various", "internet_access": "no", "real_ale": "no"}) == {}
assert not any("brewery" in details({"brewery": b}) for b in ("Fuller's;Dark Star", "guinness", "local", "Various", ""))
# Access and diets for the app's filters (2026-12-21): wheelchair yes/limited/no, dog yes/leashed/no, vegetarian and vegan limited or no too.
assert details({"wheelchair": "designated", "dog": "Leashed", "diet:vegetarian": "limited", "diet:vegan": "no"}) == {
    "wheelchair": "yes", "dog": "leashed", "diet:vegetarian": "limited", "diet:vegan": "no"}
assert details({"wheelchair": "limited", "dog": "unleashed"}) == {"wheelchair": "limited", "dog": "yes"}
assert details({"wheelchair": "bad", "dog": "outside", "diet:vegetarian": "maybe", "diet:gluten_free": "no"}) == {}
assert details({"coffee": "specialty"}) == {"specialty_coffee": True} and details({"food": "yes"}) == {"food": True}
# live_sport (owner, 2026-10-22): a yes only; "no" and other values say nothing.
assert details({"live_sport": "yes"}) == {"live_sport": True} and details({"live_sport": "no"}) == {} and details({"live_sport": "football"}) == {}
# A brand rides only on a chain of three or more, and not when the name already says it.
from make_tiles import chains_only
pubs = chains_only([{"name": n, "brand": b} for n, b in [("The Albion", "Nicholson's"), ("The Crown", "Nicholson's"), ("Nicholson's Bar", "Nicholson's"),
                                                        ("The Lamb", "Young's"), ("The Ship", "Young's"), ("Local", None),
                                                        ("GAIL's", "GAIL's Bakery"), ("Café", "GAIL's Bakery"), ("Soho", "GAIL's Bakery")]], brands={})
assert [v.get("brand") for v in pubs] == ["Nicholson's", "Nicholson's", None, None, None, None, None, "GAIL's Bakery", "GAIL's Bakery"], pubs

# chain rides on every venue of a chain of three or more, the ones whose name says the brand too (owner, 2026-11-17).
assert [v.get("chain") for v in pubs] == [True, True, True, None, None, None, True, True, True], pubs

# Venue style (owner, 2026-11-17): a starred restaurant is fine dining, never a hotel's stars; a 4-5 star hotel's venues carry its stars.
from make_tiles import fine_dining, hotel_class, in_hotels
assert all(fine_dining({"amenity": "restaurant", k: v}) for k, v in (("stars", "1"), ("stars", " 3 "), ("award:michelin", "2")))
assert not any(fine_dining(t) for t in ({"amenity": "restaurant", "stars": "0"}, {"amenity": "restaurant", "stars": "Bib gourmand"},
                                        {"amenity": "restaurant", "stars": "5"}, {"amenity": "bar", "stars": "1"},
                                        {"amenity": "restaurant", "tourism": "hotel", "stars": "2"}, {"amenity": "restaurant"}))
assert [hotel_class(t) for t in ({"tourism": "hotel", "stars": "5"}, {"tourism": "hotel", "stars": "4S"}, {"tourism": "hotel", "stars": "3"},
                                 {"stars": "5"}, {"tourism": "hotel"})] == [5, 4, None, None, None]
assert details({"amenity": "restaurant", "stars": "1"}) == {"fine_dining": True}
assert details({"amenity": "bar", "tourism": "hotel", "stars": "4"}) == {"hotel": 4}
square = {"type": "Polygon", "coordinates": [[[2.30, 48.86], [2.31, 48.86], [2.31, 48.87], [2.30, 48.87], [2.30, 48.86]]]}
inside, outside, own = ({"coordinate": {"latitude": la, "longitude": lo}} for la, lo in ((48.865, 2.305), (48.875, 2.305), (48.865, 2.306)))
own["hotel"] = 4
assert in_hotels([inside, outside, own], [(5, square, make_tiles.bounds(square))]) == [
    {"coordinate": inside["coordinate"], "hotel": 5}, {"coordinate": outside["coordinate"]}, {"coordinate": own["coordinate"], "hotel": 4}]

# Overture (owner, 2026-11-18): a place speaks for the one venue within reach under a matching name (its kind of bar, its
# brand as a chain, a permanent closure); two such venues, or places that disagree on a venue, and OSM's stands. No place
# becomes a venue.
from make_tiles import overture_facts, overture_place
def bar(name, lat, lon, **kw): return {"name": name, "coordinate": {"latitude": lat, "longitude": lon}, "amenity": "bar", **kw}
def overture(name, lat, lon, kind="bar", status="open", qid=None, confidence=0.9):
    return overture_place(name, lat, lon, status, kind, qid, confidence)
experimental, twin_a, twin_b = bar("Experimental Cocktail Club", 48.8660, 2.3470), bar("Le Syndicat", 48.8710, 2.3540), bar("Le Syndicat", 48.8712, 2.3541)
far, torn = bar("Candelaria", 48.8630, 2.3640), bar("Little Red Door", 48.8640, 2.3630)
gone, back, pret, nicholsons = (bar("Le Fantôme", 48.8600, 2.3500), bar("Chez Rita", 48.8580, 2.3500), bar("Pret A Manger", 48.8560, 2.3500),
                                bar("The Albion", 48.8540, 2.3500, brand="Nicholson's", chain=True))
osm = make_tiles.OSM.__new__(make_tiles.OSM)
osm.venues, osm.matches = {}, {}
for v in (experimental, twin_a, twin_b, far, torn, gone, back, pret, nicholsons):
    lat, lon = v["coordinate"]["latitude"], v["coordinate"]["longitude"]
    osm.venues.setdefault(make_tiles.buckets(lat, lon, lat, lon)[0], []).append(v)
counts = overture_facts(osm, [overture("Experimental Cocktail Club", 48.8662, 2.3471, "speakeasy"),
                              overture("Syndicat", 48.8711, 2.3540, "cocktail_bar"),       # two venues answer: ambiguous
                              overture("Candelaria", 48.8650, 2.3640, "speakeasy"),        # 220 m off: unmatched
                              overture("Little Red Door", 48.8640, 2.3631, "cocktail_bar"),
                              overture("Little Red Door", 48.8641, 2.3630, "speakeasy"),   # torn between two kinds
                              overture("Le Comptoir Général", 48.8660, 2.3470, "lounge"),  # no venue of that name
                              overture("Le Fantome", 48.8601, 2.3500, status="permanently_closed", confidence=0.2),
                              overture("Chez Rita", 48.8580, 2.3501, status="permanently_closed"),
                              overture("Chez Rita", 48.8581, 2.3500),                      # open again: kept
                              overture("Experimental Cocktail Club", 48.8661, 2.3470, "cocktail_bar", confidence=0.4),  # unsure
                              *(overture("Pret A Manger", 48.8561 + i / 100, 2.35, "cafe", qid="Q2109109") for i in range(3)),
                              overture("The Albion", 48.8540, 2.3501, "pub", qid="Q2109109")])
assert experimental["style"] == "speakeasy" and not any("style" in v for v in (twin_a, twin_b, far, torn)), (twin_a, torn)
assert gone not in osm.venues[make_tiles.buckets(48.86, 2.35, 48.86, 2.35)[0]] and back in sum(osm.venues.values(), [])
assert pret["chain"] and nicholsons["brand"] == "Nicholson's" and nicholsons["style"] == "pub"
assert {k: dict(c) for k, c in counts.items()} == {
    "style:speakeasy": {"matched": 1, "unmatched": 1, "ambiguous": 1}, "style:cocktail_bar": {"ambiguous": 2},
    "style:lounge": {"unmatched": 1}, "closed": {"matched": 1, "ambiguous": 1}, "dropped": {"Le Fantôme": 1},
    "chain": {"matched": 2, "unmatched": 2, "added": 1}, "style:pub": {"matched": 1}}, counts

# The name-suggestion-index names a chain by its wikidata, or by its name where the extract has that brand tagged (S5).
nsi = {"Q1": ["Pret A Manger", "sandwich", "fast_food", ["PRET A MANGER"]], "Q2": ["Paul", "", "cafe", ["PAUL"]]}
cafes = chains_only([{"name": "Station Kiosk", "_qid": "Q1"}, {"name": "Pret A Manger", "_qid": "Q1"}, {"name": "Pret A Manger"},
                     {"name": "Pret A Manger", "cuisine": "coffee_shop"}, {"name": "Paul"}, {"name": "Chez Ami", "_qid": "Q9"}], brands=nsi)
assert [(v.get("brand"), v.get("cuisine")) for v in cafes] == [("Pret A Manger", "sandwich"), (None, "sandwich"), (None, "sandwich"),
                                                                (None, "coffee_shop"), (None, None), (None, None)], cafes
assert not any("_qid" in v for v in cafes)
assert len(make_tiles.nsi_brands()) > 1000 and make_tiles.nsi_brands()["Q2109109"][1] == "sandwich"  # the committed table loads

# An unknown layer is refused before any download (#76): "terraces" or "numbers" alone used to build nothing for hours.
import subprocess, sys
for layers in ("terraces", "numbers", "venues,building"):
    r = subprocess.run([sys.executable, "make_tiles.py", "--city", "X", "--lat", "0", "--lon", "0", "--layers", layers, "--out", tempfile.mkdtemp()],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "unknown layer" in r.stderr, (layers, r.returncode, r.stderr)
print("ok (unknown layers)")

# transit/ (2026-10-13): route relations to lines, stops in member order (platforms only where a route has no stop),
# the other direction, a long-distance train and a bus with one stop left out; then each line whole in every ~4 km cell one of its stops is in.
import xml.etree.ElementTree as ET
from make_tiles import transit_lines, transit_tiles, cells_in as cells, MAIN
relations = ET.fromstring("""<osm>
 <relation id="1"><member type="node" ref="10" role="stop"/><member type="way" ref="90" role="platform"/>
  <member type="node" ref="11" role="stop_exit_only"/><member type="node" ref="12" role="stop"/><member type="way" ref="91" role=""/><member type="way" ref="92" role=""/>
  <tag k="type" v="route"/><tag k="route" v="subway"/><tag k="ref" v="1"/></relation>
 <relation id="2"><member type="node" ref="12" role="stop"/><member type="node" ref="10" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="subway"/><tag k="ref" v="1"/></relation>
 <relation id="3"><member type="way" ref="90" role="platform"/><member type="node" ref="12" role="platform"/>
  <tag k="type" v="route"/><tag k="route" v="tram"/><tag k="ref" v="T3"/><tag k="colour" v="orange"/></relation>
 <relation id="4"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="train"/><tag k="ref" v="TGV"/><tag k="service" v="high_speed"/></relation>
 <relation id="5"><member type="node" ref="10" role="stop"/><member type="node" ref="13" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="bus"/><tag k="ref" v="38"/></relation>
 <relation id="6"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="train"/><tag k="ref" v="20;22"/></relation>
 <relation id="10"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="train"/><tag k="ref" v="870603"/></relation>
 <relation id="8"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="train"/><tag k="ref" v="6821"/><tag k="network" v="TGV InOui"/></relation>
 <relation id="7"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="train"/><tag k="ref" v="Adirondack"/><tag k="network" v="Amtrak"/></relation>
 <relation id="11"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="bus"/><tag k="ref" v="N336"/><tag k="network" v="Flixbus"/></relation>
 <relation id="12"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="bus"/><tag k="ref" v="RJ"/><tag k="operator" v="RegioJet"/></relation>
 <relation id="13"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="train"/><tag k="ref" v="Frecciarossa"/><tag k="network" v="RFI"/></relation>
 <relation id="14"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="bus"/><tag k="ref" v="N6"/><tag k="network" v="VOR"/></relation>
 <relation id="15"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="bus"/><tag k="ref" v="P0001"/><tag k="operator" v="Co.Tra.L."/></relation>
 <relation id="16"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="bus"/><tag k="ref" v="13A"/><tag k="network" v="VOR"/></relation>
 <relation id="17"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>
  <tag k="type" v="route"/><tag k="route" v="subway"/><tag k="ref" v="Metromare"/><tag k="network" v="COTRAL"/></relation>
 <relation id="9"><member type="relation" ref="1" role=""/><tag k="type" v="route_master"/><tag k="colour" v="#ffbe00"/><tag k="network" v="Métro de Paris"/><tag k="operator" v="RATP"/></relation>
</osm>""")
objects = ET.fromstring("""<osm>
 <node id="10" lat="48.8500" lon="2.3000"><tag k="name" v="Alpha"/></node>
 <node id="11" lat="48.8600" lon="2.3000"/>
 <node id="12" lat="48.9300" lon="2.3000"><tag k="name" v="Gamma"/></node>
 <node id="20" lat="48.86001" lon="2.30001"/><node id="21" lat="48.86003" lon="2.30003"/>
 <way id="90"><nd ref="20"/><nd ref="21"/><tag k="name" v="Beta"/></way>
 <node id="30" lat="48.8500" lon="2.3000"/><node id="31" lat="48.8600" lon="2.3003"/><node id="32" lat="48.9300" lon="2.3000"/>
 <way id="91"><nd ref="31"/><nd ref="30"/></way><way id="92"><nd ref="32"/><nd ref="31"/></way>
</osm>""")
lines = transit_lines(relations, objects)
# Coaches (FlixBus by network, RegioJet by operator), a Frecciarossa, a night bus and Co.Tra.L.'s route codes are out;
# a day bus of the same network and COTRAL's rail line stay.
assert [(l["mode"], l["ref"], l["stops"], l.get("colour")) for l in lines] == [
    ("subway", "1", ["Alpha", "", "Gamma"], "#FFBE00"), ("tram", "T3", ["Beta", "Gamma"], None),
    ("bus", "13A", ["Alpha", "Gamma"], None), ("subway", "Metromare", ["Alpha", "Gamma"], None)], lines
assert lines[0]["network"] == "Métro de Paris" and lines[0]["operator"] == "RATP" and "network" not in lines[1], lines
# The track: way 91 turned round to meet 92, which is walked backwards; the tram has none.
assert lines[0]["shape"] == [[(48.85, 2.3), (48.86, 2.3003), (48.93, 2.3)]] and lines[1]["shape"] == [], lines[0]["shape"]
from make_tiles import chained
assert chained([["a", "b"], ["c", "b"], ["c", "d"], ["x", "y"], ["z"]]) == [["a", "b", "c", "d"], ["x", "y"]]
assert chained([["b", "a"], ["b", "c"]]) == [["a", "b", "c"]] and chained([["a", "b"], ["b", "a"]]) == [["a", "b", "a"]]
tiles = transit_tiles(cells(48.84, 2.29, 48.95, 2.31, scale=MAIN), lines)
assert sorted(tiles) == ["1221,57", "1223,57"], sorted(tiles)
assert [r["ref"] for r in tiles["1221,57"]] == ["1", "T3", "13A", "Metromare"] and [r["ref"] for r in tiles["1223,57"]] == ["1", "T3", "13A", "Metromare"]
row = tiles["1221,57"][0]
assert row["points"][:2] == [4_885_000 - 1221 * 4000, 230_000 - 57 * 4000] and row["points"][2:4] == [1000, 0], row["points"]
assert sum(row["points"][0::2]) + 1221 * 4000 == 4_893_000
assert row["shape"] == [[4_885_000 - 1221 * 4000, 230_000 - 57 * 4000, 1000, 30, 7000, -30]], row["shape"]
# Coaches, night and tourist lines (Amsterdam, Brussels, Prague, 2026-10-13) leave; a Dutch Sprinter series stays.
def route(rid, mode, ref, **tags):
    extra = "".join(f'<tag k="{k}" v="{v}"/>' for k, v in tags.items())
    return (f'<relation id="{rid}"><member type="node" ref="10" role="stop"/><member type="node" ref="12" role="stop"/>'
            f'<tag k="type" v="route"/><tag k="route" v="{mode}"/><tag k="ref" v="{ref}"/>{extra}</relation>')
pid = "Pražská integrovaná doprava"
more = ET.fromstring("<osm>" + "".join([
    route(1, "bus", "N47", network="Haarlem-IJmond"), route(2, "bus", "N05", network="IBXL"),
    route(3, "bus", "Flibco", operator="Flibco"), route(4, "bus", "818", network="Flixbus"),
    route(5, "train", "4000", network="Hoofdrailnet Nederland", service="regional"),
    route(6, "train", "3000", network="Hoofdrailnet Nederland", service="long_distance"),
    route(7, "tram", "91", network=pid), route(8, "tram", "42", network=pid), route(9, "bus", "907", network=pid),
    route(10, "tram", "22", network=pid), route(11, "bus", "177", network=pid), route(12, "tram", "EMA", network="EMA"),
    route(13, "bus", "NK", network="IBXL")]) + "</osm>")
assert [(l["mode"], l["ref"]) for l in transit_lines(more, objects)] == [
    ("train", "4000"), ("tram", "22"), ("bus", "177"), ("bus", "NK")], transit_lines(more, objects)
print("ok (transit)")

# Madrid, Barcelona, Lisbon (2026-10-13): a train number inside a ref, night buses, coaches by network or by reach,
# a sightseeing bus left out; a bracketed service pattern is the line's, so its short working goes.
def route(rid, mode, ref, stops, **more):
    tags = dict(type="route", route=mode, ref=ref, **more)
    return (f'<relation id="{rid}">' + "".join(f'<member type="node" ref="{s}" role="stop"/>' for s in stops)
            + "".join(f'<tag k="{k}" v="{v}"/>' for k, v in tags.items()) + "</relation>")
relations = ET.fromstring("<osm>" + "".join([
    route(1, "train", "C-2", [10, 11, 12], network="Cercanías Madrid"),
    route(2, "train", "C-2 (CIVIS)", [10, 12], network="Cercanías Madrid"),
    route(3, "train", "RE 18009", [10, 12], network="Renfe Regionales"),
    route(4, "train", "R-1", [10, 12], network="Renfe Media Distancia"),
    route(5, "bus", "N1", [10, 12], network="Empresa Municipal de Transportes de Madrid"),
    route(6, "bus", "N303", [10, 12], network="Alsa"),
    route(7, "bus", "27", [10, 12], network="Empresa Municipal de Transportes de Madrid"),
    route(8, "bus", "208", [10, 12], network="Carris"),
    route(9, "bus", "208", [10, 13], network="Carris Metropolitana"),
    route(14, "bus", "728", [10, 12], network="Carris"),
    route(15, "bus", "VAC-023", [10, 12], network="Autobuses de España"),
    route(16, "bus", "1005", [10, 12], network="Flixbus"),
    route(17, "bus", "100", [10, 12], network="Barcelona Bus Turístic"),
    route(18, "bus", "L0092", [10, 12, 20], network="Alsa"),
    route(19, "trolleybus", "N5", [10, 12]),
    route(20, "subway", "N1", [10, 12]),
    route(21, "bus", "661", [10, 12, 21], network="Alsa"),
    # Paris's sightseeing buses (2026-10-19): Big Bus by network, Open Tour by operator, a tourism=yes route.
    route(22, "bus", "rouge", [10, 12], network="Big Bus", operator="Big Bus"),
    route(23, "bus", "Verte", [10, 12], operator="Open Tour"),
    route(24, "bus", "PT", [10, 12], network="local", tourism="yes"),
    route(25, "bus", "CSS-A", [10, 12], network="City_Sightseeing"),
    route(26, "bus", "HOP", [10, 12], network="Hop-on Hop-off Bus"),
    route(27, "tram", "10", [10, 12], network="no", operator="Rotterdams Openbaar Vervoer Museum"),
    route(28, "bus", "P32", [10, 12], network="SMTC-AC", operator="Nenot Intertourisme"),
]) + "</osm>")
objects = ET.fromstring("""<osm>
 <node id="10" lat="40.4000" lon="-3.7000"><tag k="name" v="Sol"/></node>
 <node id="11" lat="40.4100" lon="-3.7000"><tag k="name" v="Recoletos"/></node>
 <node id="12" lat="40.4500" lon="-3.7000"><tag k="name" v="Chamartín"/></node>
 <node id="13" lat="40.4600" lon="-3.7000"><tag k="name" v="Fuencarral"/></node>
 <node id="20" lat="42.7000" lon="0.8000"><tag k="name" v="Vielha"/></node>
 <node id="21" lat="40.5900" lon="-4.1500"><tag k="name" v="El Escorial"/></node>
</osm>""")
kept = [(l["mode"], l["ref"], l.get("network")) for l in transit_lines(relations, objects)]
assert kept == [("train", "C-2", "Cercanías Madrid"), ("bus", "661", "Alsa"), ("train", "R-1", "Renfe Media Distancia"),
                ("bus", "27", "Empresa Municipal de Transportes de Madrid"), ("bus", "208", "Carris Metropolitana"),
                ("bus", "728", "Carris"), ("subway", "N1", None), ("bus", "P32", "SMTC-AC")], kept
print("ok (transit noise)")

# Buildings only near a venue or terrace (owner, 2026-10-13): the cells within SHADE_MARGIN of a point.
import tempfile
from make_tiles import shade_keys, shade_points, Cell, SHADE_MARGIN, write, path
cell = Cell(24430, 1170)                                   # Paris: ~222 m north-south, ~146 m east-west
inside = (cell.lat, cell.lon)
assert shade_keys([inside], 0) == {"24430,1170"}
# From its centre, 100 m reaches the cells east and west (73 m away), not north and south (111 m); 150 m all eight.
assert shade_keys([inside]) == {"24430,1169", "24430,1170", "24430,1171"} and SHADE_MARGIN == 100
assert shade_keys([inside], 150) == {f"{24430 + i},{1170 + j}" for i in (-1, 0, 1) for j in (-1, 0, 1)}
# 50 m north of the cell's edge: its own cell and the one below; at 0 m only its own.
north = (cell.n + 50 / 111_320, cell.lon)
assert shade_keys([north], 0) == {"24431,1170"} and "24430,1170" in shade_keys([north], 60) and "24430,1170" not in shade_keys([north], 40)
assert shade_keys([], 100) == set()
# The points: the extract's venues near the cells and the terraces of their tiles, this run's before the store's.
class FakeOSM:
    venues = {}
    def near(self, table, rect): return [{"coordinate": {"latitude": 48.8601, "longitude": 2.3401}}]
real_published_items = make_tiles.published_items; patch(_osm=FakeOSM())
asked = []
def fake_store(layer, key, bust=False):
    asked.append((layer, key))
    return [{"coordinate": {"latitude": 48.8, "longitude": 2.3}}]
patch(published_items=fake_store)
with tempfile.TemporaryDirectory() as out:
    a, b = Cell(24430, 1170), Cell(24430, 1171)
    write(path(out, "terraces-v2", a), [{"kind": "TERRASSE", "coordinate": {"latitude": 48.86, "longitude": 2.34}}])
    assert shade_points([a, b], out) == {(48.8601, 2.3401), (48.86, 2.34), (48.8, 2.3)} and asked == [("terraces-v2", "24430,1171")]
    patch(published_items=lambda layer, key, bust=False: make_tiles.SourceError("store: HTTP 503"))
    assert shade_points([a, b], out) is None   # a terrace tile not read: no cell is left without buildings
patch(published_items=real_published_items, _osm=None)
print("ok (shade)")

# Small places keep every buildings tile (owner, 2026-10-15): a commune (admin_level 8) with fewer than 5 venues.
from make_tiles import small_place_keys, cells_in, buckets, SMALL_PLACE_VENUES, OSM
def square(s, w, n, e): return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}
def venue(lat, lon): return {"coordinate": {"latitude": lat, "longitude": lon}}
def table(vs):
    t = {}
    for v in vs: t.setdefault(buckets(v["coordinate"]["latitude"], v["coordinate"]["longitude"], v["coordinate"]["latitude"], v["coordinate"]["longitude"])[0], []).append(v)
    return t
village, town, county = square(48.700, 2.550, 48.704, 2.556), square(48.710, 2.550, 48.714, 2.556), square(48.690, 2.540, 48.720, 2.570)
edge = square(48.720, 2.550, 48.740, 2.556)   # reaches past the box: its venues past it are read from the whole extract
fake = OSM.__new__(OSM)
fake.box = (48.69, 2.54, 48.73, 2.57)
fake.venues = table([venue(48.701, 2.551 + i / 1000) for i in range(SMALL_PLACE_VENUES - 1)]
                    + [venue(48.711, 2.551 + i / 1000) for i in range(SMALL_PLACE_VENUES)])
fake.areas = lambda rect: ([{"admin_level": 8, "geometry": village}, {"admin_level": 8, "geometry": town},
                            {"admin_level": 7, "geometry": county}, {"admin_level": 8, "geometry": edge},
                            {"admin_level": 8, "geometry": None}], [])
fake.venues_in = lambda rect: [venue(48.735, 2.551 + i / 1000) for i in range(SMALL_PLACE_VENUES)]
patch(_osm=fake)
cells = cells_in(48.69, 2.54, 48.73, 2.57)
keys = small_place_keys(cells, (48.69, 2.54, 48.73, 2.57))
assert keys == {c.key for c in cells if make_tiles.contains(village, c.lat, c.lon)} and keys, keys   # 4 venues: small; 5: not
fake.venues_in = lambda rect: []                                                                   # the edge commune has none
assert small_place_keys(cells, (48.69, 2.54, 48.73, 2.57)) == keys | {c.key for c in cells if make_tiles.contains(edge, c.lat, c.lon)}
def broken(rect): raise make_tiles.SourceError("osmium: no space")
fake.venues_in = broken                                                # past the crop: that commune alone is kept
assert small_place_keys(cells, (48.69, 2.54, 48.73, 2.57)) == keys | {c.key for c in cells if make_tiles.contains(edge, c.lat, c.lon)}
fake.venues = table([v for vs in fake.venues.values() for v in vs] + [venue(48.721, 2.551 + i / 1000) for i in range(SMALL_PLACE_VENUES)])
assert small_place_keys(cells, (48.69, 2.54, 48.73, 2.57)) == keys   # five venues inside the box: not small, nothing to read past it
fake.areas = broken
assert small_place_keys(cells, (48.69, 2.54, 48.73, 2.57)) is None   # communes not read: the caller keeps every cell
assert make_tiles.shaded_keys(cells, None, None, every_cell=True) == {c.key for c in cells}   # the entry's "every_cell": nothing read
patch(_osm=None)
print("ok (small places)")

# read_venues keeps each venue's OSM element (n/w/r and id) for the app's "Suggest an edit".
real_osmium, real_features = make_tiles.osmium, make_tiles.features
seen = {}
patch(osmium=lambda *a: "")
patch(features=lambda pbf, kinds="point,polygon", ids=False: seen.setdefault("ids", ids) and [
    {"properties": {"amenity": "pub", "name": "The Lamb", "@type": "node", "@id": 123}, "geometry": {"type": "Point", "coordinates": [-0.12, 51.52]}},
    {"properties": {"amenity": "cafe", "name": "Kiosk"}, "geometry": {"type": "Point", "coordinates": [-0.13, 51.53]}}])
venues = make_tiles.read_venues("x.pbf", "kept.pbf")
assert make_tiles.read_venues("x.pbf", "kept.pbf", ("fast_food",)) == []   # only the amenities asked
assert seen["ids"] and (venues[0]["osm_type"], venues[0]["osm_id"]) == ("n", 123) and "osm_id" not in venues[1], venues
patch(osmium=real_osmium, features=real_features)
print("ok (venue ids)")
# venues/ tiles carry the MATCH_ONLY amenities too, for the app's matcher; terraces never see them.
fake = OSM.__new__(OSM)
pub = {"name": "The Lamb", "coordinate": {"latitude": 51.521, "longitude": -0.121}, "amenity": "pub", "outdoor_seating": True}
kebab = {"name": "Kebab Hut", "coordinate": {"latitude": 51.522, "longitude": -0.122}, "amenity": "fast_food", "outdoor_seating": True}
fake.venues = {make_tiles.buckets(51.521, -0.121, 51.521, -0.121)[0]: [pub]}
fake.matches = {make_tiles.buckets(51.522, -0.122, 51.522, -0.122)[0]: [kebab]}
patch(_osm=fake)
cell = Cell(make_tiles.index(51.521, make_tiles.COARSE), make_tiles.index(-0.121, make_tiles.COARSE), make_tiles.COARSE)
assert [v["name"] for v in make_tiles.osm_venues(cell)] == ["The Lamb", "Kebab Hut"]
assert [t.get("name") for t in make_tiles.osm_terraces(cell.rect)] == ["The Lamb"]
patch(_osm=None)
print("ok (match-only venues)")

# Yarra's 3DS meshes: one 10 m box, its foot at 30 m AHD and its flat roof at 38 m, read on an OSM outline 2 m inside it.
import struct as _struct
def chunk(kind, body): return _struct.pack("<HI", kind, 6 + len(body)) + body
e0, n0 = 325_000.0, 5_815_000.0
corners = [(e0 + dx, n0 + dy, z) for z in (30.0, 38.0) for dx, dy in ((0, 0), (10, 0), (10, 10), (0, 10))]
faces = [(4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4)]   # the roof, and one wall: vertical, drawn as no roof
mesh = chunk(0x4110, _struct.pack("<H", len(corners)) + b"".join(_struct.pack("<3f", *c) for c in corners)) + \
       chunk(0x4120, _struct.pack("<H", len(faces)) + b"".join(_struct.pack("<4H", *f, 0) for f in faces))
model = chunk(0x4D4D, chunk(0x3D3D, chunk(0x4000, b"box\0" + chunk(0x4100, mesh))))
assert len(list(make_tiles.mesh_faces(model))) == 4
outline = [dict(zip(("latitude", "longitude"), make_tiles.tm_to_wgs84(e0 + dx, n0 + dy, 147, false_northing=10_000_000)))
           for dx, dy in ((2, 2), (8, 2), (8, 8), (2, 8))]
far = [{"latitude": p["latitude"] + 0.01, "longitude": p["longitude"]} for p in outline]
real_download, real_osm_b, asked = make_tiles.download, make_tiles.osm_buildings, []
with tempfile.TemporaryDirectory() as d:
    open(os.path.join(d, "box.3ds"), "wb").write(model)
    patch(download=lambda url, folder, max_days=6: asked.append(url) or os.path.join(d, "box.3ds"))
    patch(osm_buildings=lambda rect, tagged=False: [{"outline": outline}, {"outline": far}])
    try:
        row = next(b for b in CITY_BUILDINGS if b["city"] == "Yarra")
        got = row["fetch"]((0, 0, 1, 1))
        assert row["combine"] == "metres" and [b["height"] for b in got] == [8.0], got   # the far one has no roof
        assert len(asked) == len(make_tiles.YARRA_SUBURBS) and got[0]["outline"] == outline
        # The portal down: asked once a run, every later building fails at once.
        make_tiles._yarra.clear(); asked.clear()
        def down(url, folder, max_days=6): asked.append(url); raise make_tiles.SourceError("HTTP 503")
        patch(download=down)
        for _ in range(3):
            try: row["fetch"]((0, 0, 1, 1)); raise AssertionError("no error")
            except make_tiles.SourceError: pass
        assert len(asked) == 1, asked
    finally:
        patch(download=real_download, osm_buildings=real_osm_b)
        make_tiles._yarra.clear()
print("ok (Yarra meshes)")
# 2026-11-14: L'Union and Quint-Fonsegrives, Toulouse Métropole communes beside Toulouse, each tiled whole by its own
# entry. L'Union sits in Toulouse's box, outside its boundary; each box holds its outline, and each mairie is in its
# own commune's outline only.
from make_tiles import contains
entries = {e["city"]: e for e in json.load(open("cities.json")) if e["city"] in ("Toulouse", "L'Union", "Quint-Fonsegrives")}
shapes = {city: json.load(open(e["boundary"])) for city, e in entries.items()}
for city in ("L'Union", "Quint-Fonsegrives"):  # Toulouse's box is rounded to the nearest 1e-4, a metre inside its outline
    e = entries[city]
    s, w, n, e_ = bounds(shapes[city])
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
for city, (lat, lon) in {"L'Union": (43.6569, 1.4843), "Quint-Fonsegrives": (43.5853, 1.5303), "Toulouse": (43.6045, 1.4442)}.items():
    assert [c for c in shapes if contains(shapes[c], lat, lon)] == [city], city
print("ok (Toulouse Métropole communes)")
# 2026-11-18: connect() tries IPv4 first, then IPv6, every address, and names every failure.
import socket
import make_tiles
answers = {socket.AF_INET: [(socket.AF_INET, 1, 6, "", ("192.0.2.1", 443))],
           socket.AF_INET6: [(socket.AF_INET6, 1, 6, "", ("2001:db8::1", 443, 0, 0))]}
tried, real = [], (socket.getaddrinfo, make_tiles._create_connection)
def fake_connect(address, timeout, source):
    tried.append(address[0])
    if address[0] in down: raise OSError(101, "Network is unreachable")
    return address[0]
socket.getaddrinfo = lambda host, port, family, kind: answers[family]
patch(_create_connection=fake_connect)
try:
    down = {"2001:db8::1"}
    assert make_tiles.connect(("example.org", 443)) == "192.0.2.1" and tried == ["192.0.2.1"]
    down, tried[:] = {"192.0.2.1", "2001:db8::1"}, []
    try: make_tiles.connect(("example.org", 443)); assert False
    except OSError as e: assert tried == ["192.0.2.1", "2001:db8::1"] and "192.0.2.1" in str(e) and "2001:db8::1" in str(e), e
    del answers[socket.AF_INET]  # an answer without A records: IPv6 is still tried
    socket.getaddrinfo = lambda host, port, family, kind: answers[family] if family in answers else (_ for _ in ()).throw(socket.gaierror("no A"))
    down, tried[:] = set(), []
    assert make_tiles.connect(("example.org", 443)) == "2001:db8::1"
finally:
    socket.getaddrinfo = real[0]; patch(_create_connection=real[1])
assert socket.create_connection is make_tiles.connect
print("ok (connect: IPv4 first, every address)")

# A keyed feed's secret never reaches the log: Stockholm's permits and Auckland's boundaries name theirs.
saved = {k: os.environ.get(k) for k in ("STOCKHOLM_API_KEY", "LINZ_API_KEY")}
os.environ.update(STOCKHOLM_API_KEY="s3cret-sthlm", LINZ_API_KEY="s3cret-linz")
try:
    assert make_tiles.redact("https://x/s3cret-sthlm/a and key=s3cret-linz") == "https://x/***/a and key=***"
finally:
    for k, v in saved.items():
        if v is None: os.environ.pop(k)
        else: os.environ[k] = v
print("ok (redact: every keyed row's secret)")

# The run's index, fetched once by tiles.yml's plan job, is read from GEOFABRIK_INDEX: no request (2026-11-18).
import json, os, tempfile, make_tiles
real_get_json = make_tiles.get_json; patch(_regions=None)
patch(get_json=lambda *a, **k: (_ for _ in ()).throw(AssertionError("fetched the index")))
try:
    with tempfile.TemporaryDirectory() as folder:
        os.environ["GEOFABRIK_INDEX"] = os.path.join(folder, "index-v1.json")
        with open(os.environ["GEOFABRIK_INDEX"], "w") as f: json.dump({"features": index}, f)
        assert make_tiles.geofabrik_pbf(1, 1) == "deep"
finally:
    patch(get_json=real_get_json, _regions=None)
    del os.environ["GEOFABRIK_INDEX"]
print("ok (geofabrik_pbf: the run's index file)")

# A Geofabrik file comes from disk, else the store's copy from today, else Geofabrik, else (Geofabrik refusing this
# runner, 2026-11-19/20: ~170 city jobs lost) an older copy in the store; the caller learns which, to copy a fresh one up.
import time, builder.osmium as osmium
URL = "https://download.geofabrik.de/asia/indonesia/java/java-latest.osm.pbf"
assert osmium.store_key(URL) == "geofabrik/asia/indonesia/java/java-latest.osm.pbf"
assert osmium.store_key(osmium.GEOFABRIK) == "geofabrik/index-v1.json"
def fetched(age, refused, on_disk=False):
    """(file's text, source, the URLs downloaded) with the store's copy `age` days old (None: no copy) and Geofabrik refusing or not."""
    asked, real, real_previous = [], (osmium.download, osmium.copy_age), osmium.previous_extract
    def download(url, folder, max_days=6):
        asked.append(url)
        if refused and url != COPY: raise SourceError(f"{url}: Connection refused")   # Geofabrik and its mirror
        with open(os.path.join(folder, url.rsplit("/", 1)[1]), "w") as f: f.write(url)
        return os.path.join(folder, url.rsplit("/", 1)[1])
    osmium.download, osmium.copy_age, osmium.previous_extract = download, lambda url: age, lambda url: None
    try:
        with tempfile.TemporaryDirectory() as folder:
            if on_disk: open(os.path.join(folder, "java-latest.osm.pbf"), "w").close()
            file, source = osmium.geofabrik(URL, folder)
            return open(file).read(), source, asked
    finally: osmium.download, osmium.copy_age, osmium.previous_extract = *real, real_previous
COPY = osmium.STORE_COPY + osmium.store_key(URL)
MIRROR = "https://download.openstreetmap.fr/extracts/asia/indonesia-latest.osm.pbf"
assert fetched(0.2, refused=False) == (COPY, "store", [COPY])         # another job fetched it today: Geofabrik not asked
assert fetched(3, refused=False) == (URL, "geofabrik", [URL])         # an older copy: Geofabrik first
assert fetched(None, refused=False) == (URL, "geofabrik", [URL])
osmium.FRESH_COPY_DAYS = osmium.STALE_COPY_DAYS                       # as the data check sets it: any usable copy first
assert fetched(3, refused=False) == (COPY, "store", [COPY])
osmium.FRESH_COPY_DAYS = 1
assert fetched(7, refused=True) == (COPY, "store", [URL, MIRROR, COPY])   # refused: last week's copy beats no tiles
assert fetched(0, refused=False, on_disk=True) == ("", "disk", [])
for age in (None, osmium.STALE_COPY_DAYS + 1):
    try: fetched(age, refused=True); raise AssertionError(f"a copy {age} days old was taken")
    except SourceError as e: assert "Connection refused" in str(e) and "store" in str(e), e
# copy_age reads the copy's Last-Modified with a HEAD request; a copy the store lacks (404) is None.
import email.utils, urllib.error
class Head:
    def __init__(self, request, timeout):
        assert request.get_method() == "HEAD", request.get_method()
        if "missing" in request.full_url: raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)
        self.headers = {"Last-Modified": email.utils.formatdate(time.time() - 2 * 86_400, usegmt=True)}
    def __enter__(self): return self
    def __exit__(self, *a): pass
real_urlopen, urllib.request.urlopen = urllib.request.urlopen, Head
try:
    assert 1.99 < osmium.copy_age(COPY) < 2.01 and osmium.copy_age(COPY + "missing") is None
finally: urllib.request.urlopen = real_urlopen
print("ok (geofabrik: disk, today's copy, Geofabrik, an older copy)")

# Geofabrik's -latest redirects to a dated file; during its nightly update that file can 404 or hang for hours while the
# day before's is served (2026-11-21: 16 cities lost). The day before's is taken, under the -latest name, before the store.
PREVIOUS = URL.replace("-latest", "-261119")
class Redirect:
    def open(self, request, timeout):
        assert request.get_method() == "HEAD" and request.full_url == URL, request.full_url
        raise urllib.error.HTTPError(URL, 307, "Temporary Redirect", {"Location": URL.replace("-latest", "-261120")}, None)
real_opener, osmium.NO_REDIRECT = osmium.NO_REDIRECT, Redirect()
try:
    assert osmium.previous_extract(URL) == PREVIOUS, osmium.previous_extract(URL)
    assert osmium.previous_extract(osmium.GEOFABRIK) is None    # the index: no dated files
finally: osmium.NO_REDIRECT = real_opener
def fetched_previous(previous, age=None):
    asked, real = [], (osmium.download, osmium.copy_age, osmium.previous_extract)
    def download(url, folder, max_days=6):
        asked.append(url)
        if url in (URL, MIRROR) or (url == previous and "refused" in url): raise SourceError("HTTP Error 404: Not Found")
        with open(os.path.join(folder, url.rsplit("/", 1)[1]), "w") as f: f.write(url)
        return os.path.join(folder, url.rsplit("/", 1)[1])
    osmium.download, osmium.copy_age, osmium.previous_extract = download, lambda url: age, lambda url: previous
    try:
        with tempfile.TemporaryDirectory() as folder:
            file, source = osmium.geofabrik(URL, folder)
            return os.path.basename(file), open(file).read(), source, asked
    finally: osmium.download, osmium.copy_age, osmium.previous_extract = real
assert fetched_previous(PREVIOUS) == ("java-latest.osm.pbf", PREVIOUS, "geofabrik", [URL, PREVIOUS])
assert fetched_previous(None, age=3) == ("java-latest.osm.pbf", COPY, "store", [URL, MIRROR, COPY])   # refused: no redirect
REFUSED = PREVIOUS + "?refused"
assert fetched_previous(REFUSED, age=3) == ("java-latest.osm.pbf", COPY, "store", [URL, REFUSED, MIRROR, COPY])
print("ok (geofabrik: the day before's file when today's is not served)")

# The store's crops: each city's box padded by CROP_PAD, boxes that meet merged; a crop that does not hold the area a
# reader asks for is dropped for the whole file, the store's copies skipped (2026-12-05).
from builder.cells import padded
near, near_too, far = (45.70, 3.00, 45.80, 3.10), (45.85, 3.15, 45.90, 3.20), (43.20, 5.30, 43.40, 5.50)
boxes = osmium.crop_boxes([near, near_too, far])
assert len(boxes) == 2, boxes        # the two 20 km apart meet once padded by 10 km; Marseille's stays apart
for r in (near, near_too, far): assert any(b[0] <= p[0] and b[1] <= p[1] and p[2] <= b[2] and p[3] <= b[3]
                                           for b in boxes for p in [padded(r, osmium.CROP_PAD)]), r
import make_tiles
real_pbf = make_tiles.geofabrik_pbf
make_tiles.geofabrik_pbf = lambda lat, lon: "france" if lon < 4 else "paca"
try:
    assert make_tiles.extract_areas("paca", [{"city": "C", "box": list(near)}, {"city": "M", "box": list(far)}]) == [far]
    # A box whose centre is outside its own outline (Sefton, 2026-12-12: an L whose box centres in Lancashire while
    # the borough is Merseyside's, so its build read an extract with none of its venues) takes the outline's extract,
    # for the build, the crop and the plan alike; a centre inside the outline is asked as before.
    ell = {"type": "Polygon", "coordinates": [[[5.0, 43.0], [5.1, 43.0], [5.1, 43.1], [3.0, 43.1], [3.0, 43.0], [3.1, 43.0], [3.1, 43.09], [5.0, 43.09], [5.0, 43.0]]]}
    make_tiles.geofabrik_pbf = lambda lat, lon: "france" if lat < 43.08 and 3.2 < lon < 4.9 else "paca"
    real_holding, make_tiles.extracts_holding = make_tiles.extracts_holding, lambda lat, lon: {make_tiles.geofabrik_pbf(lat, lon)}
    assert make_tiles.geofabrik_pbf(43.05, 4.05) == "france"                  # the box's centre, in the L's hollow
    assert make_tiles.extract_of((43.0, 3.0, 43.1, 5.1), ell) == "paca"
    assert make_tiles.extract_of((43.0, 3.0, 43.1, 5.1)) == "france"          # no outline: the centre
    assert make_tiles.extract_of((43.0, 5.0, 43.1, 5.1), ell) == "paca"       # centre inside the outline
    assert make_tiles.extract_areas("paca", [{"city": "L", "box": [43.0, 3.0, 43.1, 5.1], "_boundary": ell}]) == [(43.0, 3.0, 43.1, 5.1)]
    make_tiles.extracts_holding = lambda lat, lon: {"france", "paca"}         # the centre's region holds the outline too
    assert make_tiles.extract_of((43.0, 3.0, 43.1, 5.1), ell) == "france"     # (Bremen inside Niedersachsen's): kept
finally: make_tiles.geofabrik_pbf, make_tiles.extracts_holding = real_pbf, real_holding
real_crop_of = osmium.crop_of
osmium.crop_of = lambda pbf: boxes if open(pbf).read() == COPY else None   # the store's copy is the crop
try:
    with tempfile.TemporaryDirectory() as folder:
        whole = os.path.join(folder, "whole"); open(whole, "w").write(URL)
        assert osmium.holds(whole, (0, 0, 1, 1)) and osmium.holds(whole, None)       # a whole file holds every area
        open(whole, "w").write(COPY)
        assert osmium.holds(whole, padded(near, osmium.CROP_PAD)) and not osmium.holds(whole, (50, 2, 50.1, 2.1))
    def fetched_for(rect, refused=False):
        asked, real = [], (osmium.download, osmium.copy_age, osmium.previous_extract)
        def download(url, folder, max_days=6):
            asked.append(url)
            if refused and url != COPY: raise SourceError(f"{url}: Connection refused")
            with open(os.path.join(folder, url.rsplit("/", 1)[1]), "w") as f: f.write(url)
            return os.path.join(folder, url.rsplit("/", 1)[1])
        osmium.download, osmium.copy_age, osmium.previous_extract = download, lambda url: 0.2, lambda url: None
        try:
            with tempfile.TemporaryDirectory() as folder:
                file, source = osmium.geofabrik(URL, folder, rect=rect)
                return open(file).read(), source, asked
        finally: osmium.download, osmium.copy_age, osmium.previous_extract = real
    assert fetched_for(padded(far, osmium.CROP_PAD)) == (COPY, "store", [COPY])            # the crop holds the city
    assert fetched_for((50, 2, 50.1, 2.1)) == (URL, "geofabrik", [COPY, URL])             # it does not: the whole file
    try: fetched_for((50, 2, 50.1, 2.1), refused=True); raise AssertionError("a crop short of the area was built from")
    except SourceError as e: assert "Connection refused" in str(e), e                      # never the crop again
finally: osmium.crop_of = real_crop_of
print("ok (the store's crops: the area rule and the guard)")

# crop()'s shape is a GeoJSON Feature: the runners' osmium 1.16 refuses a bare geometry (2026-12-06, every crop failed).
shapes, real_osmium = [], osmium.osmium
osmium.osmium = lambda *args: shapes.append(json.load(open(args[args.index("-p") + 1])))
try: osmium.crop("in.pbf", [near], os.path.join(tempfile.mkdtemp(), "crop.pbf"))
finally: osmium.osmium = real_osmium
assert shapes[0]["type"] == "Feature" and shapes[0]["geometry"]["type"] == "MultiPolygon", shapes
print("ok (crop's shape is a Feature)")

# Geofabrik refusing a runner's connections (2026-11-21, 8 cities with no copy in the store yet): after the day before's,
# openstreetmap.fr's copy, at the path its listing holds: Geofabrik's without the region's own folder and with "_" for
# "-", its own names, else the smallest region above it (mix-1, 2026-12-18: Cork's and Verona's guessed paths 404'd).
G = "https://download.geofabrik.de/"
assert osmium.mirror(URL) == MIRROR   # no Java of its own: Indonesia's
assert osmium.mirror(G + "europe/united-kingdom/england/greater-london/greater-london-latest.osm.pbf") \
    == "https://download.openstreetmap.fr/extracts/europe/united_kingdom/england/greater_london-latest.osm.pbf"
assert osmium.mirror(G + "europe/turkey/turkey-latest.osm.pbf") == osmium.MIRROR + "europe/turkey-latest.osm.pbf"
assert osmium.mirror(G + "north-america/canada/nova-scotia/nova-scotia-latest.osm.pbf") \
    == osmium.MIRROR + "north-america/canada/nova_scotia-latest.osm.pbf"
assert osmium.mirror(G + "europe/spain/pais-vasco/pais-vasco-latest.osm.pbf") == osmium.MIRROR + "europe/spain/euskadi-latest.osm.pbf"
assert osmium.mirror(G + "europe/italy/nord-est/nord-est-latest.osm.pbf") == osmium.MIRROR + "europe/italy-latest.osm.pbf"
assert osmium.mirror(G + "australia-oceania/australia/act/act-latest.osm.pbf") \
    == osmium.MIRROR + "oceania/australia/australian_capital_territory-latest.osm.pbf"
assert osmium.mirror(osmium.GEOFABRIK) is None   # the index: Geofabrik's own
assert osmium.mirror(G + "europe/ireland-and-northern-ireland/ireland-and-northern-ireland-latest.osm.pbf") is None   # only part of it
# US states sit under openstreetmap.fr's census regions, kept with their "-"; the region holds those it has no file for
assert osmium.mirror(G + "north-america/us/virginia/virginia-latest.osm.pbf") == osmium.MIRROR + "north-america/us-south/virginia-latest.osm.pbf"
assert osmium.mirror(G + "north-america/us/north-carolina/north-carolina-latest.osm.pbf") \
    == osmium.MIRROR + "north-america/us-south/north-carolina-latest.osm.pbf"
assert osmium.mirror(G + "north-america/us/washington/washington-latest.osm.pbf") == osmium.MIRROR + "north-america/us-west-latest.osm.pbf"
assert osmium.mirror(G + "north-america/us/california/socal/socal-latest.osm.pbf") == osmium.MIRROR + "north-america/us-west/california-latest.osm.pbf"
assert osmium.mirror(G + "north-america/us/hawaii/hawaii-latest.osm.pbf") is None
# Every extract cities.json uses (the fixture) has a file in the listing's snapshot, or is one of these: a new city's
# extract that fails here needs its row in MIRROR_NAMES, or its place below.
NO_MIRROR = {"africa/congo-democratic-republic", "asia/bangladesh", "asia/gcc-states", "asia/iran", "asia/malaysia-singapore-brunei",
             "asia/pakistan", "asia/south-korea", "asia/taiwan", "asia/thailand", "asia/vietnam", "australia-oceania/new-zealand",
             "central-america/cuba", "central-america/guatemala", "central-america/haiti-and-domrep", "europe/albania",
             "europe/bosnia-herzegovina", "europe/bulgaria", "europe/croatia", "europe/cyprus", "europe/estonia", "europe/greece",
             "europe/hungary", "europe/ireland-and-northern-ireland", "europe/kosovo", "europe/latvia", "europe/lithuania",
             "europe/macedonia", "europe/moldova", "europe/romania", "europe/serbia", "europe/slovenia", "europe/ukraine", "north-america/us/hawaii",
             "south-america/colombia", "south-america/ecuador", "south-america/peru", "south-america/uruguay"}
listed = {line.split()[0] for line in open(osmium.MIRROR_LISTING) if line.strip() and not line.startswith("#")}
in_use = [line.strip() for line in open("fixtures/extracts-in-use.txt") if line.startswith("https://")]
unmirrored = {url.removeprefix(G).rsplit("/", 1)[0] for url in in_use if osmium.mirror(url) is None}
assert unmirrored == NO_MIRROR, (unmirrored - NO_MIRROR, NO_MIRROR - unmirrored)
assert all(osmium.mirror(url).removeprefix(osmium.MIRROR) in listed for url in in_use if osmium.mirror(url))
def fetched_mirror(served):
    asked, real = [], (osmium.download, osmium.copy_age, osmium.previous_extract)
    def download(url, folder, max_days=6):
        asked.append(url)
        if url not in served: raise SourceError(f"{url}: Connection refused")
        with open(os.path.join(folder, url.rsplit("/", 1)[1]), "w") as f: f.write(url)
        return os.path.join(folder, url.rsplit("/", 1)[1])
    osmium.download, osmium.copy_age, osmium.previous_extract = download, lambda url: 3, lambda url: PREVIOUS
    try:
        with tempfile.TemporaryDirectory() as folder:
            file, source = osmium.geofabrik(URL, folder)
            return os.path.basename(file), open(file).read(), source, asked
    finally: osmium.download, osmium.copy_age, osmium.previous_extract = real
assert fetched_mirror({MIRROR, COPY}) == ("java-latest.osm.pbf", MIRROR, "mirror", [URL, PREVIOUS, MIRROR])
assert fetched_mirror({COPY}) == ("java-latest.osm.pbf", COPY, "store", [URL, PREVIOUS, MIRROR, COPY])
print("ok (geofabrik: the mirror before the store's older copy)")

# A region the mirror has no file over may have one over a part (Ireland without Northern Ireland, mix-1/2, 2026-12-18:
# Cork and Galway lost twice to Geofabrik's refusals). A part is taken only for an area wholly inside its polygon (the
# mirror's .poly, read like osmosis'), and never under the region's name: tiles.yml copies up only "geofabrik" and "mirror".
part = osmium.parse_poly(open("fixtures/part.poly").read())
assert len(part["coordinates"]) == 3 and part["coordinates"][0][:2] == [[0.0, 0.0], [10.0, 0.0]] and part["coordinates"][2][2] == [21.0, 2.0]
assert osmium.inside(part, (1, 1, 3, 3))                # [s, w, n, e] inside
assert not osmium.inside(part, (8, 8, 12, 9))           # across the border: every corner but two inside
assert not osmium.inside(part, (-1, 2, 11, 3))          # across it with every corner outside
assert not osmium.inside(part, (1, 3, 9, 7))            # around the hole: every corner inside
assert not osmium.inside(part, (30, 30, 31, 31)) and not osmium.inside(None, (1, 1, 3, 3))
assert osmium.inside(part, (0.5, 20.5, 0.8, 21.5))      # the other ring
IRELAND = G + "europe/ireland-and-northern-ireland/ireland-and-northern-ireland-latest.osm.pbf"
PART = osmium.MIRROR + "europe/ireland-latest.osm.pbf"
assert osmium.mirror(IRELAND) is None and osmium.mirror_parts(IRELAND) == ["europe/ireland", "europe/united_kingdom/northern_ireland"]
def fetched_part(rect):
    asked, real = [], (osmium.download, osmium.copy_age, osmium.previous_extract, osmium._polygons, osmium.crop_of)
    def download(url, folder, max_days=6):
        asked.append(url)
        if url.endswith(".poly"):
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, url.rsplit("/", 1)[1]), "w") as f: f.write(open("fixtures/part.poly").read())
        elif url != PART: raise SourceError(f"{url}: Connection refused")
        else:
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, url.rsplit("/", 1)[1]), "w") as f: f.write(url)
        return os.path.join(folder, url.rsplit("/", 1)[1])
    osmium.download, osmium.copy_age, osmium.previous_extract, osmium._polygons, osmium.crop_of = download, lambda url: None, lambda url: None, {}, lambda pbf: None
    try:
        with tempfile.TemporaryDirectory() as folder:
            try: file, source = osmium.geofabrik(IRELAND, folder, rect=rect)
            except SourceError: return None, asked
            assert not os.path.exists(os.path.join(folder, IRELAND.rsplit("/", 1)[1]))   # nothing under the region's name
            return (os.path.relpath(file, folder), open(file).read(), source), asked
    finally: osmium.download, osmium.copy_age, osmium.previous_extract, osmium._polygons, osmium.crop_of = real
got, asked = fetched_part((1, 1, 3, 3))
assert got == ("openstreetmap.fr/europe/ireland-latest.osm.pbf", PART, "partial"), got
assert sum(url.endswith(".poly") for url in asked) == 1, asked   # each part's polygon fetched once a run
for rect in ((8, 8, 12, 9), (30, 30, 31, 31), None):
    got, asked = fetched_part(rect)
    assert got is None and PART not in asked, (rect, got, asked)
print("ok (geofabrik: a mirror part holding the whole area, never copied up)")

# A refused download is retried for about ten minutes, each wait jittered so parallel jobs do not ask again in step.
import random, builder.net as net
slept, real_urlopen, real_sleep = [], urllib.request.urlopen, net.time.sleep
def refuse(request, timeout): raise ConnectionRefusedError(111, "Connection refused")
urllib.request.urlopen, net.time.sleep = refuse, slept.append
random.seed(1)
try:
    with tempfile.TemporaryDirectory() as folder:
        try: net.download("https://download.geofabrik.de/x-latest.osm.pbf", folder); raise AssertionError("not refused")
        except SourceError as e: assert "Connection refused" in str(e), e
finally: urllib.request.urlopen, net.time.sleep = real_urlopen, real_sleep
assert 8 * 60 < sum(slept) < 12 * 60 and len(set(slept)) == len(slept), slept
print("ok (download: about ten minutes of jittered retries)")

# A missing file (404, 410) fails at once, no backoff: the next fallback is asked straight away (Cork's mirror path, mix-1,
# 2026-12-18: four waits, ten minutes, for a file that was never there). A 5xx is still retried.
import urllib.error
for code, tries in ((404, 1), (410, 1), (503, 5)):
    slept, asked = [], []
    def missing(request, timeout, code=code):
        asked.append(request.full_url)
        raise urllib.error.HTTPError(request.full_url, code, "x", {}, None)
    urllib.request.urlopen, net.time.sleep = missing, slept.append
    try:
        with tempfile.TemporaryDirectory() as folder:
            try: net.download("https://download.openstreetmap.fr/extracts/x-latest.osm.pbf", folder); raise AssertionError("served")
            except SourceError as e: assert f"HTTP Error {code}" in str(e), e
    finally: urllib.request.urlopen, net.time.sleep = real_urlopen, real_sleep
    assert len(asked) == tries and len(slept) == tries - 1, (code, asked, slept)
print("ok (download: a missing file fails at once)")

# A closed venue is left out of venues/ (owner, 2026-11-19, the Athens audit): opening_hours off or closed, disused or
# abandoned yes, or a lifecycle prefix (disused:, was:, abandoned:…) on its own amenity or its own name. A lifecycle
# prefix on another amenity is the place's past, not a closure: The Brunchers, amenity=cafe beside disused:amenity=restaurant.
from make_tiles import closed
assert all(closed({"amenity": "fast_food", "name": "Pizza Fan", **t}) for t in (
    {"opening_hours": "off"}, {"opening_hours": " Closed "}, {"disused": "yes"}, {"abandoned": "yes"},
    {"disused:amenity": "fast_food"}, {"was:amenity": "fast_food"}, {"abandoned:amenity": "fast_food"}, {"disused:name": "Pizza Fan"}))
assert not any(closed({"amenity": "cafe", "name": "The Brunchers", **t}) for t in (
    {}, {"disused:amenity": "restaurant"}, {"was:name": "Old Café"}, {"opening_hours": "Mo-Su off; Fr 18:00-23:00"}, {"disused": "no"}))
# A venue's names in the app's other languages ride beside name, each only when it differs from it (as places/' name_en).
from make_tiles import local_names
assert local_names({"name": "Γη", "name:en": " Gi ", "name:fr": "Γη", "name:de": "", "name:el": "Γη"}) == {"name_en": "Gi"}
assert local_names({"name": "Pizza Fan"}) == {}

# Overture's places on an area's venues only where its cities.json entry says "overture": true (review T2, 2026-11-20):
# a flag on the entry, as "streets" is, not a city name in the run.
import tempfile
class FakeArea:
    box, venues = (48.85, 2.34, 48.86, 2.35), []
asked = []
saved = {k: getattr(make_tiles, k) for k in ("geofabrik_pbf", "geofabrik", "OSM", "overture_places", "overture_facts", "osm_venues")}
patch(geofabrik_pbf=lambda lat, lon: "https://download.example/europe/x-latest.osm.pbf", geofabrik=lambda url, folder, rect=None: ("x.pbf", "disk"),
      OSM=lambda pbf, box: FakeArea(), overture_places=lambda box: asked.append(box) or [], overture_facts=lambda osm, places: {},
      osm_venues=lambda cell: [])
try:
    with tempfile.TemporaryDirectory() as out:
        for flagged in (True, False):
            asked.clear()
            make_tiles.run("Paris", (48.851, 2.341, 48.853, 2.343), out, 3, ["venues"], "extracts", city="Paris", overture=flagged)
            assert asked == ([FakeArea.box] if flagged else []), (flagged, asked)
finally:
    patch(**saved)
import json as _json
assert {"Paris", "London", "Lyon", "Marseille", "New York"} <= {e["city"] for e in _json.load(open("cities.json")) if e.get("overture") is True}   # more by batch
print("ok (Overture: the entry's flag)")
# La Réunion (mix-13, 2026-12-20): a French extract outside in_france's box asks no commune, so its terraces are
# OSM's and none fails as "commune unknown" (every cell of Saint-Denis and Saint-Pierre did).
terraced = []
saved = {k: getattr(make_tiles, k) for k in ("geofabrik_pbf", "geofabrik", "OSM", "do_terraces", "commune")}
patch(geofabrik_pbf=lambda lat, lon: "https://download.example/europe/france/reunion-latest.osm.pbf",
      geofabrik=lambda url, folder, rect=None: ("x.pbf", "disk"), OSM=lambda pbf, box: FakeArea(),
      do_terraces=lambda cells, communes, out, failures: terraced.extend(cells),
      commune=lambda lat, lon: (_ for _ in ()).throw(AssertionError("asked a commune")))
try:
    with tempfile.TemporaryDirectory() as out:
        n, failed, _ = make_tiles.run("Saint-Denis", (-20.880, 55.450, -20.879, 55.451), out, 3, ["terraces-v2"], "extracts")
    assert not failed and len(terraced) == n > 0, (failed, len(terraced), n)
finally:
    patch(**saved)
print("ok (La Réunion: no commune asked, none missed)")
# Be'er Sheva's buildings-br7 (data.gov.il): a point and a floor count per building, no outline. Each OSM footprint takes
# the floors of a point inside it, × 3 m; one holding none, or a point with 0 floors, has none (OSM's own rule stays).
from builder.buildings_measured import floors_inside
square = lambda lat, lon, d=0.0002: [{"latitude": lat + a, "longitude": lon + b} for a, b in ((0, 0), (0, d), (d, d), (d, 0))]
height = floors_inside([(31.2501, 34.7901, 4), (31.2601, 34.7901, 0), (31.2701, 34.80005, 2)])
assert height(square(31.25, 34.79)) == 12 and height(square(31.26, 34.79)) is None and height(square(31.30, 34.79)) is None
assert height(square(31.2700, 34.7998, 0.0003)) == 6   # a footprint across two grid squares finds the point in the second
print("ok (Be'er Sheva: floors from the point inside each footprint)")

# A run reads sources/ past the CDN's cache: the build stamps the run before uploaded are seen, so its cells are
# skipped (London, 2026-11-26: pass 2 read pass 1's cells as unstamped and rebuilt some 7,000 of them).
from builder import store as _store
_real, _asked = _store.published_items, []
_store.published_items = lambda layer, key, bust=False: _asked.append((layer, bust)) or [{"built": "x"}]
assert _store.published_source(Cell(1, 2)) == {"built": "x"} and _asked == [("sources", True)], _asked
_store.published_items = _real
print("ok (sources past the cache)")

# 2026-12-09: seven more Toulouse-area communes, each tiled whole by its own entry (owner): six of Toulouse Métropole and
# Ramonville-Saint-Agne (Sicoval). Each box holds its outline, and each mairie is in its own commune's outline only.
suburbs = {"Colomiers": (43.6109, 1.3348), "Tournefeuille": (43.5828, 1.3466), "Blagnac": (43.6348, 1.3973),
           "Cugnaux": (43.5371, 1.345), "Balma": (43.6058, 1.5), "Ramonville-Saint-Agne": (43.5463, 1.4754),
           "Saint-Orens-de-Gameville": (43.5519, 1.5339)}
around = ("Toulouse", "L'Union", "Quint-Fonsegrives", *suburbs)
entries = {e["city"]: e for e in json.load(open("cities.json")) if e["city"] in around}
shapes = {city: json.load(open(e["boundary"])) for city, e in entries.items()}
for city in suburbs:
    e = entries[city]
    s, w, n, e_ = bounds(shapes[city])
    assert e["box"][0] <= s and e["box"][1] <= w and n <= e["box"][2] and e_ <= e["box"][3], city
for city, (lat, lon) in suburbs.items():
    assert [c for c in shapes if contains(shapes[c], lat, lon)] == [city], city
print("ok (Toulouse's suburbs)")

# A permit feed that answers short of the published tiles (2026-12-14): the block writes no terraces tile, so the upload
# keeps the published ones, and its cells count as failed; at half or more, or with few on record, it writes as before.
import tempfile
import make_tiles as mt
from builder import patch, store
cell = mt.cells_in(48.8600, 2.3400, 48.8601, 2.3401)[0]
pin = lambda n, kind="TERRASSE": [{"kind": kind, "coordinate": {"latitude": cell.lat, "longitude": cell.lon}, "name": str(i)} for i in range(n)]
published = {cell.key: pin(20) + pin(30, "TERRASSE (OSM)")}
assert "3 against 20" in mt.short_permits([cell], {cell.key: pin(3)}, published)
assert mt.short_permits([cell], {cell.key: pin(10)}, published) is None                               # half: kept
assert mt.short_permits([cell], {cell.key: []}, {cell.key: pin(9)}) is None                           # too few on record
assert mt.short_permits([cell], {cell.key: []}, {cell.key: mt.SourceError("store: HTTP 500")}) is None  # not read: no judgement
feed = {"city": "Testville"}
saved_store = store.STORE
try:
    store.STORE = "https://store.invalid/tiles/"
    patch(osm_terraces=lambda r: [], permit_city=lambda c, communes: feed, published_sources=lambda out, cells: {},
          published_items=lambda layer, key, bust=False: published[key] if layer == "terraces-v2" else [])
    for answer, written in ((pin(2), False), (pin(15), True)):
        patch(permits=lambda f, r, answer=answer: answer)
        with tempfile.TemporaryDirectory() as out:
            failures = []
            mt.do_terraces([cell], {}, out, failures)
            assert (mt.read(mt.path(out, "terraces-v2", cell)) is not None) == written, (answer, failures)
            assert bool(failures) != written and (written or "2 against 20" in failures[0][2]), failures
finally:
    store.STORE = saved_store
print("ok (a short permit feed keeps the published tiles)")

# Turku's buildings (2026-12-19): a point or a line among the polygons is passed over, not a crash of the whole city.
from builder.shapes import footprints
square = [[22.26, 60.45], [22.261, 60.45], [22.261, 60.451], [22.26, 60.451], [22.26, 60.45]]
got = footprints([{"geometry": {"type": "Point", "coordinates": [22.26, 60.45]}, "properties": {}},
                  {"geometry": {"type": "LineString", "coordinates": square}, "properties": {}},
                  {"geometry": {"type": "Polygon", "coordinates": [square]}, "properties": {}},
                  {"geometry": None, "properties": {}}], lambda p: 9)
assert len(got) == 1, got
print("ok (a point or a line among the footprints)")

# A permit feed that fails (Tartu's behind a bot wall, 2026-12-19): on a cell it never built, OSM's terraces alone and no
# feed credited; on a cell whose sources/ names it, the cell fails as before, so the upload keeps its published tile.
def broken(f, r): raise mt.SourceError("gis.example: HTTP 403")
patch(osm_terraces=lambda r: pin(2, "TERRASSE (OSM)"), permit_city=lambda c, communes: feed, published_sources=lambda out, cells: {},
      permits=broken, log=lambda m: None)
for credited, written in ((None, True), ("Testville", False)):
    with tempfile.TemporaryDirectory() as out:
        if credited: mt.write(mt.path(out, "sources", cell), [{"permits": credited}])
        failures = []
        mt.do_terraces([cell], {}, out, failures)
        assert (mt.read(mt.path(out, "terraces-v2", cell)) is not None) == written, (credited, failures)
        assert bool(failures) != written, failures
        if written:
            assert len(mt.read(mt.path(out, "terraces-v2", cell))) == 2
            assert mt.read(mt.path(out, "sources", cell))[0]["permits"] is None
print("ok (a failing permit feed on cells it never built: OSM terraces only)")

# A host that times out every range (data.bev.gv.at from a runner, 2026-12-19) is skipped after DEAD_AFTER, as get() skips it.
import builder.net as net
calls = []
def timing_out(request, timeout=None): calls.append(request.full_url); raise TimeoutError("timed out")
saved = net.urllib.request.urlopen, net.WAITS
net.urllib.request.urlopen, net.WAITS = timing_out, ()
try:
    for k in range(net.DEAD_AFTER + 2):
        try: net.get_range("https://ranges.invalid/a.tif", 0, 15); raise AssertionError("answered")
        except net.SourceError as e: assert ("skipped" in str(e)) == (k >= net.DEAD_AFTER), (k, e)
    assert len(calls) == net.DEAD_AFTER, calls
finally:
    net.urllib.request.urlopen, net.WAITS = saved
print("ok (a host timing out every range is skipped)")

# A host answering 404 is alive: absent files (CLSS sheets outside its survey, Maribor 2026-12-22) never skip it.
# A fresh copy of net.py: the fakes above replace get() wherever it is held.
import importlib.util
spec = importlib.util.spec_from_file_location("net_fresh", "builder/net.py"); fresh = importlib.util.module_from_spec(spec); spec.loader.exec_module(fresh)
asked = []
def absent(request, timeout=None, context=None): asked.append(request.full_url); raise fresh.urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)
fresh.urllib.request.urlopen, saved = absent, urllib.request.urlopen
try:
    for k in range(fresh.DEAD_AFTER + 2):
        try: fresh.get(f"https://absent.invalid/{k}.tif", waits=(), gap=0); raise AssertionError("answered")
        except fresh.SourceError as e: assert "HTTP 404" in str(e), (k, e)
    assert len(asked) == fresh.DEAD_AFTER + 2, asked
finally:
    urllib.request.urlopen = saved
print("ok (a host answering 404 is never skipped)")

# Calgary (2026-12-18): a building's polygon is text, its roof as facets. Two triangles make one square outline.
from builder.buildings_vector import facets_outline
def facet(*ring): return "MULTILINESTRING Z (" + ",".join(f"({a[0]} {a[1]} 9,{b[0]} {b[1]} 9)" for a, b in zip(ring, ring[1:] + ring[:1])) + ")"
a, b, c, d = (-114.06, 51.05), (-114.0598, 51.05), (-114.0598, 51.0502), (-114.06, 51.0502)
square = facets_outline(f"GEOMETRYCOLLECTION Z ({facet(a, b, c)}, {facet(a, c, d)})")
assert square["type"] == "Polygon" and len(square["coordinates"]) == 1 and {tuple(round(v, 6) for v in p) for p in square["coordinates"][0]} >= {a, b, c, d}, square
assert facets_outline("GEOMETRYCOLLECTION Z EMPTY") is None
print("ok (Calgary's roof facets)")
