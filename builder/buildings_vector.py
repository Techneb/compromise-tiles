"""Building feeds in vector formats: IGN, Turin, 3D BAG, Socrata, Catastro, Berlin, Liguria, Oakland, NRCan, DBT, UrbIS, Mississauga."""
import csv, json, math, os, re, struct, time, urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from builder.cells import _overlaps, bounds, contains, index, metres, padded
from builder.net import download, get, log, SourceError
from builder.projections import lambert72_to_wgs84, mercator_to_wgs84, tm_constants, to_tm, utm_to_wgs84, wgs84_to_lambert72
from builder.shapes import building, difference, footprints, from_floors, number, outer_rings, plan_area, triangle_rings, triangles_outline, vertex
from builder.formats import _atom_entries, Dbf, zip_layer
from builder.apis import arcgis, intersects, socrata, wfs

def ign_buildings(rect):
    """IGN BD TOPO: hauteur, else floors × 3 m, else the flagged 15 m guess."""
    # Only the three fields read: half the bytes of the full record, and far quicker to answer (measured 2026-09-24).
    features = wfs("https://data.geopf.fr/wfs/ows", {"TYPENAMES": "BDTOPO_V3:batiment", "OUTPUTFORMAT": "application/json",
                                                    "PROPERTYNAME": "geometrie,hauteur,nombre_d_etages"}, rect)
    out = []
    for f in features:
        p = f.get("properties") or {}
        h = p.get("hauteur")
        if not isinstance(h, (int, float)):
            floors = p.get("nombre_d_etages")
            h = from_floors(floors) if isinstance(floors, (int, float)) else None
        for ring in outer_rings(f.get("geometry")):
            out.append(building(ring, h))
    return out

def turin(rect):
    """BDTRE refuses GeoJSON: MapServer CSV, WKT in lon lat then the height, 1,000 per request."""
    s, w, n, e = rect
    q = urllib.parse.urlencode({"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": "ms:un_vol",
                                "OUTPUTFORMAT": "text/csv", "SRSNAME": "urn:ogc:def:crs:EPSG::4326", "PROPERTYNAME": "un_vol_av",
                                "COUNT": "1000", "BBOX": f"{s},{w},{n},{e},urn:ogc:def:crs:EPSG::4326"})
    rows = get("https://geoservices.csi.it/ms/wfs/taims/rp-01/taimswfs/bdtre_imm?" + q,
               parse=lambda raw: list(csv.reader(raw.decode("latin-1").splitlines()))[1:])
    if len(rows) >= 1000:
        ms, me = (s + n) / 2, (w + e) / 2
        return [b for part in ((s, w, ms, me), (s, me, ms, e), (ms, w, n, me), (ms, me, n, e)) for b in turin(part)]
    features = []
    for row in rows:
        # POLYGON ((x y,…), (hole)) or MULTIPOLYGON (((…)), ((…))): "((" opens each outer ring.
        rings = [[[float(c) for c in v.split()] for v in p.lstrip("(").split(")")[0].split(",")] for p in row[0].split("((")[1:]]
        try: h = float(row[1]) if len(row) > 1 and row[1] else None
        except ValueError: h = None
        features.append({"geometry": {"type": "MultiPolygon", "coordinates": [[r] for r in rings]}, "properties": {"h": h}})
    return footprints(features, lambda p: p.get("h"))

def bag3d(rect):
    """3DBAG LoD1.2: NAP roof (70th percentile) minus NAP ground."""
    features = wfs("https://data.3dbag.nl/api/BAG3D/wfs", {"TYPENAMES": "BAG3D:lod12", "OUTPUTFORMAT": "application/json",
                   "SRSNAME": "EPSG:4326", "PROPERTYNAME": "geom,b3_h_70p,b3_h_maaiveld"}, rect)
    return footprints(features, lambda p: None if p.get("b3_h_70p") is None or p.get("b3_h_maaiveld") is None
                      else p["b3_h_70p"] - p["b3_h_maaiveld"])

