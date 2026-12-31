"""Building heights measured from elevation: lidar and other heights grids (London, Washington DC, Naples, Florence, Belfast, Kobe,
Flanders, Prague; COGs read by range for Wales, Austria and New Zealand), USGS ground, Seattle, Virginia Beach, Yarra's
meshes."""
import array, csv, functools, html, http.cookiejar, io, json, math, os, re, struct, sys, time, urllib.error, urllib.parse, urllib.request, zipfile, zlib
from builder import ROOT
from builder.cells import contains, padded
from builder.net import download, get, get_json, get_range, log, Ranged, redact, SECRET_ENVS, SourceError, with_intermediate
from builder.projections import bng, from_tm, irish_grid, laea_europe, lcc, lv95_to_wgs84, nztm, tm_constants, to_tm, wgs84_to_krovak, wgs84_to_lambert72, wgs84_to_tm, wgs84_to_utm
from builder.shapes import building, from_floors, number, outer_rings
from builder.formats import bigtiff_tags, esri_ascii, funzipped, geotiff, mesh_faces, multipart_part, tiff_block, tiff_tags
from builder.extract import osm_buildings
from builder.apis import arcgis

# The Environment Agency's LIDAR Composite, 1 m (England; London from the National LIDAR Programme's 2018–2021
# surveys), read through its WCS: no key, a DEFLATE GeoTIFF in British National Grid metres for any window.
LIDAR_WCS = "https://environment.data.gov.uk/spatialdata/{}/wcs?service=WCS&version=2.0.1&request=GetCoverage&coverageId={}" \
            "&format=image/tiff&subset=E({},{})&subset=N({},{})&geotiff:compression=DEFLATE"
LIDAR = {"dsm": ("lidar-composite-digital-surface-model-first-return-dsm-1m", "df4e3ec3-315e-48aa-aaaf-b5ae74d7b2bb__Lidar_Composite_Elevation_FZ_DSM_1m"),
         "dtm": ("lidar-composite-digital-terrain-model-dtm-1m", "13787b9a-26a4-4775-8523-806d13af58fc__Lidar_Composite_Elevation_DTM_1m")}
LIDAR_CHUNK = 2000   # metres a side, on the grid: one DSM and one DTM request each (~8 MB apiece, 3–6 s)
LIDAR_KEPT = 64      # chunks held (8 MB each): two rows of blocks across Greater London, so each is asked once a run
LIDAR_PERCENTILE = 0.9
VOID = -32768        # a chunk's no-height pixel
_lidar = {}          # (east, north) of a chunk's south-west corner → array('h') of heights in decimetres, row 0 north

def lidar_tiff(kind, e0, n0, e1, n1):
    """One window of the DSM or the DTM, parsed inside the retry: a truncated or XML answer is asked again."""
    return get(LIDAR_WCS.format(*LIDAR[kind], e0, e1, n0, n1), parse=geotiff)

def kept(cache, key, read, most):
    """`read()`'s answer for `key`, held in `cache` (the most recent last), the oldest dropped past `most`."""
    if key in cache:
        cache[key] = cache.pop(key)
        return cache[key]
    cache[key] = value = read()
    while len(cache) > most: del cache[next(iter(cache))]
    return value

def decimetres(heights):
    """Heights above ground in metres (None where the source has none) as a chunk: array('h') of decimetres, VOID
    where None or within 0.5 m of the ground (ground, or a void the source filled from it)."""
    return array.array("h", (VOID if h is None or abs(h) < 0.5 else max(-32767, min(32767, round(h * 10))) for h in heights))

def on_grid(name, grids, e0, n0, size):
    """Every grid (geotiff()'s or esri_ascii()'s answer) on the chunk's own: no resampling, one pixel a metre."""
    if any(g[:4] != (e0, n0 + size, size, size) for g in grids):
        raise SourceError(f"{name}: chunk {e0},{n0} came back on another grid ({[g[:4] for g in grids]})")

def placed(name, grid, e0, n0, size, off=0.1):
    """A grid set on its chunk where its corner says, the rest no data: a coastal tile cut short (the sea's rows or
    columns left out), or one reaching past the chunk (its overlap kept). A corner within `off` of the metre is the
    metre's; one further off is on another grid."""
    west, north, width, height, values = grid
    x0, y0 = west - e0, n0 + size - north
    if abs(x0 - round(x0)) > off or abs(y0 - round(y0)) > off:
        raise SourceError(f"{name}: chunk {e0},{n0} came back on another grid ({grid[:4]})")
    x0, y0 = round(x0), round(y0)
    if (x0, y0, width, height) == (0, 0, size, size): return e0, n0 + size, size, size, values
    out = array.array("f", [float("-inf")]) * (size * size)
    a, b = max(0, x0), min(size, x0 + width)
    for r in range(max(0, y0), min(size, y0 + height)):
        if a < b: out[r * size + a:r * size + b] = values[(r - y0) * width + a - x0:(r - y0) * width + b - x0]
    return e0, n0 + size, size, size, out

def surface_less_ground(surface, ground, nodata=-1e30):
    return decimetres(None if a <= nodata or g <= nodata else a - g for a, g in zip(surface[4], ground[4]))

def lidar_chunk(e0, n0):
    """Heights above ground in one chunk, decimetres: DSM (first return) minus DTM. VOID where either has no data or
    the two are within 0.5 m: ground, or a void the composite filled from the DTM — dark glass returns nothing, and
    30 St Mary Axe reads under 0.5 m over most of its footprint (its 90th percentile 180.3 m with them left out)."""
    def read():
        surface, ground = (lidar_tiff(k, e0, n0, e0 + LIDAR_CHUNK, n0 + LIDAR_CHUNK) for k in ("dsm", "dtm"))
        on_grid("lidar", (surface, ground), e0, n0, LIDAR_CHUNK)
        return surface_less_ground(surface, ground)
    return kept(_lidar, (e0, n0), read, LIDAR_KEPT)

def pixel_centres(ring):
    """The 1 m pixels whose centre the ring (grid metres) holds, each as its south-west corner (east, north), row by row."""
    edges = list(zip(ring, ring[1:] + ring[:1]))
    for north in range(math.floor(min(y for _, y in ring)), math.ceil(max(y for _, y in ring))):
        y = north + 0.5
        xs = sorted(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in edges if (a[1] > y) != (b[1] > y))
        for x0, x1 in zip(xs[::2], xs[1::2]):
            for east in range(math.ceil(x0 - 0.5), math.floor(x1 - 0.5) + 1): yield east, north

def raster_height(outline, project, size, chunk, origin=(0, 0)):
    """A heights grid's height for one footprint: the 90th percentile of the heights of the 1 m pixels whose centre it
    holds (the maximum is a mast or a spire, the median half a pitched roof), ground and void pixels left out. None
    under 4 pixels, or under 2 m: a building the survey saw as ground was built after it. `project` takes (lat, lon)
    to the grid's metres, `chunk(e0, n0)` answers the size × size chunk whose south-west corner that is (row 0
    north, decimetres, VOID), the chunks laid from `origin`."""
    heights, at, pixels = [], None, None
    for east, north in pixel_centres([project(p["latitude"], p["longitude"]) for p in outline]):
        e0, n0 = origin[0] + (east - origin[0]) // size * size, origin[1] + (north - origin[1]) // size * size
        if at != (e0, n0): at, pixels = (e0, n0), chunk(e0, n0)
        h = pixels[(n0 + size - 1 - north) * size + east - e0]
        if h != VOID: heights.append(h)
    if len(heights) < 4: return None
    heights.sort()
    rank = LIDAR_PERCENTILE * (len(heights) - 1)
    lo = int(rank)
    h = (heights[lo] + (heights[min(lo + 1, len(heights) - 1)] - heights[lo]) * (rank - lo)) / 10
    return h if h >= 2 else None

def on_osm(height, base=None):
    """A combine row's fetch: OpenStreetMap's footprints (or the row's own, `base`), each with `height(outline)` where it reads one."""
    return lambda rect: [building(b["outline"], h) for b in (base or osm_footprints)(rect) if (h := height(b["outline"])) is not None]

def osm_footprints(rect): return osm_buildings(rect, True)   # a combine row's footprints, with the tag that gave each height

# The same composite as files (2026-12-11): on 2026-12-11 the WCS answered HTTP 429 to every GetCoverage, one small
# window included, while DEFRA's survey download, on the same host, served the 2022 composite's 5 km squares (a zip
# holding a 5000 px LZW float32 GeoTIFF, ~65 MB, OGL v3). A run turns to the files for good at the WCS's first 429
# or once net.get gives the host up. A square the download has neither file for (the sea, unsurveyed ground) is no data;
# "not found" is believed only when asked again (2026-12-28: a file answered 404 once and came moments later), and a square
# with one file of the two fails its cells, whose published tiles stay.
EA_FILE = "https://environment.data.gov.uk/tiles/collections/survey/{}/2022/1/{}"
EA_FILES = {"dsm": "lidar_composite_first_return_dsm", "dtm": "lidar_composite_dtm"}
EA_SQUARE = 5000     # metres a file's side
EA_KEPT = 6          # squares held (50 MB each as decimetres)
EA_ASK_AGAIN = (10, 30)   # seconds before a "not found" file is asked a second and a third time
_ea, _ea_without, _wcs_refused = {}, {}, []   # squares held; {corner: why it fails, None for no survey}, kept for the run

def ea_square(e0, n0):
    """The download's name for the 5 km square whose south-west corner is (e0, n0): SJ7595 for SJ79NE."""
    return f"{os_quarter(e0, n0)[:2]}{e0 % 100_000 // 1000:02d}{n0 % 100_000 // 1000:02d}"