def socrata_buildings(host, dataset, geometry, field, height):
    def fetch(rect):
        return footprints(socrata(host, dataset, intersects(geometry, rect), f"{field},{geometry}"),
                          lambda p: height(number(p.get(field))))
    return fetch

# Calgary: the City's 3D Buildings (Socrata cchr-krqg, "See Terms of Use"). Since 2026-12-18 `polygon` is text, a
# building's roof as facets (GEOMETRYCOLLECTION Z of one MULTILINESTRING Z a facet, its segments in ring order), so no
# spatial query answers: the rows are asked by their lowest ground point, in EPSG:3776's metres, and the outline is the
# facets' union (161 of 161 within 0.3 % of the feed's own footprint_area).
CALGARY_TM = tm_constants(6_378_137.0, 1 / 298.257222101, -114, 0.9999, 0, 0, 0)
CALGARY_REACH = 150   # metres past the rect: a building is found by one ground point, its outline may reach in

def facets_outline(wkt):
    """The outline of a roof given as facets: a GeoJSON geometry, None when no facet has an area."""
    import shapely   # here, not at the top: every other row needs none
    rings = []
    for facet in wkt.split("MULTILINESTRING")[1:]:
        ring = [tuple(map(float, segment.split(",")[0].split()[:2])) for segment in re.findall(r"\(([^()]+)\)", facet)]
        if len(ring) >= 3: rings.append(shapely.Polygon(ring).buffer(0))
    outline = shapely.unary_union(rings, grid_size=1e-7)   # about a centimetre: the facets' shared edges meet
    return None if outline.is_empty else shapely.geometry.mapping(outline)

def calgary(rect):
    s, w, n, e = rect
    corners = [to_tm(CALGARY_TM, lat, lon) for lat in (s, n) for lon in (w, e)]
    (x0, x1), (y0, y1) = ((min(v) - CALGARY_REACH, max(v) + CALGARY_REACH) for v in zip(*corners))
    rows = socrata("data.calgary.ca", "cchr-krqg",
                   f"grd_elev_min_x between {x0:.0f} and {x1:.0f} and grd_elev_min_y between {y0:.0f} and {y1:.0f}",
                   "rooftop_elev_z,grd_elev_min_z,polygon")
    return footprints([{"properties": p, "geometry": facets_outline(p["polygon"])} for p in (f["properties"] for f in rows) if p.get("polygon")],
                      lambda p: difference(p, "rooftop_elev_z", "grd_elev_min_z"))

CATASTRO_FEED = "https://www.catastro.hacienda.gob.es/INSPIRE/buildings/ES.SDGC.bu.atom.xml"
_catastro = {"provinces": None, "feeds": {}, "loaded": set(), "grid": {}}

def catastro(rect):
    """Spain's cadastre, INSPIRE Buildings as one download per municipality (the ATOM feeds, since
    2026-09-27; the block-by-block WFS took 4 s a block and ran whole cities into the 5.5 h cap):
    floors above ground × 3 m, a 0-floor part (a basement) skipped, the flagged 15 m guess when the count is missing.
    A municipality is downloaded once (kept a year), its parts inside the city's box indexed by
    200 m cell; a rect is then served from memory. Coordinates come in the province's UTM zone."""
    from builder.buildings_table import CITY_BUILDINGS   # the table names this feed: imported here, once it is complete
    focus = catastro_focus(CITY_BUILDINGS, (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2) or rect
    if _catastro["provinces"] is None: _catastro["provinces"] = _atom_entries(CATASTRO_FEED)
    for _, feed, box, _ in _catastro["provinces"]:
        if not _overlaps(box, focus): continue
        if feed not in _catastro["feeds"]: _catastro["feeds"][feed] = _atom_entries(feed)
        for title, href, mbox, crs in _catastro["feeds"][feed]:
            if not _overlaps(mbox, focus) or href in _catastro["loaded"]: continue
            _catastro["loaded"].add(href)
            _load_catastro(href, crs, focus, title)
    return from_grid(_catastro["grid"], rect)

def catastro_focus(rows, lat, lon):
    """The box a point's Catastro municipalities are loaded for, None outside every Catastro row: each row's box padded
    300 m, joined with every other row's it reaches through overlapping boxes (Madrid's with Getafe's and Alcobendas's,
    2026-12-09). A municipality is loaded once, clipped to the first box it is asked for, so two overlapping rows that
    each kept their own box would cut each other's municipality by whichever cell came first."""
    boxes = [padded((b["lat"][0], b["lon"][0], b["lat"][1], b["lon"][1]), 300) for b in rows if b["fetch"] is catastro]
    group = [x for x in boxes if x[0] <= lat <= x[2] and x[1] <= lon <= x[3]]
    while group:
        union = (min(x[0] for x in group), min(x[1] for x in group), max(x[2] for x in group), max(x[3] for x in group))
        grown = [x for x in boxes if _overlaps(x, union)]
        if len(grown) == len(group): return union
        group = grown
    return None

def to_grid(grid, b):
    """A building into a run's grid, under every cell (index()) one of its vertices is in."""
    for k in {(index(p["latitude"]), index(p["longitude"])) for p in b["outline"]}: grid.setdefault(k, []).append(b)

def from_grid(grid, rect):
    """The buildings of a grid with a vertex in the rect, each once."""
    s, w, n, e = rect
    out, seen = [], set()
    for ky in range(index(s) - 1, index(n) + 2):
        for kx in range(index(w) - 1, index(e) + 2):
            for b in grid.get((ky, kx), ()):
                if id(b) in seen: continue
                seen.add(id(b))
                if any(s <= p["latitude"] <= n and w <= p["longitude"] <= e for p in b["outline"]): out.append(b)
    return out

def _load_catastro(href, crs, focus, title):
    """One municipality's building parts into the grid: streamed from its zip, UTM → WGS84, focus only."""
    import zipfile
    zone = int(crs[-2:])
    folder = os.path.join(_catastro.get("extracts", "extracts"), "catastro")
    file = None
    for encoding in ("utf-8", "latin-1"):  # the server takes the name percent-encoded either way, one of the two
        candidate = download(urllib.parse.quote(href, safe=":/", encoding=encoding), folder, max_days=365)
        if zipfile.is_zipfile(candidate): file = candidate; break
        os.remove(candidate)   # an HTML error page, not the package
    if file is None: raise SourceError(f"{title}: no package at {href}")
    ns = {"gml": "http://www.opengis.net/gml/3.2", "bu": "http://inspire.jrc.ec.europa.eu/schemas/bu-ext2d/2.0"}
    started, kept = time.monotonic(), 0
    with zipfile.ZipFile(file) as z:
        member = next(m for m in z.namelist() if m.lower().endswith("buildingpart.gml"))
        with z.open(member) as f:
            for _, elem in ET.iterparse(f, events=("end",)):
                if elem.tag != "{%s}BuildingPart" % ns["bu"]: continue
                floors = number((elem.findtext("bu:numberOfFloorsAboveGround", namespaces=ns) or "").strip())
                if floors != 0:
                    for ring in elem.iterfind(".//gml:exterior//gml:posList", ns):
                        v = [float(x) for x in ring.text.split()]
                        pts = [utm_to_wgs84(v[i], v[i + 1], zone) for i in range(0, len(v) - 1, 2)]
                        if len(pts) < 3 or not any(focus[0] <= la <= focus[2] and focus[1] <= lo <= focus[3] for la, lo in pts): continue
                        to_grid(_catastro["grid"], building([vertex(la, lo) for la, lo in pts], from_floors(floors)))
                        kept += 1
                elem.clear()
    log(f"    catastro: {title}: {kept} parts inside the box in {time.monotonic() - started:.0f} s")

def beoland(rect):
    """Beoland's Belgrade LoD2 multipatch, which answers no GeoJSON and leaves measuredheight empty: the
    footprints' outer (clockwise) rings from one query, each height (the extent's top minus its bottom,
    metres) from a second, matched by objectid."""
    s, w, n, e = rect
    def features(option):
        def parse(raw):
            root = json.loads(raw)
            if "error" in root: raise ValueError(root["error"])
            return root
        out, last = [], -1
        while True:
            q = urllib.parse.urlencode({"where": f"objectid>{last}", "geometry": f"{w},{s},{e},{n}", "geometryType": "esriGeometryEnvelope",
                                        "inSR": "4326", "outSR": "4326", "outFields": "objectid", "returnZ": "true",
                                        "multipatchOption": option, "orderByFields": "objectid", "f": "json"})
            page = get("https://gis.beoland.com/server/rest/services/Hosted/Beograd_3D_WSL1/FeatureServer/2/query?" + q, parse=parse)
            out += page.get("features") or []
            if not page.get("features") or not page.get("exceededTransferLimit"): return out
            last = max(f["attributes"]["objectid"] for f in page["features"])
    heights = {}
    for f in features("extent"):
        z = [p[2] for r in (f.get("geometry") or {}).get("rings") or [] for p in r if len(p) > 2 and p[2] is not None]
        if z: heights[f["attributes"]["objectid"]] = max(z) - min(z)
    out = []
    for f in features("xyFootprint"):
        for r in (f.get("geometry") or {}).get("rings") or []:
            if len(r) >= 4 and sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:])) < 0:  # clockwise: outer
                h = heights.get(f["attributes"]["objectid"])
                out.append(building([vertex(p[1], p[0]) for p in r], h if h and h > 0 else None))
    return out