def tif_in_zip(raw):
    """The GeoTIFF inside a survey download's zip (beside its world file, metadata and GeoPackage)."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".tif")]
        if len(names) != 1: raise SourceError(f"survey zip holds {len(names)} GeoTIFFs")
        return z.read(names[0])

def ea_file(kind, e0, n0):
    """One square of the DSM or the DTM as geotiff() answers it; None where the download has no file, each time asked."""
    for wait in (0, *EA_ASK_AGAIN):
        time.sleep(wait)
        try: return get(EA_FILE.format(EA_FILES[kind], ea_square(e0, n0)), parse=lambda raw: geotiff(tif_in_zip(raw)))
        except SourceError as e:
            if "HTTP 404" not in str(e): raise
    return None

def ea_chunk(e0, n0):
    """Heights above ground in one 5 km square, decimetres: lidar_chunk's rule on the downloaded files."""
    def read():
        if (e0, n0) not in _ea_without:
            surface, ground = ea_file("dsm", e0, n0), ea_file("dtm", e0, n0)
            if surface is not None and ground is not None:
                on_grid("EA survey files", (surface, ground), e0, n0, EA_SQUARE)
                return surface_less_ground(surface, ground)
            _ea_without[(e0, n0)] = None if surface is ground else \
                f"EA survey files: {ea_square(e0, n0)} has no {'surface' if surface is None else 'ground'} file, only the other"
        if _ea_without[(e0, n0)]: raise SourceError(_ea_without[(e0, n0)])
        return array.array("h", [VOID]) * (EA_SQUARE * EA_SQUARE)
    return kept(_ea, (e0, n0), read, EA_KEPT)

def wcs_refusing(error):
    """The WCS's answer is a refusal the files get round: a 429, or net.get giving the host up after its retries."""
    return "HTTP 429" in str(error) or "skipped, failed" in str(error)

def lidar_height(outline):
    if not _wcs_refused:
        try: return raster_height(outline, bng, LIDAR_CHUNK, lidar_chunk)
        except SourceError as e:
            if not wcs_refusing(e): raise
            _wcs_refused.append(str(e))
            log(f"    England lidar: the WCS refused ({e}); the survey's 5 km files for the rest of the run")
    return raster_height(outline, bng, EA_SQUARE, ea_chunk)

lidar = on_osm(lidar_height)

def floors_inside(points):
    """A combine row's height(outline) from (lat, lon, floors) points, one a building: the floors of a point inside the
    outline, × 3 m (None for none, or 0 floors). Points kept in squares of 0.001°, about 100 m."""
    grid = {}
    for lat, lon, floors in points: grid.setdefault((math.floor(lat * 1000), math.floor(lon * 1000)), []).append((lat, lon, floors))
    def height(outline):
        lats, lons = [p["latitude"] for p in outline], [p["longitude"] for p in outline]
        ring = {"type": "Polygon", "coordinates": [[[p["longitude"], p["latitude"]] for p in outline]]}
        return next((from_floors(f) for y in range(math.floor(min(lats) * 1000), math.floor(max(lats) * 1000) + 1)
                     for x in range(math.floor(min(lons) * 1000), math.floor(max(lons) * 1000) + 1)
                     for lat, lon, f in grid.get((y, x), ()) if contains(ring, lat, lon)), None)
    return height

# Be'er Sheva's מבנים (buildings-br7, data.gov.il, the municipality's; licence "Other (Open)", credited as open with
# attribution): 26,350 buildings as a centroid and `floors`, no outline (the GeoJSON download refuses non-browsers;
# the datastore API answers, all of it in one request), on OSM's footprints.
BEER_SHEVA_BR7 = ("https://data.gov.il/api/3/action/datastore_search?resource_id=676cfeb1-d257-4870-9d93-26c1aeced98b"
                  "&limit=32000&fields=floors,lat,lon")

@functools.cache
def beer_sheva_height():
    rows = get(BEER_SHEVA_BR7, parse=json.loads)["result"]["records"]
    return floors_inside((number(r["lat"]), number(r["lon"]), number(r["floors"])) for r in rows if number(r["lat"]) and number(r["lon"]))

beer_sheva = on_osm(lambda outline: beer_sheva_height()(outline))

# Singapore's HDB blocks (Housing & Development Board, data.gov.sg, Singapore Open Data Licence v1.0), 2026-12-21: a
# point per block and its highest floor, heights/singapore-hdb.csv (heights/singapore_hdb.py joins the two datasets,
# which share no key), on OSM's footprints. Public housing only: the rest of the city takes Google's raster (the row).
@functools.cache
def singapore_hdb_height():
    with open(os.path.join(ROOT, "heights", "singapore-hdb.csv")) as f:
        return floors_inside((float(r["lat"]), float(r["lon"]), int(r["floors"])) for r in csv.DictReader(f))

# Switzerland's federal buildings register (GWR; Bundesamt für Statistik, MADD public download, "Freie Nutzung.
# Quellenangabe ist Pflicht."), 2026-12-16, for a city swissBUILDINGS3D 3.0 serves no CityGML (Lausanne): one zip per
# canton, a tab-separated row per building with its point in LV95 (GKODE, GKODN), its commune (GGDENR) and its floors
# above ground (GASTW); only standing buildings (GSTAT 1004). On OSM's footprints, as Be'er Sheva's.
GWR = "https://public.madd.bfs.admin.ch/{}.zip"

def gwr_points(rows, commune):
    """(lat, lon, floors) for each standing building of the commune with a point and a floor count."""
    return [(*lv95_to_wgs84(float(r["GKODE"]), float(r["GKODN"])), number(r["GASTW"])) for r in rows
            if r["GGDENR"] == commune and r["GSTAT"] == "1004" and r["GKODE"] and r["GKODN"] and number(r["GASTW"])]

@functools.cache
def gwr_height(canton, commune):
    with zipfile.ZipFile(download(GWR.format(canton), os.path.join("extracts", "gwr"), max_days=30)) as z:
        rows = csv.DictReader(io.TextIOWrapper(z.open("gebaeude_batiment_edificio.csv"), "utf-8"), delimiter="\t")
        return floors_inside(gwr_points(rows, commune))

def gwr(canton, commune):
    """A combine row's fetch: the commune's GWR floors (canton: the MADD file's code, "vd"; commune: its BFS number)."""
    return on_osm(lambda outline: gwr_height(canton, commune)(outline))

# DC GIS's 2024 LiDAR Normalized Digital Surface Model (CC0): height above ground, 1 m float32, on its own grid,
# Maryland State Plane metres (NAD83 (HARN), EPSG:2804), read whole-pixel through exportImage (nearest neighbour,
# the box on the grid's metres: no resampling). The server's limit is 15,000 × 4,100 pixels a request. OSM's
# footprints in DC came from DC GIS's own outlines, on the same datum: projected with no shift. Negative heights are
# its no-data (water reads −5).
DC_NDSM = ("https://imagery.dcgis.dc.gov/dcgis/rest/services/Lidar/nDSM_2024/ImageServer/exportImage?bbox={},{},{},{}"
           "&bboxSR=2804&imageSR=2804&size={},{}&format=tiff&pixelType=F32&interpolation=RSP_NearestNeighbor&compression=None&f=image")
MARYLAND = lcc(6_378_137.0, 1 / 298.257222101, 39.45, 38.3, 37 + 40 / 60, -77, 400_000, 0)
DC_CHUNK = 2000      # metres a side: one request (16 MB uncompressed, ~20 s; LZW's pure-Python decoding costs what it saves)
_dc = {}

def dc_tiff(e0, n0, e1, n1):
    return get(DC_NDSM.format(e0, n0, e1, n1, e1 - e0, n1 - n0), parse=geotiff)

def dc_chunk(e0, n0):
    def read():
        tiff = dc_tiff(e0, n0, e0 + DC_CHUNK, n0 + DC_CHUNK)
        on_grid("DC nDSM", (tiff,), e0, n0, DC_CHUNK)
        return decimetres(v if v > 0 else None for v in tiff[4])
    return kept(_dc, (e0, n0), read, LIDAR_KEPT)

def dc_height(outline): return raster_height(outline, MARYLAND[0], DC_CHUNK, dc_chunk)

washington_dc = on_osm(dc_height)

def surface_less_ground_chunk(name, layer, cache, size, nodata):
    """A chunk(e0, n0) for raster_height from a source that answers any window of its surface and its ground models on
    the grid as asked: layer(kind, e0, n0, e1, n1) for kind "surface" and "ground", geotiff()'s answer each."""
    def chunk(e0, n0):
        def read():
            surface, ground = (layer(k, e0, n0, e0 + size, n0 + size) for k in ("surface", "ground"))
            on_grid(name, (surface, ground), e0, n0, size)
            return surface_less_ground(surface, ground, nodata)
        return kept(cache, (e0, n0), read, LIDAR_KEPT)
    return chunk

# Flanders (2026-12-07; Antwerp, Ghent): Digitaal Vlaanderen's Digitaal Hoogtemodel Vlaanderen II (DHMV II, lidar
# 2013–2015), a DSM and a DTM at 1 m ("Modellicentie voor gratis hergebruik", "Bron: Digitaal Vlaanderen"), read
# through its WCS as England's: a window a chunk on Lambert 72 (EPSG:31370), float32, uncompressed (it ignores
# DEFLATE), -9999 off Flanders. The answer is multipart/related: the coverage's GML, then the GeoTIFF.
FLANDERS_WCS = ("https://geo.api.vlaanderen.be/DHMV/wcs?service=WCS&version=2.0.1&request=GetCoverage&coverageId=DHMVII_{}_1m"
                "&format=image/tiff&subset=x({},{})&subset=y({},{})")
FLANDERS_LAYERS = {"surface": "DSM", "ground": "DTM"}
FLANDERS_CHUNK = 2000   # metres a side: 16 MB a layer, ~4 s
_flanders = {}