LIGURIA = "https://geoservizi.regione.liguria.it/geoserver/ows"

def liguria(rect):
    """Regione Liguria's NC5 3D footprints, every vertex at the eave's elevation: the height is that minus the
    nearest spot height measured at a building's foot ("al piede", 0301) within 40 m, else the flagged 15 m guess."""
    params = {"OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326"}
    feet = {}  # 0.001° buckets
    for f in wfs(LIGURIA, {**params, "TYPENAMES": "M2052:L6911", "PROPERTYNAME": "wkb_geometry,pt_quo_q,pt_quo_sed"}, padded(rect, 50)):
        p = f.get("properties") or {}
        if p.get("pt_quo_sed") == "0301" and f.get("geometry") and p.get("pt_quo_q") is not None:
            lon, lat = f["geometry"]["coordinates"][:2]
            feet.setdefault((round(lat, 3), round(lon, 3)), []).append((lat, lon, p["pt_quo_q"]))
    out = []
    for f in wfs(LIGURIA, {**params, "TYPENAMES": "M2052:L6871", "PROPERTYNAME": "wkb_geometry"}, rect):
        g = f.get("geometry") or {}
        for polygon in [g.get("coordinates")] if g.get("type") == "Polygon" else g.get("coordinates") or []:
            ring = [v for v in (polygon or [[]])[0] if len(v) >= 3]
            if len(ring) < 3: continue
            lat, lon = sum(v[1] for v in ring) / len(ring), sum(v[0] for v in ring) / len(ring)
            near = [q for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                    for q in feet.get((round(round(lat, 3) + dy / 1000, 3), round(round(lon, 3) + dx / 1000, 3)), ())]
            foot = min(near, key=lambda q: metres(lat, lon, q[0], q[1]), default=None)
            h = ring[0][2] - foot[2] if foot and metres(lat, lon, foot[0], foot[1]) <= 40 else None
            out.append(building([vertex(v[1], v[0]) for v in ring], h if h and h > 0 else None))
    return out

def oakland(rect):
    """Oakland's footprints: nostory × 3 m. A 20-floor footprint under 5,000 sq ft is left out: the six
    of them are houses, a placeholder, not a count."""
    return footprints([f for f in socrata("data.oaklandca.gov", "iqfp-6kz5", intersects("the_geom", rect), "nostory,shape_area,the_geom")
                       if not (number(f["properties"].get("nostory")) == 20 and (number(f["properties"].get("shape_area")) or 0) < 5000)],
                      lambda p: from_floors(number(p.get("nostory"))), guess=False)

NRCAN_GTA = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_ON_GTA_2023_gpkg.zip"
NRCAN_MONTREAL = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_QC_VILLE_MONTREAL_gpkg.zip"
NRCAN_HAMILTON = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_ON_Hamilton_Niagara_2021_2_gpkg.zip"
NRCAN_LAKE_ERIE = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_ON_2017-LakeErie_gpkg.zip"
NRCAN_HALIFAX = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_NS_Halifax_County_Inland_2018_gpkg.zip"
NRCAN_WINNIPEG = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_MB_Winnipeg_2019_gpkg.zip"
NRCAN_QUEBEC = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_QC_Quebec_Levis_2017_gpkg.zip"
NRCAN_OTTAWA = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_ON_Ottawa_Gatineau_2020_gpkg.zip"
NRCAN_BURNABY = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_BC_VILLE_BURNABY_gpkg.zip"
NRCAN_QC_PARTIE_NO = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_QC_600017-31_Partie_NO_gpkg.zip"
# The Communauté métropolitaine de Montréal's lidar of 2023 (north shore, west island) and 2024 (south shore, north-west).
NRCAN_CMM_2023 = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_QC_600023_52_CMM_2023_gpkg.zip"
NRCAN_CMM_2024 = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_QC_600023_52_CMM_2024_gpkg.zip"
NRCAN_VANCOUVER_ISLAND = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_BC_Vancouver_Island_Sunshine_Coast_2018_gpkg.zip"
NRCAN_LAKE_ERIE_2018 = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_ON_Lake_Erie_2018_gpkg.zip"
NRCAN_LAKE_ERIE_FALL_2017 = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_ON_Lake_Erie_Fall_2017_gpkg.zip"
NRCAN_REGINA = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_SK_VILLE_REGINA_gpkg.zip"
NRCAN_SASKATOON = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_SK_SouthSaskatchewanRiverValley_UTM13_part1_2021_gpkg.zip"
NRCAN_SASKATCHEWAN_RIVER = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_SK_Saskatchewan_River_2021_gpkg.zip"
NRCAN_SURREY = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_BC_VILLE_SURREY_gpkg.zip"
NRCAN_OKANAGAN = "https://ftp.maps.canada.ca/pub/nrcan_rncan/extraction/auto_building/gpkg/Autobuilding_BC_Okanagan_2018_gpkg.zip"

# The Italian DBT's unità volumetriche (Milan's Comune, Regione Lazio): UN_VOL_AV is a volume's own height above its
# base. For one al suolo (UN_VOL_POR 01) that is its height above ground. A raised one (02 overhang, 03 portico
# ceiling, 04 underpass ceiling, 05 loggia, 09 covered passage: a tenth of Milan's) starts above the ground, so its top
# is UN_VOL_QE, the extrusion's elevation, less its building's ground: the lowest base (QE - AV) of the building's
# ground volumes (CEDIUV), 3.9 m more than AV at the median in Milan. Underground volumes (08) are left out.
DBT_FIELDS = ("UN_VOL_AV", "UN_VOL_POR", "UN_VOL_QE", "CEDIUV")

def dbt_height(p, f):
    if p["UN_VOL_POR"] == "08": return False
    if p["UN_VOL_POR"] in ("", "01") or p["UN_VOL_QE"] is None: return p["UN_VOL_AV"]
    if not hasattr(f, "ground"):  # {building: its ground elevation}, read once a run
        ground = f.ground = {}
        for q in f.table(DBT_FIELDS):
            if q and q["UN_VOL_POR"] == "01" and q["UN_VOL_QE"] is not None and q["UN_VOL_AV"] is not None:
                ground[q["CEDIUV"]] = min(ground.get(q["CEDIUV"], math.inf), q["UN_VOL_QE"] - q["UN_VOL_AV"])
    base = f.ground.get(p["CEDIUV"])
    return p["UN_VOL_QE"] - base if base is not None and p["UN_VOL_QE"] - base > 0 else p["UN_VOL_AV"]