def flanders_geotiff(raw): return geotiff(multipart_part(raw, "image/tiff"))

def flanders_tiff(kind, e0, n0, e1, n1):
    return get(FLANDERS_WCS.format(FLANDERS_LAYERS[kind], e0, e1, n0, n1), parse=flanders_geotiff)

def flanders_height(outline):
    chunk = surface_less_ground_chunk("DHMV II", lambda *a: flanders_tiff(*a), _flanders, FLANDERS_CHUNK, -9999)
    return raster_height(outline, wgs84_to_lambert72, FLANDERS_CHUNK, chunk)

flanders = on_osm(flanders_height)

# Czechia (2026-12-07; Prague): ČÚZK's DMP 1G (digital surface model, 1st generation, from 2009–2013 aerial imagery)
# less its DMR 5G (terrain), each an ImageServer on S-JTSK / Krovak East North (EPSG:5514; the services' wkid
# 102067), 2 m natively, read at 1 m through exportImage (nearest neighbour) on our own grid. Rights: "žádné podmínky
# neplatí" in the ATOM feeds, CC BY 4.0 linked on their index, "© ČÚZK": credited under CC BY 4.0. A thin tower
# reads low (the Žižkov TV tower's 216 m reads 129 m at most), and towers newer than the survey are missing.
CUZK_EXPORT = ("https://ags.cuzk.gov.cz/arcgis2/rest/services/{}/ImageServer/exportImage?bbox={},{},{},{}&bboxSR=5514"
               "&imageSR=5514&size={},{}&format=tiff&pixelType=F32&interpolation=RSP_NearestNeighbor&compression=None&f=image")
CUZK_LAYERS = {"surface": "dmp1g", "ground": "dmr5g"}
CUZK_CHUNK = 1000       # metres a side: 4 MB a layer, 3–6 s (a 2 km square took 25–50 s, 2026-12-07)
_cuzk = {}

def cuzk_tiff(kind, e0, n0, e1, n1):
    return get(CUZK_EXPORT.format(CUZK_LAYERS[kind], e0, n0, e1, n1, e1 - e0, n1 - n0), parse=geotiff)

def czechia_height(outline):
    chunk = surface_less_ground_chunk("ČÚZK DMP 1G", lambda *a: cuzk_tiff(*a), _cuzk, CUZK_CHUNK, -9999)
    return raster_height(outline, wgs84_to_krovak, CUZK_CHUNK, chunk)

czechia = on_osm(czechia_height)

# Norway (2026-12-16; Bergen, Trondheim): Kartverket's Nasjonal høydemodell, DOM (surface) less DTM (terrain)
# at 1 m, from the national lidar, through its WCS 1.0.0 on UTM 32 (EPSG:25832, which holds both): no key, float32
# GeoTIFF for any window. Geonorge's record: "Åpne data", no conditions; credited as CC BY 4.0 (its 10 m sibling's), the
# stricter reading.
NORWAY_WCS = ("https://wcs.geonorge.no/skwms1/wcs.hoyde-{0}-nhm-25832?service=WCS&version=1.0.0&request=GetCoverage"
              "&coverage=nhm_{0}_topo_25832&crs=EPSG:25832&bbox={1},{2},{3},{4}&width={5}&height={6}&format=GeoTIFF")
NORWAY_LAYERS = {"surface": "dom", "ground": "dtm"}
NORWAY_CHUNK = 1000   # metres a side: 4 MB a layer
_norway = {}

def norway_tiff(kind, e0, n0, e1, n1):
    return get(NORWAY_WCS.format(NORWAY_LAYERS[kind], e0, n0, e1, n1, e1 - e0, n1 - n0), parse=geotiff)

def norway_height(outline):
    chunk = surface_less_ground_chunk("Nasjonal høydemodell", norway_tiff, _norway, NORWAY_CHUNK, -9999)
    return raster_height(outline, lambda lat, lon: wgs84_to_utm(lat, lon, 32), NORWAY_CHUNK, chunk)

norway = on_osm(norway_height)

# Bolzano (2026-12-18): the Provincia autonoma di Bolzano's DSM and DTM at 0.5 m over the province's settled areas
# (lidar, 2013; CC0 on data.civis.bz.it), through its WCS 2.0.1 on UTM 32 (EPSG:25832): float32 GeoTIFF for any
# window, read here at 1 m (scale 0.5). Its pixels' edges lie a quarter metre off the metre (679999.75), so a window
# comes back that far from the one asked: taken as the one asked. The Duomo's bell tower reads 66.9 m.
BOLZANO_WCS = ("https://geoservices9.civis.bz.it/geoserver/ows?service=WCS&version=2.0.1&request=GetCoverage"
               "&coverageId=p_bz-Elevation__Digital{}Model-0.5m&format=image/tiff&subset=E({},{})&subset=N({},{})&scaleFactor=0.5")
BOLZANO_LAYERS = {"surface": "Elevation", "ground": "Terrain"}
BOLZANO_CHUNK = 1000   # metres a side: 4 MB a layer at 1 m
_bolzano = {}

def bolzano_tiff(kind, e0, n0, e1, n1):
    west, north, width, height, values = get(BOLZANO_WCS.format(BOLZANO_LAYERS[kind], e0, e1, n0, n1), parse=geotiff)
    if abs(west - e0) > 0.5 or abs(north - n1) > 0.5: raise SourceError(f"Bolzano DSM: window {e0},{n0} came back at {west},{north}")
    return e0, n1, width, height, values

def bolzano_height(outline):
    chunk = surface_less_ground_chunk("Bolzano DSM", bolzano_tiff, _bolzano, BOLZANO_CHUNK, -9999)
    return raster_height(outline, lambda lat, lon: wgs84_to_utm(lat, lon, 32), BOLZANO_CHUNK, chunk)

bolzano = on_osm(bolzano_height)

# Slovenia (2026-12-18; Ljubljana, Maribor): GURS's Ciklično lasersko skeniranje Slovenije (CLSS, lidar 2023–2025), its
# nDMP (the surface's height above the terrain), one GeoTIFF a 1 km sheet on D96/TM (EPSG:3794), named by its south-west
# corner in km: 0.5 m, uncompressed strips of int16 whole metres (-32767 for none; Ljubljana's block) or of float32
# metres (Maribor's). The files lie on the CLSS viewer's
# store (assets.flycom.si) in each survey block's folder: a row names its block, and the sheets lying in another. The
# store answers 429 to quick requests: two seconds between them. GURS's data are CC BY 4.0. The grid counts half
# metres, as Scotland's.
CLSS_NDMP = "https://assets.flycom.si/clss/raw/{}/zls/ndmp/nDMP_{}_{}.tif"
CLSS_SHEET = 2000    # half metres a sheet's side
CLSS_NONE = -32767
_clss = {}

def d96(lat, lon): return wgs84_to_tm(lat, lon, 15, 0.9999, 500_000, -5_000_000)

CLSS_TYPES = {(16, 2): "h", (32, 3): "f"}   # (bits, sample format) → the values' array type

def clss_layout(tags):
    """The tags, checked as a CLSS sheet: one band of int16 or float32, uncompressed, 2000 px a side at 0.5 m."""
    if ((tags.get(258, (0,))[0], tags.get(339, (1,))[0]) not in CLSS_TYPES or (tags.get(259, (1,))[0], tags.get(277, (1,))[0],
            tags[256][0], tags[257][0], tags.get(33550, ())[:2]) != (1, 1, CLSS_SHEET, CLSS_SHEET, (0.5, 0.5))):
        raise SourceError("not a CLSS nDMP sheet (int16 or float32, uncompressed, 2000 px at 0.5 m)")
    return tags

def clss_metres(raw, e0, n0):
    """A sheet's heights, row 0 north, metres (None where none), its corner checked against (e0, n0) in half metres: the
    tie point is its first pixel's centre."""
    order, tags = tiff_tags(raw, check=clss_layout)
    if (round(tags[33922][3] * 2 - 0.5), round(tags[33922][4] * 2 + 0.5)) != (e0, n0 + CLSS_SHEET):
        raise SourceError(f"CLSS nDMP: sheet {e0 // 2000}_{n0 // 2000} lies at {tags[33922][3:5]}")
    values = array.array(CLSS_TYPES[(tags[258][0], tags[339][0])], b"".join(raw[start:start + size] for start, size in zip(tags[273], tags[279])))
    if order != ("<" if sys.byteorder == "little" else ">"): values.byteswap()
    if len(values) != CLSS_SHEET * CLSS_SHEET: raise SourceError("CLSS nDMP: a sheet cut short")
    return [None if v == CLSS_NONE else float(v) for v in values]

def clss(block, elsewhere=None):
    """A combine row's fetch on CLSS's nDMP: each sheet in `block`'s folder, or in the folder `elsewhere` gives it
    ({folder: "478_97 479_101 …"}). A sheet the store lacks gives no heights."""
    folder = {sheet: b for b, sheets in (elsewhere or {}).items() for sheet in sheets.split()}
    def chunk(e0, n0):
        def read():
            sheet = f"{e0 // 2000}_{n0 // 2000}"
            try: raw = get(CLSS_NDMP.format(folder.get(sheet, block), *sheet.split("_")), gap=2)
            except SourceError as e:
                if "HTTP 404" not in str(e): raise
                return array.array("h", [VOID]) * (CLSS_SHEET * CLSS_SHEET)
            return decimetres(clss_metres(raw, e0, n0))
        return kept(_clss, (e0, n0), read, LIDAR_KEPT)
    def height(outline): return raster_height(outline, lambda lat, lon: tuple(2 * v for v in d96(lat, lon)), CLSS_SHEET, chunk)
    fetch = on_osm(height)
    fetch.source = ("clss", block)
    return fetch