MILAN_DBT = "https://gisportal.comune.milano.it/download/area_download/SIT/DBT2020/DBT_2020.zip"
LAZIO_DBGT = "https://geoportale.regione.lazio.it/cartografia/api/raw/2020_DBGT_5K_SHP/Roma.zip"
PALERMO_CTC = "https://opendata.comune.palermo.it/js/server/uploads/dataset/shp/_09062021064719.zip"
BUENOS_AIRES_TEJIDO = "https://cdn.buenosaires.gob.ar/datosabiertos/datasets/secretaria-de-desarrollo-urbano/tejido-urbano/tejido.zip"

def lazio_token():
    """Regione Lazio's file browser serves its files to an anonymous session: its login endpoint hands any caller a JWT."""
    token = get("https://geoportale.regione.lazio.it/cartografia/api/login", data=b"{}").decode().strip()
    if token.count(".") != 2: raise SourceError("Lazio file browser: no token")
    return {"X-Auth": token}

# Brussels: UrbIS-Buildings3D (paradigm.brussels, CC0), LoD2 solids in 1 km Shapefile tiles in Lambert 72, named by the
# south-west corner in km and dated (monthly); the INSPIRE ATOM feed lists every tile's every date.
URBIS_FEED = "https://urbisdownload.datastore.brussels/atomfeed/e9ec2aa4-cffd-11ee-bccc-00090ffe0001-en.xml"
_urbis = {}   # "feed" → {(km east, km north): the latest tile's URL}; a tile's URL → its buildings, parsed once a run

def multipatch_faces(raw):
    """A MultiPatch .shp, one entry per record: its parts as rings of (x, y, z), or None (not a MultiPatch). Every part
    is read as a ring (FirstRing on all 3,569 solids of UrbIS tile 148170, 2026-10-03; Ring, OuterRing or InnerRing on
    all 6,177 of Mississauga's Tile 72, 2026-11-24: no strip or fan)."""
    out, at = [], 100
    while at + 8 <= len(raw):
        size = 2 * struct.unpack_from(">i", raw, at + 4)[0]
        body, at = raw[at + 8:at + 8 + size], at + 8 + size
        if len(body) < 44 or struct.unpack_from("<i", body)[0] != 31: out.append(None); continue
        parts, points = struct.unpack_from("<ii", body, 36)
        starts = struct.unpack_from(f"<{parts}i", body, 44) + (points,)
        o = 44 + 8 * parts
        xy = struct.unpack_from(f"<{2 * points}d", body, o)
        z = struct.unpack_from(f"<{points}d", body, o + 16 * points + 16)
        out.append([[(xy[2 * i], xy[2 * i + 1], z[i]) for i in range(a, b)] for a, b in zip(starts, starts[1:])])
    return out

def flat_at(faces, z):
    """The faces lying flat at elevation z (within 1 cm), in plan."""
    return [[(x, y) for x, y, _ in f] for f in faces if all(abs(q - z) < 0.01 for _, _, q in f)]

def urbis_solids(raw):
    """UrbIS-Buildings3D's BuildingSolids .shp (Lambert 72, one closed solid per record): the rings lying flat at the
    solid's lowest z make its outline (triangles_outline), its z range its height; a solid whose bottom is not flat
    (6 of tile 148170's) is left out."""
    out = []
    for faces in filter(None, multipatch_faces(raw)):
        z = [q for f in faces for _, _, q in f]
        ring = triangles_outline(flat_at(faces, min(z)))
        if ring: out.append(building([vertex(*lambert72_to_wgs84(x, y)) for x, y in ring], max(z) - min(z) if max(z) > min(z) else None))
    return out