# Portugal (2026-12-18; Braga, Coimbra, Faro): DGT's LiDAR 2024–2025 Modelos Digitais de Superfície and do Terreno
# (MDS-50cm, MDT-50cm; CC BY 4.0), one float32 GeoTIFF a 1 km sheet on PT-TM06 (EPSG:3763), 0.5 m, -999 for none, mainland
# only (no Madeira: Funchal stays on OSM). The STAC search is public and names each sheet's download; the download wants
# a session on DGT's Centro de Dados, opened by its Keycloak login form with the owner's free account (DGT_USERNAME,
# DGT_PASSWORD: never logged, never in a URL; a row without them is passed over, buildings_table.usable). The grid counts
# half metres, as CLSS's.
DGT = "https://cdd.dgterritorio.gov.pt"
DGT_LOGIN = ("DGT_USERNAME", "DGT_PASSWORD")
SECRET_ENVS.extend(DGT_LOGIN)
DGT_SHEET = 2000     # half metres a sheet's side
DGT_NONE = -999
PT_TM06 = tm_constants(6_378_137.0, 1 / 298.257222101, -8.133108333333, 1.0, 39.668258333333, 0, 0)
_portugal, _dgt = {}, {}   # sheets held; the run's session ({"opener"})

def pt_tm06(lat, lon): return to_tm(PT_TM06, lat, lon)

def dgt_sheet(e0, n0):
    """The number DGT's items give the 1 km sheet whose south-west corner is (e0, n0) metres (MDS-50cm-176510-07-2025):
    its column from 200 km west of the origin, its row from 301 km south."""
    return f"{e0 // 1000 + 200:03d}{n0 // 1000 + 301:03d}"

class _NoLoginPage(urllib.request.HTTPRedirectHandler):
    """A download sent to the login page (the session ended) fails as HTTP 401 instead of following it there."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if "/auth/login" in newurl or urllib.parse.urlsplit(newurl).hostname.startswith("auth."):
            raise urllib.error.HTTPError(req.full_url, 401, "login needed", headers, None)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def dgt_login():
    """A new session: the data centre's /auth/login leads to Keycloak's form, the form is posted with the login once (its
    code is single-use), and Keycloak's redirect back sets the session cookie. Nothing raised or logged holds the login."""
    user, password = (os.environ.get(k, "").strip() for k in DGT_LOGIN)
    jar = http.cookiejar.CookieJar()
    follow = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    try:
        page = get(DGT + "/auth/login", opener=follow).decode("utf-8", "replace")
        form = re.search(r'<form[^>]*id="kc-form-login"[^>]*action="([^"]+)"', page)
        if not form: raise SourceError("DGT login: no login form on the login page")
        body = urllib.parse.urlencode({"username": user, "password": password, "credentialId": ""}).encode()
        answer = get(html.unescape(form[1]), data=body, opener=follow, waits=())
    except SourceError as e:
        raise SourceError(redact(str(e))) from None
    if b'id="kc-' in answer: raise SourceError("DGT login refused or unfinished (Keycloak answered with its own page)")
    _dgt["opener"] = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), _NoLoginPage)

def dgt_get(url, parse):
    """A download in the run's session, logged in first, and once more when the session has ended."""
    for attempt in (1, 2):
        if "opener" not in _dgt: dgt_login()
        try: return get(url, parse=parse, opener=_dgt["opener"])
        except SourceError as e:
            if "HTTP 401" not in str(e) or attempt == 2: raise SourceError(redact(str(e))) from None
            del _dgt["opener"]

def dgt_downloads(e0, n0):
    """{"MDS-50cm": url, "MDT-50cm": url} for the sheet at (e0, n0) metres, from the public STAC search at its centre (only
    that sheet's items); the latest of each where flights overlap. Empty where the lidar has none."""
    lat, lon = from_tm(PT_TM06, e0 + 500, n0 + 500)
    query = {"filter-lang": "cql2-json", "limit": 50, "filter": {"op": "and", "args": [
        {"op": "intersects", "args": [{"property": "geometry"}, {"type": "Point", "coordinates": [lon, lat]}]},
        {"op": "in", "args": [{"property": "collection"}, ["MDS-50cm", "MDT-50cm"]]}]}}
    items = get(DGT + "/dgt-be/v1/search", data=json.dumps(query).encode(), parse=json.loads,
                headers={"Content-Type": "application/json"})["features"]
    sheet = dgt_sheet(e0, n0)
    return {f["collection"]: f["assets"]["data"]["href"] for f in sorted(items, key=lambda f: f["properties"].get("datetime") or "")
            if f["id"].split("-")[2] == sheet}

def half_metres(grid):
    """A DGT sheet in half metres, its corner on the half-metre grid. Braga's GeoTIFFs give the first pixel's centre
    (-24999.75 for a sheet at -25000, the login check of 2026-12-18), Coimbra's and Faro's its corner (-24000 for a
    sheet at -24000, the run of 2026-12-19): a centre is moved a quarter metre out, a corner kept."""
    west, north, width, height, values = grid
    return round(2 * west - 0.25), round(2 * north + 0.25), width, height, values