def urbis(rect):
    """The UrbIS solids of every tile the rect meets (the feed read once a run; a tile's BuildingSolids layer fetched
    by range once a year, zip_layer), those with a vertex in the rect."""
    if "feed" not in _urbis:
        latest = {}
        for url, e, n, day in re.findall(r'href="([^"]*/SHP/UrbISBuildings3D_31370_SHP_(\d{3})(\d{3})_(\d{8})\.zip)"', get(URBIS_FEED).decode()):
            if day > latest.get((int(e), int(n)), ("", ""))[0]: latest[(int(e), int(n))] = (day, url)
        if not latest: raise SourceError("UrbIS: no SHP tile in the feed")
        _urbis["feed"] = {k: url for k, (_, url) in latest.items()}
    s, w, n, e = rect
    corners = [wgs84_to_lambert72(la, lo) for la in (s, n) for lo in (w, e)]
    out = []
    for x in range(int(min(c[0] for c in corners) // 1000), int(max(c[0] for c in corners) // 1000) + 1):
        for y in range(int(min(c[1] for c in corners) // 1000), int(max(c[1] for c in corners) // 1000) + 1):
            url = _urbis["feed"].get((x, y))
            if url is None: continue   # outside the Region
            if url not in _urbis:
                with open(zip_layer(url, f"UrbISBuildings3D_{x}{y}_BuildingSolids", "urbis") + ".shp", "rb") as f:
                    _urbis[url] = urbis_solids(f.read())
            out += [b for b in _urbis[url] if any(s <= p["latitude"] <= n and w <= p["longitude"] <= e for p in b["outline"])]
    return out

# Mississauga: the City's LoD2 3D Massing Model, 30 tiles of MultiPatch solids (EPSG:3857, z metres above sea level), each
# a public ArcGIS item (a zip with a DWG, an SKP, a File Geodatabase and the Shapefile TileNN/TileNN.*), indexed by
# Massing_Tiles/FeatureServer/4. Modified 2026-02-02; the items' ids from the index's tinyurls, 2026-11-24.
MISSISSAUGA_INDEX = "https://services6.arcgis.com/hM5ymMLbxIyWTjn2/arcgis/rest/services/Massing_Tiles/FeatureServer/4"
MISSISSAUGA_ITEMS = {
    11: "4db7cc63d5e54ab09936cc2f56c753ab", 12: "1546716965cc41b1b6855e68cf0ff4cf", 13: "7a1a5a69fa0b4707a3db5cae9255bc9b",
    21: "a4cc494e1cd14f0a89b21a27d80d8414", 22: "f13aac12029c4f509adf832e7b742b10", 23: "a39c0fbf061541a992016dad39c2d6b0",
    31: "023d948d6c4a4865b98162be6b6c4bc6", 32: "409e507e4c6749d6927724f73ab8d260", 33: "26d1c0d12c29403d90e080dc35c5efc9",
    41: "909e2de4a40c4d57bd3e714eb4b9d2ff", 42: "1dff95bd126648e68ca466f25b308013", 43: "98bc0e42e9724e80b16493c91ea85e5a",
    51: "fbdede11f835449e84a650c17e0cc1aa", 52: "a6dcdcdd178447118e0b6af618027e9e", 53: "bb5f8aeb1f4f4e15ba4a93578e66307b",
    61: "73ff11c8574944759e4038db23038493", 62: "59f916aceb804acb91fd8ae5f9cfb426", 63: "f0c0773f8a9a4a37a0a732768da18100",
    71: "bad0248ca5f34eb9919134b583ab1c27", 72: "310b8dfcc68d4447803726ff94e9f46c", 73: "af8d394f650b451abace124169f6ff3b",
    81: "0868121bfb884937bbb802fadee02e69", 82: "767e10072da64e09bfd6942d536d8c6a", 83: "f48ac8b915df4fa1815e7330c849caa0",
    91: "5f0df91387f740e9bb7a6be5ff557b09", 92: "21f4ca9183e54885a30b30492354a17b", 93: "8bd0d3c8f571405cbb10065614482002",
    101: "429f3d6f6eb942718caedb3bbc755aed", 102: "8d26b47a342048d4b7a8b901fa82b439", 103: "33a4216dba9b41fcb5c879166513dd04"}
_mississauga = {}   # "index" → [(box, tile)], "loaded" → tiles read this run, "grid" → their buildings by cell

def massing_prisms(faces, base):
    """One LoD2 solid as LoD1 prisms: each ring of its faces lying flat at a level above its base (a roof, a podium's
    top, a setback) a building that high, a hole in a level (a tower rising through a podium roof) left out. BLDGHEIGHT
    is not the height: on a tower over a podium it is the podium's (4033 Hurontario St: 10.1 m, its tower 162 m). The
    base is BASEELEV, else the solid's lowest z (a few solids have a vertex at z 0). A solid with no flat level (a
    pitched roof) is its bottom outline at its top."""
    # ponytail: a sloped face above the highest flat level (a spire, a pitched top on a podium) adds no height.
    z = [q for f in faces for _, _, q in f]
    ground = base or min(z)
    levels = {}
    for f in faces:
        if f and f[0][2] > ground + 0.5 and all(abs(q - f[0][2]) < 0.01 for _, _, q in f):
            levels.setdefault(round(f[0][2], 2), []).append([(x, y) for x, y, _ in f])
    out = []
    for level, flat in levels.items():
        rings = sorted(triangle_rings(flat), key=plan_area, reverse=True)
        boxes = [(min(x for x, _ in r), min(y for _, y in r), max(x for x, _ in r), max(y for _, y in r)) for r in rings]
        for i, r in enumerate(rings):
            x, y = r[0]
            if any(b[0] <= x <= b[2] and b[1] <= y <= b[3] and contains({"type": "Polygon", "coordinates": [o]}, y, x)
                   for o, b in zip(rings[:i], boxes[:i])): continue   # a hole of a larger ring
            out.append(building([vertex(*mercator_to_wgs84(x, y)) for x, y in r], level - ground))
    if not out:
        ring = triangles_outline(flat_at(faces, min(z)))
        if ring: out.append(building([vertex(*mercator_to_wgs84(x, y)) for x, y in ring], max(z) - ground if max(z) > ground else None))
    return out

def mississauga(rect):
    """The Existing solids of every tile the rect meets (the index read once a run; a tile's Shapefile fetched by range
    once a year, zip_layer, and read once a run), as massing_prisms(). A solid without BLDGHEIGHT is left out: 3 of Tile
    72's 6,104 Existing ones, among them Absolute World drawn a second time, floor by floor, 208.5 m high."""
    if "index" not in _mississauga:
        tiles = [(bounds(f["geometry"]), int(f["properties"]["TileNum"]))
                 for f in arcgis(MISSISSAUGA_INDEX, (-90, -180, 90, 180), ["TileNum"], oid="OBJECTID_1")]
        if not tiles: raise SourceError("Mississauga: no tile in the index")
        _mississauga.update(index=tiles, loaded=set(), grid={})
    for box, tile in _mississauga["index"]:
        if tile in _mississauga["loaded"] or not _overlaps(box, rect): continue
        if tile not in MISSISSAUGA_ITEMS: raise SourceError(f"Mississauga: tile {tile} has no item")
        base = zip_layer(f"https://www.arcgis.com/sharing/rest/content/items/{MISSISSAUGA_ITEMS[tile]}/data", f"Tile{tile}", "mississauga")
        rows = Dbf(base).table(["Status", "BASEELEV", "BLDGHEIGHT"])
        with open(base + ".shp", "rb") as f: solids = multipatch_faces(f.read())
        for row, faces in zip(rows, solids):
            if faces and row and row["Status"] == "Existing" and row["BLDGHEIGHT"]:
                for b in massing_prisms(faces, row["BASEELEV"]): to_grid(_mississauga["grid"], b)
        _mississauga["loaded"].add(tile)
    return from_grid(_mississauga["grid"], rect)