def portugal_chunk(e0, n0):
    """Heights above ground in one sheet (corner in half metres), decimetres: MDS less MDT, both placed on the sheet."""
    def read():
        urls = dgt_downloads(e0 // 2, n0 // 2)
        if len(urls) < 2: return array.array("h", [VOID]) * (DGT_SHEET * DGT_SHEET)
        surface, ground = (placed("DGT LiDAR", dgt_get(urls[k], lambda raw: half_metres(geotiff(raw))), e0, n0, DGT_SHEET)
                           for k in ("MDS-50cm", "MDT-50cm"))
        return surface_less_ground(surface, ground, DGT_NONE)
    return kept(_portugal, (e0, n0), read, LIDAR_KEPT)

def portugal_height(outline):
    return raster_height(outline, lambda lat, lon: tuple(2 * v for v in pt_tm06(lat, lon)), DGT_SHEET, portugal_chunk)

portugal = on_osm(portugal_height)

# The Scottish Remote Sensing Portal's LiDAR for Scotland Phase V (2020–21, Open Government Licence v3): a DSM and a
# DTM, 0.5 m, in 5 km GeoTIFFs on British National Grid (an OS 10 km square and its quarter, NT27SE), LZW in 256 px
# tiles, on a public S3 bucket with no WCS: each chunk is read by HTTP range, one request a row of tiles. The grid
# counts half metres, so a footprint's pixels are a quarter square metre each (the rule's 4 pixels are 1 m²).
SRSP = "https://srsp-open-data.s3.eu-west-2.amazonaws.com/lidar/phase-5/{}/27700/gridded/{}_50CM_{}_PHASE5.tif"
SRSP_FILE = 10_000   # half metres a file's side
SRSP_CHUNK = 2000    # half metres a chunk's side (1 km, 8 MB): divides a file
SRSP_HEAD = 65_535   # the bytes a file's tags lie in (6.6 KB for a 5 km file)
_srsp, _srsp_tags = {}, {}

def os_quarter(east, north):
    """The Ordnance Survey 5 km square holding a BNG point, as Phase V names its files: NT27SE."""
    e, n = int(east) // 100_000, int(north) // 100_000
    letters = "ABCDEFGHJKLMNOPQRSTUVWXYZ"
    first, second = letters[(19 - n) // 5 * 5 + (e + 10) // 5], letters[(19 - n) * 5 % 25 + e % 5]
    return (f"{first}{second}{int(east) % 100_000 // 10_000}{int(north) % 100_000 // 10_000}"
            f"{'N' if north % 10_000 >= 5000 else 'S'}{'E' if east % 10_000 >= 5000 else 'W'}")

def srsp_range(url, start, end): return get_range(url, start, end)[0]

def srsp_grid(kind, e0, n0):
    """One chunk of the DSM or the DTM (south-west corner e0, n0 in half metres), as geotiff() answers."""
    fe, fn, c = e0 // SRSP_FILE * SRSP_FILE, n0 // SRSP_FILE * SRSP_FILE, SRSP_CHUNK
    url = SRSP.format(kind, os_quarter(fe / 2, fn / 2), kind.upper())
    if url not in _srsp_tags: _srsp_tags[url] = tiff_tags(srsp_range(url, 0, SRSP_HEAD))
    order, tags = _srsp_tags[url]
    tw, offsets, sizes = tags[322][0], tags[324], tags[325]
    if (tags[256][0], tags[257][0], tags[33922][3] * 2, tags[33922][4] * 2, tags[33550][:2]) != (SRSP_FILE, SRSP_FILE, fe, fn + SRSP_FILE, (0.5, 0.5)):
        raise SourceError(f"{url}: not a 5 km file at 0.5 m on its square")
    across, x0, y0 = -(-SRSP_FILE // tw), e0 - fe, fn + SRSP_FILE - n0 - c   # the chunk's top-left pixel in the file
    out = array.array("f", bytes(4 * c * c))
    for ty in range(y0 // tw, (y0 + c - 1) // tw + 1):
        first, last = ty * across + x0 // tw, ty * across + (x0 + c - 1) // tw
        if any(offsets[k + 1] != offsets[k] + sizes[k] for k in range(first, last)): raise SourceError(f"{url}: tiles not in order")
        span = srsp_range(url, offsets[first], offsets[last] + sizes[last] - 1)
        for k in range(first, last + 1):
            tx, values = k - ty * across, tiff_block(span[offsets[k] - offsets[first]:][:sizes[k]], order, tags)
            a, b = max(x0, tx * tw), min(x0 + c, tx * tw + tw)
            for r in range(max(y0, ty * tw), min(y0 + c, ty * tw + tw)):
                out[(r - y0) * c + a - x0:(r - y0) * c + b - x0] = values[(r - ty * tw) * tw + a - tx * tw:(r - ty * tw) * tw + b - tx * tw]
    return e0, n0 + c, c, c, out

def srsp_chunk(e0, n0):
    def read():
        surface, ground = srsp_grid("dsm", e0, n0), srsp_grid("dtm", e0, n0)
        return surface_less_ground(surface, ground, nodata=-9999)
    return kept(_srsp, (e0, n0), read, LIDAR_KEPT)

def scotland_height(outline):
    return raster_height(outline, lambda lat, lon: tuple(2 * v for v in bng(lat, lon)), SRSP_CHUNK, srsp_chunk)

scotland = on_osm(scotland_height)

# A Cloud Optimised GeoTIFF read by HTTP range (2026-12-07, from Wales's reader, now shared with Austria's and
# Auckland's): the head's tags give the grid; the tile index is read a tile row at a time, by range where it lies past
# the head (a country's runs to megabytes), then the tiles a window needs, a row's run of them in one request.
COG_HEAD = 65_535     # the bytes a file's tags lie in
COG_GAP = 64          # bytes between two tiles one request still spans (GDAL's leader and trailer)
_cog_heads, _cog_rows = {}, {}

def cog_head(url, read, head=COG_HEAD, grid=(1.0, 1)):
    """A COG's byte order, tags and far arrays (bigtiff_tags; a classic TIFF's arrays all in its head), read once a run
    by `read(url, start, end)`; checked as a grid of `grid` = (pixel size, bands) in square tiles: a 1 m grid of one
    band, unless the reader says otherwise (Google's Open Buildings: half metres, three bands stored apart)."""
    if url not in _cog_heads:
        raw = read(url, 0, head)
        pixel, bands = grid
        order, tags, far = bigtiff_tags(raw, bands) if raw[2:3] == b"+" or raw[3:4] == b"+" else (*tiff_tags(raw, bands), {})
        if tags.get(33550, (0, 0))[:2] != (pixel, pixel) or tags.get(322) != tags.get(323) or not {324, 325} <= set(tags) | set(far):
            raise SourceError(f"{url}: not a {pixel} m grid in square tiles")
        _cog_heads[url] = order, tags, far
    return _cog_heads[url]

def cog_row(url, ty, read, head=COG_HEAD, grid=(1.0, 1), band=0):
    """One tile row's (offsets, sizes) in one band; a tile the survey left empty has size 0. A planar file's tile index
    holds each band's tiles after the band before's."""
    if (url, band, ty) not in _cog_rows:
        order, tags, far = cog_head(url, read, head, grid)
        across, down = (-(-tags[k][0] // tags[322][0]) for k in (256, 257))
        first = (band * down + ty) * across
        row = []
        for tag in (324, 325):
            if tag in tags: row.append(tags[tag][first:first + across]); continue
            at, _, code, size = far[tag]
            row.append(struct.unpack(order + code * across, read(url, at + first * size, at + (first + across) * size - 1)))
        _cog_rows[(url, band, ty)] = row
    return _cog_rows[(url, band, ty)]

def cog_window(url, x0, y0, c, read, head=COG_HEAD, nodata=-9999.0, grid=(1.0, 1), band=0):
    """The c × c pixels whose top-left one is column x0, row y0 of the file, row by row from the north; `nodata` off it."""
    order, tags, _ = cog_head(url, read, head, grid)
    tw, width, height = tags[322][0], tags[256][0], tags[257][0]
    out = array.array("f", [nodata]) * (c * c)
    for ty in range(max(0, y0 // tw), min(-(-height // tw), (y0 + c - 1) // tw + 1)):
        offsets, sizes = cog_row(url, ty, read, head, grid, band)
        tiles = [tx for tx in range(max(0, x0 // tw), min(len(offsets), (x0 + c - 1) // tw + 1)) if sizes[tx]]
        while tiles:
            run = [tiles.pop(0)]
            while tiles and 0 <= offsets[tiles[0]] - offsets[run[-1]] - sizes[run[-1]] <= COG_GAP: run.append(tiles.pop(0))
            span = read(url, offsets[run[0]], offsets[run[-1]] + sizes[run[-1]] - 1)
            for tx in run:
                values = tiff_block(span[offsets[tx] - offsets[run[0]]:][:sizes[tx]], order, tags)
                a, b = max(x0, tx * tw), min(x0 + c, tx * tw + tw, width)
                for r in range(max(y0, ty * tw), min(y0 + c, ty * tw + tw, height)):
                    out[(r - y0) * c + a - x0:(r - y0) * c + b - x0] = values[(r - ty * tw) * tw + a - tx * tw:(r - ty * tw) * tw + b - tx * tw]
    return out

def cog_corner(url, read, head=COG_HEAD, grid=(1.0, 1)):
    """The file's north-west corner (west, north), in its own metres."""
    tags = cog_head(url, read, head, grid)[1]
    return tags[33922][3], tags[33922][4]

def ranged(url, start, end): return get_range(url, start, end)[0]

# Wales (2026-12-07): the Welsh Government's and Natural Resources Wales' LiDAR on DataMapWales ("LiDAR Data
# download", Open Government Licence v3; no survey years stated): a DSM and a DTM at 1 m over all Wales, each one
# BigTIFF COG of ~50 GB (British National Grid, 256 px DEFLATE tiles, -9999 where none) on a public blob store, no
# WCS: read as a COG by range (its tile index is 5 MB of offsets and 3 MB of sizes a file).
WALES = "https://dmwproductionblob.blob.core.windows.net/cogs/lidar/wales_{}_32bit_cog.tif"
WALES_HEAD = COG_HEAD
WALES_CHUNK = 1000    # metres a chunk's side (4 MB a layer)
_wales = {}

def wales_range(url, start, end): return ranged(url, start, end)

def wales_grid(kind, e0, n0):
    """One chunk of the DSM or the DTM (south-west corner e0, n0 in metres), as geotiff() answers, -9999 off the file."""
    url, c = WALES.format(kind), WALES_CHUNK
    west, north = cog_corner(url, wales_range, WALES_HEAD)
    return e0, n0 + c, c, c, cog_window(url, round(e0 - west), round(north - n0 - c), c, wales_range, WALES_HEAD)

def wales_chunk(e0, n0):
    def read():
        return surface_less_ground(wales_grid("dsm", e0, n0), wales_grid("dtm", e0, n0), nodata=-9999)
    return kept(_wales, (e0, n0), read, LIDAR_KEPT)

def wales_height(outline): return raster_height(outline, bng, WALES_CHUNK, wales_chunk)

wales = on_osm(wales_height)

# Austria (2026-12-07, Graz): the BEV's ALS-DOM and ALS-DGM Höhenraster 1 m (Stichtag 15.09.2025, CC BY 4.0), the
# yearly mosaic of the federal and state airborne laser scans, as BigTIFF COGs of 50 km squares on ETRS89-LAEA
# (EPSG:3035; 512 px LZW tiles with the floating-point predictor, -9999 where none, ~10 GB a file), each named by its
# south-west corner. The pixels' centres lie on the metre, so the grid here is LAEA shifted half a pixel (east + 0.5,
# north − 0.5): a file's north-west corner on the square's, its pixels on the chunks' metres.
AUSTRIA = "https://data.bev.gv.at/download/ALS/{0}/20250915/ALS_{0}_CRS3035RES50000mN{2}E{1}.tif"
AUSTRIA_FILE = 50_000   # metres a file's side (it holds one pixel more, its neighbours' edge)
AUSTRIA_HEAD = COG_HEAD
AUSTRIA_CHUNK = 1000
_austria = {}

def austria_range(url, start, end): return ranged(url, start, end)

def austria_grid(kind, e0, n0):
    """One chunk of the DSM or the DTM (south-west corner e0, n0 on the shifted grid), as geotiff() answers."""
    fe, fn, c = e0 // AUSTRIA_FILE * AUSTRIA_FILE, n0 // AUSTRIA_FILE * AUSTRIA_FILE, AUSTRIA_CHUNK
    url = AUSTRIA.format(kind, fe, fn)
    west, north = cog_corner(url, austria_range, AUSTRIA_HEAD)
    if (west + 0.5, north - 0.5) != (fe, fn + AUSTRIA_FILE): raise SourceError(f"{url}: not on its 50 km square")
    return e0, n0 + c, c, c, cog_window(url, e0 - fe, fn + AUSTRIA_FILE - n0 - c, c, austria_range, AUSTRIA_HEAD)

def austria_chunk(e0, n0):
    def read():
        return surface_less_ground(austria_grid("DSM", e0, n0), austria_grid("DTM", e0, n0), nodata=-9999)
    return kept(_austria, (e0, n0), read, LIDAR_KEPT)

def austria_grid_point(lat, lon):
    east, north = laea_europe(lat, lon)
    return east + 0.5, north - 0.5

def austria_height(outline): return raster_height(outline, austria_grid_point, AUSTRIA_CHUNK, austria_chunk)

austria = on_osm(austria_height)

# New Zealand (Auckland 2026-12-07, Dunedin and Tauranga 2026-12-16): Toitū Te Whenua LINZ's LiDAR 1m DSM and DEM
# (CC BY 4.0) on the nz-elevation open bucket, one or more surveys a city: COGs of LINZ's 1:10k tiles (4.8 × 7.2 km,
# named by their Topo50 sheet, "BA32_10000_0401"), NZTM2000, 512 px LERC tiles (1 mm error), -9999 where none. A tile
# is found by its name; each survey's STAC collection lists its own, and a tile two surveys list is read from both,
# the first survey's pixels first. Chunks of 800 m laid from 400 m north fall in one tile each.
# Auckland: its Part 1 and Part 2 (2024; licensors Regional Software Holdings Limited and Auckland Council). Dunedin:
# Dunedin and Mosgiel (2021), the city's core, then Otago's Coastal Catchments (2021) round it. Tauranga: 2025's.
NZ_ELEVATION = "https://nz-elevation.s3.ap-southeast-2.amazonaws.com/{}/{}_1m/2193/"
AUCKLAND_SURVEYS = ("auckland/auckland-part-1_2024", "auckland/auckland-part-2_2024")
DUNEDIN_SURVEYS = ("otago/dunedin-and-mosgiel_2021", "otago/coastal-catchments_2021")
TAURANGA_SURVEYS = ("bay-of-plenty/tauranga_2025",)
HAMILTON_NZ_SURVEYS = ("waikato/hamilton_2025",)
NAPIER_HASTINGS_SURVEYS = ("hawkes-bay/hawkes-bay_2023",)
NZ_HEAD = COG_HEAD
NZ_CHUNK = 800
NZ_ORIGIN = (0, 400)
NZ_SHEET_ORIGIN = (988_000, 6_234_000)   # Topo50's west and north edges; its rows lettered from "AS"
NZ_TILE = (4800, 7200)                   # a 1:10k tile, a fifth of a sheet each way
NZ_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # no I, no O
_nz, _nz_items = {}, {}

def nz_tile(east, north):
    """The 1:10k tile holding an NZTM point: its name and its north-west corner."""
    column, row = int((east - NZ_SHEET_ORIGIN[0]) // NZ_TILE[0]), int((NZ_SHEET_ORIGIN[1] - north) // NZ_TILE[1])
    letters = row // 5 + NZ_LETTERS.index("S")
    name = f"{NZ_LETTERS[letters // 24]}{NZ_LETTERS[letters % 24]}{column // 5:02d}_10000_{row % 5 + 1:02d}{column % 5 + 1:02d}"
    return name, (NZ_SHEET_ORIGIN[0] + column * NZ_TILE[0], NZ_SHEET_ORIGIN[1] - row * NZ_TILE[1])

def nz_items(survey, kind):
    """The tile names a survey's collection lists for the DSM or the DEM, read once a run."""
    if (survey, kind) not in _nz_items:
        links = get(NZ_ELEVATION.format(survey, kind) + "collection.json", parse=json.loads)["links"]
        _nz_items[(survey, kind)] = {l["href"].rsplit("/", 1)[-1].removesuffix(".json") for l in links if l["rel"] == "item"}
    return _nz_items[(survey, kind)]

def nz_range(url, start, end): return ranged(url, start, end)

def nz_grid(surveys, kind, e0, n0):
    """One chunk of the DSM or the DEM (south-west corner e0, n0 in NZTM metres), as geotiff() answers, -9999 where
    no survey has it."""
    c = NZ_CHUNK
    name, (west, north) = nz_tile(e0 + c / 2, n0 + c / 2)
    out = array.array("f", [-9999.0]) * (c * c)
    for survey in surveys:
        if name not in nz_items(survey, kind): continue
        url = f"{NZ_ELEVATION.format(survey, kind)}{name}.tiff"
        if cog_corner(url, nz_range, NZ_HEAD) != (west, north): raise SourceError(f"{url}: not on its tile")
        window = cog_window(url, e0 - west, north - n0 - c, c, nz_range, NZ_HEAD)
        for p, v in enumerate(window):
            if out[p] <= -9999 < v: out[p] = v
    return e0, n0 + c, c, c, out

def nz_chunk(surveys, e0, n0):
    def read():
        return surface_less_ground(nz_grid(surveys, "dsm", e0, n0), nz_grid(surveys, "dem", e0, n0), nodata=-9999)
    return kept(_nz, (surveys, e0, n0), read, LIDAR_KEPT)

def nz_height(surveys, outline):
    return raster_height(outline, nztm, NZ_CHUNK, lambda e0, n0: nz_chunk(surveys, e0, n0), NZ_ORIGIN)

def nz_lidar(surveys): return on_osm(functools.partial(nz_height, surveys))

auckland, dunedin, tauranga, hamilton_nz, napier_hastings = (nz_lidar(s) for s in (
    AUCKLAND_SURVEYS, DUNEDIN_SURVEYS, TAURANGA_SURVEYS, HAMILTON_NZ_SURVEYS, NAPIER_HASTINGS_SURVEYS))

# The Città Metropolitana di Napoli's 2009 LiDAR (its SIT; no licence stated): a DSM and a DTM, 1 m Esri ASCII grids
# in WGS84 / UTM 33N, 500 m tiles laid from 327 E, 244 N over Naples (the province's other two grids lie off the
# city). A few tiles sit up to 0.46 m off the metre (2026-12-30): each pixel is taken as the nearest metre's, under
# half a pixel away. Each layer's WFS tile index gives a tile's URL by its corner; the two layers number their tiles apart. The
# server sends its certificate without Sectigo's intermediate.
NAPLES_INDEX = ("https://sit.cittametropolitana.na.it/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature"
                "&typeNames=sit:quadro_unione_lidar_{}&propertyName=geom,url&outputFormat=application/json")
NAPLES_TILE = 500
NAPLES_INTERMEDIATE = "http://crt.sectigo.com/SectigoPublicServerAuthenticationCADVR36.crt"
NAPLES_ORIGIN = (327, 244)
NAPLES_KEPT = 256    # chunks held (0.5 MB each)
_naples, _naples_index = {}, {}   # _naples_index also holds the TLS context

def tile_index(collection):
    """A tile index's URLs by each tile's south-west corner, rounded to the metre (the grids' own corners)."""
    out = {}
    for f in collection["features"]:
        ring = f["geometry"]["coordinates"][0][0]
        out[(round(min(x for x, _ in ring)), round(min(y for _, y in ring)))] = f["properties"]["url"].strip()
    return out

def naples_tile(kind, e0, n0):
    """One tile of the DSM or the DTM, None where the survey has none."""
    if "tls" not in _naples_index: _naples_index["tls"] = with_intermediate(NAPLES_INTERMEDIATE)
    if kind not in _naples_index:
        _naples_index[kind] = tile_index(get(NAPLES_INDEX.format(kind), parse=json.loads, context=_naples_index["tls"]))
    url = _naples_index[kind].get((e0, n0))
    return url and get(url, parse=esri_ascii, context=_naples_index["tls"])

def naples_chunk(e0, n0):
    def read():
        surface, ground = naples_tile("dsm", e0, n0), naples_tile("dtm", e0, n0)
        if not surface or not ground: return array.array("h", [VOID]) * (NAPLES_TILE * NAPLES_TILE)
        return surface_less_ground(*(placed("Naples lidar", g, e0, n0, NAPLES_TILE, off=0.5) for g in (surface, ground)))
    return kept(_naples, (e0, n0), read, NAPLES_KEPT)

def naples_height(outline):
    return raster_height(outline, lambda lat, lon: wgs84_to_utm(lat, lon, 33), NAPLES_TILE, naples_chunk, NAPLES_ORIGIN)

naples = on_osm(naples_height)

# Florence (2026-12-07): the Comune di Firenze's DSM and DTM Lidar 2023 (surveyed 27 June 2023; CC BY 4.0, dati.toscana.it),
# 0.5 m Esri ASCII grids in ETRS89 / UTM 32N (the files' names and the Duomo's dome say so; the records' "ROMA40/OVEST"
# is the 2017 edition's), 500 m tiles named 32_<east>_<north> by their south-west corner, one zip a layer (485 tiles,
# 1.0 and 0.9 GB) whose members are Deflate64. The zip's directory is read by HTTP range, a tile's member fetched by
# range and inflated by funzip. The grids count half metres, as Scotland's: a tile is 1000 pixels a side.
FLORENCE = "https://datigis.comune.fi.it/grid/{}_LIDAR_2023_ASCII.zip"
FLORENCE_LAYERS = {"dsm": "MDS", "dtm": "MDT"}
FLORENCE_TILE = 1000   # half metres a tile's side
FLORENCE_KEPT = 64     # chunks held (2 MB each)
_florence, _florence_index = {}, {}

def florence_range(url, start, end): return get_range(url, start, end)[0]

def half_metre_tiles(infos):
    """A zip's members named 32_<east>_<north>.ASC, by their south-west corner in half metres."""
    out = {}
    for info in infos:
        parts = info.filename.rsplit("/", 1)[-1].upper().removesuffix(".ASC").split("_")
        if len(parts) == 3 and parts[0] == "32" and all(p.isdigit() for p in parts[1:]):
            out[(2 * int(parts[1]), 2 * int(parts[2]))] = info
    return out

def member_bytes(url, info, read=None):
    """A member's local header and data, as funzip reads them: its header's 30 bytes first, for the name's and the
    extra field's lengths. `read(url, start, end)`: florence_range unless given (Belfast's)."""
    read = read or florence_range
    head = read(url, info.header_offset, info.header_offset + 29)
    if head[:4] != b"PK\x03\x04": raise SourceError(f"{url}: no member at {info.header_offset}")
    names, extra = struct.unpack("<HH", head[26:30])
    return read(url, info.header_offset, info.header_offset + 30 + names + extra + info.compress_size - 1)

def florence_tile(kind, e0, n0):
    """One tile of the DSM or the DTM as esri_ascii answers, its corner in half metres; None where the survey has none."""
    url = FLORENCE.format(FLORENCE_LAYERS[kind])
    if kind not in _florence_index: _florence_index[kind] = half_metre_tiles(zipfile.ZipFile(Ranged(url, {})).infolist())
    info = _florence_index[kind].get((e0, n0))
    if not info: return None
    west, north, width, height, values = esri_ascii(funzipped(member_bytes(url, info)))
    return 2 * west, 2 * north, width, height, values

def florence_chunk(e0, n0):
    def read():
        surface, ground = florence_tile("dsm", e0, n0), florence_tile("dtm", e0, n0)
        if not surface or not ground: return array.array("h", [VOID]) * (FLORENCE_TILE * FLORENCE_TILE)
        return surface_less_ground(*(placed("Florence lidar", g, e0, n0, FLORENCE_TILE) for g in (surface, ground)))
    return kept(_florence, (e0, n0), read, FLORENCE_KEPT)

def florence_height(outline):
    return raster_height(outline, lambda lat, lon: tuple(2 * v for v in wgs84_to_utm(lat, lon, 32)), FLORENCE_TILE, florence_chunk)

florence = on_osm(florence_height)

# Belfast (2026-12-08): DfI Rivers' Belfast City LIDAR 2006 (flown 18 March 2006, owned by Cyient Europe Ltd; OGL v3 with its
# statement, opendatani), DSM ("_DEM") and DTM 0.5 m Esri ASCII grids in Irish Grid (EPSG:29903), 1 km tiles named by
# their Irish Grid square (J3373: J's 100 km square, then 33 km east and 73 km north), split across four zone zips
# (295-402 MB) whose members are plain Deflate: each zip's directory read by HTTP range, a tile's member fetched by
# range and inflated by funzip, as Florence's. The grids count half metres: a tile is 2000 pixels a side. Towers built
# since 2006 (Obel Tower) read nothing: OSM's own height stays.
BELFAST = "https://opendatani.blob.core.windows.net/dfiriverslidar/BelfastCityLidar_{}_18032006.zip"
BELFAST_ZONES = ("NorthEast", "NorthWest", "SouthEast", "SouthWest")
BELFAST_TILE = 2000   # half metres a tile's side
BELFAST_KEPT = 16     # chunks held (8 MB each)
IRISH_SQUARES = "VWXYZQRSTULMNOPFGHJKABCDE"   # the 100 km squares from the south-west, rows of five (no I)
_belfast, _belfast_index = {}, {}

def belfast_range(url, start, end): return get_range(url, start, end)[0]

def irish_grid_tiles(url, infos):
    """A zone zip's DSM and DTM members (DSM_<zone>/J3373_DEM.asc, DTM_<zone>/J3373_DTM.asc) by layer and south-west
    corner in half metres, each with its zip's URL."""
    out = {}
    for info in infos:
        name = info.filename.rsplit("/", 1)[-1].upper()
        if len(name) != 13 or name[0] not in IRISH_SQUARES or not name[1:5].isdigit() or name[5:] not in ("_DEM.ASC", "_DTM.ASC"):
            continue
        row, col = divmod(IRISH_SQUARES.index(name[0]), 5)
        east, north = col * 100_000 + int(name[1:3]) * 1000, row * 100_000 + int(name[3:5]) * 1000
        out[("dsm" if name[5:] == "_DEM.ASC" else "dtm", 2 * east, 2 * north)] = (url, info)
    return out

def belfast_tile(kind, e0, n0):
    """One tile of the DSM or the DTM as esri_ascii answers, its corner in half metres; None where the survey has none."""
    if not _belfast_index:
        for zone in BELFAST_ZONES:
            url = BELFAST.format(zone)
            _belfast_index.update(irish_grid_tiles(url, zipfile.ZipFile(Ranged(url, {})).infolist()))
    found = _belfast_index.get((kind, e0, n0))
    if not found: return None
    west, north, width, height, values = esri_ascii(funzipped(member_bytes(*found, read=belfast_range)))
    return 2 * west, 2 * north, width, height, values

def belfast_chunk(e0, n0):
    def read():
        surface, ground = belfast_tile("dsm", e0, n0), belfast_tile("dtm", e0, n0)
        if not surface or not ground: return array.array("h", [VOID]) * (BELFAST_TILE * BELFAST_TILE)
        return surface_less_ground(*(placed("Belfast lidar", g, e0, n0, BELFAST_TILE) for g in (surface, ground)))
    return kept(_belfast, (e0, n0), read, BELFAST_KEPT)

def belfast_height(outline):
    return raster_height(outline, lambda lat, lon: tuple(2 * v for v in irish_grid(lat, lon)), BELFAST_TILE, belfast_chunk)

belfast = on_osm(belfast_height)

# Kobe (2026-12-15): Hyogo Prefecture's 2010–2018 airborne laser survey (CC BY 4.0, through G空間情報センター), the DSM and
# the DEM as 1 m XYZ text in JGD2000's plane rectangular zone V (EPSG:2447; east first, rows from the south), one member
# a 1:2500 sheet of the national base map (2 km × 1.5 km: DSM_05OF891_1g.txt), four in each 1:5000 sheet's zip (05of89.zip),
# each zip a resource of the dataset's CKAN package. A member is fetched by range and inflated (plain Deflate); its
# chunks are 500 m squares, twelve a sheet, on the same grid as the sheets. DSM minus DEM on OSM's footprints.
HYOGO = {"dsm": "2010-2018-hyogo-geo-dsm-old", "dtm": "2010-2018-hyogo-geo-dem-old"}
HYOGO_PACKAGE = "https://www.geospatial.jp/ckan/api/3/action/package_show?id={}"
HYOGO_CHUNK = 500     # metres a chunk's side
HYOGO_KEPT = 24       # sheets held (twelve 0.5 MB chunks each): a row of sheets across Kobe (40 km, 20 sheets)
JGD2000_V = tm_constants(6_378_137.0, 1 / 298.257222101, 134 + 1 / 3, 0.9999, 36, 0, 0)
_hyogo, _hyogo_zips, _hyogo_members = {}, {}, {}

def hyogo_sheet(east, north):
    """The 1:2500 sheet (05OF891) holding a zone V point, and its south-west corner: the 1:50,000 sheets are 30 km rows
    lettered from 300 km north, 40 km columns from 160 km west; the 1:5000 ten by ten in each (row, column digits);
    the 1:2500 four in each, 1 2 over 3 4."""
    row, col = int((300_000 - north) // 30_000), int((east + 160_000) // 40_000)
    top, left = 300_000 - row * 30_000, -160_000 + col * 40_000
    r5, c5 = int((top - north) // 3000), int((east - left) // 4000)
    top, left = top - r5 * 3000, left + c5 * 4000
    low, right = north < top - 1500, east >= left + 2000
    name = f"05{'ABCDEFGHIJKLMNOPQRST'[row]}{'ABCDEFGH'[col]}{r5}{c5}{1 + right + 2 * low}"
    return name, left + 2000 * right, top - 1500 - 1500 * low

def hyogo_member(kind, name):
    """A sheet's member as text, None where the survey has no such sheet."""
    if kind not in _hyogo_zips:
        _hyogo_zips[kind] = {r["name"].upper(): r["url"] for r in get_json(HYOGO_PACKAGE.format(HYOGO[kind]))["result"]["resources"]}
    url = _hyogo_zips[kind].get(name[:6])
    if not url: return None
    if url not in _hyogo_members: _hyogo_members[url] = {i.filename.upper(): i for i in zipfile.ZipFile(Ranged(url, {})).infolist()}
    info = _hyogo_members[url].get(f"{kind.replace('dtm', 'dem').upper()}_{name}_1G.TXT")
    if not info: return None
    local = member_bytes(url, info)
    names, extra = struct.unpack("<HH", local[26:30])
    return zlib.decompress(local[30 + names + extra:], -15)

def hyogo_grid(text, west, south):
    """XYZ text on a sheet's 1 m grid as a 1500 × 2000 float32 array, row 0 north, NaN where no point."""
    import numpy
    out = numpy.full((1500, 2000), numpy.nan, dtype="float32")
    if text is None: return out
    xyz = numpy.array(text.split(), dtype="float64").reshape(-1, 3)
    cols, rows = (xyz[:, 0] - west).astype(int), (south + 1500 - xyz[:, 1]).astype(int)
    keep = (cols >= 0) & (cols < 2000) & (rows >= 0) & (rows < 1500)
    out[rows[keep], cols[keep]] = xyz[keep, 2]
    return out

def hyogo_chunks(name, west, south):
    """A sheet's twelve chunks, by south-west corner: DSM minus DEM in decimetres, VOID where either has no point or
    the two are within 0.5 m."""
    import numpy
    h = hyogo_grid(hyogo_member("dsm", name), west, south) - hyogo_grid(hyogo_member("dtm", name), west, south)
    dm = numpy.where(numpy.isnan(h) | (numpy.abs(h) < 0.5), VOID, numpy.clip(numpy.round(numpy.nan_to_num(h) * 10), -32767, 32767))
    return {(west + x, south + 1500 - y - HYOGO_CHUNK): array.array("h", dm[y:y + HYOGO_CHUNK, x:x + HYOGO_CHUNK].astype("int16").tobytes())
            for y in range(0, 1500, HYOGO_CHUNK) for x in range(0, 2000, HYOGO_CHUNK)}

def hyogo_chunk(e0, n0):
    name, west, south = hyogo_sheet(e0 + 1, n0 + 1)
    return kept(_hyogo, name, lambda: hyogo_chunks(name, west, south), HYOGO_KEPT)[(e0, n0)]

def kobe_height(outline):
    return raster_height(outline, lambda lat, lon: to_tm(JGD2000_V, lat, lon), HYOGO_CHUNK, hyogo_chunk)

kobe = on_osm(kobe_height)

# Seattle's Building Outlines 2015 (roof outlines, BP99_APEX the roof apex's elevation in feet above NAVD88) and the
# USGS 3DEP bare-earth elevation (public domain, NAVD88 metres), exported for a block as an uncompressed float32 GeoTIFF.
SEATTLE_OUTLINES = "https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Building_Outline_2015/FeatureServer/0"
USGS_DEM = ("https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox={},{},{},{}"
            "&bboxSR=4326&imageSR=4326&size={},{}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image")
DEM_STEP = 1e-4   # degrees a ground pixel: ~11 m north–south, ~7.5 m east–west at Seattle; the ground under a roof
DEM_PAD = 200     # metres the ground grid reaches past a block: an outline it meets may have its centre outside
FOOT = 0.3048

def sampler(tiff, rect):
    """A ground grid's elevation at a point (its pixel), None outside the grid or on a no-data pixel. `tiff` is
    geotiff()'s answer for the lat/lon `rect`, which sets the pixel size."""
    west, north, width, height, values = tiff
    s, w, n, e = rect
    def at(lat, lon):
        x, y = math.floor((lon - west) / (e - w) * width), math.floor((north - lat) / (n - s) * height)
        if not (0 <= x < width and 0 <= y < height): return None
        v = values[y * width + x]
        return v if v > -1e30 else None
    return at

def usgs_ground(rect):
    s, w, n, e = padded(rect, DEM_PAD)
    width, height = math.ceil((e - w) / DEM_STEP), math.ceil((n - s) / DEM_STEP)
    s, w, n, e = rect = s, w, s + height * DEM_STEP, w + width * DEM_STEP   # square pixels: the server keeps the box as asked
    tiff = get(USGS_DEM.format(w, s, e, n, width, height), parse=geotiff)
    if abs(tiff[0] - w) > 1e-6 or abs(tiff[1] - n) > 1e-6: raise SourceError(f"3DEP: grid at {tiff[:2]}, asked {w},{n}")
    return sampler(tiff, rect)

def apex_heights(features, ground, field="BP99_APEX", guess=False):
    """Roof elevations in feet above NAVD88 (Seattle's BP99_APEX, Virginia Beach's HEIGHT_HIGHEST) less the ground under
    the outline's centre (the mean of its vertices). One with no apex, no ground, under 2 m above it (an outline the apex
    survey missed) or over 400 m (Virginia Beach's few apexes typed as a year, 2020 ft) is left out: OSM's own height
    stays (a combine row). With guess=True one with no apex at all is kept at the flagged 15 m guess instead."""
    out = []
    for f in features:
        apex = number((f.get("properties") or {}).get(field))
        for ring in outer_rings(f.get("geometry")) if apex or guess else ():
            g = ground(sum(p["latitude"] for p in ring) / len(ring), sum(p["longitude"] for p in ring) / len(ring)) if apex else None
            if g is not None and 2 <= apex * FOOT - g <= 400: out.append(building(ring, apex * FOOT - g))
            elif not apex: out.append(building(ring, None))
    return out

def seattle(rect):
    return apex_heights(arcgis(SEATTLE_OUTLINES, rect, ["BP99_APEX"], where="BP99_TYPE IN ('BLD','GAR')"), usgs_ground(rect))

# Virginia Beach's Structures_Buildings (232,372 outlines from the City's aerials, 2017–2026): HEIGHT_HIGHEST is the
# roof's highest point in feet above NAVD88, not above the ground (HEIGHT_LOWEST, the lowest roof point, never lies
# below 3DEP's ground; the raw value rises with the ground, 2026-11-05). A shed, canopy or other structure with no
# height is left out rather than guessed at 15 m; a building with none keeps the guess.
VIRGINIA_BEACH_BUILDINGS = "https://geo.vbgov.com/mapservices/rest/services/Basemaps/VB_Basemap/MapServer/8"

def virginia_beach(rect):
    return apex_heights(arcgis(VIRGINIA_BEACH_BUILDINGS, rect, ["HEIGHT_HIGHEST"],
                               where="HEIGHT_HIGHEST > 0 OR FCODE LIKE 'Building%' OR FCODE = 'Parking Garage'"),
                        usgs_ground(rect), field="HEIGHT_HIGHEST", guess=True)

# The City of Yarra's 3D buildings by suburb (data.gov.au, CC BY 4.0): every building of the municipality as built in
# 2015, one 3DS mesh a suburb, vertices in MGA zone 55 metres and AHD (OSM's outlines in Fitzroy sit on them within a
# metre, 2026-11-10). The roofs (every face not vertical) are drawn on a 1 m grid, a pixel holding the highest one over
# its centre; a footprint's height is the 90th percentile of its pixels (lidar_height's rule) less the lowest mesh
# vertex within 2 m of its box: its walls' foot. 280 MB for the 12 suburbs, read once a run. The Atherton Gardens towers
# read 57.6–59.2 m (OSM 63 m); a two-storey Victorian terrace 8–9 m (OSM's levels × 3 m: 6 m).
YARRA_3D = "https://data.gov.au/data/dataset/50923ab8-864c-4fbe-a2e2-42034b16cf5e/resource/{}/download/{}.3ds"
YARRA_SUBURBS = {"abbotsford": "6c30ac7f-fdc4-4236-a706-54f0d223da3c", "alphington": "59a0c906-f71f-4bcc-89cf-f2b179e46da2",
                 "burnley": "9e5313cc-50ed-4fd2-a218-b6535025ac5d", "carlton_north": "9f052ce3-111d-4dbd-84b4-3480a86d1eb9",
                 "clifton_hill": "c9e6b511-dab2-452a-8313-2e9ecd2fd271", "collingwood": "91230a66-1b8c-45dd-bb94-a7e83ec2e971",
                 "cremorne": "113bf0f6-4f0c-466e-a3ac-21cb1c4470e6", "fairfield": "19f15e3f-638f-4d2e-bc5e-77fd93fa4f0c",
                 "fitzroy": "bffd8969-6bfd-43c0-9546-1882ed7e5f96", "fitzroy_north": "6d6960ed-dcc6-4aba-81c9-692f79b8ebcb",
                 "princes_hill": "741670ff-1198-4770-9cd3-3c7fd54094b6", "richmond": "4b55f8eb-5203-4d5e-9d11-16ad44cc4960"}
YARRA_CHUNK = 500    # metres a side: a chunk's roofs (1 m pixels) and walls' feet (2 m cells), decimetres AHD
_yarra = {}          # (east, north) // YARRA_CHUNK → (roof array('h'), foot array('h')); "read" once the meshes are in

def yarra_chunk(key):
    if key not in _yarra:
        _yarra[key] = (array.array("h", [VOID]) * (YARRA_CHUNK * YARRA_CHUNK), array.array("h", [32767]) * (YARRA_CHUNK * YARRA_CHUNK // 4))
    return _yarra[key]

def draw_faces(faces):
    """The faces' roofs and walls' feet into the chunks."""
    for tri in faces:
        for x, y, z in tri:
            roof, foot = yarra_chunk((int(x // YARRA_CHUNK), int(y // YARRA_CHUNK)))
            i = int(y % YARRA_CHUNK // 2) * (YARRA_CHUNK // 2) + int(x % YARRA_CHUNK // 2)
            foot[i] = min(foot[i], round(z * 10))
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = tri
        d = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
        if abs(d) < 1e-6: continue   # a wall
        for gy in range(math.floor(min(y1, y2, y3)), math.ceil(max(y1, y2, y3))):
            for gx in range(math.floor(min(x1, x2, x3)), math.ceil(max(x1, x2, x3))):
                a = ((y2 - y3) * (gx + 0.5 - x3) + (x3 - x2) * (gy + 0.5 - y3)) / d
                b = ((y3 - y1) * (gx + 0.5 - x3) + (x1 - x3) * (gy + 0.5 - y3)) / d
                if a < 0 or b < 0 or a + b > 1: continue
                roof, _ = yarra_chunk((gx // YARRA_CHUNK, gy // YARRA_CHUNK))
                i = gy % YARRA_CHUNK * YARRA_CHUNK + gx % YARRA_CHUNK
                roof[i] = max(roof[i], round((a * z1 + b * z2 + (1 - a - b) * z3) * 10))

def yarra_height(outline):
    """One footprint's height from the meshes, None under 4 roof pixels or under 2 m (built after 2015)."""
    if "failed" in _yarra: raise _yarra["failed"]
    if "read" not in _yarra:
        # Every file on disk before the first is drawn. One refused is not asked again this run: download()'s ten minutes
        # of retries, once a block, ran Melbourne's job to its 290-minute cap twice (data.gov.au's 503s, 2026-12-29).
        try: files = [download(YARRA_3D.format(resource, name), os.path.join("extracts", "yarra3d"), max_days=365)
                      for name, resource in YARRA_SUBURBS.items()]
        except SourceError as e: _yarra["failed"] = e; raise
        for file in files:
            with open(file, "rb") as f: draw_faces(mesh_faces(f.read()))
        _yarra["read"] = True
    ring = [wgs84_to_tm(p["latitude"], p["longitude"], 147, false_northing=10_000_000) for p in outline]
    heights = []
    for east, north in pixel_centres(ring):
        roof = _yarra.get((east // YARRA_CHUNK, north // YARRA_CHUNK))
        h = roof[0][north % YARRA_CHUNK * YARRA_CHUNK + east % YARRA_CHUNK] if roof else VOID
        if h != VOID: heights.append(h)
    feet = [c[1][int(y % YARRA_CHUNK // 2) * (YARRA_CHUNK // 2) + int(x % YARRA_CHUNK // 2)]
            for x in range(math.floor(min(x for x, _ in ring) - 2), math.ceil(max(x for x, _ in ring) + 2) + 1, 2)
            for y in range(math.floor(min(y for _, y in ring) - 2), math.ceil(max(y for _, y in ring) + 2) + 1, 2)
            if (c := _yarra.get((int(x // YARRA_CHUNK), int(y // YARRA_CHUNK))))]
    if len(heights) < 4 or not feet or min(feet) == 32767: return None
    heights.sort()
    h = (heights[int(LIDAR_PERCENTILE * (len(heights) - 1))] - min(feet)) / 10
    return h if h >= 2 else None

yarra = on_osm(yarra_height)
