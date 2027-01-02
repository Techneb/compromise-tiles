"""CITY_BUILDINGS: one row per city height feed, and which feed a cell takes."""
import gzip, json, os, re
from builder.net import download, log, SourceError
from builder.cells import boundary, in_feed, in_france
from builder.shapes import building, combined, difference, footprints, from_floors, number, plan_area, with_added
from builder.formats import geopackage, shapefile
from builder.extract import osm_buildings
from builder.apis import arcgis, in_bbox, intersects, ogc_features, opendatasoft, socrata, wfs
from builder.buildings_citygml import citygml_archive, citygml_tiles, espoo, estonia_lod1_buildings, gipuzkoa, hamburg, hessen_lod2, lod1_archive, plateau, saarland, sh_lod2_url, st_lod2_url, swissbuildings3d, act_buildings
from builder.buildings_vector import mississauga, oakland, PALERMO_CTC
from builder.overture import overture_footprints, overture_heights
from builder.open_buildings import gob_height, open_buildings
from builder.buildings_measured import on_osm, osm_footprints, singapore_hdb_height, auckland, austria, bolzano, clss, DGT_LOGIN, portugal, dunedin, tauranga, hamilton_nz, napier_hastings, beer_sheva, belfast, czechia, flanders, florence, gwr, kobe, lidar, naples, norway, scotland, seattle, virginia_beach, wales, washington_dc, yarra
from builder.buildings_vector import bag3d, beoland, BUENOS_AIRES_TEJIDO, calgary, catastro, DBT_FIELDS, dbt_height, ign_buildings, LAZIO_DBGT, lazio_token, liguria, MILAN_DBT, NRCAN_BURNABY, NRCAN_CMM_2023, NRCAN_CMM_2024, NRCAN_GTA, NRCAN_HALIFAX, NRCAN_HAMILTON, NRCAN_LAKE_ERIE, NRCAN_MONTREAL, NRCAN_OTTAWA, NRCAN_LAKE_ERIE_2018, NRCAN_LAKE_ERIE_FALL_2017, NRCAN_REGINA, NRCAN_SASKATOON, NRCAN_SASKATCHEWAN_RIVER, NRCAN_SURREY, NRCAN_OKANAGAN, NRCAN_QC_PARTIE_NO, NRCAN_QUEBEC, NRCAN_VANCOUVER_ISLAND, NRCAN_WINNIPEG, oakland, socrata_buildings, turin, urbis

SWISSBUILDINGS3D = ("https://data.geo.admin.ch/ch.swisstopo.swissbuildings3d_3_0/swissbuildings3d_3_0_{0}_{1}/"
                    "swissbuildings3d_3_0_{0}_{1}_2056_5728.citygml.zip")

def building_row(name, lat, lon, fetch, osm_on_error=False, boundary=None, combine=None, credit=None, footprints=None, login=None):
    """`credit`: the name sources/ gives the row's heights, when not the city's (a shared source such as Overture's).
    `footprints`: a combine row's footprints when not OSM's alone (osm_and_overture). `login`: the environment variables
    a source behind an account needs (DGT's); a row without them is passed over (usable)."""
    return dict(city=name, lat=lat, lon=lon, fetch=fetch, osm_on_error=osm_on_error, boundary=boundary, combine=combine, credit=credit,
                footprints=footprints, login=login)

# Santa Clara County's 2020 lidar footprints (county-wide, no licence stated): Building_H is feet above
# ground (houses 10–30, San Jose City Hall 285.6).
santa_clara = lambda r: footprints(arcgis(
    "https://maps.santaclaracounty.gov/server/rest/services/opendata/SCCGISHUB/MapServer/40", r, ["Building_H"]),
    lambda p: p["Building_H"] * 0.3048 if p.get("Building_H") else None)

# Queensland's Building outlines [generated] (2026-12-08; © State of Queensland, CC BY 4.0), as Santa Clara's: the
# layer's own footprints, drawn from each lidar project's building class (Brisbane 2025, Logan 2023, Gold Coast 2022).
# bsm_max (the highest roof point) less dtm_centre (the ground at the centroid), metres AHD. Only status 'Current': an
# older project's outlines stay in the layer as 'Superseded' (Brisbane 2019's, beside 2025's). Q1 reads 302.4 m (322.5 m
# to its spire, 245 m to its roof), Brisbane's tallest current outline 274.3 m.
QLD_OUTLINES = "https://spatial-gis.information.qld.gov.au/arcgis/rest/services/Structure/BuildingsAndSettlements/MapServer/11"
queensland = lambda r: footprints(arcgis(QLD_OUTLINES, r, ["bsm_max", "dtm_centre"], where="status='Current'", oid="objectid"),
                                  lambda p: difference(p, "bsm_max", "dtm_centre"))

# Bavaria's LoD2, 2 km tiles (Nuremberg, Augsburg, Munich): download2, as download1 served the same files at ~5 KB/s on
# 2026-11-25 (Augsburg stopped by the 290-minute cap), download2 at ~7 MB/s.
BAVARIA_LOD2 = "https://download2.bayernwolke.de/a/lod2/citygml/{e}_{n}.gml"
# NRW's statewide LoD2, 1 km tiles, and Baden-Württemberg's (LGL), 2 km zips at odd eastings, for the rows of 2026-12-16.
NRW_LOD2 = "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml"
BW_LOD2 = "https://opengeodata.lgl-bw.de/data/lod2/LoD2_32_{e}_{n}_2_bw.zip"
# Rhineland-Palatinate's LoD2 (LVermGeo RP, dl-de/by-2-0; 2026-12-16), 2 km GML tiles, as the GeoShop's tile download.
RLP_LOD2 = "https://geobasis-rlp.de/data/geb3dlo/current/gml/LoD2_32_{e}_{n}_2_RP.gml"
# Mecklenburg-Western Pomerania's LoD2 (LAiV M-V, CC BY 4.0; 2026-12-16), 2 km zipped tiles in UTM 33N, its ATOM feed's.
MV_LOD2 = ("https://www.geodaten-mv.de/dienste/gebaeude_download?index=0&dataset=8397b554-5cb9-4274-8be8-c20490d9a6e8"
           "&file=lod2_33_{e}_{n}_2_gml.zip")
# Lower Saxony's (LGLN, 1 km tiles, as Hannover's), Saxony's (GeoSN, 2 km zips in UTM 33N, as Leipzig's) and
# Brandenburg's LoD2 (LGB, dl-de/by-2-0, 1 km zips in UTM 33N; 2026-12-18), for the rows of 2026-12-18.
LGLN_LOD2 = "https://lod2.opengeodata.lgln.niedersachsen.de/LoD2_32_{e}_{n}_1_ni.gml"
SN_LOD2 = "https://geocloud.landesvermessung.sachsen.de/public.php/dav/files/AyJqXpJAZJXomCb/lod2_33{e}_{n}_2_sn_citygml.zip"
BB_LOD2 = "https://data.geobasis-bb.de/geobasis/daten/3d_gebaeude/lod2_gml/lod2_33{e}-{n}.zip"
# The canton of Geneva's Bâtiments hors-sol (SITG): HAUTEUR, metres. Canton-wide: Geneva's row and its communes'.
sitg_buildings = lambda r: footprints(arcgis(
    "https://vector.sitg.ge.ch/arcgis/rest/services/CAD_BATIMENT_HORSOL/FeatureServer/0", r, ["HAUTEUR"]),
    lambda p: p.get("HAUTEUR"))
# Wallonia (2026-12-18): the SPW's Bâtiments 3D 2013-2014 (LoD1 from the 2013–2014 lidar on the PICC's footprints;
# CC BY 4.0, "Service public de Wallonie (SPW)"), through its INSPIRE OGC API, a GeoServer, paged by startIndex: the
# value in heightaboveground, metres, ground to roof. Each solid comes as a MultiPolygon of its faces flattened (its walls
# with no area, its floor and roof alike): its largest face is the footprint.
WALLONIA_LOD1 = "https://geoservices.wallonie.be/geoserver/inspire_bu/ogc/features/v1/collections/BU.Building_building_lod1"

def lod1_value(p):
    m = re.search(r"value : ([0-9.]+)", p.get("heightaboveground") or "")
    return float(m.group(1)) if m else None

def lod1_footprint(f):
    g = f.get("geometry") or {}
    if g.get("type") != "MultiPolygon": return f
    return dict(f, geometry={"type": "Polygon", "coordinates": max(g["coordinates"], key=lambda p: plan_area(p[0]))})

wallonia = lambda r: footprints(map(lod1_footprint, ogc_features(WALLONIA_LOD1, r, start="startIndex")), lod1_value, guess=False)
# ACT's Bâtiments 3D 2023, one zip a commune (buildings_citygml.act_buildings).
ACT_BATI3D = "https://download.data.public.lu/resources/base-de-donnees-nationale-des-batiments-3d-2023/{}/act2023v2-bati3d-{}.zip"
CYPRUS_DLS = "https://eservices.dls.moi.gov.cy/inspire/rest/services/INSPIRE/BU_Buildings/MapServer/6"
cyprus_dls = lambda r: footprints(arcgis(CYPRUS_DLS, r, ["H_ROOF_A_1", "FLOOR_QTY"]),
                                  lambda p: number(p.get("H_ROOF_A_1")) or from_floors(number(p.get("FLOOR_QTY"))))
USA_STRUCTURES ="https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer/0"
# Maa- ja Ruumiamet's ETAK buildings (CC BY 4.0, its open WFS): korgus_m, metres (Tartu, Pärnu).
etak = lambda r: footprints(wfs("https://gsavalik.envir.ee/geoserver/etak/wfs", {"TYPENAMES": "etak:e_401_hoone_ka",
    "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326"}, r), lambda p: number(p.get("korgus_m")))
# A combine row's fetch on USA Structures (Houston's, Orlando's and the 2026-12-06 cities'): HEIGHT in metres, no guess.
usa_structures = lambda r: footprints(arcgis(USA_STRUCTURES, r, ["HEIGHT"]), lambda p: number(p.get("HEIGHT")), guess=False)
# Regione Siciliana's 1:2000 DBTRS volumetric units (SITR, CART 2000; CC BY 4.0 on the CART 2000 download page, credited
# "Regione Siciliana - SITR"): eaves minus ground, metres; over `cap` (when given) the flagged guess.
SITR_DBTRS = "https://map.sitr.regione.sicilia.it/gis/rest/services/ctn_2000/cart2000_dbtrs/MapServer/30"

def dbtrs_height(p, cap=None):
    grond, terra = number(p.get("quotagrond")), number(p.get("quotaterra"))
    if not grond or terra is None: return None
    return None if cap is not None and grond - terra > cap else grond - terra

def sitr_dbtrs(cap=None):
    return lambda r: footprints(arcgis(SITR_DBTRS, r, ["quotaterra", "quotagrond"]), lambda p: dbtrs_height(p, cap))

palermo_ring = sitr_dbtrs(45)   # the comuni beside Palermo (2026-12-12): over 45 m is the flagged guess

# Regione Friuli Venezia Giulia's CTRN 1:5000 buildings, 2nd edition (CC BY 4.0), one WFS layer per IGM 1:50,000 sheet:
# ALTEZZA, eaves above the foot (QUOTA_GRONDA − QUOTA_PIEDE), metres; 0 the flagged guess.
FVG_EDIFICI = "https://serviziogc.regione.fvg.it/geoserver/EDIFICI/wfs"

# 2026-12-18: the Comune di Bergamo's DBT (ArcGIS), the Comune di Parma's and the Comune di Prato's buildings (zipped
# Shapefiles), the Comune di Reggio Emilia's (WFS).
BERGAMO_DBT = "https://territorio.comune.bergamo.it/arcgis/rest/services/AtlanteBG/DBT_2k/MapServer/43"
PARMA_FABBRICATI = "https://opendata.comune.parma.it/sites/default/files/Fabbricati_PARMA_2025_RDN2008%20%28SHP%29.zip"
PRATO_EDIFICI = ("https://odn.comune.prato.it/dataset/1295f18c-5a10-43fc-81ed-18e1a931cfab/resource/"
                 "865f2dcc-159a-4636-bacb-a58f60c20fb6/download/edifici.zip")
REGGIO_EDIFICI = "https://geoserver.comune.re.it/geoserver/geo_re/ows"
WGS84_PRJ = ('GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],'
             'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]')

# The store's copy of each sheet (2026-12-19): the WFS times out from GitHub's runners (Trieste held, 2026-12-19) and
# answers from a Mac. The CTRN is static (flown 2003), so each sheet was fetched whole once from the Mac (ALTEZZA and the
# geometry as the WFS serves them, a gzipped FeatureCollection) and is read from the store; the WFS only without a copy.
FVG_COPY = "https://tiles.alephb.uk/sources/fvg-ctrn/{}.geojson.gz"
_fvg_sheets = {}   # sheet → [(its box, a building)], or None where the store holds no copy; read once a run

def fvg_height(p): return number(p.get("ALTEZZA"))

def fvg_sheet(sheet):
    if sheet not in _fvg_sheets:
        try: file = download(FVG_COPY.format(sheet), os.path.join("extracts", "fvg-ctrn"), max_days=365)
        except SourceError as missing:
            log(f"  CTRN sheet {sheet}: {missing}; the live WFS instead")
            _fvg_sheets[sheet] = None
        else:
            with gzip.open(file, "rt") as f: features = json.load(f).get("features") or []
            _fvg_sheets[sheet] = [(box(b), b) for b in footprints(features, fvg_height)]
    return _fvg_sheets[sheet]

def box(b):
    lats, lons = [p["latitude"] for p in b["outline"]], [p["longitude"] for p in b["outline"]]
    return min(lats), min(lons), max(lats), max(lons)

def fvg_ctrn(sheet):
    def fetch(r):
        held = fvg_sheet(sheet)
        if held is None:
            return footprints(wfs(FVG_EDIFICI, {"TYPENAMES": f"EDIFICI:EDIFICATO_CTRN_ED2_{sheet}", "OUTPUTFORMAT": "application/json",
                                                "SRSNAME": "urn:ogc:def:crs:EPSG::4326"}, r), fvg_height)
        s, w, n, e = r
        # ponytail: a scan of the sheet a cell (57k buildings for Trieste's); a grid index if a sheet's run gets slow.
        return [b for (bs, bw, bn, be), b in held if bs <= n and bn >= s and bw <= e and be >= w]
    return fetch

def point_cloud(name, *args):
    """A fetch from buildings_points (lidar point clouds), imported when a cell first asks: numpy, laspy and lazrs are in
    requirements.txt, which a run without such a row does not need. `source` names it, for the tests."""
    def fetch(rect):
        from builder import buildings_points
        reader = getattr(buildings_points, name)
        return (reader(*args) if args else reader)(rect)
    fetch.source = (name, *args)
    return fetch
def lidar_then_floors(lidar, floors):
    """A combine row's fetch: `lidar`'s heights on OSM's footprints, and where it reads none, `floors`' footprints by
    the floors combine (a mapper's `building:levels` stays, as combined(metres=False)). Oakland (2026-12-16): 3DEP's
    2021 Alameda County survey leaves gaps downtown (Chinatown, Jack London Square, San Antonio), where the city's 2015
    floor counts had given heights. Every building returned is on OSM's own outline, which the row's combine matches
    first."""
    def fetch(rect):
        measured = lidar(rect)
        outlines = {outline_key(b) for b in measured}
        rest = [b for b in osm_buildings(rect, True) if outline_key(b) not in outlines]
        city = floors(rect)
        filled = [{k: b[k] for k in ("outline", "height", "floors") if k in b} for b in combined(rest, city) if b.get("city")]
        # The run's word on each block (2026-12-16: CI's rebuild filled far fewer than the same code on a Mac).
        log(f"    floors fallback {tuple(round(v, 4) for v in rect)}: {len(measured)} measured, {len(rest)} not, "
            f"{len(city)} city footprints, {len(filled)} filled")
        return measured + filled
    fetch.source = lidar.source
    return fetch

def newest_lidar(lat0, *projects):
    """A combine row's fetch on several 3DEP projects, the newest first: each footprint takes the first one that reads it
    (a project's edge crosses the city, or the building stands since the older one)."""
    surveys = [point_cloud("usgs_3dep", project, lat0) for project in projects]
    def fetch(rect):
        read = {}
        for survey in surveys:
            for b in survey(rect): read.setdefault(outline_key(b), b)
        return list(read.values())
    fetch.source = tuple(survey.source for survey in surveys)
    return fetch

def outline_key(b): return tuple((p["latitude"], p["longitude"]) for p in b["outline"])

def then_estimated(measured):
    """A combine row's fetch ("metres"): `measured`'s heights, then Overture's estimates on the OSM footprints left at the
    15 m guess only, so that neither a mapper's `height` or `building:levels` nor a measured height gives way to one."""
    def fetch(rect):
        city = measured(rect)
        left = [b for b in combined(osm_footprints(rect), city, True) if b.get("guessed")]
        return city + [building(b["outline"], b["height"]) for b in combined(left, overture_heights(rect)) if b.get("city")]
    return fetch

def estimated_row(name, lat, lon, boundary=None, footprints=None):
    """A city with no official heights, on Overture's (owner, 2026-12-07: a grade below B, "estimated heights"): the
    heights Overture's buildings take from a source other than OSM, landed on OSM's footprints. "floors": a mapper's
    `height` and `building:levels` stay, an estimate fills only what OSM leaves to the 15 m guess (downtown Mesa: a
    building of 8 levels in OSM reads 12.0 m in Microsoft's estimate). The tiles credit "Overture+OSM".
    `footprints`: osm_and_overture where OSM draws too few (Greater Sydney, 2026-12-31)."""
    return building_row(name, lat, lon, overture_heights, boundary=boundary, combine="floors", credit="Overture", footprints=footprints)

def google_row(name, lat, lon, boundary=None):
    """A city with no official heights where Overture holds none from a source other than OSM (owner, 2026-12-07, the
    same grade as estimated_row's): Google's Open Buildings 2.5D Temporal raster (builder/open_buildings.py) read on
    OSM's footprints, "floors" as estimated_row's: a mapper's `height` and `building:levels` stay, the raster fills
    only what OSM leaves to the 15 m guess. The tiles credit "GoogleOpenBuildings+OSM"."""
    return building_row(name, lat, lon, open_buildings, boundary=boundary, combine="floors", credit="GoogleOpenBuildings")

def osm_and_overture(rect):
    """OSM's footprints, and Overture's machine-learned ones where OSM draws none (with_added)."""
    return with_added(osm_footprints(rect), overture_footprints(rect))

def footprints_row(name, lat, lon, boundary=None):
    """google_row's where OSM draws too few footprints (2026-12-15; the app offers the filter from 20 in a cell): the
    raster read on OSM's footprints and on Overture's (osm_and_overture). A cell holding Overture's names
    "OvertureFootprints" in sources/ (combined_name)."""
    return building_row(name, lat, lon, on_osm(gob_height, osm_and_overture), boundary=boundary, combine="floors",
                        credit="GoogleOpenBuildings", footprints=osm_and_overture)

CORDOBA_AR_EDIFICACIONES = "https://gis.cordoba.gob.ar/server/rest/services/Catastro/Edificaciones_v2/FeatureServer/0"
MENDOZA_EDIFICACIONES = "https://webgis.ciudaddemendoza.gob.ar/server/rest/services/Catastro_p%C3%BAblico/FeatureServer/6"
BRASILIA_EDIFICACAO = "https://www.ide.df.gov.br/server/rest/services/Publico/edificacao/MapServer/0"

# USGS 3DEP's 2017 survey of Cook County, where USA Structures holds no building (2026-12-31).
COOK_2017 = "USGS_LPC_IL_4County_Cook_2017_LAS_2019"

# The two years' surveys meet inside some cities: 2024's footprints, then 2023's that overlap none of them.
montreal_metro = lambda r: with_added(geopackage(NRCAN_CMM_2024, "heightmax")(r), geopackage(NRCAN_CMM_2023, "heightmax")(r))
SOCAL_2018 = "USGS_LPC_CA_SoCal_Wildfires_B1_2018_LAS_2019"   # Orange County but its south-west

CITY_BUILDINGS = [
    # 2026-12-31: the municipalities around Amsterdam, Copenhagen and Lisbon, each held to its outline, first so that no older row's box
    # (Amsterdam's) takes their cells: 3DBAG; Overture's estimated heights (Denmark's height model and BBR want a Datafordeler
    # user; Overture holds Microsoft's for 99 % of Rødovre's buildings); DGT's LiDAR, as Braga's.
    building_row("Diemen", (52.3139, 52.3539), (4.976, 5.0353), boundary=boundary("diemen"), fetch=bag3d),
    building_row("Ouder-Amstel", (52.2507, 52.31), (4.8701, 4.9553), boundary=boundary("ouder-amstel"), fetch=bag3d),
    building_row("Zaanstad", (52.4166, 52.5213), (4.6748, 4.8629), boundary=boundary("zaanstad"), fetch=bag3d),
    building_row("Landsmeer", (52.416, 52.4905), (4.893, 4.9509), boundary=boundary("landsmeer"), fetch=bag3d),
    building_row("Oostzaan", (52.4244, 52.4799), (4.8429, 4.9065), boundary=boundary("oostzaan"), fetch=bag3d),
    building_row("Haarlemmermeer", (52.2144, 52.4334), (4.5504, 4.8147), boundary=boundary("haarlemmermeer"), fetch=bag3d),
    building_row("Waterland", (52.4151, 52.4948), (4.9468, 5.1394), boundary=boundary("waterland"), fetch=bag3d),
    building_row("Purmerend", (52.4703, 52.6142), (4.8339, 5.0247), boundary=boundary("purmerend"), fetch=bag3d),
    building_row("Aalsmeer", (52.2163, 52.3058), (4.6702, 4.8239), boundary=boundary("aalsmeer"), fetch=bag3d),
    building_row("Uithoorn", (52.2065, 52.2611), (4.7236, 4.8522), boundary=boundary("uithoorn"), fetch=bag3d),
    building_row("Heemstede", (52.3222, 52.3634), (4.5901, 4.6411), boundary=boundary("heemstede"), fetch=bag3d),
    building_row("Bloemendaal", (52.3093, 52.4381), (4.5413, 4.6317), boundary=boundary("bloemendaal"), fetch=bag3d),
    building_row("Zandvoort", (52.314, 52.4014), (4.494, 4.5917), boundary=boundary("zandvoort"), fetch=bag3d),
    building_row("Velsen", (52.4108, 52.4894), (4.5319, 4.722), boundary=boundary("velsen"), fetch=bag3d),
    building_row("Beverwijk", (52.4555, 52.5018), (4.5813, 4.708), boundary=boundary("beverwijk"), fetch=bag3d),
    building_row("Heemskerk", (52.4863, 52.5318), (4.5866, 4.7204), boundary=boundary("heemskerk"), fetch=bag3d),
    building_row("Wormerland", (52.4684, 52.5427), (4.7886, 4.9348), boundary=boundary("wormerland"), fetch=bag3d),
    building_row("Edam-Volendam", (52.4845, 52.6125), (4.9493, 5.0858), boundary=boundary("edam-volendam"), fetch=bag3d),
    building_row("Gooise Meren", (52.2558, 52.3656), (5.0127, 5.2304), boundary=boundary("gooise-meren"), fetch=bag3d),
    estimated_row("Hvidovre", (55.5977, 55.6662), (12.4259, 12.5067), boundary=boundary("hvidovre")),
    estimated_row("Rødovre", (55.6647, 55.715), (12.4229, 12.4786), boundary=boundary("rodovre")),
    estimated_row("Tårnby", (55.5724, 55.6727), (12.5087, 12.7983), boundary=boundary("tarnby")),
    estimated_row("Gladsaxe", (55.7168, 55.7768), (12.4161, 12.5215), boundary=boundary("gladsaxe")),
    estimated_row("Herlev", (55.7075, 55.7599), (12.3933, 12.4588), boundary=boundary("herlev")),
    estimated_row("Ballerup", (55.6973, 55.7635), (12.2635, 12.4262), boundary=boundary("ballerup")),
    estimated_row("Brøndby", (55.6066, 55.6716), (12.3634, 12.46), boundary=boundary("brondby")),
    estimated_row("Glostrup", (55.6579, 55.7095), (12.3678, 12.4324), boundary=boundary("glostrup")),
    estimated_row("Albertslund", (55.6419, 55.7111), (12.311, 12.3963), boundary=boundary("albertslund")),
    estimated_row("Lyngby-Taarbæk", (55.7595, 55.8098), (12.4132, 12.597), boundary=boundary("lyngby-taarbaek")),
    estimated_row("Dragør", (55.5547, 55.6087), (12.5553, 12.6821), boundary=boundary("dragor")),
    estimated_row("Vallensbæk", (55.6095, 55.6563), (12.3413, 12.405), boundary=boundary("vallensbaek")),
    estimated_row("Ishøj", (55.594, 55.6376), (12.2093, 12.401), boundary=boundary("ishoj")),
    estimated_row("Høje-Taastrup", (55.6045, 55.7087), (12.1504, 12.3467), boundary=boundary("hoje-taastrup")),
    estimated_row("Rudersdal", (55.7951, 55.8782), (12.3927, 12.5824), boundary=boundary("rudersdal")),
    estimated_row("Furesø", (55.7523, 55.8515), (12.2933, 12.439), boundary=boundary("fureso")),
    estimated_row("Greve", (55.5532, 55.6221), (12.1379, 12.3633), boundary=boundary("greve")),
    estimated_row("Hørsholm", (55.8524, 55.9134), (12.3975, 12.5623), boundary=boundary("horsholm")),
    building_row("Amadora", (38.728, 38.797), (-9.2653, -9.202), boundary=boundary("amadora"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Odivelas", (38.762, 38.8306), (-9.2412, -9.1498), boundary=boundary("odivelas"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Loures", (38.7748, 38.941), (-9.246, -9.0687), boundary=boundary("loures"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Cascais", (38.6758, 38.769), (-9.4866, -9.308), boundary=boundary("cascais"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Sintra", (38.7385, 38.9325), (-9.5006, -9.2206), boundary=boundary("sintra"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Seixal", (38.5406, 38.655), (-9.1784, -9.0477), boundary=boundary("seixal"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Barreiro", (38.5779, 38.6902), (-9.0949, -8.9971), boundary=boundary("barreiro"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Moita", (38.6012, 38.6969), (-9.0507, -8.9448), boundary=boundary("moita"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Montijo", (38.6521, 38.7276), (-9.0499, -8.9103), boundary=boundary("montijo"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Vila Franca de Xira", (38.7962, 39.0172), (-9.1185, -8.9448), boundary=boundary("vila-franca-de-xira"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Alcochete", (38.6713, 38.8262), (-9.0311, -8.9), boundary=boundary("alcochete"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    # 2026-12-31: the municipalities round Rio de Janeiro (the built-up part where the município is largely hills) and
    # round Mexico City (each municipio whole), held to their outlines, on Google's raster as Niterói and Naucalpan de
    # Juárez; OSM draws under 600 footprints in the 1 km box at each town hall, so Overture's are added.
    footprints_row("São Gonçalo", (-22.9092, -22.7582), (-43.1041, -42.9033), boundary=boundary("sao-goncalo")),
    footprints_row("Duque de Caxias", (-22.8104, -22.5565), (-43.4167, -43.1943), boundary=boundary("duque-de-caxias")),
    footprints_row("São João de Meriti", (-22.8148, -22.7559), (-43.4107, -43.3292), boundary=boundary("sao-joao-de-meriti")),
    footprints_row("Nilópolis", (-22.849, -22.7917), (-43.4692, -43.3906), boundary=boundary("nilopolis")),
    footprints_row("Nova Iguaçu", (-22.8627, -22.5846), (-43.6325, -43.383), boundary=boundary("nova-iguacu")),
    footprints_row("Mesquita", (-22.8129, -22.7648), (-43.4477, -43.3971), boundary=boundary("mesquita")),
    footprints_row("Belford Roxo", (-22.7776, -22.6851), (-43.4341, -43.3198), boundary=boundary("belford-roxo")),
    footprints_row("Tlalnepantla de Baz", (19.4972, 19.5956), (-99.2495, -99.0802), boundary=boundary("tlalnepantla")),
    footprints_row("Ecatepec de Morelos", (19.4845, 19.6592), (-99.1186, -98.9757), boundary=boundary("ecatepec")),
    footprints_row("Huixquilucan", (19.3033, 19.4389), (-99.4042, -99.2394), boundary=boundary("huixquilucan")),
    footprints_row("Atizapán de Zaragoza", (19.5158, 19.6123), (-99.3545, -99.2115), boundary=boundary("atizapan")),
    footprints_row("Cuautitlán Izcalli", (19.5856, 19.7298), (-99.2897, -99.175), boundary=boundary("cuautitlan-izcalli")),
    footprints_row("Cuautitlán", (19.6434, 19.7667), (-99.2001, -99.118), boundary=boundary("cuautitlan")),
    footprints_row("Coacalco de Berriozábal", (19.5884, 19.6641), (-99.1288, -99.0724), boundary=boundary("coacalco")),
    footprints_row("Tultitlán", (19.5723, 19.6896), (-99.1933, -99.0684), boundary=boundary("tultitlan")),
    footprints_row("Chimalhuacán", (19.3728, 19.4636), (-98.9906, -98.8942), boundary=boundary("chimalhuacan")),
    footprints_row("Los Reyes La Paz", (19.333, 19.3945), (-98.9946, -98.898), boundary=boundary("la-paz-mx")),
    footprints_row("Chicoloapan", (19.3549, 19.436), (-98.9387, -98.7992), boundary=boundary("chicoloapan")),
    footprints_row("Ixtapaluca", (19.2468, 19.4116), (-98.954, -98.6318), boundary=boundary("ixtapaluca")),
    footprints_row("Valle de Chalco Solidaridad", (19.2249, 19.3402), (-98.9766, -98.9111), boundary=boundary("valle-de-chalco")),
    footprints_row("Chalco", (19.1573, 19.3193), (-98.9697, -98.6828), boundary=boundary("chalco")),
    # 2026-12-31: the cities round Montréal, each tiled whole and held to its census subdivision (the small ones with a
    # neighbour's), on NRCan's files of the metropolitan lidar of 2023 and 2024 (Open Government Licence – Canada): every
    # footprint has a height, and every city holds footprints throughout. Before Montréal's 2015 row, whose outline
    # holds the island.
    building_row("Longueuil", (45.4329, 45.5889), (-73.527, -73.3388), boundary=boundary("longueuil"), fetch=montreal_metro),
    building_row("Dorval", (45.4305, 45.4944), (-73.7947, -73.7083), boundary=boundary("dorval-qc"), fetch=montreal_metro),
    building_row("Pointe-Claire", (45.4249, 45.483), (-73.8464, -73.7786), boundary=boundary("pointe-claire-qc"), fetch=montreal_metro),
    building_row("Dollard-des-Ormeaux", (45.4625, 45.5061), (-73.8573, -73.7683), boundary=boundary("dollard-des-ormeaux-qc"), fetch=montreal_metro),
    building_row("Kirkland", (45.435, 45.4706), (-73.9055, -73.8321), boundary=boundary("kirkland-qc"), fetch=montreal_metro),
    building_row("Beaconsfield", (45.4029, 45.4456), (-73.934, -73.8313), boundary=boundary("beaconsfield-qc"), fetch=montreal_metro),
    building_row("Sainte-Anne-de-Bellevue", (45.4021, 45.4506), (-73.9767, -73.901), boundary=boundary("sainte-anne-de-bellevue-qc"), fetch=montreal_metro),
    building_row("Montréal-Est", (45.6107, 45.6482), (-73.5676, -73.4904), boundary=boundary("montreal-est-qc"), fetch=montreal_metro),
    building_row("Saint-Lambert", (45.4762, 45.5185), (-73.5242, -73.4745), boundary=boundary("saint-lambert-qc"), fetch=montreal_metro),
    building_row("Brossard", (45.4132, 45.4856), (-73.5115, -73.3763), boundary=boundary("brossard-qc"), fetch=montreal_metro),
    building_row("Boucherville", (45.5329, 45.6573), (-73.4939, -73.3597), boundary=boundary("boucherville-qc"), fetch=montreal_metro),
    building_row("Saint-Bruno-de-Montarville", (45.4793, 45.5735), (-73.3943, -73.2925), boundary=boundary("saint-bruno-de-montarville-qc"), fetch=montreal_metro),
    building_row("Sainte-Julie", (45.5531, 45.6508), (-73.3835, -73.2763), boundary=boundary("sainte-julie-qc"), fetch=montreal_metro),
    building_row("La Prairie", (45.3553, 45.434), (-73.5258, -73.3804), boundary=boundary("la-prairie-qc"), fetch=montreal_metro),
    building_row("Candiac", (45.3373, 45.411), (-73.5384, -73.4784), boundary=boundary("candiac-qc"), fetch=montreal_metro),
    building_row("Delson", (45.3483, 45.4029), (-73.5688, -73.5197), boundary=boundary("delson-qc"), fetch=montreal_metro),
    building_row("Sainte-Catherine", (45.3848, 45.4118), (-73.6092, -73.5326), boundary=boundary("sainte-catherine-qc"), fetch=montreal_metro),
    building_row("Saint-Constant", (45.2961, 45.3953), (-73.6568, -73.5163), boundary=boundary("saint-constant-qc"), fetch=montreal_metro),
    building_row("Châteauguay", (45.3037, 45.4023), (-73.8143, -73.6757), boundary=boundary("chateauguay-qc"), fetch=montreal_metro),
    building_row("Repentigny", (45.7016, 45.8194), (-73.5295, -73.3991), boundary=boundary("repentigny-qc"), fetch=montreal_metro),
    building_row("Terrebonne", (45.67, 45.8269), (-73.8465, -73.4875), boundary=boundary("terrebonne-qc"), fetch=montreal_metro),
    building_row("Rosemère", (45.6109, 45.6859), (-73.8285, -73.7464), boundary=boundary("rosemere-qc"), fetch=montreal_metro),
    building_row("Sainte-Thérèse", (45.629, 45.6632), (-73.8808, -73.8122), boundary=boundary("sainte-therese-qc"), fetch=montreal_metro),
    building_row("Boisbriand", (45.5802, 45.6503), (-73.9314, -73.8092), boundary=boundary("boisbriand-qc"), fetch=montreal_metro),
    building_row("Blainville", (45.6429, 45.7248), (-73.9257, -73.7889), boundary=boundary("blainville-qc"), fetch=montreal_metro),
    building_row("Saint-Eustache", (45.5339, 45.6218), (-74.0259, -73.8407), boundary=boundary("saint-eustache-qc"), fetch=montreal_metro),
    building_row("Deux-Montagnes", (45.53, 45.5592), (-73.9258, -73.8817), boundary=boundary("deux-montagnes-qc"), fetch=montreal_metro),
    # 2026-12-31: the townships round Chicago, each tiled whole and held to its outline, first so that Chicago's box takes
    # none of their cells. USA Structures (a HEIGHT on every footprint sampled); New Trier, Northfield and Thornton, where
    # it holds none, on 3DEP's lidar of the county.
    building_row("Cicero", (41.8215, 41.8658), (-87.7791, -87.7386), boundary=boundary("cicero-il"), combine="metres", fetch=usa_structures),
    building_row("Berwyn", (41.8211, 41.8654), (-87.8042, -87.7777), boundary=boundary("berwyn-il"), combine="metres", fetch=usa_structures),
    building_row("Riverside (Illinois)", (41.8205, 41.8504), (-87.8428, -87.8026), boundary=boundary("riverside-il"), combine="metres", fetch=usa_structures),
    building_row("River Forest", (41.8791, 41.909), (-87.8348, -87.8049), boundary=boundary("river-forest-il"), combine="metres", fetch=usa_structures),
    building_row("Glenview", (42.0651, 42.153), (-87.8883, -87.7702), boundary=boundary("glenview-il"), combine="metres", fetch=point_cloud("usgs_3dep", COOK_2017, 42.1)),
    building_row("Skokie", (41.9973, 42.0656), (-87.8068, -87.7086), boundary=boundary("skokie-il"), combine="metres", fetch=usa_structures),
    building_row("Winnetka", (42.0646, 42.1525), (-87.7901, -87.6793), boundary=boundary("winnetka-il"), combine="metres", fetch=point_cloud("usgs_3dep", COOK_2017, 42.1)),
    building_row("Maywood", (41.8185, 41.9086), (-87.9207, -87.8037), boundary=boundary("maywood-il"), combine="metres", fetch=usa_structures),
    building_row("Franklin Park", (41.9068, 41.9965), (-87.9205, -87.8057), boundary=boundary("franklin-park-il"), combine="metres", fetch=usa_structures),
    building_row("Des Plaines", (41.9845, 42.0662), (-87.9214, -87.8058), boundary=boundary("des-plaines-il"), combine="metres", fetch=usa_structures),
    building_row("Burbank (Illinois)", (41.7335, 41.8294), (-87.8027, -87.7409), boundary=boundary("burbank-il"), combine="metres", fetch=usa_structures),
    building_row("La Grange", (41.7166, 41.8212), (-87.9183, -87.7991), boundary=boundary("la-grange-il"), combine="metres", fetch=usa_structures),
    building_row("Oak Lawn", (41.6462, 41.7356), (-87.7991, -87.6797), boundary=boundary("oak-lawn-il"), combine="metres", fetch=usa_structures),
    building_row("Calumet Park", (41.6444, 41.6776), (-87.6807, -87.6172), boundary=boundary("calumet-park-il"), combine="metres", fetch=usa_structures),
    building_row("Elmhurst", (41.8159, 41.9069), (-88.0344, -87.9182), boundary=boundary("elmhurst-il"), combine="metres", fetch=usa_structures),
    building_row("Calumet City", (41.5572, 41.6487), (-87.6798, -87.525), boundary=boundary("calumet-city-il"), combine="metres", fetch=point_cloud("usgs_3dep", COOK_2017, 41.6)),
    # 2026-12-31: towns beside Los Angeles, Anaheim and Oakland, Napoleon (Ohio), Hartford and West Hartford, each whole and
    # held to its outline, on USGS 3DEP lidar, first so that Los Angeles's and Oakland's boxes do not take their cells.
    building_row("Napoleon", (41.3625, 41.4247), (-84.1607, -84.084), boundary=boundary("napoleon-oh"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "USGS_LPC_OH_LowerMaumee_B16_2016_LAS_2017", 41.39)),
    building_row("La Habra", (33.9064, 33.9461), (-117.9766, -117.9189), boundary=boundary("la-habra"), combine="metres",
                 fetch=newest_lidar(33.93, "CA_LosAngeles_1_B23", SOCAL_2018)),
    building_row("Santa Ana", (33.6919, 33.7841), (-117.944, -117.8302), boundary=boundary("santa-ana"), combine="metres",
                 fetch=newest_lidar(33.74, SOCAL_2018, "CA_OrangeCo_2011")),
    building_row("Tustin", (33.6934, 33.7737), (-117.8447, -117.7585), boundary=boundary("tustin"), combine="metres",
                 fetch=newest_lidar(33.74, SOCAL_2018, "CA_OrangeCo_2011")),
    building_row("North Tustin", (33.7352, 33.7881), (-117.8301, -117.7621), boundary=boundary("north-tustin"), combine="metres",
                 fetch=newest_lidar(33.76, SOCAL_2018, "CA_OrangeCo_2011")),
    building_row("Rosemead", (34.0344, 34.0951), (-118.1082, -118.0557), boundary=boundary("rosemead"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "CA_LosAngeles_1_B23", 34.07)),
    building_row("Temple City", (34.0853, 34.121), (-118.0814, -118.0284), boundary=boundary("temple-city"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "CA_LosAngeles_1_B23", 34.1)),
    building_row("Alameda", (37.7198, 37.7972), (-122.332, -122.2247), boundary=boundary("alameda"), combine="metres",
                 fetch=newest_lidar(37.76, "CA_AlamedaCo_3_2021", "CA_AlamedaCo_2_2021")),
    building_row("West Hartford", (41.7183, 41.8066), (-72.8001, -72.7139), boundary=boundary("west-hartford"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "CT_Statewide_B5_2016", 41.76)),
    building_row("Hartford", (41.7236, 41.8076), (-72.7182, -72.6434), boundary=boundary("hartford"), combine="metres",
                 fetch=newest_lidar(41.77, "CT_Statewide_B4_2016", "CT_Statewide_B5_2016", "CT_Statewide_B6_2016")),
    # 2026-12-21: towns and cities beside the tiled ones, each tiled whole and held to its outline, first so that no
    # older row's box (Hamburg's, San Jose's, New York's) takes their cells; Giza is a box west of the Nile, beside Cairo.
    building_row("Wangen im Allgäu", (47.603, 47.7738), (9.7274, 9.8984), boundary=boundary("wangen-im-allgau"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    building_row("Eriskirch", (47.612, 47.6618), (9.5107, 9.5691), boundary=boundary("eriskirch"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    building_row("Oberkochen", (48.7533, 48.809), (10.0565, 10.1485), boundary=boundary("oberkochen"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    building_row("Barsbüttel", (53.5541, 53.599), (10.1475, 10.2784), boundary=boundary("barsbuettel"), fetch=citygml_tiles(sh_lod2_url, 1)),
    building_row("Schwentinental", (54.2499, 54.3193), (10.1889, 10.2928), boundary=boundary("schwentinental"), fetch=citygml_tiles(sh_lod2_url, 1)),
    building_row("Mülheim an der Ruhr", (51.3507, 51.4714), (6.8067, 6.9595), boundary=boundary("muelheim-an-der-ruhr"), fetch=citygml_tiles(NRW_LOD2, 1)),
    building_row("Weert", (51.1804, 51.2906), (5.566, 5.7918), boundary=boundary("weert"), fetch=bag3d),
    building_row("Nederweert", (51.2369, 51.3469), (5.644, 5.8779), boundary=boundary("nederweert"), fetch=bag3d),
    building_row("Sneek", (52.8481, 53.1539), (5.1658, 5.7883), boundary=boundary("sudwest-fryslan"), fetch=bag3d),
    building_row("Zaventem", (50.8343, 50.9024), (4.4208, 4.5364), boundary=boundary("zaventem"), combine="metres", fetch=flanders),
    building_row("Tubize", (50.6522, 50.7291), (4.1309, 4.2463), boundary=boundary("tubize"), combine="metres", fetch=wallonia),
    building_row("Henley-on-Thames", (51.4594, 51.8138), (-1.2903, -0.87), boundary=boundary("south-oxfordshire"), combine="metres", fetch=lidar),
    building_row("Torrelles de Llobregat", (41.3333, 41.376), (1.9435, 2.0032), boundary=boundary("torrelles-de-llobregat"), fetch=catastro),
    building_row("Pozuelo de Alarcón", (40.392, 40.4664), (-3.8632, -3.7707), boundary=boundary("pozuelo-de-alarcon"), fetch=catastro),
    # Sheet 1127-12 (the outline's north-west corner) has no CityGML file in any year, only DWG and GDB (2026-12-24):
    # that corner keeps the other sheets' buildings with a vertex in it.
    building_row("Derendingen", (47.1741, 47.2132), (7.5748, 7.6057), boundary=boundary("derendingen"), fetch=swissbuildings3d([SWISSBUILDINGS3D.format(year, sheet) for year, sheet in (
        ("2024", "1127-14"), ("2024", "1127-21"), ("2024", "1127-23"))])),
    building_row("Vyšší Brod", (48.5518, 48.681), (14.219, 14.3937), boundary=boundary("vyssi-brod"), combine="metres", fetch=czechia),
    building_row("Volders", (47.1708, 47.3005), (11.5403, 11.5949), boundary=boundary("volders"), combine="metres", fetch=austria),
    building_row("Wattens", (47.2425, 47.3031), (11.5777, 11.6186), boundary=boundary("wattens"), combine="metres", fetch=austria),
    building_row("Tulfes", (47.1708, 47.2816), (11.5109, 11.5633), boundary=boundary("tulfes"), combine="metres", fetch=austria),
    building_row("San Pietro Clarenza", (37.5493, 37.5845), (15.0096, 15.0393), boundary=boundary("san-pietro-clarenza"), fetch=sitr_dbtrs(45)),
    building_row("Alessandria della Rocca", (37.4836, 37.6027), (13.407, 13.5129), boundary=boundary("alessandria-della-rocca"), fetch=sitr_dbtrs(45)),
    estimated_row("Vicenza", (45.4834, 45.6091), (11.4856, 11.615), boundary=boundary("vicenza")),
    estimated_row("Torri di Quartesolo", (45.4976, 45.5533), (11.6008, 11.6586), boundary=boundary("torri-di-quartesolo")),
    estimated_row("Lonigo", (45.3363, 45.4383), (11.3308, 11.4556), boundary=boundary("lonigo")),
    estimated_row("Preganziol", (45.5758, 45.6429), (12.1911, 12.2681), boundary=boundary("preganziol")),
    estimated_row("Paese", (45.6561, 45.7438), (12.1086, 12.196), boundary=boundary("paese")),
    estimated_row("Zero Branco", (45.5739, 45.6324), (12.0834, 12.1937), boundary=boundary("zero-branco")),
    estimated_row("Carate Brianza", (45.6516, 45.7002), (9.2115, 9.2615), boundary=boundary("carate-brianza")),
    building_row("Sunnyvale", (37.3302, 37.4641), (-122.0652, -121.9824), boundary=boundary("sunnyvale"), fetch=santa_clara),
    building_row("Mountain View", (37.354, 37.4699), (-122.1177, -122.0449), boundary=boundary("mountain-view"), fetch=santa_clara),
    google_row("Giza", (29.98, 30.1), (31.13, 31.21)),
    # 2026-12-31: Austrian, German, Dutch and Italian municipalities, each tiled whole on the source its tiled neighbours use and
    # held to its outline, early so that no older row's box (Vienna's, Salzburg's, Dresden's) takes their cells.
    building_row("Klosterneuburg", (48.2383, 48.3595), (16.2015, 16.3632), boundary=boundary("klosterneuburg"), combine="metres", fetch=austria),
    building_row("St. Andrä-Wördern", (48.2678, 48.3669), (16.1655, 16.2705), boundary=boundary("st-andrae-woerdern"), combine="metres", fetch=austria),
    building_row("Biedermannsdorf", (48.0638, 48.1077), (16.3294, 16.375), boundary=boundary("biedermannsdorf"), combine="metres", fetch=austria),
    building_row("Laxenburg", (48.0366, 48.0781), (16.3265, 16.3801), boundary=boundary("laxenburg"), combine="metres", fetch=austria),
    building_row("Achau", (48.0523, 48.1009), (16.361, 16.4155), boundary=boundary("achau"), combine="metres", fetch=austria),
    building_row("Münchendorf", (48.0032, 48.0606), (16.3517, 16.4169), boundary=boundary("muenchendorf"), combine="metres", fetch=austria),
    building_row("Hornstein", (47.8568, 47.9107), (16.3826, 16.5275), boundary=boundary("hornstein"), combine="metres", fetch=austria),
    building_row("Sierndorf", (48.3969, 48.4932), (16.0928, 16.2389), boundary=boundary("sierndorf"), combine="metres", fetch=austria),
    building_row("Göllersdorf", (48.4631, 48.5574), (16.0657, 16.1911), boundary=boundary("goellersdorf"), combine="metres", fetch=austria),
    building_row("Hallwang", (47.8272, 47.8672), (13.0566, 13.1238), boundary=boundary("hallwang"), combine="metres", fetch=austria),
    building_row("Kössen", (47.5972, 47.6964), (12.3191, 12.5254), boundary=boundary("koessen"), combine="metres", fetch=austria),
    building_row("Bregenz", (47.4799, 47.5341), (9.6679, 9.8077), boundary=boundary("bregenz"), combine="metres", fetch=austria),
    building_row("Rankweil", (47.239, 47.3071), (9.5764, 9.688), boundary=boundary("rankweil"), combine="metres", fetch=austria),
    building_row("Göfis", (47.2253, 47.2583), (9.6007, 9.6584), boundary=boundary("goefis"), combine="metres", fetch=austria),
    building_row("Feldkirch", (47.2046, 47.3002), (9.5308, 9.6324), boundary=boundary("feldkirch"), combine="metres", fetch=austria),
    building_row("Nieuwkoop", (52.1065, 52.2288), (4.6812, 4.8923), boundary=boundary("nieuwkoop"), fetch=bag3d),
    building_row("Siegbach", (50.7128, 50.7975), (8.3693, 8.4593), boundary=boundary("siegbach"), fetch=hessen_lod2(
        "3D-Daten/3D-Gebäudemodelle/3D-Gebäudemodelle LoD2/Lahn-Dill-Kreis", "Siegbach-LoD2.zip")),
    building_row("Murrhardt", (48.9337, 49.0262), (9.5195, 9.6979), boundary=boundary("murrhardt"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    building_row("Schwabhausen", (48.2767, 48.3478), (11.2898, 11.4037), boundary=boundary("schwabhausen"), fetch=citygml_tiles(BAVARIA_LOD2, 2)),
    building_row("Jettingen-Scheppach", (48.3489, 48.4303), (10.3914, 10.5486), boundary=boundary("jettingen-scheppach"), fetch=citygml_tiles(BAVARIA_LOD2, 2)),
    building_row("Langdorf", (48.9927, 49.069), (13.108, 13.2065), boundary=boundary("langdorf"), fetch=citygml_tiles(BAVARIA_LOD2, 2)),
    building_row("Tharandt", (50.9226, 51.0126), (13.4284, 13.6123), boundary=boundary("tharandt"), fetch=citygml_tiles(SN_LOD2, 2, zone=33)),
    building_row("Preist", (49.8968, 49.9235), (6.6096, 6.6671), boundary=boundary("preist"), fetch=citygml_tiles(RLP_LOD2, 2)),
    building_row("Eisenach (Eifel)", (49.8356, 49.8633), (6.4878, 6.5344), boundary=boundary("eisenach-eifel"), fetch=citygml_tiles(RLP_LOD2, 2)),
    building_row("Ralingen", (49.7622, 49.842), (6.475, 6.5708), boundary=boundary("ralingen"), fetch=citygml_tiles(RLP_LOD2, 2)),
    building_row("Gimbweiler", (49.5753, 49.6048), (7.171, 7.2165), boundary=boundary("gimbweiler"), fetch=citygml_tiles(RLP_LOD2, 2)),
    building_row("Nohfelden", (49.5218, 49.6394), (6.9896, 7.214), boundary=boundary("nohfelden"), fetch=saarland),
    estimated_row("Inverigo", (45.7168, 45.7562), (9.1923, 9.2573), boundary=boundary("inverigo")),
    building_row("Melbourne", (-37.8507, -37.7755), (144.897, 144.9913), boundary=boundary("melbourne"), fetch=lambda r: footprints(opendatasoft(
        "data.melbourne.vic.gov.au", "2023-building-footprints", in_bbox("geo_point_2d", r) + ' and footprint_type != "Tunnel"',
        "structure_extrusion"), lambda p: p.get("structure_extrusion"))),
    # Geelong (2026-12-16, owner): the City of Greater Geelong's Roofprints (Geelong Data Exchange, CC BY 3.0 AU; lidar and
    # photogrammetry, 2013): roof_ht, metres, on OSM's footprints, which are newer; held to the built-up area (ABS Urban
    # Centre Geelong in the City of Greater Geelong, ASGS 2021).
    building_row("Geelong", (-38.2595, -38.048), (144.2772, 144.4483), boundary=boundary("geelong"), combine="metres", fetch=lambda r: footprints(
        opendatasoft("www.geelongdataexchange.com.au", "roofprints-city-of-greater-geelong", in_bbox("geo_point_2d", r), "roof_ht"),
        lambda p: number(p.get("roof_ht")), guess=False)),
    # Wired 2026-11-10: the City of Yarra's 2015 meshes on OSM's footprints, held to its boundary (ABS ASGS 2021 LGA
    # 27350, CC BY 4.0): Fitzroy, Collingwood, Richmond, Abbotsford, Cremorne, Carlton North, Fitzroy North, Clifton Hill.
    building_row("Yarra", (-37.8346, -37.7753), (144.9614, 145.0453), boundary=boundary("yarra"), combine="metres", fetch=yarra),
    # 2026-12-09 (owner): Amstelveen and Haarlem, each tiled whole, on 3DBAG too, each held to its outline (CBS Wijken en
    # buurten 2025, CC BY 4.0) and named for its own credit; before Amsterdam's row, whose box holds part of Amstelveen.
    building_row("Amstelveen", (52.2418, 52.3306), (4.7945, 4.9092), boundary=boundary("amstelveen"), fetch=bag3d),
    building_row("Haarlem", (52.3389, 52.4286), (4.5995, 4.687), boundary=boundary("haarlem"), fetch=bag3d),
    building_row("Amsterdam", (52.2779, 52.4311), (4.7287, 5.1077), bag3d),   # 3DBAG is national: the whole municipality's box
    # 2026-12-10 (owner): Schiedam, Delft and Rijswijk, each tiled whole, on 3DBAG (a height on every building of 30 sampled cells),
    # held to its outline (CBS Wijken en buurten 2025) and named for its own credit; before Rotterdam's and The Hague's
    # rows, whose boxes hold all or part of each.
    building_row("Schiedam", (51.8966, 51.9635), (4.3506, 4.41), boundary=boundary("schiedam"), fetch=bag3d),
    building_row("Delft", (51.9663, 52.0326), (4.3202, 4.408), boundary=boundary("delft"), fetch=bag3d),
    building_row("Rijswijk", (52.0127, 52.062), (4.2909, 4.3579), boundary=boundary("rijswijk"), fetch=bag3d),
    building_row("Rotterdam", (51.8421, 52.002), (3.9614, 4.6019), bag3d),
    building_row("The Hague", (52.00, 52.13), (4.18, 4.42), bag3d),
    building_row("Utrecht", (52.03, 52.14), (4.97, 5.20), bag3d),
    # 2026-12-16 (owner): eight more Dutch cities, each tiled whole on 3DBAG and held to its outline (CBS Wijken en
    # buurten 2025, CC BY 4.0); no other row's box reaches them.
    building_row("Groningen", (53.1062, 53.313), (6.4627, 6.7726), boundary=boundary("groningen"), fetch=bag3d),
    building_row("Tilburg", (51.5295, 51.6417), (4.9478, 5.2108), boundary=boundary("tilburg"), fetch=bag3d),
    building_row("Almere", (52.3031, 52.4355), (5.121, 5.3793), boundary=boundary("almere"), fetch=bag3d),
    building_row("Breda", (51.4855, 51.6432), (4.6579, 4.8717), boundary=boundary("breda"), fetch=bag3d),
    building_row("Nijmegen", (51.7905, 51.8947), (5.7576, 5.9084), boundary=boundary("nijmegen"), fetch=bag3d),
    building_row("Arnhem", (51.9334, 52.0779), (5.8029, 5.9904), boundary=boundary("arnhem"), fetch=bag3d),
    building_row("Maastricht", (50.8038, 50.912), (5.6388, 5.763), boundary=boundary("maastricht"), fetch=bag3d),
    building_row("Leiden", (52.1189, 52.1847), (4.4388, 4.5241), boundary=boundary("leiden"), fetch=bag3d),
    # 2026-12-18 (owner): each tiled whole on 3DBAG, held to its gemeente (CBS, Wijken en buurten 2025, through PDOK, CC BY 4.0).
    building_row("'s-Hertogenbosch", (51.664, 51.7651), (5.2064, 5.4997), boundary=boundary("s-hertogenbosch"), fetch=bag3d),
    building_row("Amersfoort", (52.1083, 52.2192), (5.3064, 5.4844), boundary=boundary("amersfoort"), fetch=bag3d),
    building_row("Leeuwarden", (53.0458, 53.2948), (5.6319, 5.9497), boundary=boundary("leeuwarden"), fetch=bag3d),
    building_row("Alkmaar", (52.5191, 52.6825), (4.7082, 4.927), boundary=boundary("alkmaar"), fetch=bag3d),
    # 2026-12-18 (owner): three more, the same way (3DBAG, held to its gemeente: CBS, Wijken en buurten 2025, CC BY 4.0).
    building_row("Zwolle", (52.4405, 52.588), (6.0036, 6.2109), boundary=boundary("zwolle"), fetch=bag3d),
    building_row("Enschede", (52.1612, 52.2856), (6.7558, 6.9811), boundary=boundary("enschede"), fetch=bag3d),
    building_row("Dordrecht", (51.7173, 51.8234), (4.6212, 4.8847), boundary=boundary("dordrecht"), fetch=bag3d),
    building_row("Berlin", (52.33, 52.68), (13.08, 13.77), lambda r: footprints(wfs(
        "https://gdi.berlin.de/services/wfs/ua_gebaeudehoehen", {"TYPENAMES": "ua_gebaeudehoehen:gebaeudehoehen",
        "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326", "PROPERTYNAME": "geom,hoehe"}, r), lambda p: p.get("hoehe"))),
    # 2026-12-10 (owner): eight communes beside Geneva, each tiled whole, on the canton's Bâtiments hors-sol (canton-wide:
    # a height on nearly every building of every sampled cell), held to its outline (SITG's communes) and named for its
    # own credit; before Geneva's row, whose box holds parts of six of them.
    *(building_row(name, lat, lon, boundary=boundary(slug), fetch=sitg_buildings) for name, slug, lat, lon in (
        ("Vernier", "vernier", (46.1921, 46.225), (6.0688, 6.1193)),
        ("Lancy", "lancy", (46.1673, 46.2029), (6.1028, 6.1404)),
        ("Meyrin", "meyrin", (46.2171, 46.2472), (6.0461, 6.112)),
        ("Carouge", "carouge", (46.1681, 46.1909), (6.1276, 6.1546)),
        ("Onex", "onex", (46.1739, 46.1969), (6.0865, 6.1127)),
        ("Thônex", "thonex", (46.1783, 46.2119), (6.1813, 6.2245)),
        ("Le Grand-Saconnex", "le-grand-saconnex", (46.2219, 46.2507), (6.1008, 6.1361)),
        ("Chêne-Bougeries", "chene-bougeries", (46.1756, 46.2084), (6.1673, 6.202)))),
    building_row("Geneva", (46.17, 46.24), (6.10, 6.19), sitg_buildings),
    # Aurora (2026-12-06, USA Structures, Houston's rule, below): before Denver's row, whose box reaches its district.
    building_row("Aurora", (39.5509, 39.8269), (-104.8867, -104.489), boundary=boundary("aurora"), combine="metres", fetch=usa_structures),
    # BLDG_HEIGH is feet.
    building_row("Denver", (39.6143, 39.9143), (-105.1099, -104.5997), lambda r: footprints(arcgis(
        "https://services1.arcgis.com/zdB7qR0BtYrg0Xpl/arcgis/rest/services/ODC_PROP_BUILDINGOUTLINES_A/FeatureServer/111",
        r, ["BLDG_HEIGH"]), lambda p: p["BLDG_HEIGH"] * 0.3048 if p.get("BLDG_HEIGH") else None)),
    building_row("Cape Town", (-34.36, -33.47), (18.30, 19.01), lambda r: footprints(arcgis(
        "https://esapqa.capetown.gov.za/agsext/rest/services/Theme_Based/ODP_SPLIT_6/FeatureServer/2", r, ["BLD_HGT"]),
        lambda p: p.get("BLD_HGT"))),
    building_row("São Paulo", (-24.01, -23.35), (-46.83, -46.36), boundary=boundary("sao-paulo"), fetch=lambda r: footprints(wfs(
        "https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/ows", {"TYPENAMES": "geoportal:edificacao",
        "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326", "PROPERTYNAME": "ge_poligono,qt_altura_edificacao"}, r),
        lambda p: p.get("qt_altura_edificacao"))),
    building_row("Wrocław", (51.0426, 51.2101), (16.8073, 17.1763), lambda r: footprints(arcgis(
        "https://gis.um.wroc.pl/portal_srv/rest/services/SMH_2022_Budynki/MapServer/0", r, ["HA"]), lambda p: p.get("HA"))),
    # Ramat Gan, Holon, Herzliya (ArcGIS Online, no licence stated): floors × 3 m. Before Tel Aviv's
    # box, which covers Ramat Gan whole; each held to its municipal boundary (OSM, admin level 8).
    building_row("Ramat Gan", (32.035, 32.106), (34.799, 34.855), boundary=boundary("ramat-gan"), fetch=lambda r: footprints(arcgis(
        "https://services8.arcgis.com/MdnyDq2GlaTWezhQ/arcgis/rest/services/building_23_02_2025/FeatureServer/0", r,
        ["NUM_FLOORS"]), lambda p: from_floors(number(p.get("NUM_FLOORS"))))),
    # Be'er Sheva: the municipality's floor counts on OSM's footprints (buildings_measured.beer_sheva).
    building_row("Be'er Sheva", (31.1926, 31.3235), (34.7339, 34.8549), boundary=boundary("beer-sheva"), combine="floors",
                 fetch=beer_sheva),
    building_row("Holon", (31.988, 32.039), (34.755, 34.815), boundary=boundary("holon"), fetch=lambda r: footprints(arcgis(
        "https://services2.arcgis.com/cjDo9oPmimdHxumn/arcgis/rest/services/Buildings_shp/FeatureServer/0", r,
        ["NUM_FLOORS"], oid="FID"), lambda p: from_floors(number(p.get("NUM_FLOORS"))))),
    building_row("Herzliya", (32.144, 32.203), (34.787, 34.865), boundary=boundary("herzliya"), fetch=lambda r: footprints(arcgis(
        "https://services3.arcgis.com/9qGhZGtb39XMVQyR/arcgis/rest/services/herzliya_reka_2023/FeatureServer/3", r,
        ["Num_floors"]), lambda p: from_floors(number(p.get("Num_floors"))))),
    # Netanya (2026-10-21): the municipality's קונטור מבנים layer (ArcGIS Online, no licence stated), NUM_FLOORS × 3 m
    # (13,810 of 14,000 with floors; ELEV is an elevator flag, not a height). Held to the municipal boundary (OSM).
    building_row("Netanya", (32.2549, 32.3606), (34.8247, 34.8961), boundary=boundary("netanya"), fetch=lambda r: footprints(arcgis(
        "https://services5.arcgis.com/ySpO9UsTrqoVbhLe/arcgis/rest/services/%D7%A7%D7%95%D7%A0%D7%98%D7%95%D7%A8_%D7%9E%D7%91%D7%A0%D7%99%D7%9D/FeatureServer/709",
        r, ["NUM_FLOORS"], oid="OBJECTID_12"), lambda p: from_floors(number(p.get("NUM_FLOORS"))))),
    # Petah Tikva (2026-12-06): the municipality's "מבנים לפי קומות" (no licence stated: credited to the municipality),
    # BldgHgt in metres, else NUM_FLOORS × 3 m (1,998 and 1,871 of a 2,000 sample).
    building_row("Petah Tikva", (32.0541, 32.1272), (34.8457, 34.9291), boundary=boundary("petah-tikva"), fetch=lambda r: footprints(arcgis(
        "https://services9.arcgis.com/tfeLX7LFVABzD11G/arcgis/rest/services/%D7%A0%D7%AA%D7%95%D7%A0%D7%99%D7%9D_%D7%A4%D7%99%D7%96%D7%99%D7%99%D7%9D/FeatureServer/3",
        r, ["BldgHgt", "NUM_FLOORS"]), lambda p: number(p.get("BldgHgt")) or from_floors(number(p.get("NUM_FLOORS"))))),
    # Metres, else floors × 3 m. Answers only from Israel (HTTP 571 elsewhere): from the cloud every
    # Tel Aviv cell fails and no tile is written — never an OSM tile in its place.
    building_row("Tel Aviv", (32.02, 32.16), (34.73, 34.86), lambda r: footprints(arcgis(
        "https://gisn.tel-aviv.gov.il/arcgis/rest/services/IView2/MapServer/513", r, ["gova_simplex_2019", "ms_komot"],
        oid="oid_mivne"), lambda p: p.get("gova_simplex_2019") or from_floors(p.get("ms_komot")))),
    # Jerusalem Municipality, bldg2020 (metres; "for reference and general use only"). West to 35.085 E with the
    # municipality's boundary (cities.json, 2026-10-11).
    building_row("Jerusalem", (31.70, 31.89), (35.085, 35.27), lambda r: footprints(arcgis(
        "https://services3.arcgis.com/jeqc1A7OfE9m4EPO/arcgis/rest/services/bldg2020/FeatureServer/0", r,
        ["realHeight", "height"]), lambda p: p["realHeight"] if (p.get("realHeight") or 0) > 0 else p.get("height"))),
    # Nicosia, Limassol, Larnaca, Paphos (2026-12-18): the Department of Lands and Surveys' INSPIRE buildings
    # (data.gov.cy, CC BY 4.0), every footprint of the four with H_ROOF_A_1, the roof above the ground in metres, else
    # FLOOR_QTY × 3 m. Each held to its municipality: Nicosia's stops at the buffer zone.
    *[building_row(city, lat, lon, boundary=boundary(slug), fetch=cyprus_dls) for city, slug, lat, lon in (
        ("Nicosia", "nicosia", (35.1207, 35.1962), (33.295, 33.428)),
        ("Limassol", "limassol", (34.6222, 34.7402), (32.9678, 33.0708)),
        ("Larnaca", "larnaca", (34.8455, 35.0109), (33.5835, 33.6781)),
        ("Paphos", "paphos", (34.7432, 34.8018), (32.3998, 32.4659)))],
    # Spain's cadastre (owner's decision, 2026-09-25): tiles hold derived footprints and heights, never
    # Catastro's GML, which its licence forbids spreading untransformed. A cell Catastro fails gets no tile
    # (the next run retries), never an OSM tile.
    # 2026-12-08, whole-city batch 6: Madrid's, Valencia's, Las Palmas's and Vigo's rows widened from their old going-out
    # boxes to the whole municipality's (cities.json), held to it (boundary(slug)): Catastro's download is the whole
    # municipality, so the Monte de El Pardo, Valencia's pedanías, Las Palmas's western barrios and Vigo's outer parishes
    # leave OSM (6,903 cells). Neighbours' parts in the box are still loaded, for shade; no neighbour's cell takes the row.
    building_row("Madrid", (40.3119, 40.6438), (-3.889, -3.5183), boundary=boundary("madrid"), fetch=catastro),
    # 2026-12-09 (owner): the municipalities beside Madrid and Barcelona tiled whole, each its own row held to its outline
    # (Comunidad de Madrid's and ICGC's limits) and named for its own credit. L'Hospitalet's and Badalona's come before
    # Barcelona's, whose box holds all of the one and part of the other. Overlapping boxes share one Catastro load box
    # (catastro_focus).
    building_row("Getafe", (40.2663, 40.335), (-3.7618, -3.57), boundary=boundary("getafe"), fetch=catastro),
    building_row("Alcobendas", (40.5011, 40.5889), (-3.7016, -3.5502), boundary=boundary("alcobendas"), fetch=catastro),
    building_row("Seville", (37.32, 37.45), (-6.03, -5.87), catastro),
    building_row("L'Hospitalet de Llobregat", (41.336, 41.3806), (2.0867, 2.1375), boundary=boundary("lhospitalet-de-llobregat"), fetch=catastro),
    building_row("Badalona", (41.4261, 41.493), (2.2109, 2.27), boundary=boundary("badalona"), fetch=catastro),
    # 2026-12-10 (owner): four more beside Barcelona, the same way (ICGC's limits), before Barcelona's row, whose box holds
    # parts of each; their boxes join Barcelona's Catastro load box (catastro_focus).
    building_row("Santa Coloma de Gramenet", (41.4334, 41.4735), (2.187, 2.2228), boundary=boundary("santa-coloma-de-gramenet"), fetch=catastro),
    building_row("Cornellà de Llobregat", (41.3413, 41.3699), (2.0501, 2.0999), boundary=boundary("cornella-de-llobregat"), fetch=catastro),
    building_row("Esplugues de Llobregat", (41.3659, 41.3944), (2.0752, 2.1034), boundary=boundary("esplugues-de-llobregat"), fetch=catastro),
    building_row("Sant Adrià de Besòs", (41.4088, 41.435), (2.2061, 2.2375), boundary=boundary("sant-adria-de-besos"), fetch=catastro),
    # 2026-12-13 (owner): thirteen more of Barcelona's ring, the same way (ICGC's limits, each named for its own credit),
    # before Barcelona's row, whose box holds parts of ten of them; their boxes join Barcelona's Catastro load box.
    building_row("Sant Boi de Llobregat", (41.2874, 41.3623), (1.9984, 2.0785), boundary=boundary("sant-boi-de-llobregat"), fetch=catastro),
    building_row("El Prat de Llobregat", (41.2765, 41.3478), (2.0573, 2.1676), boundary=boundary("el-prat-de-llobregat"), fetch=catastro),
    building_row("Viladecans", (41.2703, 41.3378), (1.9882, 2.0748), boundary=boundary("viladecans"), fetch=catastro),
    building_row("Castelldefels", (41.2634, 41.2965), (1.9373, 2.0032), boundary=boundary("castelldefels"), fetch=catastro),
    building_row("Gavà", (41.2644, 41.3233), (1.9148, 2.0459), boundary=boundary("gava"), fetch=catastro),
    building_row("Sant Feliu de Llobregat", (41.3701, 41.4189), (2.0218, 2.0786), boundary=boundary("sant-feliu-de-llobregat"), fetch=catastro),
    building_row("Sant Joan Despí", (41.3475, 41.3796), (2.0356, 2.0791), boundary=boundary("sant-joan-despi"), fetch=catastro),
    building_row("Sant Just Desvern", (41.3734, 41.4098), (2.0525, 2.1039), boundary=boundary("sant-just-desvern"), fetch=catastro),
    building_row("Molins de Rei", (41.3897, 41.4456), (2.0056, 2.0642), boundary=boundary("molins-de-rei"), fetch=catastro),
    building_row("Sant Cugat del Vallès", (41.415, 41.5197), (1.9997, 2.1299), boundary=boundary("sant-cugat-del-valles"), fetch=catastro),
    building_row("Cerdanyola del Vallès", (41.4431, 41.5117), (2.0742, 2.1599), boundary=boundary("cerdanyola-del-valles"), fetch=catastro),
    building_row("Ripollet", (41.4885, 41.5114), (2.1349, 2.1733), boundary=boundary("ripollet"), fetch=catastro),
    building_row("Montcada i Reixac", (41.4499, 41.575), (2.1523, 2.2247), boundary=boundary("montcada-i-reixac"), fetch=catastro),
    building_row("Barcelona", (41.32, 41.47), (2.05, 2.23), catastro),
    # 2026-12-13 (owner): Sabadell, Terrassa and Mataró, each tiled whole, the same way; no earlier row's box reaches them.
    # Sabadell's and Terrassa's boxes join Barcelona's load box through Sant Cugat's (catastro_focus), Mataró's loads alone.
    building_row("Sabadell", (41.5067, 41.5907), (2.0464, 2.15), boundary=boundary("sabadell"), fetch=catastro),
    building_row("Terrassa", (41.517, 41.6489), (1.9436, 2.0689), boundary=boundary("terrassa"), fetch=catastro),
    building_row("Mataró", (41.5191, 41.5806), (2.4152, 2.4872), boundary=boundary("mataro"), fetch=catastro),
    building_row("Valencia", (39.2784, 39.5666), (-0.4326, -0.2725), boundary=boundary("valencia"), fetch=catastro),
    # 2026-12-13 (owner): ten municipalities around Zaragoza, each tiled whole, the same way (IGEAR's limits, each named
    # for its own credit), smallest box first, before Zaragoza's row, whose box holds all or part of each; their boxes
    # join Zaragoza's Catastro load box (catastro_focus), Tauste's and Zuera's widening it north, La Muela's and Tauste's west.
    building_row("Cuarte de Huerva", (41.5687, 41.608), (-0.9565, -0.9062), boundary=boundary("cuarte-de-huerva"), fetch=catastro),
    building_row("Cadrete", (41.5174, 41.5782), (-0.9825, -0.9336), boundary=boundary("cadrete"), fetch=catastro),
    building_row("Alagón", (41.7408, 41.8019), (-1.1533, -1.0902), boundary=boundary("alagon"), fetch=catastro),
    building_row("Utebo", (41.6913, 41.7447), (-1.041, -0.966), boundary=boundary("utebo"), fetch=catastro),
    building_row("La Puebla de Alfindén", (41.6074, 41.6664), (-0.7806, -0.7125), boundary=boundary("la-puebla-de-alfinden"), fetch=catastro),
    building_row("Villanueva de Gállego", (41.727, 41.8452), (-0.9367, -0.7965), boundary=boundary("villanueva-de-gallego"), fetch=catastro),
    building_row("La Muela", (41.4804, 41.6472), (-1.2095, -1.0324), boundary=boundary("la-muela"), fetch=catastro),
    building_row("María de Huerva", (41.4261, 41.5894), (-1.1043, -0.9145), boundary=boundary("maria-de-huerva"), fetch=catastro),
    building_row("Zuera", (41.7932, 42.0151), (-0.9554, -0.6241), boundary=boundary("zuera"), fetch=catastro),
    building_row("Tauste", (41.8216, 42.043), (-1.3863, -0.979), boundary=boundary("tauste"), fetch=catastro),
    building_row("Zaragoza", (41.4516, 41.9315), (-1.1738, -0.6803), catastro),
    building_row("Málaga", (36.6356, 36.8941), (-4.5879, -4.2605), catastro),   # the whole municipality's box (2026-10-11)
    building_row("Palma", (39.5038, 39.6583), (2.5638, 2.847), catastro),   # the whole municipality's box (2026-10-11)
    building_row("Las Palmas", (28.0244, 28.1815), (-15.5273, -15.3949), boundary=boundary("las-palmas"), fetch=catastro),
    building_row("Murcia", (37.7159, 38.1179), (-1.3855, -0.8509), catastro),   # the whole municipality's box (2026-10-25)
    # 2026-12-18 (owner): Elche, tiled whole on Catastro, held to its municipality (IGN, Unidades administrativas, CC BY 4.0);
    # before Alicante's row, whose box reaches into it (their boxes share one Catastro load box, catastro_focus).
    building_row("Elche", (38.1274, 38.3448), (-0.782, -0.5103), boundary=boundary("elche"), fetch=catastro),
    building_row("Alicante", (38.2742, 38.5371), (-0.6567, -0.375), catastro),   # the whole municipality's box (2026-10-11)
    building_row("Córdoba", (37.6658, 38.0315), (-4.9986, -4.3514), catastro),   # the whole municipality's box (2026-10-25)
    building_row("Granada", (37.1367, 37.2251), (-3.7004, -3.4963), boundary=boundary("granada"), fetch=catastro),   # whole (2026-12-16)
    # 2026-12-18 (owner): each tiled whole on Catastro, held to its municipality (Instituto Geográfico Nacional, Unidades
    # administrativas, INSPIRE, CC BY 4.0; offshore islets left out).
    building_row("A Coruña", (43.3012, 43.39), (-8.4691, -8.3743), boundary=boundary("a-coruna"), fetch=catastro),
    building_row("Santiago de Compostela", (42.8241, 42.9897), (-8.6321, -8.3896), boundary=boundary("santiago-de-compostela"), fetch=catastro),
    building_row("Santander", (43.4341, 43.495), (-3.8889, -3.7546), boundary=boundary("santander"), fetch=catastro),
    building_row("Oviedo", (43.2791, 43.4275), (-6.0179, -5.7422), boundary=boundary("oviedo"), fetch=catastro),
    building_row("Salamanca", (40.9145, 40.9942), (-5.7359, -5.6226), boundary=boundary("salamanca"), fetch=catastro),
    building_row("Burgos", (42.2852, 42.4043), (-3.7944, -3.5853), boundary=boundary("burgos"), fetch=catastro),
    building_row("Cádiz", (36.4359, 36.5488), (-6.3222, -6.224), boundary=boundary("cadiz"), fetch=catastro),
    building_row("Tarragona", (41.0786, 41.1669), (1.1868, 1.3753), boundary=boundary("tarragona"), fetch=catastro),
    building_row("Santa Cruz de Tenerife", (28.4097, 28.6053), (-16.3454, -16.1194), boundary=boundary("santa-cruz-de-tenerife"), fetch=catastro),
    # 2026-12-18 (owner): more, the same way (Catastro, held to its municipality: IGN, Unidades administrativas, CC BY 4.0).
    building_row("León", (42.5469, 42.6404), (-5.6313, -5.5336), boundary=boundary("leon"), fetch=catastro),
    building_row("Almería", (36.7364, 37.0001), (-2.5445, -2.2022), boundary=boundary("almeria"), fetch=catastro),
    building_row("Jerez de la Frontera", (36.5157, 36.8638), (-6.3062, -5.4555), boundary=boundary("jerez-de-la-frontera"), fetch=catastro),
    building_row("Girona", (41.9382, 42.0298), (2.7827, 2.8979), boundary=boundary("girona"), fetch=catastro),
    building_row("Castellón de la Plana", (39.9425, 40.0645), (-0.1642, 0.0393), boundary=boundary("castellon-de-la-plana"), fetch=catastro),
    building_row("Cartagena", (37.5339, 37.7306), (-1.2257, -0.6881), boundary=boundary("cartagena"), fetch=catastro),
    # 2026-12-18 (owner, europe-7w): each tiled whole on Catastro, held to its municipality (Instituto Geográfico Nacional,
    # Unidades administrativas, INSPIRE, CC BY 4.0; offshore islets left out).
    building_row("Albacete", (38.6723, 39.1866), (-2.1804, -1.6228), boundary=boundary("albacete"), fetch=catastro),
    building_row("Lleida", (41.5101, 41.7404), (0.3635, 0.7426), boundary=boundary("lleida"), fetch=catastro),
    building_row("Alcalá de Henares", (40.4458, 40.5455), (-3.4472, -3.2838), boundary=boundary("alcala-de-henares"), fetch=catastro),
    building_row("Lugo", (42.8833, 43.0988), (-7.7353, -7.4059), boundary=boundary("lugo"), fetch=catastro),
    building_row("Torrevieja", (37.941, 38.0481), (-0.7619, -0.6473), boundary=boundary("torrevieja"), fetch=catastro),
    building_row("Marbella", (36.4595, 36.555), (-5.0147, -4.7307), boundary=boundary("marbella"), fetch=catastro),
    building_row("Jaén", (37.6281, 37.9343), (-3.8732, -3.6117), boundary=boundary("jaen"), fetch=catastro),
    building_row("Logroño", (42.4289, 42.52), (-2.5422, -2.3419), boundary=boundary("logrono"), fetch=catastro),
    building_row("Valladolid", (41.5231, 41.8156), (-4.9282, -4.6308), catastro),
    building_row("Vigo", (42.1324, 42.2647), (-8.9183, -8.627), boundary=boundary("vigo"), fetch=catastro),
    building_row("Gijón", (43.4415, 43.5868), (-5.8214, -5.5628), catastro),
    # Not Catastro: the Basque cadastres are their own. Gipuzkoa's covers the whole province, so the
    # box is the municipality's (cities.json) and needs no boundary.
    building_row("San Sebastián", (43.2178, 43.3382), (-2.0868, -1.8879), gipuzkoa),
    # Bilbao (2026-12-06): Bizkaia's own cadastre (Spain's Catastro leaves the Basque Country out; Gipuzkoa's row is its
    # province's), INSPIRE Buildings on the Diputación Foral's ArcGIS (CC BY 4.0, the datos.gob.es record):
    # numberOfFloorsAboveGround × 3 m (864 of 868 central buildings; hag_value1 is empty). Held to the municipality.
    building_row("Bilbao", (43.2137, 43.2901), (-2.986, -2.8803), boundary=boundary("bilbao"), fetch=lambda r: footprints(arcgis(
        "https://geo.bizkaia.eus/arcgisserverinspire/rest/services/Catastro/Buildings/MapServer/2", r,
        ["numberOfFloorsAboveGround"]), lambda p: from_floors(number(p.get("numberOfFloorsAboveGround"))))),
    # CoJ Building Footprints (no licence stated): ELEVATION is metres above ground (Carlton Centre
    # 204.1, Michelangelo Towers 145.7; the city sits at ~1,750 m). Captured for the CBDs, business
    # zones and station areas only; the box is the layer's extent.
    building_row("Johannesburg", (-26.5696, -25.9075), (27.7418, 28.2540), lambda r: footprints(arcgis(
        "https://ags.joburg.org.za/server/rest/services/Property/MapServer/1", r, ["ELEVATION"]),
        lambda p: p.get("ELEVATION"))),
    building_row("Bologna", (44.42, 44.56), (11.23, 11.44), lambda r: footprints(opendatasoft(
        "opendata.comune.bologna.it", "c_a944ctc_edifici_pl", in_bbox("geo_point_2d", r), "altezza_gr"),
        lambda p: p.get("altezza_gr"))),
    building_row("Turin", (45.00, 45.14), (7.57, 7.78), turin),
    # height_roof is feet; one row carries its own BIN as its height, hence the cap.
    building_row("New York", (40.49, 40.92), (-74.26, -73.68), socrata_buildings(
        "data.cityofnewyork.us", "5zhs-2jue", "the_geom", "height_roof", lambda h: h * 0.3048 if h and h < 2000 else None)),
    # No height at all: floors × 3 m; 0 floors (a third of the Loop) falls to 15 m.
    building_row("Chicago", (41.64, 42.02), (-87.94, -87.52), socrata_buildings(
        "data.cityofchicago.org", "syp8-uezg", "the_geom", "stories", from_floors)),
    building_row("San Francisco", (37.70, 37.83), (-122.52, -122.35), socrata_buildings(
        "data.sf.gov", "ynuv-fyni", "shape", "hgt_median_m", lambda h: h)),
    # Roof elevation minus the lowest ground point, metres (Open Government Licence – City of Calgary).
    building_row("Calgary", (50.84, 51.22), (-114.32, -113.86), calgary),
    # 2026-12-10 (owner): Burnaby, tiled whole, on NRCan's Automatically Extracted Buildings, Burnaby's own file (Open
    # Government Licence – Canada; 26 of 30 sampled cells built, all with heights, Metrotown's towers to 150 m), held to
    # its census subdivision; before Vancouver's row, whose box reaches Burnaby's western edge.
    building_row("Burnaby", (49.1809, 49.2953), (-123.0236, -122.8924), boundary=boundary("burnaby"),
                 fetch=geopackage(NRCAN_BURNABY, "heightmax")),
    # 2026-12-16 (owner): Victoria and Kitchener, each tiled whole on NRCan's Automatically Extracted Buildings (Open
    # Government Licence – Canada), held to the census subdivision. Victoria: the Vancouver Island 2018 file (every 0.01°
    # square of the city holds footprints, all with heights; downtown's to 60 m). Kitchener: two files that meet near
    # 43.40° N without overlapping (24 of 32,886 footprints in both), Lake Erie 2018 north of it, Lake Erie Fall 2017
    # south; read together.
    building_row("Victoria", (48.4029, 48.4505), (-123.3944, -123.3223), boundary=boundary("victoria-bc"),
                 fetch=geopackage(NRCAN_VANCOUVER_ISLAND, "heightmax")),
    building_row("Kitchener", (43.3538, 43.5068), (-80.5741, -80.3787), boundary=boundary("kitchener"),
                 fetch=lambda r: geopackage(NRCAN_LAKE_ERIE_2018, "heightmax")(r) + geopackage(NRCAN_LAKE_ERIE_FALL_2017, "heightmax")(r)),
    # 2026-12-18 (owner): four more Canadian cities, each tiled whole on NRCan's Automatically Extracted Buildings (Open
    # Government Licence – Canada), held to the census subdivision; every footprint inside each outline has a height.
    # Saskatoon: the South Saskatchewan River Valley 2021 file covers the city but reads no roof above 46 m, so the
    # Saskatchewan River 2021 file (downtown and the riverbanks, towers to 91 m) comes first and the valley file adds
    # only the footprints it does not overlap (with_added; its "added" flag is read by combine rows only).
    building_row("Regina", (50.3963, 50.5217), (-104.7784, -104.4923), boundary=boundary("regina"),
                 fetch=geopackage(NRCAN_REGINA, "heightmax")),
    building_row("Saskatoon", (52.0695, 52.2313), (-106.8244, -106.5037), boundary=boundary("saskatoon"),
                 fetch=lambda r: with_added(geopackage(NRCAN_SASKATCHEWAN_RIVER, "heightmax")(r), geopackage(NRCAN_SASKATOON, "heightmax")(r))),
    building_row("Surrey", (49.0021, 49.2212), (-122.9234, -122.678), boundary=boundary("surrey-bc"),
                 fetch=geopackage(NRCAN_SURREY, "heightmax")),
    building_row("Kelowna", (49.7734, 50.026), (-119.5898, -119.3199), boundary=boundary("kelowna"),
                 fetch=geopackage(NRCAN_OKANAGAN, "heightmax")),
    # The 2009 capture, height above ground in metres.
    building_row("Vancouver", (49.19, 49.32), (-123.23, -123.02), lambda r: footprints(opendatasoft(
        "opendata.vancouver.ca", "building-footprints-2009", in_bbox("geo_point_2d", r), "hgt_agl"),
        lambda p: p.get("hgt_agl"))),
    # Mean roof height above ground; the QGIS server answers WFS 1.1.0 only (2.0.0 returns an HTML error page).
    building_row("Zurich", (47.32, 47.44), (8.44, 8.63), lambda r: footprints(wfs(
        "https://www.ogd.stadt-zuerich.ch/wfs/geoportal/Bauten___Blockmodell", {"VERSION": "1.1.0",
        "TYPENAME": "bauten_blockmodell_2d", "MAXFEATURES": "5000", "OUTPUTFORMAT": "application/vnd.geo+json",
        "SRSNAME": "EPSG:4326", "PROPERTYNAME": "geometry,h_rel_mean_boden"}, r), lambda p: p.get("h_rel_mean_boden"))),
    # Basel (2026-12-14): swisstopo's swissBUILDINGS3D 3.0 Beta (swissbuildings3d), the six sheet quarters over the city,
    # each the newest year with a CityGML file (2024, else 2021). The STAC collection's licence field reads "proprietary";
    # swisstopo's terms are open use with the source named: credited under that stricter reading. Held to the
    # municipality (basel.geojson): Riehen, Bettingen and the French and German sides stay OSM.
    building_row("Basel", (47.5193, 47.5899), (7.5547, 7.6341), boundary=boundary("basel"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format(year, sheet) for year, sheet in (
            ("2024", "1047-34"), ("2024", "1047-43"), ("2024", "1067-12"), ("2024", "1067-21"),
            ("2021", "1047-32"), ("2021", "1047-41"))])),
    # Bern, Lucerne, Lugano, Winterthur and St. Gallen (2026-12-16) as Basel: the sheet quarters meeting each outline, each
    # the newest year with a CityGML file. Each held to its municipality (swissBOUNDARIES3D).
    building_row("Bern", (46.919, 46.9902), (7.2943, 7.4956), boundary=boundary("bern"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format(year, sheet) for year, sheet in (
            ("2021", "1166-14"), ("2021", "1166-22"), ("2021", "1166-23"), ("2021", "1166-24"), ("2021", "1166-31"),
            ("2021", "1166-32"), ("2023", "1166-33"), ("2021", "1166-34"), ("2021", "1166-41"), ("2021", "1166-42"),
            ("2021", "1166-43"), ("2021", "1167-13"), ("2021", "1167-31"))])),
    building_row("Lucerne", (46.998, 47.0836), (8.2065, 8.428), boundary=boundary("lucerne"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format("2024", sheet) for sheet in (
            "1150-12", "1150-13", "1150-14", "1150-23", "1150-24", "1150-32", "1150-41", "1150-42", "1150-43", "1150-44",
            "1151-33", "1170-22", "1171-11")])),
    building_row("Lugano", (45.9396, 46.1192), (8.8936, 9.0897), boundary=boundary("lugano"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format("2024", sheet) for sheet in (
            "1333-22", "1333-24", "1333-41", "1333-42", "1333-43", "1333-44", "1334-11", "1334-13", "1334-31", "1353-12",
            "1353-14", "1353-21", "1353-22", "1353-23", "1353-24", "1353-32", "1353-34", "1353-41")])),
    building_row("Winterthur", (47.4497, 47.548), (8.6566, 8.81), boundary=boundary("winterthur"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format("2025", sheet) for sheet in (
            "1052-34", "1052-43", "1072-11", "1072-12", "1072-13", "1072-14", "1072-21", "1072-23", "1072-24", "1072-31",
            "1072-32", "1072-34", "1072-41", "1072-42")])),
    building_row("St. Gallen", (47.3951, 47.4531), (9.2915, 9.4353), boundary=boundary("st-gallen"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format("2022", sheet) for sheet in (
            "1074-44", "1075-31", "1075-32", "1075-33", "1075-34", "1094-22", "1095-11", "1095-12")])),
    # Lausanne (2026-12-16): swissBUILDINGS3D 3.0 has no CityGML there (its quarters are DWG and FileGDB only), and the
    # city publishes footprints without heights: the federal buildings register's floors (buildings_measured.gwr, Vaud's
    # file, commune 5586) on OSM's footprints, held to the municipality.
    building_row("Lausanne", (46.4548, 46.6026), (6.5838, 6.7209), boundary=boundary("lausanne"), combine="floors",
                 fetch=gwr("vd", "5586")),
    # Zug, Biel/Bienne, Fribourg and Neuchâtel (2026-12-18) as Bern: the sheet quarters meeting each outline, each the newest
    # year with a CityGML file, held to its municipality (swissBOUNDARIES3D).
    building_row("Zug", (47.081, 47.1899), (8.4738, 8.5776), boundary=boundary("zug"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format("2025", sheet) for sheet in (
            "1131-12", "1131-14", "1131-23", "1131-32", "1131-34", "1131-41", "1131-43", "1151-21", "1151-22")])),
    building_row("Biel/Bienne", (47.1221, 47.1771), (7.2011, 7.3128), boundary=boundary("biel"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format("2021", sheet) for sheet in ("1125-42", "1125-44", "1126-13", "1126-31", "1126-32", "1126-33")])),
    building_row("Fribourg", (46.7848, 46.8216), (7.1356, 7.184), boundary=boundary("fribourg"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format("2023", sheet) for sheet in ("1185-41", "1185-43", "1205-21")])),
    building_row("Neuchâtel", (46.9778, 47.0639), (6.8451, 6.9918), boundary=boundary("neuchatel"), fetch=swissbuildings3d([
        SWISSBUILDINGS3D.format("2023", sheet) for sheet in (
            "1144-24", "1144-34", "1144-41", "1144-42", "1144-43", "1144-44", "1164-12", "1164-21", "1164-22")])),
    # max_height is feet (2013 capture).
    building_row("Austin", (30.10, 30.52), (-97.94, -97.56), socrata_buildings(
        "data.austintexas.gov", "3qcc-8uhz", "the_geom", "max_height", lambda h: h * 0.3048 if h else None)),
    # LARIAC4, City of Los Angeles only (neighbouring cities answer nothing and fall to OSM); HEIGHT is feet.
    building_row("Los Angeles", (33.70, 34.34), (-118.67, -118.15), lambda r: footprints(arcgis(
        "https://services5.arcgis.com/7nsPwEMP38bSkCjy/arcgis/rest/services/Building_Footprints/FeatureServer/0",
        r, ["HEIGHT"]), lambda p: p["HEIGHT"] * 0.3048 if p.get("HEIGHT") else None)),
    # LoD2 measuredHeight, metres (Datenlizenz Deutschland – Namensnennung – 2.0); box: the model's extent.
    building_row("Hamburg", (53.39, 53.94), (8.48, 10.34), hamburg),
    # max_hgt is feet, else approx_hgt.
    building_row("Philadelphia", (39.86, 40.14), (-75.29, -74.95), lambda r: footprints(arcgis(
        "https://services.arcgis.com/fLeGjb7u4uXqeF9q/arcgis/rest/services/LI_BUILDING_FOOTPRINTS/FeatureServer/0",
        r, ["max_hgt", "approx_hgt"], oid="objectid"),
        lambda p: (p.get("max_hgt") or p.get("approx_hgt") or 0) * 0.3048 or None)),
    # Wired 2026-10-02. Statewide LoD2 models (Düsseldorf: Dreischeibenhaus 93.6 m; Nuremberg: Business
    # Tower 131.6 m), so the box is the city's cities.json area.
    building_row("Düsseldorf", (51.1243, 51.3525), (6.6888, 6.94), citygml_tiles(
        "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml", 1)),
    building_row("Nuremberg", (49.3314, 49.5408), (10.9887, 11.2826), citygml_tiles(
        BAVARIA_LOD2, 2)),
    # Saxony's LoD2 (GeoSN; no licence on the download, credited Datenlizenz Deutschland – Namensnennung – 2.0, the
    # stricter reading): 2 km zipped tiles in UTM 33N, through the download app's public share. Baden-Württemberg's
    # (LGL, Datenlizenz Deutschland in each zip, read the same way): 2 km zips at odd eastings of 1 km GMLs.
    # Bremen: Landesamt GeoInformation Bremen's LoD2 (CC BY 4.0), one 403 MB zip of the city's 2 km tiles, read whole.
    # The overnight run's US rows (2026-10-21), each the whole city held to its OSM boundary (Honolulu: the urban core's
    # box); feet × 0.3048 unless said. Licences: none stated (a disclaimer at most), credited to the publisher, the
    # stricter reading; Anaheim's item quotes the CC BY deed, read as CC BY 4.0; Detroit's is SEMCOG's Copyright
    # License Agreement, its notice shown in the credit.
    building_row("Detroit", (42.2551, 42.4504), (-83.288, -82.9104), boundary=boundary("detroit"), fetch=lambda r: footprints(arcgis(
        "https://gis.semcog.org/server/rest/services/Hosted/Buildings_2024/FeatureServer/2", r,
        ["median_hgt"], oid="objectid"), lambda p: number(p.get("median_hgt")) * 0.3048 if number(p.get("median_hgt")) else None)),
    # Columbus: FLOORS × 3 m, empty downtown, so combined with OSM's footprints.
    building_row("Columbus", (39.8086, 40.1573), (-83.2102, -82.7713), boundary=boundary("columbus-oh"), combine="floors", fetch=lambda r: footprints(arcgis(
        "https://maps2.columbus.gov/arcgis/rest/services/Schemas/RegionalLayers/MapServer/4", r,
        ["FLOORS"], oid="OBJECTID"), lambda p: from_floors(number(p.get("FLOORS"))), guess=False)),
    building_row("Anaheim", (33.7889, 33.8791), (-118.0174, -117.6739), boundary=boundary("anaheim"), fetch=lambda r: footprints(arcgis(
        "https://gis.anaheim.net/map/rest/services/OpenData2/FeatureServer/47", r,
        ["BUILDINGHEIGHT"], oid="OBJECTID"), lambda p: number(p.get("BUILDINGHEIGHT")) * 0.3048 if number(p.get("BUILDINGHEIGHT")) else None)),
    # Las Vegas and Honolulu (2026-12-14, coverage audit): USGS 3DEP lidar on OSM's footprints, in place of the city
    # layers (downtown Las Vegas only, 35 % of venue cells; HoLIS gis_height blank on much of the core, 46 %).
    building_row("Las Vegas", (36.1295, 36.4015), (-115.4066, -115.062), boundary=boundary("las-vegas"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "NV_ClarkCo_2_B22", 36.2)),
    building_row("Honolulu", (21.26, 21.35), (-157.89, -157.76), combine="metres",
                 fetch=point_cloud("usgs_3dep", "HI_NOAAMauiOahu_2_B20", 21.3)),
    building_row("Cincinnati", (39.052, 39.2211), (-84.7124, -84.3695), boundary=boundary("cincinnati"), fetch=lambda r: footprints(arcgis(
        "https://services.arcgis.com/JyZag7oO4NteHGiq/arcgis/rest/services/Open_Data_Feature_Collection/FeatureServer/58", r,
        ["HEIGHT_IN_FEET"], oid="OBJECTID"), lambda p: number(p.get("HEIGHT_IN_FEET")) * 0.3048 if number(p.get("HEIGHT_IN_FEET")) else None)),
    building_row("Nashville", (35.9677, 36.4056), (-87.0548, -86.5155), boundary=boundary("nashville"), fetch=lambda r: footprints(arcgis(
        "https://services2.arcgis.com/HdTo6HJqh92wn4D8/arcgis/rest/services/Building_Footprints_view/FeatureServer/0", r,
        ["Height"], oid="OBJECTID"), lambda p: number(p.get("Height")) * 0.3048 if number(p.get("Height")) else None)),
    # Louisville: LOJIC's roofline heights (metres, the whole consolidated metro). Phoenix: the 2014 LiDAR footprints
    # (NGA/USGS, metres above ground) cover the metro's core only; a cell they leave empty asks OSM next. Omaha (DCGIS
    # 2022 LiDAR) and Memphis (LiDAR, MAXHT_F) in feet; Memphis's few readings over 600 ft (its tallest tower is
    # ~430 ft) are noise, left to the guess.
    building_row("Louisville", (37.9971, 38.3802), (-85.9471, -85.4051), boundary=boundary("louisville"), fetch=lambda r: footprints(arcgis(
        "https://gis.lojic.org/maps/rest/services/LojicSolutions/OpenDataBase/MapServer/8", r,
        ["PTD.building_heights.MAX_HEIGHT_METERS"], oid="PTD.bg.OBJECTID"), lambda p: number(p.get("PTD.building_heights.MAX_HEIGHT_METERS")))),
    building_row("Phoenix", (33.2904, 33.9184), (-112.3241, -111.9255), boundary=boundary("phoenix"), fetch=lambda r: footprints(arcgis(
        "https://services3.arcgis.com/0OPQIK59PJJqLK0A/arcgis/rest/services/Phoenix_AZ_3D_Building/FeatureServer/0", r,
        ["HGT_AGL"], oid="FID"), lambda p: number(p.get("HGT_AGL")))),
    building_row("Omaha", (41.1905, 41.3931), (-96.2682, -95.8711), boundary=boundary("omaha"), fetch=lambda r: footprints(arcgis(
        "https://dcgis.org/server/rest/services/Hosted/2022_Building_Footprints/FeatureServer/0", r,
        ["buildingheight"], oid="objectid"), lambda p: number(p.get("buildingheight")) * 0.3048 if number(p.get("buildingheight")) else None)),
    building_row("Memphis", (34.9941, 35.2639), (-90.3084, -89.637), boundary=boundary("memphis"), fetch=lambda r: footprints(arcgis(
        "https://maps.memphistn.gov/mapping/rest/services/Basemaps/Common_Services_PROD/MapServer/28", r,
        ["MAXHT_F"], oid="OBJECTID"), lambda p: number(p.get("MAXHT_F")) * 0.3048 if 0 < (number(p.get("MAXHT_F")) or 0) < 600 else None)),
    # Riverside: the City's downtown buildings (HeightFt, 2019); a cell it leaves empty asks OSM next.
    # Step 4 (2026-11-04). Houston and Orlando: FEMA/ORNL's USA Structures (CC BY 4.0), HEIGHT in metres, combined with
    # OSM's footprints: its heights of the tallest towers run low (Orlando's 134 m SunTrust Center reads 56 m), so a
    # mapper's height tag stays. San Salvador: MITUR's Altura de las edificaciones, the historic centre only (the box is
    # the layer's extent; a cell it leaves empty asks OSM next), Altura_metros.
    building_row("Houston", (29.547, 30.1104), (-95.9098, -95.012), boundary=boundary("houston"), combine="metres", fetch=lambda r: footprints(arcgis(
        USA_STRUCTURES, r, ["HEIGHT"]), lambda p: number(p.get("HEIGHT")), guess=False)),
    building_row("Orlando", (28.348, 28.6143), (-81.5076, -81.1241), boundary=boundary("orlando"), combine="metres", fetch=lambda r: footprints(arcgis(
        USA_STRUCTURES, r, ["HEIGHT"]), lambda p: number(p.get("HEIGHT")), guess=False)),
    # The heights survey of 2026-12-06: Houston's rule for 17 more US cities graded C, where USA Structures gave a HEIGHT
    # to 74–96 % of a downtown box's footprints (Aurora 990 of 1,062, Cleveland 87 of 118). Its towers read low (Charlotte's
    # tallest 109 m for ~265 m), so a mapper's height tag stays first. Atlanta and Miami are tiled whole and held to their
    # boundaries; the others' boxes are the union of their tiled districts' (cities.json), none near another tiled city
    # but Aurora, whose row stands before Denver's (Denver's box, held to no boundary, reaches Aurora's district).
    building_row("San Antonio", (29.1838, 29.7311), (-98.8135, -98.2227), boundary=boundary("san-antonio"), combine="metres", fetch=usa_structures),
    building_row("Dallas", (32.6185, 33.0238), (-96.995, -96.4637), boundary=boundary("dallas"), combine="metres", fetch=usa_structures),
    building_row("Jacksonville", (30.1037, 30.5863), (-82.0495, -81.3926), boundary=boundary("jacksonville"), combine="metres", fetch=usa_structures),
    building_row("Fort Worth", (32.5506, 33.0492), (-97.6002, -97.0338), boundary=boundary("fort-worth"), combine="metres", fetch=usa_structures),
    building_row("Charlotte", (35.0104, 35.4002), (-81.0117, -80.6347), boundary=boundary("charlotte"), combine="metres", fetch=usa_structures),
    building_row("Indianapolis", (39.6321, 39.9274), (-86.3282, -85.9373), boundary=boundary("indianapolis"), combine="metres", fetch=usa_structures),
    building_row("Oklahoma City", (35.2907, 35.6749), (-97.8399, -97.1247), boundary=boundary("oklahoma-city"), combine="metres", fetch=usa_structures),
    # 2026-12-10 (owner): Decatur, Miami Beach and Coral Gables, each tiled whole and held to its outline, on USA Structures
    # too (HEIGHT on 90, 92 and 94 % of the footprints in their boxes), each named for its own credit and before its
    # parent's row, whose box overlaps it.
    building_row("Decatur", (33.7509, 33.7937), (-84.3158, -84.2751), boundary=boundary("decatur-ga"), combine="metres", fetch=usa_structures),
    building_row("Atlanta", (33.6479, 33.8869), (-84.5509, -84.2895), boundary=boundary("atlanta"), combine="metres", fetch=usa_structures),
    building_row("Raleigh", (35.7066, 35.9709), (-78.819, -78.4707), boundary=boundary("raleigh"), combine="metres", fetch=usa_structures),
    building_row("Kansas City", (38.8242, 39.3563), (-94.7656, -94.3854), boundary=boundary("kansas-city"), combine="metres", fetch=usa_structures),
    building_row("Miami Beach", (25.7591, 25.8727), (-80.169, -80.1187), boundary=boundary("miami-beach"), combine="metres", fetch=usa_structures),
    building_row("Coral Gables", (25.6272, 25.7718), (-80.3013, -80.245), boundary=boundary("coral-gables"), combine="metres", fetch=usa_structures),
    building_row("Miami", (25.709, 25.8558), (-80.3198, -80.1391), boundary=boundary("miami"), combine="metres", fetch=usa_structures),
    building_row("Tampa", (27.8208, 28.1715), (-82.648, -82.2538), boundary=boundary("tampa"), combine="metres", fetch=usa_structures),
    building_row("Tulsa", (35.9683, 36.3366), (-96.0734, -95.6817), boundary=boundary("tulsa"), combine="metres", fetch=usa_structures),
    building_row("Cleveland", (41.3906, 41.5993), (-81.879, -81.5327), boundary=boundary("cleveland"), combine="metres", fetch=usa_structures),
    building_row("New Orleans", (29.8666, 30.1775), (-90.1401, -89.625), boundary=boundary("new-orleans"), combine="metres", fetch=usa_structures),
    building_row("Colorado Springs", (38.7157, 39.0359), (-104.9232, -104.581), boundary=boundary("colorado-springs"), combine="metres", fetch=usa_structures),
    # Point clouds (2026-12-07): where USA Structures has no height (Albuquerque, 0 of 1,401) or too few (Mesa, the Twin
    # Cities, Lexington, Sacramento, Fresno, Milwaukee, San Juan), USGS 3DEP's lidar on OSM's footprints, each city on
    # the newest project covering its tiled area (buildings_points.usgs_3dep); the box is the city's tiled districts'
    # (cities.json), Minneapolis whole and held to its boundary. Combined, so a mapper's height tag stays first.
    building_row("Albuquerque", (35.0727, 35.1041), (-106.6775, -106.5954), combine="metres", fetch=point_cloud("usgs_3dep", "NM_MRCOG_B1_2018", 35.09)),
    building_row("Mesa", (33.3828, 33.4224), (-111.8694, -111.8235), combine="metres", fetch=point_cloud("usgs_3dep", "AZ_MaricopaPinal_1_2020", 33.4)),
    building_row("Minneapolis", (44.8906, 45.0513), (-93.3292, -93.1938), boundary=boundary("minneapolis"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "MN_CentralMissRiver_4_B22", 44.97)),
    building_row("Saint Paul", (44.9399, 44.9562), (-93.1188, -93.076), combine="metres", fetch=point_cloud("usgs_3dep", "MN_CentralMissRiver_5_B22", 44.95)),
    building_row("Lexington", (38.0225, 38.0559), (-84.5094, -84.4816), combine="metres", fetch=point_cloud("usgs_3dep", "KY_Eastern_B1_2019", 38.04)),
    building_row("Sacramento", (38.5652, 38.588), (-121.5057, -121.461), combine="metres",
                 fetch=point_cloud("usgs_3dep", "USGS_LPC_CA_NoCAL_Wildfires_B5a_2018", 38.58)),
    building_row("Fresno", (36.7251, 36.7642), (-119.8072, -119.7818), combine="metres", fetch=point_cloud("usgs_3dep", "CA_SanJoaquin_3_2021", 36.74)),
    building_row("Milwaukee", (43.0306, 43.0606), (-87.9128, -87.893), combine="metres",
                 fetch=point_cloud("usgs_3dep", "USGS_LPC_WI_SEWRPC_2017_LAS_2019", 43.05)),
    # San Juan: the 2018 survey, after Hurricane María, covers 99.7 % of the two districts (the rest OSM's alone).
    building_row("San Juan", (18.4494, 18.4755), (-66.1285, -66.0637), combine="metres", fetch=point_cloud("usgs_3dep", "USGS_LPC_PR_PRVI_E_2018", 18.46)),
    # New whole cities (2026-12-15, owner): USGS 3DEP lidar on OSM's footprints, each on the newest project covering its
    # municipality (Spokane's 99.5 %, the rest whole), the box the entry's, held to its outline. Combined, as above.
    building_row("Richmond", (37.4475, 37.6029), (-77.6012, -77.3855), boundary=boundary("richmond-va"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "USGS_LPC_VA_Sandy_2014_LAS_2015", 37.54)),
    building_row("Madison", (42.9982, 43.1721), (-89.5717, -89.2318), boundary=boundary("madison-wi"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "WI_DaneCo_2017", 43.07)),
    building_row("Tacoma", (47.1668, 47.319), (-122.5616, -122.3483), boundary=boundary("tacoma"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "WA_PierceCounty_1_2020", 47.25)),
    building_row("Providence", (41.7723, 41.8619), (-71.4725, -71.3696), boundary=boundary("providence"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "RI_Statewide_1_D22", 41.82)),
    building_row("Spokane", (47.5867, 47.7588), (-117.6041, -117.3038), boundary=boundary("spokane"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "WA_NorthEast_2_B22", 47.66)),
    building_row("Boulder", (39.9569, 40.0944), (-105.3015, -105.1783), boundary=boundary("boulder"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "CO_DRCOG_1_2020", 40.01)),
    building_row("Ann Arbor", (42.2226, 42.324), (-83.7996, -83.6758), boundary=boundary("ann-arbor"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "USGS_LPC_MI_31Co_Washtenaw_2016_LAS_2019", 42.28)),
    building_row("Santa Barbara", (34.3952, 34.4639), (-119.8598, -119.6399), boundary=boundary("santa-barbara"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "USGS_LPC_CA_SoCal_Wildfires_B4_2018_LAS_2019", 34.42)),
    # Five more whole cities (2026-12-15, owner), as above. Asheville's project covers 99.6 % of the city, Des Moines's
    # 98.1 % (IA_FullState is sparse), Charleston's 86 % (Daniel Island and Cainhoy on Berkeley County's project, the row
    # before Charleston's). Boise has no 3DEP project (3 %), so USA Structures, which has a HEIGHT for 89 % of downtown's
    # footprints (2026-12-15).
    building_row("Asheville", (35.4164, 35.6562), (-82.6705, -82.4603), boundary=boundary("asheville"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "NC_Phase5_Buncombe_2017", 35.6)),
    building_row("St. Petersburg", (27.6447, 27.9135), (-82.7583, -82.5861), boundary=boundary("st-petersburg-fl"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "FL_Peninsular_Pinellas_2018", 27.77)),
    # Charleston's gap (2026-12-15): Daniel Island and Cainhoy, in Berkeley County, on that county's 2016 project, which
    # covers all of it; the box the gap's, held to the city's outline, before the city's row so its cells ask this one.
    # Credited as the city's row is (the same 3DEP).
    building_row("Charleston (Berkeley County)", (32.8642, 32.9736), (-79.9303, -79.799), boundary=boundary("charleston-sc"),
                 combine="metres", credit="Charleston", fetch=point_cloud("usgs_3dep", "SC_Berkeley_2016", 32.92)),
    building_row("Charleston", (32.6699, 32.9736), (-80.1859, -79.797), boundary=boundary("charleston-sc"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "USGS_LPC_SC_Charleston_2016_LAS_2019", 32.78)),
    building_row("Des Moines", (41.4796, 41.6587), (-93.7096, -93.4937), boundary=boundary("des-moines"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "IA_NorthCentral_2_2020", 41.59)),
    building_row("Boise", (43.5021, 43.6923), (-116.3657, -116.0941), boundary=boundary("boise"), combine="metres",
                 fetch=usa_structures),
    # Two college towns, each whole (2026-12-16, owner), as above: each project covers the whole city.
    building_row("Athens (Georgia)", (33.8479, 34.0403), (-83.5374, -83.2408), boundary=boundary("athens-ga"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "GA_Statewide_B4_2018", 33.96)),
    building_row("Ithaca", (42.4183, 42.4649), (-76.527, -76.4698), boundary=boundary("ithaca"), combine="metres",
                 fetch=point_cloud("usgs_3dep", "NY_FingerLakes_1_2020", 42.44)),
    # 2026-12-18 (owner): seven more US cities, each whole, as above. Each 3DEP project covers 98 % or more of its city
    # (resources.geojson); Santa Fe has none, so USA Structures, which has a HEIGHT for every footprint downtown.
    building_row("Salt Lake City", (40.6998, 40.854), (-112.1014, -111.7405), boundary=boundary("salt-lake-city"),
                 combine="metres", fetch=point_cloud("usgs_3dep", "USGS_LPC_UT_Wasatch_L4_2013_LAS_2016", 40.76)),
    building_row("St. Louis", (38.533, 38.7743), (-90.3205, -90.1753), boundary=boundary("st-louis"),
                 combine="metres", fetch=point_cloud("usgs_3dep", "USGS_LPC_MO_StLouis_2017_LAS_2018", 38.63)),
    building_row("Buffalo", (42.826, 42.9665), (-78.9125, -78.7951), boundary=boundary("buffalo-ny"),
                 combine="metres", fetch=point_cloud("usgs_3dep", "NY_3County_2019", 42.89)),
    building_row("New Haven", (41.2464, 41.3504), (-72.9981, -72.8603), boundary=boundary("new-haven"),
                 combine="metres", fetch=point_cloud("usgs_3dep", "CT_Statewide_B1_2016", 41.31)),
    building_row("Rochester (New York)", (43.1033, 43.2678), (-77.7017, -77.5311), boundary=boundary("rochester-ny"),
                 combine="metres", fetch=point_cloud("usgs_3dep", "NY_FEMAR2_Central_3_2018", 43.16)),
    building_row("El Paso", (31.6224, 32.0017), (-106.636, -106.1992), boundary=boundary("el-paso"),
                 combine="metres", fetch=point_cloud("usgs_3dep", "USGS_LPC_TX_RioGrand_FTWhit_2014_LAS_2016", 31.76)),
    building_row("Santa Fe", (35.5879, 35.7547), (-106.1122, -105.8942), boundary=boundary("santa-fe"),
                 combine="metres", fetch=usa_structures),
    # Dublin: NYU's 2015 survey of the centre (buildings_points.dublin), the box its tiles' (the rest of the city OSM's
    # alone), held to the city's boundary.
    building_row("Dublin", (53.3298, 53.3622), (-6.2897, -6.2282), boundary=boundary("dublin"), combine="metres", fetch=point_cloud("dublin")),
    building_row("San Salvador", (13.6945, 13.7012), (-89.2055, -89.1864), fetch=lambda r: footprints(arcgis(
        "https://services8.arcgis.com/AamuaBHBnpGFgvGV/arcgis/rest/services/Altura_de_las_edificaciones/FeatureServer/9", r,
        ["Altura_metros"]), lambda p: number(p.get("Altura_metros")))),
    # Vienna: the Flächen-Mehrzweckkarte's Baukörpermodell (WFS, CC BY 4.0), one polygon per building part, O_KOTE − T_KOTE
    # (roof minus ground, metres); only the Gebäude parts (portals, overhangs, kiosks left out). Stephansdom: 136 m.
    # Hong Kong: LandsD's Building layer on CSDI (CSDI Portal Terms and Conditions), TopHeight − BaseHeight (mPD).
    building_row("Vienna", (48.1179, 48.3227), (16.1818, 16.5776), boundary=boundary("vienna"), fetch=lambda r: footprints(
        [f for f in wfs("https://data.wien.gv.at/daten/geo", {"TYPENAMES": "ogdwien:FMZKBKMOGD", "OUTPUTFORMAT": "json",
            "SRSNAME": "urn:ogc:def:crs:EPSG::4326"}, r) if (f.get("properties") or {}).get("LAYER") == "Gebäude"],
        lambda p: difference(p, "O_KOTE", "T_KOTE"), guess=False)),
    building_row("Hong Kong", (22.1534, 22.562), (113.835, 114.4419), boundary=boundary("hong-kong"), fetch=lambda r: footprints(arcgis(
        "https://portal.csdi.gov.hk/server/rest/services/common/landsd_rcd_1637211194312_35158/FeatureServer/0", r,
        ["TopHeight", "BaseHeight"]), lambda p: difference(p, "TopHeight", "BaseHeight"))),
    # Antwerp and Ghent (2026-12-07): Flanders' DHMV II lidar, DSM minus DTM on OSM's footprints (London's rule), each
    # held to its city's boundary (the cities' own districts, merged). The Boerentoren reads 96.9 m at its top pixel,
    # Ghent's Belfry 93.7 m.
    building_row("Antwerp", (51.1432, 51.3777), (4.2175, 4.5091), boundary=boundary("antwerp"), combine="metres", fetch=flanders),
    building_row("Ghent", (50.9795, 51.1889), (3.5797, 3.8494), boundary=boundary("ghent"), combine="metres", fetch=flanders),
    # 2026-12-18 (owner): each tiled whole on Antwerp's and Ghent's DHMV II heights, held to its gemeente (Digitaal Vlaanderen,
    # VRBG, the reference municipal boundaries, Modellicentie Gratis Hergebruik).
    building_row("Leuven", (50.8242, 50.9441), (4.6403, 4.7705), boundary=boundary("leuven"), combine="metres", fetch=flanders),
    building_row("Mechelen", (50.9909, 51.0786), (4.37, 4.5491), boundary=boundary("mechelen"), combine="metres", fetch=flanders),
    building_row("Ostend", (51.1845, 51.2459), (2.8384, 3.0044), boundary=boundary("ostend"), combine="metres", fetch=flanders),
    building_row("Hasselt", (50.8077, 50.9816), (5.2121, 5.4502), boundary=boundary("hasselt"), combine="metres", fetch=flanders),
    building_row("Kortrijk", (50.731, 50.8747), (3.2007, 3.3591), boundary=boundary("kortrijk"), combine="metres", fetch=flanders),
    # 2026-12-18 (owner, europe-7w): Bruges, tiled whole on the DHMV II heights, held to its gemeente (Digitaal Vlaanderen, VRBG).
    building_row("Bruges (Belgium)", (51.1581, 51.3634), (3.1341, 3.3101), boundary=boundary("bruges-belgium"), combine="metres", fetch=flanders),
    # Liège and Namur (2026-12-18): Wallonia's LoD1 heights (wallonia) on OSM's footprints, which are newer, each
    # held to its commune (AGDP's Limites administratives, through the SPW, CC BY 4.0).
    building_row("Liège", (50.561, 50.6882), (5.5232, 5.6753), boundary=boundary("liege"), combine="metres", fetch=wallonia),
    building_row("Namur", (50.3873, 50.5312), (4.7229, 4.9844), boundary=boundary("namur"), combine="metres", fetch=wallonia),
    # 2026-12-18 (owner, europe-7w): Mons, Wallonia's LoD1 heights on OSM's footprints, held to its commune (SPW, AGDP).
    building_row("Mons", (50.3777, 50.5139), (3.8544, 4.0852), boundary=boundary("mons"), combine="metres", fetch=wallonia),
    # Luxembourg and Esch-sur-Alzette (2026-12-18): ACT's Bâtiments 3D 2023, the commune's own file, its own footprints, held
    # to the commune (ACT's Limites administratives, CC0).
    building_row("Luxembourg", (49.5609, 49.6549), (6.0692, 6.2037), boundary=boundary("luxembourg"),
                 fetch=act_buildings(ACT_BATI3D.format("20260325-131430", "luxembourg"))),
    building_row("Esch-sur-Alzette", (49.4609, 49.5187), (5.9432, 6.0052), boundary=boundary("esch-sur-alzette"),
                 fetch=act_buildings(ACT_BATI3D.format("20260325-134753", "esch-sur-alzette"))),
    # Brussels: UrbIS-Buildings3D's LoD2 solids (CC0), the city's own footprints; the Town Hall's tower reads 93 m.
    # Seattle: Building Outlines 2015's roof apex less the 3DEP ground (licence not stated: credited to the City),
    # combined with OSM's footprints: the outlines are 2015's, OSM's are newer.
    # UrbIS covers the whole Region: since 2026-12-09 the row holds its 19 communes (brussels-region.geojson, UrbIS's
    # Municipalities merged with the City's own outline), each tiled by its own entry, all under the one "Brussels" credit.
    building_row("Brussels", (50.7636, 50.9139), (4.2437, 4.4823), boundary=boundary("brussels-region"), fetch=urbis),
    building_row("Seattle", (47.4956, 47.7342), (-122.436, -122.2359), boundary=boundary("seattle"), combine="metres", fetch=seattle),
    # Virginia Beach: the City's own outlines, HEIGHT_HIGHEST (feet above NAVD88) less the 3DEP ground (warranty
    # disclaimer only: credited to the City). The box is the layer's extent and the city's (2026-12-08, the whole city
    # tiled), held to its boundary (Census TIGER place 5182000 without water of 1 km² or more, united with the old core),
    # so Norfolk's and Chesapeake's edge cells stay off it.
    building_row("Virginia Beach", (36.5487, 36.9845), (-76.2281, -75.8674), boundary=boundary("virginia-beach"),
                 fetch=virginia_beach),
    building_row("Riverside", (33.8726, 34.0195), (-117.5238, -117.2788), boundary=boundary("riverside"), fetch=lambda r: footprints(arcgis(
        "https://services.arcgis.com/Fu2oOWg1Aw7azh41/arcgis/rest/services/DowntownBuildings/FeatureServer/0", r,
        ["HeightFt"], oid="FID"), lambda p: number(p.get("HeightFt")) * 0.3048 if number(p.get("HeightFt")) else None)),
    # Portland: the Bureau of Planning and Sustainability's footprints on PortlandMaps (unreachable on 2026-09-25,
    # answering now): AVG_HEIGHT in feet, else NUM_STORY × 3 m.
    building_row("Portland", (45.4325, 45.6529), (-122.8368, -122.472), boundary=boundary("portland"), fetch=lambda r: footprints(arcgis(
        "https://www.portlandmaps.com/od/rest/services/COP_OpenData_Property/MapServer/48", r, ["AVG_HEIGHT", "NUM_STORY"]),
        lambda p: number(p.get("AVG_HEIGHT")) * 0.3048 if (number(p.get("AVG_HEIGHT")) or 0) > 0
        else from_floors(number(p.get("NUM_STORY"))))),
    building_row("Bremen", (53.0111, 53.6102), (8.4815, 8.9909), boundary=boundary("bremen"),
                 fetch=citygml_archive("https://gdi2.geo.bremen.de/inspire/download/LoD/data/LOD2_CITYGML_HB.zip",
                                       "LoD2_32_{e}_{n}_2_HB.gml", 2)),
    building_row("Leipzig", (51.2381, 51.4482), (12.2366, 12.5425), boundary=boundary("leipzig"), fetch=citygml_tiles(
        "https://geocloud.landesvermessung.sachsen.de/public.php/dav/files/AyJqXpJAZJXomCb/lod2_33{e}_{n}_2_sn_citygml.zip", 2, zone=33)),
    building_row("Dresden", (50.9749, 51.1777), (13.5793, 13.9661), boundary=boundary("dresden"), fetch=citygml_tiles(
        "https://geocloud.landesvermessung.sachsen.de/public.php/dav/files/AyJqXpJAZJXomCb/lod2_33{e}_{n}_2_sn_citygml.zip", 2, zone=33)),
    building_row("Mannheim", (49.4103, 49.5905), (8.4141, 8.59), boundary=boundary("mannheim"), fetch=citygml_tiles(
        "https://opengeodata.lgl-bw.de/data/lod2/LoD2_32_{e}_{n}_2_bw.zip", 2, odd_e=True)),
    building_row("Stuttgart", (48.692, 48.8664), (9.0386, 9.3161), boundary=boundary("stuttgart"), fetch=citygml_tiles(
        "https://opengeodata.lgl-bw.de/data/lod2/LoD2_32_{e}_{n}_2_bw.zip", 2, odd_e=True)),
    # Copenhagen (2026-11-24): the city's own k101:bygning (the permits' WFS; no licence stated, credited as unstated),
    # tagrendehoejde_estimat (eaves height, metres) on 96 % of the centre's buildings, else antaletager × 3 m. On OSM's
    # footprints: the layer stops at the city limit, and Frederiksberg, inside the boundary, is not in it.
    # 2026-12-31: Overture's estimates where neither the layer nor OSM gives a height (Frederiksberg, the outbuildings).
    building_row("Copenhagen", (55.6129, 55.7327), (12.453, 12.7342), boundary=boundary("copenhagen"), combine="metres",
                 credit="Copenhagen+Overture", fetch=then_estimated(lambda r: footprints(wfs("https://wfs-kbhkort.kk.dk/k101/ows", {"TYPENAMES": "k101:bygning",
                 "OUTPUTFORMAT": "json", "SRSNAME": "EPSG:4326", "PROPERTYNAME": "wkb_geometry,tagrendehoejde_estimat,antaletager"}, r),
                 lambda p: number(p.get("tagrendehoejde_estimat")) or from_floors(number(p.get("antaletager"))), guess=False))),
    estimated_row("Gentofte", (55.7218, 55.7795), (12.4986, 12.6034), boundary=boundary("gentofte")),
    # Aarhus (2026-12-16, tiled whole): Aarhus Kommune's geokodede BBR-bygninger (Open Data DK, CC BY 4.0), which hold no
    # floor count: the building's total floor area over its built area, × 3 m (Rådhuset's box: 1 to 6 floors, 2 the
    # most common). On OSM's footprints, as Copenhagen's. Odense and Aalborg publish no heights keyless (Datafordeler and
    # Dataforsyningen ask a user for BBR and the height model): OSM's.
    building_row("Aarhus", (55.9957, 56.3305), (9.9485, 10.3891), boundary=boundary("aarhus"), combine="metres",
                 fetch=lambda r: footprints(wfs("https://webkort.aarhuskommune.dk/wfs/wfs", {
                 "TYPENAMES": "spatialsuite:geokodede_bbr_bygninger", "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326"}, r),
                 lambda p: from_floors(round(p["Byg_Arl_Saml"] / p["Byg_Bebyg_Arl"])) if number(p.get("Byg_Arl_Saml"))
                 and number(p.get("Byg_Bebyg_Arl")) else None, guess=False)),
    # The overnight run's LoD2 rows (2026-10-21), each the whole city, held to its OSM boundary: NRW's statewide
    # model (as Düsseldorf's) for seven cities, LGLN's 1 km tiles for Hannover, Bavaria's (as Nuremberg's) for Augsburg.
    building_row("Essen", (51.3475, 51.5343), (6.8943, 7.1377), boundary=boundary("essen"), fetch=citygml_tiles(
        "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml", 1)),
    building_row("Dortmund", (51.4157, 51.6001), (7.3023, 7.6382), boundary=boundary("dortmund"), fetch=citygml_tiles(
        "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml", 1)),
    building_row("Wuppertal", (51.1657, 51.3181), (7.014, 7.3135), boundary=boundary("wuppertal"), fetch=citygml_tiles(
        "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml", 1)),
    building_row("Duisburg", (51.3333, 51.5601), (6.6256, 6.8303), boundary=boundary("duisburg"), fetch=citygml_tiles(
        "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml", 1)),
    building_row("Bochum", (51.4105, 51.5314), (7.102, 7.3494), boundary=boundary("bochum"), fetch=citygml_tiles(
        "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml", 1)),
    building_row("Bielefeld", (51.9148, 52.1148), (8.3778, 8.6634), boundary=boundary("bielefeld"), fetch=citygml_tiles(
        "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml", 1)),
    building_row("Bonn", (50.6326, 50.7745), (7.0225, 7.2107), boundary=boundary("bonn"), fetch=citygml_tiles(
        "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml", 1)),
    building_row("Hannover", (52.3048, 52.4544), (9.6044, 9.9186), boundary=boundary("hannover"), fetch=citygml_tiles(
        "https://lod2.opengeodata.lgln.niedersachsen.de/LoD2_32_{e}_{n}_1_ni.gml", 1)),
    building_row("Augsburg", (48.2581, 48.4587), (10.7633, 10.9594), boundary=boundary("augsburg"), fetch=citygml_tiles(
        BAVARIA_LOD2, 2)),
    # 2026-10-25: Cologne on NRW's model, Munich on Bavaria's, each the whole city held to its boundary (Cologne
    # Cathedral 161 m, the Frauenkirche's square 80 m at most).
    building_row("Cologne", (50.8304, 51.085), (6.7725, 7.1621), boundary=boundary("cologne"), fetch=citygml_tiles(
        "https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_{e}_{n}_1_NW.gml", 1)),
    building_row("Munich", (48.0616, 48.2481), (11.3607, 11.723), boundary=boundary("munich"), fetch=citygml_tiles(
        BAVARIA_LOD2, 2)),
    # Prague (2026-12-07): ČÚZK's DMP 1G less its DMR 5G on OSM's footprints (buildings_measured.czechia), held to the
    # city's boundary (IPR Praha's městské části, merged). City Tower reads 116 m at its top pixel.
    building_row("Prague", (49.9418, 50.1775), (14.2244, 14.7068), boundary=boundary("prague"), combine="metres", fetch=czechia),
    # 2026-12-18 (owner): each tiled whole on Prague's ČÚZK heights (DMP 1G less DMR 5G, national), held to its obec
    # (ČÚZK, RÚIAN, CC BY 4.0).
    building_row("Ostrava", (49.7257, 49.9138), (18.0984, 18.3763), boundary=boundary("ostrava"), combine="metres", fetch=czechia),
    building_row("Plzeň", (49.6776, 49.8058), (13.2679, 13.4759), boundary=boundary("plzen"), combine="metres", fetch=czechia),
    building_row("Olomouc", (49.5347, 49.662), (17.1621, 17.3961), boundary=boundary("olomouc"), combine="metres", fetch=czechia),
    building_row("České Budějovice", (48.9334, 49.0199), (14.3869, 14.5952), boundary=boundary("ceske-budejovice"), combine="metres", fetch=czechia),
    # 2026-12-18 (owner): two more, the same way (ČÚZK's heights, held to its obec: ČÚZK, RÚIAN, CC BY 4.0).
    building_row("Liberec", (50.7079, 50.8244), (14.953, 15.1469), boundary=boundary("liberec"), combine="metres", fetch=czechia),
    building_row("Hradec Králové", (50.1599, 50.2674), (15.7467, 15.9351), boundary=boundary("hradec-kralove"), combine="metres", fetch=czechia),
    # 2026-12-18 (owner): each tiled whole on Prague's ČÚZK heights, held to its obec (ČÚZK, RÚIAN, CC BY 4.0).
    building_row("Pardubice", (49.9924, 50.0775), (15.625, 15.8918), boundary=boundary("pardubice"), combine="metres", fetch=czechia),
    building_row("Zlín", (49.1642, 49.2998), (17.5598, 17.7867), boundary=boundary("zlin"), combine="metres", fetch=czechia),
    building_row("Karlovy Vary", (50.1669, 50.2668), (12.7848, 12.944), boundary=boundary("karlovy-vary"), combine="metres", fetch=czechia),
    # Bergen and Trondheim (2026-12-16, each tiled whole): Kartverket's Nasjonal høydemodell, DOM less DTM at 1 m
    # on OSM's footprints (buildings_measured.norway), held to each kommune's outline. Bergen's FKB-Bygning is restricted
    # nationally (Geonorge): not used.
    building_row("Bergen", (60.2035, 60.5269), (5.1705, 5.6868), boundary=boundary("bergen"), combine="metres", fetch=norway),
    building_row("Trondheim", (63.1599, 63.4574), (10.0561, 10.7252), boundary=boundary("trondheim"), combine="metres", fetch=norway),
    # Offenbach am Main (2026-12-10, owner), tiled whole: HVBG's LoD2 as Frankfurt's, its one file (56,612 buildings, its
    # extent over every cell of the city), held to its outline (BKG's VG25 less Frankfurt's tiled area) and named for its
    # own credit; before Frankfurt's row, whose box holds part of it.
    building_row("Offenbach am Main", (50.0468, 50.1375), (8.7224, 8.8427), boundary=boundary("offenbach-am-main"), fetch=hessen_lod2(
        "3D-Daten/3D-Gebäudemodelle/3D-Gebäudemodelle LoD2/Kreisfreie Stadt Offenbach-am-Main")),
    # Frankfurt (2026-12-07): HVBG's 3D-Gebäudemodelle LoD2 (HVBG's terms: any use, no condition; credited as dl-de/by-2-0
    # asks, the stricter reading), its 59 Stadtteil files read through the download centre's listing; held to the city, the union
    # of Stadt Frankfurt am Main's 46 Stadtteile (dl-de/by-2-0; "frankfurt.geojson", the tiled area's, is OSM's), the box
    # that outline's. The Commerzbank Tower reads 261.8 m, the Messeturm 256.2 m.
    building_row("Frankfurt", (50.0153, 50.2272), (8.4727, 8.8005), boundary=boundary("frankfurt-stadt"), fetch=hessen_lod2(
        "3D-Daten/3D-Gebäudemodelle/3D-Gebäudemodelle LoD2/Kreisfreie Stadt Frankfurt")),
    # 2026-12-16 (owner): fourteen German cities, each tiled whole and held to its outline (BKG's VG25, CC BY 4.0), on its
    # state's LoD2: NRW's, Baden-Württemberg's, Hesse's and Bavaria's as above, Rhineland-Palatinate's, Schleswig-Holstein's
    # and Mecklenburg-Western Pomerania's. Erfurt and Jena have no row: Thuringia's download sits behind a bot check.
    building_row("Münster", (51.8402, 52.06), (7.4738, 7.7743), boundary=boundary("munster"), fetch=citygml_tiles(NRW_LOD2, 1)),
    building_row("Aachen", (50.6621, 50.8573), (5.9749, 6.2181), boundary=boundary("aachen"), fetch=citygml_tiles(NRW_LOD2, 1)),
    building_row("Freiburg", (47.9036, 48.071), (7.662, 7.9308), boundary=boundary("freiburg"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    building_row("Heidelberg", (49.3519, 49.4597), (8.5732, 8.794), boundary=boundary("heidelberg"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    building_row("Karlsruhe", (48.9403, 49.0913), (8.2774, 8.5417), boundary=boundary("karlsruhe"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    building_row("Mainz", (49.8955, 50.0353), (8.1433, 8.3432), boundary=boundary("mainz"), fetch=citygml_tiles(RLP_LOD2, 2)),
    building_row("Wiesbaden", (49.9932, 50.1518), (8.1105, 8.3862), boundary=boundary("wiesbaden"), fetch=hessen_lod2(
        "3D-Daten/3D-Gebäudemodelle/3D-Gebäudemodelle LoD2/Kreisfreie Stadt Wiesbaden")),
    building_row("Kiel", (54.2507, 54.4333), (10.0328, 10.2186), boundary=boundary("kiel"), fetch=citygml_tiles(sh_lod2_url, 1)),
    building_row("Lübeck", (53.768, 53.994), (10.5541, 10.9686), boundary=boundary("lubeck"), fetch=citygml_tiles(sh_lod2_url, 1)),
    building_row("Rostock", (54.0505, 54.2446), (11.9984, 12.2956), boundary=boundary("rostock"), fetch=citygml_tiles(MV_LOD2, 2, zone=33)),
    building_row("Regensburg", (48.9667, 49.0764), (12.0291, 12.1916), boundary=boundary("regensburg"), fetch=citygml_tiles(BAVARIA_LOD2, 2)),
    building_row("Würzburg", (49.7105, 49.8456), (9.8716, 10.0144), boundary=boundary("wurzburg"), fetch=citygml_tiles(BAVARIA_LOD2, 2)),
    # 2026-12-18 (owner): fifteen more German cities, each tiled whole and held to its outline (BKG's VG25, CC BY 4.0), on
    # its state's LoD2: Lower Saxony's, Saxony's, Hesse's, Baden-Württemberg's and NRW's as above, and three new ones:
    # Saxony-Anhalt's (LVermGeo ST, the map downloader's tiles), Brandenburg's (LGB) and Saarland's (LVGL's INSPIRE WFS).
    building_row("Braunschweig", (52.1868, 52.3576), (10.4124, 10.6434), boundary=boundary("braunschweig"), fetch=citygml_tiles(LGLN_LOD2, 1)),
    building_row("Göttingen", (51.4829, 51.5909), (9.8001, 10.0536), boundary=boundary("gottingen"), fetch=citygml_tiles(LGLN_LOD2, 1)),
    building_row("Chemnitz", (50.7414, 50.9039), (12.7274, 13.054), boundary=boundary("chemnitz"), fetch=citygml_tiles(SN_LOD2, 2, zone=33)),
    building_row("Halle (Saale)", (51.4021, 51.5435), (11.8552, 12.0892), boundary=boundary("halle-saale"), fetch=citygml_tiles(st_lod2_url, 2)),
    building_row("Magdeburg", (52.0238, 52.2284), (11.5173, 11.764), boundary=boundary("magdeburg"), fetch=citygml_tiles(st_lod2_url, 2)),
    building_row("Potsdam", (52.342, 52.5147), (12.8867, 13.1682), boundary=boundary("potsdam"), fetch=citygml_tiles(BB_LOD2, 1, zone=33)),
    building_row("Kassel", (51.2603, 51.3694), (9.3511, 9.5701), boundary=boundary("kassel"), fetch=hessen_lod2(
        "3D-Daten/3D-Gebäudemodelle/3D-Gebäudemodelle LoD2/Kreisfreie Stadt Kassel")),
    building_row("Darmstadt", (49.7956, 49.9539), (8.5581, 8.7498), boundary=boundary("darmstadt"), fetch=hessen_lod2(
        "3D-Daten/3D-Gebäudemodelle/3D-Gebäudemodelle LoD2/Kreisfreie Stadt Darmstadt")),
    building_row("Saarbrücken", (49.1721, 49.3222), (6.827, 7.138), boundary=boundary("saarbrucken"), fetch=saarland),
    building_row("Ulm", (48.3067, 48.4685), (9.8421, 10.0428), boundary=boundary("ulm"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    building_row("Konstanz", (47.654, 47.7627), (9.0854, 9.218), boundary=boundary("konstanz"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    building_row("Gelsenkirchen", (51.4808, 51.6316), (6.9875, 7.1523), boundary=boundary("gelsenkirchen"), fetch=citygml_tiles(NRW_LOD2, 1)),
    building_row("Oberhausen", (51.4487, 51.58), (6.7773, 6.9305), boundary=boundary("oberhausen"), fetch=citygml_tiles(NRW_LOD2, 1)),
    building_row("Mönchengladbach", (51.0858, 51.2479), (6.2911, 6.5365), boundary=boundary("monchengladbach"), fetch=citygml_tiles(NRW_LOD2, 1)),
    building_row("Krefeld", (51.2858, 51.4056), (6.4779, 6.7062), boundary=boundary("krefeld"), fetch=citygml_tiles(NRW_LOD2, 1)),
    # Brno's Výška budov (data.brno.cz, CC BY): vyska_komp, metres (228 of 236 at náměstí Svobody).
    building_row("Brno", (49.1098, 49.2944), (16.4279, 16.7279), boundary=boundary("brno"), fetch=lambda r: footprints(arcgis(
        "https://services6.arcgis.com/fUWVlHWZNxUvTUh8/arcgis/rest/services/V%C3%BD%C5%A1ka_budov/FeatureServer/0", r,
        ["vyska_komp"], oid="FID"), lambda p: number(p.get("vyska_komp")))),
    # GUGiK's Modele 3D budynków, LoD1 2024 (CC BY 4.0): one zip of CityGML sheets per powiat, each
    # the city itself: Lublin, Bydgoszcz, Gdańsk, and since 2026-10-25 Szczecin, Warsaw, Kraków, Łódź, Poznań, and since
    # 2026-12-13 Radom, Białystok, Katowice, Gdynia, Częstochowa (lod1_archive).
    building_row("Lublin", (51.1398, 51.2966), (22.4537, 22.6736), boundary=boundary("lublin"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/06/0663.zip")),
    building_row("Bydgoszcz", (53.0501, 53.2094), (17.8741, 18.2026), boundary=boundary("bydgoszcz"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/04/0461.zip")),
    building_row("Gdańsk", (54.2749, 54.5828), (18.4295, 19.0703), boundary=boundary("gdansk"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/22/2261.zip")),
    building_row("Szczecin", (53.3217, 53.5377), (14.4438, 14.8054), boundary=boundary("szczecin"),   # 2026-10-25
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/32/3262.zip")),
    building_row("Warsaw", (52.0978, 52.3682), (20.8516, 21.2712), boundary=boundary("warsaw"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/14/1465.zip")),
    building_row("Kraków", (49.9676, 50.1262), (19.7923, 20.2174), boundary=boundary("krakow"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/12/1261.zip")),
    building_row("Łódź", (51.6861, 51.8599), (19.3208, 19.64), boundary=boundary("lodz"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/10/1061.zip")),
    building_row("Poznań", (52.2919, 52.5094), (16.7315, 17.0718), boundary=boundary("poznan"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/30/3064.zip")),
    building_row("Radom", (51.3473, 51.4859), (21.0531, 21.2591), boundary=boundary("radom"),   # 2026-12-13
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/14/1463.zip")),
    building_row("Białystok", (53.0666, 53.1886), (23.0657, 23.2472), boundary=boundary("bialystok"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/20/2061.zip")),
    building_row("Katowice", (50.13, 50.2977), (18.8915, 19.1245), boundary=boundary("katowice"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/24/2469.zip")),
    building_row("Gdynia", (54.4227, 54.6242), (18.3579, 18.9099), boundary=boundary("gdynia"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/22/2262.zip")),
    building_row("Częstochowa", (50.7347, 50.8846), (19.0112, 19.2332), boundary=boundary("czestochowa"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/24/2464.zip")),
    # 2026-12-18 (owner): Kołobrzeg (its powiat's zip, held to the town), Kielce, Rzeszów, Gorzów Wielkopolski, Sopot and
    # Gliwice, each held to its outline: GUGiK's Państwowy Rejestr Granic (Sopot less Gdańsk's and Gdynia's outlines).
    building_row("Kołobrzeg", (54.1499, 54.2017), (15.5078, 15.6862), boundary=boundary("kolobrzeg"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/32/3208.zip")),
    building_row("Kielce", (50.7933, 50.9151), (20.5105, 20.7207), boundary=boundary("kielce"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/26/2661.zip")),
    building_row("Rzeszów", (49.9325, 50.0942), (21.8586, 22.0942), boundary=boundary("rzeszow"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/18/1863.zip")),
    building_row("Gorzów Wielkopolski", (52.6841, 52.777), (15.1233, 15.311), boundary=boundary("gorzow-wielkopolski"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/08/0861.zip")),
    building_row("Sopot", (54.4197, 54.4664), (18.5044, 18.6166), boundary=boundary("sopot"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/22/2264.zip")),
    building_row("Gliwice", (50.2272, 50.3752), (18.5429, 18.7564), boundary=boundary("gliwice"),
                 fetch=lod1_archive("https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/24/2466.zip")),
    # Riga (2026-10-25): the State Land Service's cadastre buildings through GEO RĪGA (licence not stated by the
    # publisher), surfacenumberoffloors × 3 m (69 of 83 in the Old Town), held to the city's boundary.
    building_row("Riga", (56.8573, 57.0862), (23.9325, 24.3245), boundary=boundary("riga"), fetch=lambda r: footprints(arcgis(
        "https://georiga.lv/server/rest/services/VZD_kadastrs_opendata/MapServer/3", r, ["surfacenumberoffloors"], oid="gid"),
        lambda p: from_floors(number(p.get("surfacenumberoffloors"))))),
    # The City of Espoo's buildings (Espoon rakennukset, CC BY 4.0 through HRI): KERROSLUKU floors × 3 m, its own WFS.
    building_row("Espoo", (59.901, 60.364), (24.4992, 24.9424), boundary=boundary("espoo"), fetch=espoo),
    # Tampere (2026-12-16, tiled whole): the City's building parts in use (KMTK's 3D parts on its GeoServer; CC BY 4.0, the
    # City's buildings dataset's), roof elevation less base elevation, metres (Keskustori's box: 301 of 331 parts, median
    # 19.7 m). Turku: the City's Rakennukset (Turku and Kaarina, its OGC API; licence not stated by the publisher, credited
    # as such), Kerrosluku floors × 3 m (all 107 at the Cathedral). Oulu's servers did not answer: OSM's.
    building_row("Tampere", (61.4233, 61.8282), (23.5422, 24.1185), boundary=boundary("tampere"), fetch=lambda r: footprints(wfs(
        "https://geodata.tampere.fi/geoserver/wfs", {"TYPENAMES": "julkinen:mml_rakennusten_osat_3d_polygon_kaytossa",
        "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326"}, r), lambda p: difference(p, "kattokorkeus", "kivijalkakorkeus"))),
    building_row("Turku", (60.3349, 60.7373), (22.0716, 22.4582), boundary=boundary("turku"), fetch=lambda r: footprints(ogc_features(
        "https://turku.asiointi.fi/TrimbleOGCApi/collections/GIS:Rakennukset", r), lambda p: from_floors(number(p.get("Kerrosluku"))))),
    # Tallinn: Maa- ja Ruumiamet's Eesti 3D hoonete LoD1 (CC BY 4.0), the municipality's one CityGML file (733 MB,
    # streamed out of its 27 MB zip), each footprint drawn as triangles (estonia_lod1_buildings).
    building_row("Tallinn", (59.3518, 59.5916), (24.5501, 24.9263), boundary=boundary("tallinn"), fetch=lod1_archive(
        "https://geoportaal.maaamet.ee/index.php?lang_id=1&plugin_act=otsing&andmetyyp=hooned_lod1&dl=1"
        "&f=hooned_lod1-Tallinn-citygml.zip&page_id=833", reader=estonia_lod1_buildings)),
    # Tartu (2026-12-16, tiled whole): Maa- ja Ruumiamet's Eesti topograafia andmekogu buildings (ETAK, its open WFS; the
    # Board's open-data licence, CC BY 4.0), korgus_m, metres (154 of 157 at Raekoda).
    building_row("Tartu", (58.332, 58.4587), (26.4571, 26.7981), boundary=boundary("tartu"), fetch=etak),
    # Pärnu (2026-12-18): the town (Pärnu linn, OSM's boundary), ETAK as Tartu (84 of 85 at the centre's cell).
    building_row("Pärnu", (58.3416, 58.4164), (24.4512, 24.6045), boundary=boundary("parnu"), fetch=etak),
    # Christchurch City Council's Building layer (CC BY 4.0): drvLiDARHeight, metres, 2019 lidar (94 of 96 at Cathedral
    # Square); the tiled box is the urban area. Wellington City Council's footprints (CC BY 4.0): approx_hei, metres.
    building_row("Christchurch", (-43.6, -43.42), (172.5, 172.78), fetch=lambda r: footprints(arcgis(
        "https://gis.ccc.govt.nz/server/rest/services/OpenData/Property/FeatureServer/12", r,
        ["drvLiDARHeight"], oid="BuildingID"), lambda p: number(p.get("drvLiDARHeight")))),
    building_row("Wellington", (-41.3624, -41.1435), (174.6131, 174.8955), boundary=boundary("wellington"), fetch=lambda r: footprints(arcgis(
        "https://gis.wcc.govt.nz/arcgis/rest/services/PropertyAndBoundaries/BuildingFootprints/MapServer/0", r,
        ["approx_hei"], oid="OBJECTID_1"), lambda p: number(p.get("approx_hei")))),
    # Catania: Regione Siciliana's 1:2000 DBTRS volumetric units (sitr_dbtrs): eaves minus ground, metres (399 of 399 at
    # Piazza del Duomo).
    building_row("Catania", (37.3583, 37.5624), (14.9358, 15.1258), boundary=boundary("catania"), fetch=sitr_dbtrs()),
    # ZG3D 2022 (Otvorena dozvola): Z_Delta is metres from ground to top (the cathedral 103.5 m). The box is the layer's.
    building_row("Zagreb", (45.622, 45.969), (15.771, 16.229), lambda r: footprints(arcgis(
        "https://services8.arcgis.com/Usi0jGQwMmBUpFjr/arcgis/rest/services/ZG3D_2022_3d_model_GZ/FeatureServer/0", r,
        ["Z_Delta"]), lambda p: p.get("Z_Delta"))),
    # Ljubljana and Maribor (2026-12-18): GURS's CLSS 2023–2025 nDMP (height above terrain, 0.5 m, CC BY 4.0) on OSM's
    # footprints, each held to its občina (GURS RPE). A sheet in another survey block's folder is named there.
    building_row("Ljubljana", (45.9739, 46.146), (14.4086, 14.7553), boundary=boundary("ljubljana"), combine="metres",
                 fetch=clss("05-ljubljana", {"07-novomesto": (
                     "478_95 478_96 478_97 478_98 478_99 479_94 479_95 479_96 479_97 479_98 479_99 480_94 "
                     "480_95 480_96 480_97 480_98 480_99 481_96 481_97 481_98 481_99")})),
    building_row("Maribor", (46.4994, 46.6343), (15.517, 15.7722), boundary=boundary("maribor"), combine="metres",
                 fetch=clss("11-maribor", {"12-velenje": (
                     "539_161 539_162 539_163 539_164 539_165 540_161 540_162 540_163 540_164 540_165 540_166 541_152 "
                     "541_153 541_154 541_155 541_158 541_159 541_160 541_161 541_162 541_163 541_164 541_165 541_166 "
                     "542_151 542_152 542_153 542_154 542_155 542_156 542_157 542_158 542_159 542_160 542_161 542_162 "
                     "542_163 542_164 542_165 542_166 543_151 543_152 543_153 543_154 543_155 543_156 543_157 543_158 "
                     "543_159 543_160 543_161 543_162 543_163 543_164 543_165 543_166 544_152 544_153 544_154 544_155 "
                     "544_156 544_157 544_158 544_159 544_160 544_161 544_162 544_163 544_164 544_165 544_166")})),
    # Beoland's central-Belgrade model (no licence stated; Beograđanka 99.8 m). The box is the layer's.
    building_row("Belgrade", (44.797, 44.824), (20.438, 20.485), beoland),
    # One polygon per floor slab: the ground floor's, CantPisos × 3.5 m (each slab's ALTURA). The box is the layer's.
    building_row("San José", (9.9005, 9.9658), (-84.1499, -84.0472), lambda r: footprints(arcgis(
        "https://services5.arcgis.com/0ZvuJDanWVJc4vYr/arcgis/rest/services/SIG_SER_3D_Edificaciones/FeatureServer/0", r,
        ["CantPisos"], where="PISO=1"), lambda p: from_floors(number(p.get("CantPisos")), 3.5))),
    # Cupertino (2026-11-21): the county's lidar below, held to the City's boundary and listed before San Jose's box,
    # which overlaps it. The City's own Building Footprints (2011 base, BLDG_HEIGHT feet, sheds and pools among them,
    # no licence stated) were surveyed; the county's 2020 lidar has a height on every footprint.
    building_row("Cupertino", (37.2785, 37.3405), (-122.0924, -121.9957), boundary=boundary("cupertino"), fetch=santa_clara),
    building_row("San Jose", (37.1231, 37.4691), (-122.0463, -121.5858), santa_clara),
    # Regione Liguria's region-wide NC5 3D footprints (CC BY 4.0; Torre Piacentini 99.9 m); where NC5
    # has nothing (Pegli, Voltri) the cell falls to OSM. The box is Genoa's cities.json area.
    building_row("Genoa", (44.371, 44.52), (8.6657, 9.0956), liguria),
    # Sofiaplan's "Сгради 18.12.2009" (the 2009 cadastre's buildings; licence not stated by the publisher, wired
    # 2026-10-02 on the owner's decision): sgr_text's leading number is floors (26МСБЖ, Park Hotel Moskva: 78 m),
    # none is one floor, a leading minus underground floors (-1МС: the Serdika underpasses), left out (2026-11-20).
    # Towers built since 2009 are missing. The box is the layer's.
    building_row("Sofia", (42.424, 42.857), (23.077, 23.639), lambda r: footprints([f for f in arcgis(
        "https://gis.sofiaplan.bg/server/rest/services/oup_2009/oup_2009/FeatureServer/98", r, ["sgr_text"], oid="objectid")
        if not re.match(r"-\d", (f.get("properties") or {}).get("sgr_text") or "")],
        lambda p: from_floors(int((re.match(r"\d+", p.get("sgr_text") or "") or ["1"])[0])))),
    # Combined with OSM (owner, 2026-10-02): Bratislava's Pocet_obyvatelov_budovy holds residential buildings
    # only (Vyska, metres; licence not stated by the publisher), so the office towers come from OSM.
    # The box is the layer's extent.
    building_row("Bratislava", (48.0059, 48.2894), (16.9578, 17.3772), combine="metres", fetch=lambda r: footprints(arcgis(
        "https://services8.arcgis.com/pRlN1m0su5BYaFAS/arcgis/rest/services/Pocet_obyvatelov_budovy/FeatureServer/0", r,
        ["Vyska"]), lambda p: number(p.get("Vyska")), guess=False)),
    # Oakland (2026-12-14, coverage audit): USGS 3DEP lidar on OSM's footprints. The 2015 BuildingFootprints held
    # 10,651 footprints (15 % of venue cells); since 2026-12-16 their floors fill the lidar's gaps (lidar_then_floors). The box also takes in the area's Emeryville and Berkeley cells.
    building_row("Oakland", (37.6992, 37.8855), (-122.3427, -122.1144), combine="metres",
                 fetch=lidar_then_floors(point_cloud("usgs_3dep", "CA_AlamedaCo_2_2021", 37.8), oakland)),
    # Wired 2026-10-03. NRCan's Automatically Extracted Buildings, the GTA's 2023 lidar (Open Government Licence –
    # Canada): heightmax, metres above ground, on every footprint. One GeoPackage for the whole GTA, cut to Vaughan's
    # box and held to its boundary (York Region's Municipal Boundary, York Region Open Data Licence): Toronto,
    # Brampton, Markham and King stay OSM.
    building_row("Vaughan", (43.7498, 43.9243), (-79.7108, -79.42), boundary=boundary("vaughan"),
                 fetch=geopackage(NRCAN_GTA, "heightmax")),
    # The overnight run's NRCan rows (2026-10-21; Automatically Extracted Buildings, Open Government Licence – Canada,
    # heightmax in metres): Markham from the GTA file (before Toronto's box, which it touches), Hamilton, London (Ontario),
    # Winnipeg (its 2019 file covers the north of the city: the rest stays OSM, the next source a cell asks), Québec, each
    # held to its OSM boundary; Halifax's Regional Centre, the tiled box (the Inland file covers the peninsula).
    building_row("Markham", (43.798, 43.9626), (-79.4288, -79.1702), boundary=boundary("markham"),
                 fetch=geopackage(NRCAN_GTA, "heightmax")),
    building_row("Hamilton", (43.0505, 43.4707), (-80.2486, -79.6221), boundary=boundary("hamilton-on"),
                 fetch=geopackage(NRCAN_HAMILTON, "heightmax")),
    building_row("London (Canada)", (42.8245, 43.0731), (-81.3907, -81.107), boundary=boundary("london-ca"),
                 fetch=geopackage(NRCAN_LAKE_ERIE, "heightmax")),
    building_row("Winnipeg", (49.7135, 49.9941), (-97.3492, -96.9565), boundary=boundary("winnipeg"),
                 fetch=geopackage(NRCAN_WINNIPEG, "heightmax")),
    building_row("Québec", (46.7277, 46.9807), (-71.5493, -71.1336), boundary=boundary("quebec"),
                 fetch=geopackage(NRCAN_QUEBEC, "heightmax")),
    building_row("Halifax", (44.62, 44.705), (-63.63, -63.53), fetch=geopackage(NRCAN_HALIFAX, "heightmax")),
    # City of Edmonton Rooflines as of 2019 (Socrata jpxi-a9a5; Open Government Licence – City of Edmonton):
    # building_height, metres (roof minus ground). The box is the layer's; held to the corporate boundary (a62q-eaea),
    # which keeps St. Albert and Sherwood Park off it.
    building_row("Edmonton", (53.3382, 53.7158), (-113.7134, -113.2784), boundary=boundary("edmonton"), fetch=socrata_buildings(
        "data.edmonton.ca", "jpxi-a9a5", "the_geom", "building_height", lambda h: h)),
    # Wired 2026-10-03. The Environment Agency's LIDAR Composite DSM and DTM, 1 m (Open Government Licence; "© Environment
    # Agency copyright and/or database right 2022. All rights reserved."), on OSM's footprints: each takes the 90th
    # percentile of DSM minus DTM inside it (lidar() above). Against OSM's height tags, within 2 m on 16 of 21 ordinary
    # buildings (median error 1.0 m); against 22 towers' published heights, a median error of 4 m. Held to Greater
    # London: ONS Regions (December 2024) BFE, the tidal Thames included (Open Government Licence v3.0; contains OS
    # data © Crown copyright and database right 2024).
    building_row("London", (51.2868, 51.6919), (-0.5102, 0.334), boundary=boundary("london"), combine="metres", fetch=lidar),
    # Wired 2026-10-04: London's lidar fetch for five more English cities (the composite is England-wide: no void over
    # any of the five centres, and every footprint of a central cell read a height in Birmingham, Leeds, Liverpool and
    # Sheffield, 9 of 12 in Bristol's Castle Park, the three others built after the survey). Flat-topped towers read
    # within 2 m of their published heights (BT Tower 139.8 for 140, Altus House 113.4 for 114, St Paul's Tower 99.9
    # for 101, Arts Tower 78.5 for 78, Beetham Tower 93.1 for 90); a clock tower or a spire on a wide footprint reads
    # the main roof (the 90th percentile), as in London. Each row is held to its own Local Authority District: ONS
    # Local Authority Districts (December 2025) BFC (Open Government Licence v3.0; contains OS data © Crown copyright
    # and database right 2025), simplified to 2 m. The cities.json areas are unchanged; Liverpool's tiled area keeps
    # OpenStreetMap's boundary (liverpool.geojson, the estuary included), the lidar row the ONS one.
    # 2026-12-10 (owner): Salford, Trafford, Gateshead, Sefton and Wirral, each tiled whole, on the same lidar (every cell
    # inside the composite's 2022 DSM and DTM extents index but 3 of Wirral's 5,440, on its shore), each held to its
    # outline (its ONS district, 2 m, less the parent's tiled area) and named for its own credit; before the rows of
    # Liverpool, Manchester and Newcastle upon Tyne.
    building_row("Salford", (53.4158, 53.5423), (-2.4898, -2.2452), boundary=boundary("salford"), combine="metres", fetch=lidar),
    building_row("Trafford", (53.3574, 53.4804), (-2.4785, -2.253), boundary=boundary("trafford"), combine="metres", fetch=lidar),
    building_row("Gateshead", (54.8777, 54.9845), (-1.8528, -1.5103), boundary=boundary("gateshead"), combine="metres", fetch=lidar),
    building_row("Sefton", (53.4383, 53.6985), (-3.1048, -2.8812), boundary=boundary("sefton"), combine="metres", fetch=lidar),
    building_row("Wirral", (53.2893, 53.443), (-3.2291, -2.9286), boundary=boundary("wirral"), combine="metres", fetch=lidar),
    building_row("Birmingham", (52.381, 52.6088), (-2.0337, -1.7288), boundary=boundary("birmingham"), combine="metres", fetch=lidar),
    building_row("Bristol", (51.3972, 51.5445), (-2.7559, -2.5104), boundary=boundary("bristol"), combine="metres", fetch=lidar),
    building_row("Leeds", (53.6989, 53.9459), (-1.8005, -1.2903), boundary=boundary("leeds"), combine="metres", fetch=lidar),
    building_row("Liverpool", (53.3268, 53.475), (-3.0088, -2.818), boundary=boundary("liverpool-ons"), combine="metres", fetch=lidar),
    building_row("Sheffield", (53.3045, 53.5032), (-1.8015, -1.3245), boundary=boundary("sheffield"), combine="metres", fetch=lidar),
    # 2026-12-06: the same lidar fetch for nine more English cities graded C (cities.csv), each held to its Local
    # Authority District, ONS (December 2025) BFC, simplified to 2 m as the five above (Birmingham's rebuilt the same way
    # matches its file to 0.04 % of the area). "-ons" where cities.json already holds an OpenStreetMap outline of that
    # name. The boxes are the districts'; most of these cities are tiled only at their centre today.
    building_row("Manchester", (53.3401, 53.5446), (-2.32, -2.1468), boundary=boundary("manchester-ons"), combine="metres", fetch=lidar),
    building_row("Bradford", (53.7243, 53.9632), (-2.0613, -1.6403), boundary=boundary("bradford"), combine="metres", fetch=lidar),
    building_row("Newcastle upon Tyne", (54.9599, 55.0794), (-1.7757, -1.5308), boundary=boundary("newcastle-upon-tyne-ons"),
                 combine="metres", fetch=lidar),
    building_row("Nottingham", (52.8889, 53.0188), (-1.247, -1.0861), boundary=boundary("nottingham"), combine="metres", fetch=lidar),
    building_row("Leicester", (52.5806, 52.6915), (-1.216, -1.0462), boundary=boundary("leicester"), combine="metres", fetch=lidar),
    building_row("Kingston upon Hull", (53.7195, 53.8133), (-0.4226, -0.2414), boundary=boundary("kingston-upon-hull"),
                 combine="metres", fetch=lidar),
    building_row("Reading", (51.4097, 51.4931), (-1.053, -0.9285), boundary=boundary("reading"), combine="metres", fetch=lidar),
    building_row("Preston", (53.7482, 53.8962), (-2.826, -2.5954), boundary=boundary("preston"), combine="metres", fetch=lidar),
    building_row("Coventry", (52.3638, 52.4648), (-1.6145, -1.4239), boundary=boundary("coventry"), combine="metres", fetch=lidar),
    # 2026-12-16 (owner): Brighton and Hove, Oxford and Cambridge (UK), each tiled whole on the same lidar, held to its ONS
    # district (December 2025, 2 m) and named for its own credit; no other row's box reaches them.
    building_row("Brighton and Hove", (50.799, 50.8924), (-0.2451, -0.016), boundary=boundary("brighton-and-hove"),
                 combine="metres", fetch=lidar),
    building_row("Oxford", (51.7109, 51.7963), (-1.3043, -1.1757), boundary=boundary("oxford"), combine="metres", fetch=lidar),
    building_row("Cambridge (UK)", (52.1579, 52.2373), (0.0686, 0.1846), boundary=boundary("cambridge-uk"), combine="metres",
                 fetch=lidar),
    # 2026-12-18 (owner, europe-7w): Koblenz, tiled whole on LVermGeo RP's LoD2, held to its Gemeinde (BKG VG25, CC BY 4.0).
    building_row("Koblenz", (50.283, 50.4096), (7.4807, 7.6964), boundary=boundary("koblenz"), fetch=citygml_tiles(RLP_LOD2, 2)),
    # 2026-12-18 (owner, europe-7w): Heilbronn, tiled whole on LGL's LoD2, held to its Gemeinde (BKG VG25, CC BY 4.0).
    building_row("Heilbronn", (49.0929, 49.2097), (9.0446, 9.302), boundary=boundary("heilbronn"), fetch=citygml_tiles(BW_LOD2, 2, odd_e=True)),
    # 2026-12-18 (owner, europe-7w): Erlangen, tiled whole on Bavaria's LoD2, held to its Gemeinde (BKG VG25, CC BY 4.0).
    building_row("Erlangen", (49.5328, 49.6456), (10.9154, 11.0536), boundary=boundary("erlangen"), fetch=citygml_tiles(BAVARIA_LOD2, 2)),
    # 2026-12-18 (owner, europe-7w): each tiled whole on the Environment Agency's lidar, held to its ONS district
    # (December 2025, BFC) and named for its own credit.
    building_row("Bournemouth", (50.6826, 50.8097), (-2.0408, -1.6816), boundary=boundary("bournemouth"), combine="metres", fetch=lidar),
    building_row("Portsmouth", (50.7498, 50.8593), (-1.171, -1.0206), boundary=boundary("portsmouth"), combine="metres", fetch=lidar),
    building_row("Southampton", (50.88, 50.9562), (-1.4774, -1.3219), boundary=boundary("southampton"), combine="metres", fetch=lidar),
    building_row("Wakefield", (53.5753, 53.7418), (-1.6249, -1.1987), boundary=boundary("wakefield"), combine="metres", fetch=lidar),
    building_row("York", (53.8746, 54.0569), (-1.2238, -0.9196), boundary=boundary("york"), combine="metres", fetch=lidar),
    building_row("Norwich", (52.5952, 52.685), (1.2038, 1.3423), boundary=boundary("norwich"), combine="metres", fetch=lidar),
    building_row("Derby", (52.861, 52.9682), (-1.5569, -1.383), boundary=boundary("derby"), combine="metres", fetch=lidar),
    building_row("Plymouth", (50.333, 50.4442), (-4.2054, -4.0196), boundary=boundary("plymouth"), combine="metres", fetch=lidar),
    building_row("Milton Keynes", (51.9692, 52.1964), (-0.8874, -0.5918), boundary=boundary("milton-keynes"), combine="metres", fetch=lidar),
    building_row("Exeter", (50.6749, 50.7615), (-3.5702, -3.4514), boundary=boundary("exeter"), combine="metres", fetch=lidar),
    # 2026-12-18 (owner, europe-7w): each tiled whole on Geobasis NRW's LoD2, held to its Gemeinde (BKG VG25, CC BY 4.0).
    building_row("Hagen", (51.2649, 51.4186), (7.3759, 7.5989), boundary=boundary("hagen"), fetch=citygml_tiles(NRW_LOD2, 1)),
    # 2026-12-18 (owner, europe-7w): each tiled whole on LGLN's LoD2, held to its Gemeinde (BKG VG25, CC BY 4.0).
    building_row("Osnabrück", (52.2186, 52.3374), (7.9298, 8.1805), boundary=boundary("osnabrueck"), fetch=citygml_tiles(LGLN_LOD2, 1)),
    building_row("Oldenburg", (53.0833, 53.2048), (8.1292, 8.3123), boundary=boundary("oldenburg"), fetch=citygml_tiles(LGLN_LOD2, 1)),
    building_row("Wolfsburg", (52.316, 52.4952), (10.6472, 10.9067), boundary=boundary("wolfsburg"), fetch=citygml_tiles(LGLN_LOD2, 1)),
    # Wired 2026-11-24 (the heights survey of that day). Mississauga: the City's LoD2 3D Massing Model (30 tiles; City of
    # Mississauga Terms of Use, any lawful purpose, the Terms' URL passed on), its Existing solids as LoD1 prisms
    # (massing_prisms): Absolute World's towers read 179.3 and 162.1 m (published 176 and 158). NRCan's GTA file has
    # no footprint in central Mississauga (Square One, Port Credit). The box is the city's tiled area (cities.json),
    # held to the City (mississauga.geojson); before Toronto's box, which it overlaps.
    building_row("Mississauga", (43.4789, 43.7371), (-79.8104, -79.5385), boundary=boundary("mississauga"), fetch=mississauga),
    # Wired 2026-11-24 (OVERTURE_HEIGHTS.md, the four cities' own portals): London's rule on more heights grids.
    # Washington DC: DC GIS's 2024 LiDAR nDSM (CC0 1.0), height above ground. Naples: the Città Metropolitana di
    # Napoli's 2009 LiDAR, DSM minus DTM (no licence stated: credited to the publisher). Each combined with OSM's
    # footprints and held to its municipal boundary (the tiled area's).
    building_row("Washington DC", (38.7916, 38.996), (-77.1198, -76.9093), boundary=boundary("washington-dc"), combine="metres",
                 fetch=washington_dc),
    building_row("Naples", (40.7912, 40.9162), (14.1321, 14.3538), boundary=boundary("naples"), combine="metres", fetch=naples),
    # Florence (2026-12-07): the Comune di Firenze's DSM and DTM Lidar 2023 (CC BY 4.0), 0.5 m, DSM minus DTM on OSM's
    # footprints, each tile read by range from the two 1 GB zips; held to the Comune, the union of its 74 aree elementari
    # 2021 (CC BY 4.0; "florence.geojson", the tiled area's, is OSM's), the box that outline's. Palazzo Vecchio's tower
    # reads 93.9 m at its top pixel (94 m built), the Duomo's dome 114.0 m.
    building_row("Florence", (43.7258, 43.8353), (11.1505, 11.3392), boundary=boundary("florence-comune"), combine="metres",
                 fetch=florence),
    # Belfast (2026-12-08): DfI Rivers' Belfast City LIDAR 2006 (OGL v3), DSM minus DTM at 0.5 m on OSM's footprints, each
    # 1 km tile read by range from the four zone zips, as Florence's; held to the council's boundary (the tiled area's).
    # Windsor House reads 79.8 m over a 16 m square on its slab (80 m built). Towers since 2006 keep OSM's height.
    building_row("Belfast", (54.5307, 54.665), (-6.0602, -5.8073), boundary=boundary("belfast"), combine="metres", fetch=belfast),
    # Edinburgh: the Scottish Remote Sensing Portal's LiDAR for Scotland Phase V (2020–21, Open Government Licence v3),
    # DSM minus DTM at 0.5 m; the Scott Monument's spire reads 48.2 m (61 m built, its top pixel 57.5 m). ~1 min a km².
    building_row("Edinburgh", (55.8187, 56.0017), (-3.4496, -3.0776), boundary=boundary("edinburgh"), combine="metres", fetch=scotland),
    # Glasgow (2026-12-06): Edinburgh's fetch, as Phase V's 50 cm grids cover the city (NS56NE, NS66SW answered), held to
    # Glasgow City, ONS Local Authority Districts (December 2025) BFC simplified to 2 m ("-ons": cities.json holds OSM's).
    building_row("Glasgow", (55.7812, 55.9297), (-4.3924, -4.0717), boundary=boundary("glasgow-ons"), combine="metres", fetch=scotland),
    # Cardiff and Swansea (2026-12-07): the Welsh Government's and NRW's 1 m LiDAR on DataMapWales (OGL v3), DSM minus
    # DTM on OSM's footprints like England's, read by range from the two all-Wales COGs; each held to its council, ONS
    # Local Authority Districts (December 2025) BFC simplified to 2 m, the box that outline's.
    building_row("Cardiff", (51.3749, 51.5605), (-3.3438, -3.0689), boundary=boundary("cardiff-ons"), combine="metres", fetch=wales),
    building_row("Swansea", (51.5357, 51.7742), (-4.3336, -3.8427), boundary=boundary("swansea-ons"), combine="metres", fetch=wales),
    # Graz (2026-12-07): the BEV's ALS-DOM minus ALS-DGM Höhenraster 1 m (Stichtag 15.09.2025, CC BY 4.0), read by
    # range from its 50 km COG (EPSG:3035), on OSM's footprints; the Science Tower reads 54.1 m (60 m built). Held to the
    # municipality, Statistik Austria's Gemeinden 2026-01-01 (CC BY 4.0), simplified to 5 m ("-statistik": cities.json
    # holds OSM's).
    building_row("Graz", (47.0119, 47.1345), (15.3497, 15.5342), boundary=boundary("graz-statistik"), combine="metres", fetch=austria),
    # 2026-12-16 (owner): Linz, Salzburg and Innsbruck, each tiled whole on Graz's BEV heights (the national composite
    # covers all three), held to its municipality, Statistik Austria's Gemeinden 2026-01-01 (CC BY 4.0), simplified to 5 m.
    building_row("Linz", (48.2113, 48.3787), (14.2457, 14.4093), boundary=boundary("linz"), combine="metres", fetch=austria),
    building_row("Salzburg", (47.7512, 47.8544), (12.9856, 13.1276), boundary=boundary("salzburg"), combine="metres", fetch=austria),
    building_row("Innsbruck", (47.2107, 47.3602), (11.3016, 11.456), boundary=boundary("innsbruck"), combine="metres", fetch=austria),
    # 2026-12-18 (owner): Klagenfurt, Villach and Wels, the same way (BEV's heights, held to its municipality: Statistik
    # Austria's Gemeinden 2026-01-01, CC BY 4.0, simplified to 5 m).
    building_row("Klagenfurt", (46.5743, 46.7088), (14.2102, 14.4163), boundary=boundary("klagenfurt"), combine="metres", fetch=austria),
    building_row("Villach", (46.5585, 46.6684), (13.6937, 13.9793), boundary=boundary("villach"), combine="metres", fetch=austria),
    building_row("Wels", (48.1258, 48.2114), (13.9635, 14.0908), boundary=boundary("wels"), combine="metres", fetch=austria),
    # 2026-12-18 (owner): two communes of La Réunion, each tiled whole on IGN's BD TOPO, which covers the island (in_france's box
    # does not reach it), held to its commune (Etalab geo API, IGN Admin Express, Licence Ouverte 2.0).
    building_row("Saint-Denis (La Réunion)", (-21.0151, -20.8718), (55.3756, 55.5132), boundary=boundary("saint-denis-la-reunion"), fetch=ign_buildings),
    building_row("Saint-Pierre (La Réunion)", (-21.3635, -21.2545), (55.404, 55.6048), boundary=boundary("saint-pierre-la-reunion"), fetch=ign_buildings),
    # Trieste (2026-12-16): Regione Friuli Venezia Giulia's CTRN 1:5000 buildings, 2nd edition (flown 2003; CC BY 4.0),
    # sheet 110, which holds the whole comune: ALTEZZA, eaves above the foot, metres (Piazza Unità's palaces read up to
    # 46 m). Held to the comune (ISTAT, Confini delle unità amministrative a fini statistici al 1° gennaio 2025, CC BY 4.0).
    building_row("Trieste", (45.6068, 45.7462), (13.6683, 13.8984), boundary=boundary("trieste"), fetch=fvg_ctrn("110")),
    # 2026-12-18 (owner, europe-7w): Udine, the Region's CTRN buildings (sheet 066), held to its comune (ISTAT, CC BY 4.0).
    building_row("Udine", (46.0017, 46.1172), (13.1847, 13.2942), boundary=boundary("udine"), fetch=fvg_ctrn("066")),
    # 2026-12-18 (owner): Bergamo, Parma, Reggio Emilia, Prato and Bolzano, each tiled whole on its comune's or province's
    # heights, held to the comune (ISTAT, Confini delle unità amministrative a fini statistici al 1° gennaio 2025, CC BY
    # 4.0). Bergamo: the Comune di Bergamo's DBT 2007–2008 (IODL 2.0), Unità volumetrica, UN_VOL_AV, a volume's height
    # above its base, metres (the Campanone's volume 55.7 m).
    building_row("Bergamo", (45.6551, 45.7321), (9.6192, 9.7138), boundary=boundary("bergamo"), fetch=lambda r: footprints(arcgis(
        BERGAMO_DBT, r, ["UN_VOL_AV"]), lambda p: number(p.get("UN_VOL_AV")))),
    # Parma: the Comune di Parma's Fabbricati e manufatti 2025 (CC BY), H_METRI, metres; RDN2008 / UTM 32N.
    building_row("Parma", (44.6625, 44.901), (10.2135, 10.4427), boundary=boundary("parma"),
                 fetch=shapefile(PARMA_FABBRICATI, "Fabbricati_PARMA_2025_RDN2008", "parma", ("H_METRI",), lambda p, f: p["H_METRI"])),
    # Reggio Emilia: the Comune's buildings by main use (GeoSmartCity, 2017; CC BY 4.0), HEIGHT_HEIGHT_VAL, metres, each
    # flagged estimated by the Comune (coarse: 43 values in the centre's 283 buildings, the highest 21.4 m).
    building_row("Reggio Emilia", (44.6242, 44.7741), (10.4908, 10.7734), boundary=boundary("reggio-emilia"), fetch=lambda r: footprints(wfs(
        REGGIO_EDIFICI, {"TYPENAMES": "geo_re:GSC_P_EDIFICI_USO_PREVALENTE", "OUTPUTFORMAT": "application/json",
                         "SRSNAME": "urn:ogc:def:crs:EPSG::4326"}, r), lambda p: number(p.get("HEIGHT_HEIGHT_VAL")))),
    # Prato: the Comune di Prato's edifici (2022, mostly from the CTR 1:2000; CC BY-SA), altezza, eaves above ground,
    # metres (the Duomo 45 m); longitude and latitude, the zip holding no .prj, and its server no range.
    building_row("Prato", (43.8158, 43.9495), (11.0131, 11.1694), boundary=boundary("prato"),
                 fetch=shapefile(PRATO_EDIFICI, "edifici", "prato", ("altezza",), lambda p, f: p["altezza"], prj=WGS84_PRJ)),
    # Bolzano: the Provincia autonoma di Bolzano's DSM minus DTM, 0.5 m (lidar 2013, CC0), on OSM's footprints
    # (buildings_measured.bolzano).
    building_row("Bolzano", (46.4449, 46.5304), (11.2753, 11.4328), boundary=boundary("bolzano"), combine="metres", fetch=bolzano),
    # Braga, Coimbra, Faro (2026-12-18, owner): DGT's LiDAR MDS less MDT, 0.5 m (2024–2025, CC BY 4.0), on OSM's footprints
    # (buildings_measured.portugal), behind the owner's DGT account; without it, OSM's heights as before. Funchal: no lidar.
    building_row("Braga", (41.4637, 41.6172), (-8.5261, -8.2954), boundary=boundary("braga"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Coimbra", (40.0989, 40.3521), (-8.5917, -8.3129), boundary=boundary("coimbra"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Faro", (36.9617, 37.1458), (-8.0065, -7.8093), boundary=boundary("faro"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    # Lisbon, Almada, Oeiras (2026-12-31): the same; Lisbon's last, its outline holds Almada's centre.
    building_row("Almada", (38.5503, 38.6885), (-9.263, -9.1285), boundary=boundary("almada"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Oeiras", (38.6731, 38.752), (-9.3297, -9.2112), boundary=boundary("oeiras"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    building_row("Lisbon", (38.65, 38.7968), (-9.244, -9.0899), boundary=boundary("lisbon"), combine="metres", fetch=portugal, login=DGT_LOGIN),
    # Auckland (2026-12-07): LINZ's Auckland Part 1 and Part 2 LiDAR 1m DSM minus DEM (2024, CC BY 4.0), read by range
    # from the nz-elevation bucket's 1:10k COGs, on OSM's footprints; the Sky Tower reads 298.0 m (328 m to its tip),
    # the PwC Tower 157.4 m (180 m). Held to the tiled city (auckland.geojson, LINZ's NZ Suburbs and Localities).
    building_row("Auckland", (-37.2674, -36.2729), (174.4236, 175.0988), boundary=boundary("auckland"), combine="metres", fetch=auckland),
    # Dunedin and Tauranga (2026-12-16, owner): LINZ's lidar the same way (buildings_measured: Dunedin and Mosgiel 2021 with
    # Otago's Coastal Catchments 2021; Tauranga 2025), each held to its built-up area (Stats NZ, Urban Rural 2023).
    building_row("Dunedin", (-45.933, -45.8001), (170.3778, 170.665), boundary=boundary("dunedin"), combine="metres", fetch=dunedin),
    building_row("Tauranga", (-37.7838, -37.6251), (176.0699, 176.4149), boundary=boundary("tauranga"), combine="metres", fetch=tauranga),
    # Hamilton (New Zealand) and Napier–Hastings (2026-12-18, owner): LINZ's lidar the same way (Waikato - Hamilton 2025;
    # Hawke's Bay 2023), each held to its built-up area (Stats NZ, Urban Rural 2023; Napier's and Hastings' together).
    building_row("Hamilton (New Zealand)", (-37.8461, -37.6993), (175.1843, 175.3449), boundary=boundary("hamilton-nz"), combine="metres",
                 fetch=hamilton_nz),
    building_row("Napier–Hastings", (-39.6611, -39.3879), (176.7651, 176.9265), boundary=boundary("napier-hastings"), combine="metres",
                 fetch=napier_hastings),
    # Wired 2026-10-05 (the heights survey of 2026-10-04). Toronto: Vaughan's GTA GeoPackage again (heightmax on all
    # 928,813 footprints; one download serves both rows), the box the City's boundary's and held to it (toronto.geojson,
    # the permit row's): York University is in, Mississauga, Markham and Pickering stay OSM. After Vaughan, whose box
    # it overlaps. Both NRCan files draw attached buildings as one footprint (a Plateau block is one outline at its
    # tallest part), so a cell holds fewer footprints than OSM's, every one with a height.
    building_row("Toronto", (43.581, 43.8555), (-79.6393, -79.1152), boundary=boundary("toronto"),
                 fetch=geopackage(NRCAN_GTA, "heightmax")),
    # Montréal: NRCan's Autobuilding_QC_VILLE_MONTREAL (the 2015 municipal lidar, Open Government Licence – Canada):
    # heightmax on 227,310 of 227,327 footprints, -1 on the rest (the flagged guess). The box is the file's extent,
    # which reaches Pont-Viau across the Rivière des Prairies; held to the agglomeration (montreal.geojson: the island,
    # the villes liées included, which the file covers like the arrondissements), so Laval and Longueuil take none of its cells.
    # 2026-12-10 (owner): Laval, tiled whole, on NRCan's file of the 2017-18 lidar north and east of Montréal ("600017-31
    # Partie NO", Open Government Licence – Canada: every 0.01° square of Laval holds footprints but its eastern farmland,
    # all with heights), held to its census subdivision; before Montréal's row, whose box holds it. Longueuil, of
    # which that file holds four fifths, is on the metropolitan lidar of 2023 and 2024 since 2026-12-31 (first rows).
    building_row("Laval", (45.5121, 45.6996), (-73.8902, -73.5291), boundary=boundary("laval"),
                 fetch=geopackage(NRCAN_QC_PARTIE_NO, "heightmax")),
    building_row("Montréal", (45.3933, 45.7044), (-73.9762, -73.4732), boundary=boundary("montreal"),
                 fetch=geopackage(NRCAN_MONTREAL, "heightmax")),
    # Ottawa (2026-12-06): NRCan's Ottawa–Gatineau 2020 file (the municipal lidar of April–May 2020, Open Government
    # Licence – Canada), heightmax on all 304,860 footprints. Held to the City (ottawa.geojson): Gatineau stays OSM.
    building_row("Ottawa", (45.1159, 45.5247), (-76.184, -75.337), boundary=boundary("ottawa"),
                 fetch=geopackage(NRCAN_OTTAWA, "heightmax")),
    # Bogotá: IDECA's Construcción (UAECD, CC BY 4.0; 2.4 M footprints, refreshed monthly, 2,000 a page): CONNPISOS
    # floors × 3 m, 0 floors (9 of 261 at Zona T) the flagged guess; CONALTURA is not a height. The box is the layer's
    # extent, the Distrito Capital.
    building_row("Bogotá", (3.8214, 4.8324), (-74.3934, -73.9939), lambda r: footprints(arcgis(
        "https://serviciosgis.catastrobogota.gov.co/arcgis/rest/services/catastro/construccion/MapServer/0", r, ["CONNPISOS"]),
        lambda p: from_floors(number(p.get("CONNPISOS"))))),
    # Rio de Janeiro (2026-12-06): the Prefeitura's (IPP) Edificações 2013, the 1:2,000 restitution (CC BY 4.0), ALTURA in
    # metres (Centro's 1 km: 3,254 footprints, median 13.8 m, max 149 m). Towers built since 2013 are missing.
    building_row("Rio de Janeiro", (-23.0827, -22.746), (-43.7963, -43.099), boundary=boundary("rio-de-janeiro"), fetch=lambda r: footprints(arcgis(
        "https://services5.arcgis.com/mgrvZxGU0bSJbVld/arcgis/rest/services/Quadras_Lotes_Edificacoes/FeatureServer/0", r,
        ["ALTURA"], oid="FID"), lambda p: number(p.get("ALTURA")))),
    # Wired 2026-10-05 (the heights survey of 2026-10-04). MLIT's Project PLATEAU 3D都市モデル, the 2025 editions (PLATEAU site
    # policy: PDL 1.0, CC BY-compatible, commercial use allowed; the credit names the model and says it was processed):
    # bldg:measuredHeight, metres (lidar 2021 in Tokyo, 2017 in Osaka), on the LoD2 ground surface, else the LoD0 footprint or
    # roof edge (plateau_buildings). Each box is the city's tiled area (cities.json), no other tiled city near it; widened on
    # 2026-10-11 from the going-out core to the whole city and the old core's cells (cities.json's boundary, which holds the
    # build). Tokyo: the 23 wards' files (688 meshes, 35.517–35.825 N, 139.5625–139.925 E), which cover the wards whole.
    # Osaka: 大阪市's (270 meshes, 34.583–34.775 N, 135.375–135.6 E); its land west of 135.375 E (about 1 km² of
    # Konohana-ku) and the old core's cells past the city line (Higashiōsaka, Moriguchi) have no file and fall to OSM.
    # Yokohama and Kawasaki (2026-12-15, the rows below Osaka's) come before Tokyo's box, which reaches into both; each also
    # reads its tiled neighbours' files, for a cell across the line (Ōta 13111, Setagaya 13112).
    building_row("Yokohama", (35.3127, 35.593), (139.4648, 139.7254), plateau(["14100", "14130"]), boundary=boundary("yokohama")),
    building_row("Kawasaki", (35.4692, 35.6429), (139.4489, 139.7965), plateau(["14130", "14100", "13111", "13112"]),
                 boundary=boundary("kawasaki")),
    building_row("Tokyo", (35.5209, 35.8175), (139.5629, 139.9189), plateau([f"131{k:02d}" for k in range(1, 24)])),
    building_row("Osaka", (34.5861, 34.7689), (135.3434, 135.602), plateau(["27100"])),
    # 2026-12-15: ten more cities, each tiled whole (Yokohama's and Kawasaki's rows above Tokyo's), on PLATEAU's latest
    # edition of each designated city's code (Yokohama 2024, Kawasaki 2022, Saitama 2025, Nagoya 2022, Kyoto 2025,
    # Hiroshima 2024, Fukuoka 2024, Kitakyushu 2020, Sendai 2024, Sapporo 2020), each held to its outline (e-Stat's 2020
    # census small areas less their water areas, dissolved). Every file parsed, its city hall's mesh read heights for all.
    building_row("Saitama", (35.8286, 36.0025), (139.5402, 139.7574), plateau(["11100"]), boundary=boundary("saitama")),
    building_row("Nagoya", (35.0339, 35.2605), (136.7918, 137.061), plateau(["23100"]), boundary=boundary("nagoya")),
    building_row("Kyoto", (34.8752, 35.3213), (135.5591, 135.8787), plateau(["26100"]), boundary=boundary("kyoto")),
    building_row("Hiroshima", (34.2967, 34.6147), (132.1785, 132.694), plateau(["34100"]), boundary=boundary("hiroshima")),
    building_row("Fukuoka", (33.4257, 33.8742), (130.0329, 130.495), plateau(["40130"]), boundary=boundary("fukuoka")),
    building_row("Kitakyushu", (33.7212, 34.0219), (130.6734, 131.0389), plateau(["40100"]), boundary=boundary("kitakyushu")),
    building_row("Sendai", (38.1743, 38.4547), (140.4689, 141.0466), plateau(["04100"]), boundary=boundary("sendai")),
    building_row("Sapporo", (42.7807, 43.19), (140.9904, 141.5055), plateau(["01100"]), boundary=boundary("sapporo")),
    # 2026-12-16: ten more, each tiled whole and held to its e-Stat outline, the same way, on PLATEAU's latest edition
    # (Chiba 2024, Sagamihara 2024, Shizuoka 2023, Hamamatsu 2023, Niigata 2023, Kanazawa 2024, Okayama 2025,
    # Matsuyama 2020, Utsunomiya 2023, Naha 2020). Chiba's 2024 edition covers Chūō-ku only (65 meshes, 29 % of the people):
    # the other wards fall to OSM. Shizuoka and Hamamatsu (1,405 and 1,553 km², mostly mountains) are held to their built-up
    # area instead: e-Stat's 2020 Densely Inhabited Districts with a 400 m disk around each going-out cell, inside the city
    # (106 and 95 km²; Hamamatsu's 33 going-out cells outside its DIDs kept). No tiled neighbour borders any of them. Kagoshima is in no PLATEAU edition and has no
    # other open heights, Kumamoto has 49 going-out cells (the survey floor is 50): neither tiled.
    building_row("Chiba", (35.4935, 35.7141), (140.0182, 140.3032), plateau(["12100"]), boundary=boundary("chiba")),
    building_row("Sagamihara", (35.4746, 35.6731), (139.066, 139.4585), plateau(["14150"]), boundary=boundary("sagamihara")),
    building_row("Shizuoka", (34.9112, 35.1331), (138.3248, 138.6281), plateau(["22100"]), boundary=boundary("shizuoka")),
    building_row("Hamamatsu", (34.6783, 34.8132), (137.5902, 137.8058), plateau(["22130"]), boundary=boundary("hamamatsu")),
    building_row("Niigata", (37.6785, 38.0016), (138.7843, 139.267), plateau(["15100"]), boundary=boundary("niigata")),
    building_row("Kanazawa", (36.3381, 36.674), (136.557, 136.8173), plateau(["17201"]), boundary=boundary("kanazawa")),
    building_row("Okayama", (34.5183, 34.949), (133.7395, 134.123), plateau(["33100"]), boundary=boundary("okayama")),
    building_row("Matsuyama", (33.6873, 34.0738), (132.4909, 132.9268), plateau(["38201"]), boundary=boundary("matsuyama")),
    building_row("Utsunomiya", (36.4639, 36.7301), (139.7421, 140.011), plateau(["09201"]), boundary=boundary("utsunomiya")),
    building_row("Naha", (26.1763, 26.2462), (127.6365, 127.739), plateau(["47201"]), boundary=boundary("naha")),
    # Kobe (2026-12-15) is in no PLATEAU edition: Hyogo Prefecture's 2010–2018 laser survey (CC BY 4.0), DSM minus DEM at 1 m
    # on OSM's footprints (buildings_measured.kobe). City Hall's tower reads 131.3 m (132 m built), Port Tower 97.0 (108).
    building_row("Kobe", (34.6241, 34.8907), (134.9099, 135.3043), boundary=boundary("kobe"), combine="metres", fetch=kobe),
    # Wired 2026-11-24 (the heights survey of that day). Palermo: the Comune's Carta Tecnica Comunale, Unità volumetriche
    # (CC BY 4.0; 2021; RDN2008 / UTM 33N), 100,432 volumes: ALTEZZA, metres from the volume's foot to its eaves (the
    # Teatro Massimo's 46.6, the Palazzo dei Normanni's tower 41.0). Three volumes of under 100 m² read 93, 127.5 and
    # 204.1 m, over the city's tallest (71.1): over 80 is the flagged guess. The box is the city's tiled area (cities.json),
    # held to the Comune (palermo.geojson): the neighbouring comuni take the rows below or stay OSM.
    # 2026-12-12 (owner): ten of the eleven comuni beside Palermo tiled whole, on Regione Siciliana's DBTRS (sitr_dbtrs,
    # 3,000–14,000 volumes each), each its own row held to its outline (ISTAT, CC BY 4.0) and named for its own credit,
    # before Palermo's, whose box reaches into most of them. Units of 5–160 m² read 90–257 m there (quota errors; the
    # tallest plausible 36–42 m): over 45 is the flagged guess. Monreale's town is outside the survey: OSM.
    *(building_row(name, lat, lon, boundary=boundary(slug), fetch=palermo_ring) for name, slug, lat, lon in (
        ("Bagheria", "bagheria", (38.0353, 38.1197), (13.4648, 13.5331)),
        ("Carini", "carini", (38.0762, 38.187), (13.0802, 13.2314)),
        ("Misilmeri", "misilmeri", (37.9529, 38.0865), (13.374, 13.4905)),
        ("Villabate", "villabate", (38.0645, 38.0923), (13.4299, 13.4554)),
        ("Ficarazzi", "ficarazzi", (38.0801, 38.1001), (13.45, 13.481)),
        ("Capaci", "capaci", (38.1463, 38.1864), (13.2238, 13.2543)),
        ("Belmonte Mezzagno", "belmonte-mezzagno", (38.0024, 38.0721), (13.349, 13.429)),
        ("Altofonte", "altofonte", (37.9919, 38.067), (13.2696, 13.3586)),
        ("Isola delle Femmine", "isola-delle-femmine", (38.1771, 38.2127), (13.2337, 13.2591)),
        ("Torretta", "torretta", (38.1, 38.1996), (13.2045, 13.276)))),
    building_row("Palermo", (38.0499, 38.2246), (13.2422, 13.4521), boundary=boundary("palermo"),
                 fetch=shapefile(PALERMO_CTC, "VOLUMETRIE_7792", "palermo", ("ALTEZZA",),
                                 lambda p, f: p["ALTEZZA"] if p["ALTEZZA"] and p["ALTEZZA"] <= 80 else None)),
    # Wired 2026-10-05 (the heights survey of 2026-10-04): three zipped Shapefiles (shapefile()), each box the city's
    # tiled area (cities.json), held to the municipality its file covers. Buenos Aires: Tejido Urbano (Subsecretaría de
    # Planeamiento, data to 2021, CC BY 2.5 AR; WGS84): altura, metres, on all 1,386,616 volumes; two read 280 and
    # 830 m, over the city's tallest (Alvear Tower, 235 m): over 250 is the flagged guess. Held to CABA's perimetro
    # (CC BY 2.5 AR): Vicente López and the partidos past General Paz stay OSM. Both boxes widened on 2026-10-11 to the
    # whole city's (cities.json, buenos-aires-whole and milan-whole), which each file covers; still held to the municipality.
    building_row("Buenos Aires", (-34.7059, -34.5265), (-58.5315, -58.3351), boundary=boundary("buenos-aires"),
                 fetch=shapefile(BUENOS_AIRES_TEJIDO, "tejido", "buenos-aires", ("altura",),
                                 lambda p, f: p["altura"] if p["altura"] and p["altura"] <= 250 else None)),
    # Milan: the Comune's DBT 2020 (CC BY 4.0; RDN2008 / UTM 32N), 237,743 unità volumetriche (dbt_height). Held to the
    # Comune's confine (CC BY 4.0): Sesto San Giovanni, Bresso, Corsico and the rest of the box stay OSM.
    building_row("Milan", (45.3867, 45.546), (9.0408, 9.2782), boundary=boundary("milan"),
                 fetch=shapefile(MILAN_DBT, "UN_VOL", "milan", DBT_FIELDS, dbt_height)),
    # Rome: Regione Lazio's DBGT 2020 for Roma (ETRS89 / UTM 33N; 386,769 volumes, 78 % surveyed 2003, the rest 2014 and
    # 2023; the licence asks that the source be named), the same rule. Monuments drawn as other classes (the Colosseum)
    # are not volumes. Held to Roma Capitale (ISTAT's 2025 limits, CC BY 4.0): the Vatican, which the file leaves out,
    # stays OSM.
    building_row("Rome", (41.6556, 42.1411), (12.2344, 12.8558), boundary=boundary("rome"),
                 fetch=shapefile(LAZIO_DBGT, "UN_VOL", "rome", DBT_FIELDS, dbt_height, headers=lazio_token)),
    # Queensland (2026-12-08): the State's generated building outlines (queensland, above), measured, in place of
    # Overture's estimates for Logan City and Brisbane; each held to its boundary (the tiled area's), Logan City's
    # before Brisbane's box, which holds it.
    building_row("Logan City", (-27.8338, -27.5873), (152.9337, 153.2338), queensland, boundary=boundary("logan")),
    building_row("Brisbane", (-27.6603, -27.022), (152.6796, 153.4683), queensland, boundary=boundary("brisbane")),
    building_row("Gold Coast", (-28.1777, -27.7254), (153.1938, 153.552), queensland, boundary=boundary("gold-coast")),
    # Cairns (2026-12-18, owner): the same outlines (the Cairns 2024 project), held to its built-up area (ABS Urban Centre
    # Cairns in the Cairns LGA, ASGS 2021).
    building_row("Cairns", (-17.0387, -16.7223), (145.6504, 145.7835), queensland, boundary=boundary("cairns")),
    # Sunshine Coast (2026-12-21, owner): the same outlines (the Sunshine Coast 2022 project), held to its built-up area (ABS
    # Urban Centre Sunshine Coast, ASGS 2021, Caloundra to Noosa).
    building_row("Sunshine Coast", (-26.8534, -26.3596), (152.974, 153.1514), queensland, boundary=boundary("sunshine-coast")),
    # Bangkok: on OSM. The BMA's server (cpudgiapp.bangkok.go.th) resets every connection, from GitHub and elsewhere,
    # since 2026-12-08; Overture's estimates gave no cell a height (run 49517644686, 2026-12-15, so its row went); not
    # Google's raster (owner, 2026-12-08: it reads Bangkok's towers low). The BMA's row returns when its server answers: the City Planning
    # and Urban Development Department's CPUD Basemap 2568, อาคาร (buildings; no licence stated by the publisher, credited
    # to it), its own footprints, BL_HEIGHT metres above ground, only BL_HEIGHT asked (the layer's other fields name
    # residents and addresses), Mahanakhon 313.9 m (314 m):
    #   building_row("Bangkok", (13.4933, 13.9552), (100.3278, 100.9386), boundary=boundary("bangkok"), fetch=lambda r: footprints(arcgis(
    #       "https://cpudgiapp.bangkok.go.th/arcgis/rest/services/Basemap_Service/CPUD_Basemap_2568/MapServer/5", r,
    #       ["BL_HEIGHT"]), lambda p: number(p.get("BL_HEIGHT")))),
    # Jakarta (2026-12-08, partial): Pemprov DKI Jakarta's Master Bangunan (no licence stated by the publisher, credited
    # to it), JMLLNT floors × 3 m on the ~11,000 of its 1.74 M buildings that have a count (Indonesia One: 58 floors,
    # 174 m). Only those, and only JMLLNT, are asked. "floors", as Oakland's: OSM's `height` and `building:levels` stay,
    # a count fills only what OSM leaves to the guess.
    building_row("Jakarta", (-6.3745, -6.074), (106.6855, 106.974), boundary=boundary("jakarta"), combine="floors", fetch=lambda r: footprints(arcgis(
        "https://tataruang.jakarta.go.id/server/rest/services/Master_Bangunan/Master_Bangunan_View/FeatureServer/0", r,
        ["JMLLNT"], where="JMLLNT>0"), lambda p: from_floors(number(p.get("JMLLNT"))), guess=False)),
    # Wired 2026-12-07: Overture's estimated heights (estimated_row) for the grade-C cities where at least 40 % of the
    # buildings in a 1 km box at the centre take a height from a source other than OSM (Overture 2026-11-18.0): Mesa 98 %
    # (Microsoft's ML estimates and USGS lidar), Fresno 85 %, Logan City 82 %, Lexington 66 %, Albuquerque 65 %, Brisbane
    # 59 %, Canberra 42 % (Microsoft's). Each box is the city's tiled areas' (cities.json), Brisbane's held to its
    # boundary; Logan City's before Brisbane's box, which holds it. Logan City and Canberra span their whole built-up
    # area since 2026-12-08, each held to its boundary. Mesa, Fresno, Lexington and Albuquerque left this list the same day for
    # USGS 3DEP's measured point clouds (point_cloud rows above), which a city's measured heights outrank; Logan City and
    # Brisbane the same day for Queensland's measured outlines (above).
    estimated_row("Canberra", (-35.4755, -35.1587), (148.992, 149.1921), boundary=boundary("canberra")),
    # Greater Sydney (2026-12-31): the councils around the City of Sydney's tiles, each held to its outline (NSW Spatial
    # Services), then Sydney's own box. OSM draws a third of the buildings there (4,500 of 52,000 in Cumberland), so
    # Overture's outlines are added, most with an estimated height. No open measured source: NSW's lidar is in a
    # requester-pays bucket, Geoscape's Buildings are licensed.
    estimated_row("Parramatta", (-33.857, -33.757), (150.9475, 151.0984), boundary=boundary("parramatta"), footprints=osm_and_overture),
    estimated_row("Blacktown", (-33.8341, -33.6463), (150.7596, 150.9654), boundary=boundary("blacktown"), footprints=osm_and_overture),
    estimated_row("Cumberland", (-33.8883, -33.7852), (150.9124, 151.0706), boundary=boundary("cumberland"), footprints=osm_and_overture),
    estimated_row("Fairfield", (-33.9143, -33.8207), (150.8114, 150.9906), boundary=boundary("fairfield"), footprints=osm_and_overture),
    estimated_row("Canterbury-Bankstown", (-33.9838, -33.8639), (150.966, 151.1553), boundary=boundary("canterbury-bankstown"), footprints=osm_and_overture),
    estimated_row("Strathfield", (-33.9096, -33.8499), (151.0569, 151.0947), boundary=boundary("strathfield"), footprints=osm_and_overture),
    estimated_row("Burwood", (-33.9037, -33.867), (151.0889, 151.1207), boundary=boundary("burwood"), footprints=osm_and_overture),
    estimated_row("Canada Bay", (-33.8742, -33.8228), (151.078, 151.1648), boundary=boundary("canada-bay"), footprints=osm_and_overture),
    estimated_row("Inner West", (-33.9338, -33.8459), (151.1123, 151.1966), boundary=boundary("inner-west"), footprints=osm_and_overture),
    estimated_row("Georges River", (-34.0079, -33.9388), (151.0328, 151.1381), boundary=boundary("georges-river"), footprints=osm_and_overture),
    estimated_row("Bayside (New South Wales)", (-34.0102, -33.9192), (151.1007, 151.2317), boundary=boundary("bayside-nsw"), footprints=osm_and_overture),
    estimated_row("Randwick", (-34.0015, -33.8894), (151.2071, 151.272), boundary=boundary("randwick"), footprints=osm_and_overture),
    estimated_row("Sutherland Shire", (-34.1724, -33.9712), (150.9222, 151.2323), boundary=boundary("sutherland-shire"), footprints=osm_and_overture),
    estimated_row("Northern Beaches", (-33.8239, -33.5717), (151.1605, 151.3439), boundary=boundary("northern-beaches"), footprints=osm_and_overture),
    estimated_row("Mosman", (-33.8534, -33.8033), (151.2283, 151.2689), boundary=boundary("mosman"), footprints=osm_and_overture),
    estimated_row("Willoughby", (-33.8248, -33.7785), (151.1434, 151.233), boundary=boundary("willoughby"), footprints=osm_and_overture),
    estimated_row("Lane Cove", (-33.8434, -33.803), (151.1421, 151.1983), boundary=boundary("lane-cove"), footprints=osm_and_overture),
    estimated_row("Ryde", (-33.8417, -33.7611), (151.065, 151.1588), boundary=boundary("ryde"), footprints=osm_and_overture),
    estimated_row("Ku-ring-gai", (-33.7945, -33.6599), (151.0897, 151.2075), boundary=boundary("ku-ring-gai"), footprints=osm_and_overture),
    estimated_row("Hornsby", (-33.7655, -33.3792), (150.9719, 151.2848), boundary=boundary("hornsby"), footprints=osm_and_overture),
    estimated_row("The Hills", (-33.7743, -33.377), (150.8695, 151.05), boundary=boundary("the-hills"), footprints=osm_and_overture),
    estimated_row("Liverpool (New South Wales)", (-34.0411, -33.8639), (150.6177, 150.994), boundary=boundary("liverpool-nsw"), footprints=osm_and_overture),
    estimated_row("Campbelltown", (-34.1897, -33.9582), (150.7371, 150.9409), boundary=boundary("campbelltown"), footprints=osm_and_overture),
    estimated_row("Camden", (-34.0934, -33.9388), (150.6278, 150.8226), boundary=boundary("camden-nsw"), footprints=osm_and_overture),
    estimated_row("Penrith", (-33.8832, -33.6122), (150.5883, 150.8235), boundary=boundary("penrith"), footprints=osm_and_overture),
    estimated_row("Sydney", (-33.937, -33.818), (151.1274, 151.285), footprints=osm_and_overture),
    # Wollongong (2026-12-16, owner): 46 % of a 1 km box at its centre (Microsoft's), held to its built-up area (ABS Urban
    # Centre Wollongong in the City of Wollongong, ASGS 2021). Hobart's 21 % stays OSM's.
    estimated_row("Wollongong", (-34.553, -34.2513), (150.7439, 150.9739), boundary=boundary("wollongong")),
    # Greater Melbourne around the Cities of Melbourne and Yarra (2026-12-31): no open official heights found; each held to
    # its outline (Vicmap Admin, CC BY 4.0; the nine largest less the land outside the urban growth boundary).
    estimated_row("Port Phillip", (-37.8918, -37.8258), (144.9124, 145.0106), boundary=boundary("port-phillip")),
    estimated_row("Stonnington", (-37.893, -37.8296), (144.9833, 145.0922), boundary=boundary("stonnington")),
    estimated_row("Merri-bek", (-37.7803, -37.6908), (144.8861, 144.9887), boundary=boundary("merri-bek")),
    estimated_row("Darebin", (-37.7857, -37.6909), (144.9703, 145.0755), boundary=boundary("darebin")),
    estimated_row("Maribyrnong", (-37.827, -37.7558), (144.8391, 144.9165), boundary=boundary("maribyrnong")),
    estimated_row("Moonee Valley", (-37.7897, -37.7092), (144.8461, 144.9404), boundary=boundary("moonee-valley")),
    estimated_row("Boroondara", (-37.876, -37.7768), (144.9992, 145.1067), boundary=boundary("boroondara")),
    estimated_row("Glen Eira", (-37.9387, -37.8602), (144.9967, 145.0852), boundary=boundary("glen-eira")),
    estimated_row("Bayside", (-37.9967, -37.8832), (144.9826, 145.0553), boundary=boundary("bayside")),
    estimated_row("Monash", (-37.9403, -37.8533), (145.0741, 145.2202), boundary=boundary("monash")),
    estimated_row("Whitehorse", (-37.8652, -37.7923), (145.0951, 145.2136), boundary=boundary("whitehorse")),
    estimated_row("Hobsons Bay", (-37.9001, -37.8138), (144.7514, 144.9156), boundary=boundary("hobsons-bay")),
    estimated_row("Kingston (Victoria)", (-38.0851, -37.9239), (145.0343, 145.1563), boundary=boundary("kingston-vic")),
    estimated_row("Manningham", (-37.8119, -37.7024), (145.0672, 145.294), boundary=boundary("manningham")),
    estimated_row("Banyule", (-37.7851, -37.6826), (145.0278, 145.1438), boundary=boundary("banyule")),
    estimated_row("Brimbank", (-37.8229, -37.6629), (144.7443, 144.8885), boundary=boundary("brimbank")),
    estimated_row("Maroondah", (-37.844, -37.7618), (145.2133, 145.3188), boundary=boundary("maroondah")),
    estimated_row("Knox", (-37.964, -37.8329), (145.1908, 145.3477), boundary=boundary("knox")),
    estimated_row("Greater Dandenong", (-38.0775, -37.9246), (145.129, 145.2521), boundary=boundary("greater-dandenong")),
    estimated_row("Frankston", (-38.2006, -38.0674), (145.06, 145.2394), boundary=boundary("frankston")),
    estimated_row("Wyndham", (-37.9773, -37.7992), (144.5625, 144.8275), boundary=boundary("wyndham")),
    estimated_row("Casey", (-38.2498, -37.9491), (145.2265, 145.4317), boundary=boundary("casey")),
    estimated_row("Hume", (-37.7124, -37.5044), (144.6708, 144.9778), boundary=boundary("hume")),
    estimated_row("Whittlesea", (-37.7, -37.4421), (144.9464, 145.1469), boundary=boundary("whittlesea")),
    estimated_row("Melton", (-37.8105, -37.5965), (144.5196, 144.7681), boundary=boundary("melton")),
    estimated_row("Mornington Peninsula", (-38.4871, -38.1624), (144.6985, 145.2631), boundary=boundary("mornington-peninsula")),
    estimated_row("Cardinia", (-38.2817, -37.9354), (145.3641, 145.7426), boundary=boundary("cardinia")),
    estimated_row("Nillumbik", (-37.7418, -37.5145), (145.0677, 145.2825), boundary=boundary("nillumbik")),
    estimated_row("Yarra Ranges", (-37.93, -37.5249), (145.2895, 146.145), boundary=boundary("yarra-ranges")),
    # 2026-12-16 (owner): Venice, Verona and Padua, each tiled whole, on Overture's estimates: the Regione del Veneto's
    # buildings (Edifici del Veneto, the WFS of idt2-geoserver.regione.veneto.it) did not answer on 2026-12-16 (port 443
    # closed). Venice is the whole comune, its lagoon included: a cell with no venue gets no building tile. Each held to
    # its comune (ISTAT, Confini delle unità amministrative a fini statistici al 1° gennaio 2025, CC BY 4.0).
    estimated_row("Venice", (45.2311, 45.578), (12.1668, 12.5967), boundary=boundary("venice")),
    estimated_row("Verona", (45.3494, 45.5418), (10.8767, 11.1239), boundary=boundary("verona")),
    estimated_row("Padua", (45.34, 45.4576), (11.8054, 11.9761), boundary=boundary("padua")),
    # 2026-12-18 (owner): Brescia, Modena, Pisa, Livorno, Trento and Cagliari, each tiled whole, on Overture's estimates
    # until their official heights are wired: Regione Lombardia's DBTR withholds its outlines from queries (Brescia);
    # Emilia-Romagna's DBTR answers no geometry and Modena's servers refuse the connection; Tuscany's 2008 lidar (Pisa)
    # and Sardinia's 2008 coastal lidar (Cagliari) are zipped grids per sheet, Trento's 2014 lidar a queued download, not
    # read yet; Livorno's DBT gives absolute eaves only. Each held to its comune (ISTAT 2025, as above; Livorno's
    # mainland).
    estimated_row("Brescia", (45.4814, 45.5901), (10.1473, 10.3), boundary=boundary("brescia")),
    estimated_row("Modena", (44.5629, 44.7425), (10.7819, 11.011), boundary=boundary("modena")),
    estimated_row("Pisa", (43.5812, 43.7517), (10.2681, 10.4558), boundary=boundary("pisa")),
    estimated_row("Livorno", (43.4465, 43.596), (10.2904, 10.4195), boundary=boundary("livorno")),
    estimated_row("Trento", (45.9757, 46.1522), (11.0214, 11.1939), boundary=boundary("trento")),
    estimated_row("Cagliari", (39.1571, 39.2829), (9.0107, 9.1821), boundary=boundary("cagliari")),
    # Wired 2026-12-07: Google's Open Buildings 2.5D Temporal (google_row) for the grade-C cities where Overture gives no
    # height from a source other than OSM and Google's raster covers the city. Each reads a height for at least 40 % of
    # OSM's footprints in a 1 km box at its centre (2023 rasters): Panama City, San Luis Potosí, Toluca, Cancún 100 %;
    # Cairo, Mexico City, Puebla, Xalapa de Enríquez, Guatemala City, Tegucigalpa, Santo Domingo 99 %; Manila, Mazatlán
    # 98 %; Kinshasa, Kolkata, Mumbai, Lima 97 %; Singapore, Ho Chi Minh City, Mérida 96 %; Zapopan 95 %;
    # Bangalore 94 %; Managua 93 %; Tijuana 88 %; Delhi 87 %. The 45 grade-C cities still on OSM
    # lie outside Google's coverage (Europe, Israel and Palestine, Ukraine, Turkey, Dubai, Seoul, Taipei, Australia).
    # Jakarta, Bangkok and Kuala Lumpur are left out (owner, 2026-12-08): Google reads their towers 19-30 m low against
    # OSM's tagged heights, worse than OSM's levels alone. Jakarta has the DKI's floor counts since the same day, and Bangkok
    # Overture's estimates while the BMA's server is down (rows above, which win: the first row holding a cell takes it).
    # Each box is the city's tiled areas' (cities.json), held to its boundary where cities.json gives one; the ten
    # Mexican, Central American and Vietnamese rows whose city became its whole built-up area (2026-12-08) with it.
    google_row("Kinshasa", (-4.6489, -4.112), (15.1298, 15.7155), boundary=boundary("kinshasa")),
    google_row("Cairo", (29.754, 30.1965), (31.21, 31.7681), boundary=boundary("cairo")),   # the whole city since 2026-12-08
    google_row("Kolkata", (22.4335, 22.6326), (88.2421, 88.459), boundary=boundary("kolkata")),
    google_row("Mumbai", (18.8921, 19.2695), (72.776, 72.9816), boundary=boundary("mumbai")),
    google_row("Bangalore", (12.8334, 13.1427), (77.4598, 77.7841), boundary=boundary("bangalore")),
    google_row("Lima", (-12.3126, -11.68), (-77.1883, -76.6466), boundary=boundary("lima")),
    google_row("Manila", (14.5333, 14.6433), (120.9314, 121.0873)),
    google_row("Delhi", (28.4046, 28.8835), (76.8388, 77.3454), boundary=boundary("delhi")),
    # Singapore (2026-12-21): HDB's floor counts × 3 m on the public housing blocks (buildings_measured.singapore_hdb_height),
    # Google's raster on the rest, both as google_row's ("floors": a mapper's `height` and `building:levels` stay).
    building_row("Singapore", (1.1586, 1.4716), (103.6056, 104.0884), boundary=boundary("singapore"), combine="floors",
                 credit="HDB+GoogleOpenBuildings", fetch=on_osm(lambda o: singapore_hdb_height()(o) or gob_height(o))),
    google_row("Mexico City", (19.1662, 19.583), (-99.3496, -98.9402), boundary=boundary("mexico-city")),
    google_row("Ho Chi Minh City", (10.3758, 11.1496), (106.367, 106.9755), boundary=boundary("ho-chi-minh-city")),
    google_row("San Luis Potosí", (22.0245, 22.2246), (-101.058, -100.8579), boundary=boundary("san-luis-potosi")),
    google_row("Puebla", (19.0362, 19.0502), (-98.2057, -98.1909)),
    google_row("Panama City", (8.9329, 9.1996), (-79.6413, -79.2745), boundary=boundary("panama-city")),
    # 2026-12-10 (owner): Guadalajara and San Pedro Tlaquepaque, each tiled whole, on Zapopan's source, each held to its
    # outline and named for its own credit; before Zapopan's row, whose box overlaps theirs. Checked by cells: every
    # ~200 m cell of both outlines lies in the raster's UTM 13N files, and 16 sampled 1 km chunks hold data throughout.
    google_row("Guadalajara", (20.6037, 20.7527), (-103.4047, -103.2638), boundary=boundary("guadalajara")),
    footprints_row("San Pedro Tlaquepaque", (20.5385, 20.6468), (-103.4578, -103.2393), boundary=boundary("san-pedro-tlaquepaque")),
    # 2026-12-15: OSM's footprints and Overture's (footprints_row): each tiled whole, each held to its outline.
    footprints_row("Tonalá", (20.534, 20.7056), (-103.2868, -103.137), boundary=boundary("tonala")),
    footprints_row("Ciudad Nezahualcoyotl", (19.3662, 19.4988), (-99.068, -98.9658), boundary=boundary("nezahualcoyotl")),
    footprints_row("Naucalpan de Juárez", (19.412, 19.5368), (-99.4141, -99.2068), boundary=boundary("naucalpan")),
    footprints_row("Santiago de Querétaro", (20.5235, 20.9285), (-100.5966, -100.3288), boundary=boundary("queretaro")),
    google_row("Zapopan", (20.5847, 20.833), (-103.558, -103.3162), boundary=boundary("zapopan")),
    google_row("Guatemala City", (14.591, 14.6493), (-90.5202, -90.5058)),
    google_row("Managua", (12.1208, 12.1633), (-86.2788, -86.2595)),
    google_row("Santo Domingo", (18.465, 18.4822), (-69.9469, -69.876)),
    google_row("Tijuana", (32.3912, 32.5558), (-117.1242, -116.7162), boundary=boundary("tijuana")),
    google_row("Toluca", (19.2322, 19.2998), (-99.6625, -99.582)),
    google_row("Mérida", (20.8829, 21.0913), (-89.733, -89.5245), boundary=boundary("merida")),
    google_row("Tegucigalpa", (13.9666, 14.2913), (-87.4246, -87.1162), boundary=boundary("tegucigalpa")),
    google_row("Cancún", (20.8495, 21.2131), (-87.2163, -86.738), boundary=boundary("cancun")),
    google_row("Xalapa de Enríquez", (19.5211, 19.5351), (-96.9306, -96.9158)),
    google_row("Mazatlán", (23.1829, 23.2913), (-106.4686, -106.1995), boundary=boundary("mazatlan")),
    # 2026-12-18 (owner): fifteen Latin American cities, each tiled whole, each held to its outline. Three on their city's
    # own buildings, every footprint replacing OSM's, as Bogotá's (no licence stated by any of the three publishers;
    # credited under the stricter reading). Córdoba: the Municipalidad's Catastro, Edificaciones_v2 (1.1 M parts; the
    # covered ones, tipo_sup CU), plantas × 3 m (Plaza San Martín: 1–24 floors). Mendoza: the Ciudad's Catastro público,
    # Edificaciones (the standing covered ones), edi_plantas × 3 m. Brasília: IDE-DF's Edificação (SEDUH, 2016 survey),
    # vlr_edif_alt_aprox in metres, else qtd_edif_pav × 3 m (Conjunto Nacional: 63–86 m towers).
    building_row("Córdoba (Argentina)", (-31.5251, -31.3073), (-64.3102, -64.056), boundary=boundary("cordoba-ar"),
                 fetch=lambda r: footprints(arcgis(CORDOBA_AR_EDIFICACIONES, r, ["plantas"], "tipo_sup = 'CU'", oid="objectid_1"),
                                            lambda p: from_floors(number(p.get("plantas"))))),
    building_row("Mendoza", (-32.9046, -32.8621), (-68.9583, -68.8173), boundary=boundary("mendoza"),
                 fetch=lambda r: footprints(arcgis(MENDOZA_EDIFICACIONES, r, ["edi_plantas"], "edi_tipo = 'CU' AND edi_baja IS NULL",
                                                   oid="objectid"), lambda p: from_floors(number(p.get("edi_plantas"))))),
    building_row("Brasília", (-15.851, -15.6879), (-47.9533, -47.8185), boundary=boundary("brasilia"),
                 fetch=lambda r: footprints(arcgis(BRASILIA_EDIFICACAO, r, ["vlr_edif_alt_aprox", "qtd_edif_pav"], oid="objectid"),
                                            lambda p: number(p.get("vlr_edif_alt_aprox")) or from_floors(number(p.get("qtd_edif_pav"))))),
    # The other twelve on Google's raster: each reads a height for 89–99 % of OSM's footprints in a 1 km box at its city
    # hall. Where OSM draws under 600 footprints in that box (Valparaíso 437, Viña del Mar 413, Montevideo 281, Medellín
    # 116, Cali 117, Rosario 557, Curitiba 221, Belo
    # Horizonte 133), footprints_row adds Overture's. Medellín's Catastro (numero_pisos, altura)
    # is left out: a sibling layer of the same Alcaldía says its data "no puede ser comercializada o transferida".
    google_row("Santiago", (-33.4867, -33.3642), (-70.6919, -70.4281), boundary=boundary("santiago-cl")),
    footprints_row("Valparaíso", (-33.0811, -33.0185), (-71.6583, -71.5571), boundary=boundary("valparaiso")),
    footprints_row("Viña del Mar", (-33.0669, -32.9459), (-71.5868, -71.4737), boundary=boundary("vina-del-mar")),
    footprints_row("Montevideo", (-34.9381, -34.7018), (-56.4316, -56.0164), boundary=boundary("montevideo")),
    footprints_row("Rosario", (-33.039, -32.8699), (-60.7969, -60.6071), boundary=boundary("rosario")),
    footprints_row("Medellín", (6.1757, 6.3129), (-75.6325, -75.5247), boundary=boundary("medellin")),
    footprints_row("Cali", (3.3318, 3.5059), (-76.5908, -76.4612), boundary=boundary("cali")),
    google_row("Quito", (-0.3663, -0.0493), (-78.6193, -78.4411), boundary=boundary("quito")),
    footprints_row("Curitiba", (-25.6454, -25.3451), (-49.3893, -49.1852), boundary=boundary("curitiba")),
    google_row("Porto Alegre", (-30.2692, -29.9323), (-51.3032, -51.0119), boundary=boundary("porto-alegre")),
    google_row("Florianópolis", (-27.848, -27.2684), (-48.6135, -48.3279), boundary=boundary("florianopolis")),
    footprints_row("Belo Horizonte", (-20.0597, -19.7765), (-44.0633, -43.8572), boundary=boundary("belo-horizonte")),
    # 2026-12-21 (owner: the southern summer first): South American cities, each tiled whole, each held to its outline, on
    # Google's raster. No city publishes open building heights: Salvador's Edificação WFS needs a registration (CPF) and
    # forbids commercial use; Recife's portal and ESIG did not answer. Fortaleza's own heights are in OSM already (the
    # Prefeitura's import: 1,842 of 1,881 footprints at the Paço carry a height), and stay: google_row fills only the rest.
    # Where OSM draws under 600 footprints in the 1 km box at the city hall (Recife 344, Guayaquil 395, Callao 438,
    # Campinas 239, La Plata 133), footprints_row adds Overture's. São Paulo's row is held to its outline since, so its
    # neighbours take their own rows.
    google_row("Salvador", (-13.0173, -12.7335), (-38.6993, -38.3043), boundary=boundary("salvador")),
    google_row("Fortaleza", (-3.8946, -3.692), (-38.6379, -38.4014), boundary=boundary("fortaleza")),
    footprints_row("Recife", (-8.1551, -7.9292), (-35.0167, -34.859), boundary=boundary("recife")),
    google_row("Belém", (-1.48, -1.28), (-48.5201, -48.4), boundary=boundary("belem")),
    footprints_row("Guayaquil", (-2.3, -2.02), (-80.0401, -79.8563), boundary=boundary("guayaquil")),
    google_row("Santa Cruz de la Sierra", (-17.88, -17.7), (-63.26, -63.08), boundary=boundary("santa-cruz-bo")),
    google_row("Arequipa", (-16.48, -16.32), (-71.63, -71.4599), boundary=boundary("arequipa")),
    footprints_row("Callao", (-12.1208, -11.8178), (-77.2516, -77.0767), boundary=boundary("callao")),
    google_row("Asunción", (-25.3812, -25.2188), (-57.6737, -57.5249), boundary=boundary("asuncion")),
    google_row("Cochabamba", (-17.45, -17.3299), (-66.24, -66.1), boundary=boundary("cochabamba")),
    footprints_row("Campinas", (-23.0612, -22.7292), (-47.2468, -46.8153), boundary=boundary("campinas")),
    google_row("São Bernardo do Campo", (-23.8, -23.6409), (-46.652, -46.4799), boundary=boundary("sao-bernardo-do-campo")),
    google_row("Santo André", (-23.72, -23.6057), (-46.5672, -46.4742), boundary=boundary("santo-andre")),
    google_row("Niterói", (-22.9897, -22.8558), (-43.1382, -42.9529), boundary=boundary("niteroi")),
    footprints_row("La Plata", (-35.0201, -34.85), (-58.08, -57.88), boundary=boundary("la-plata")),
    google_row("Concepción", (-36.93, -36.69), (-73.1801, -72.97), boundary=boundary("concepcion-cl")),
]

def login_unset(row):
    """The row's login variables not set (a fork, a local run, the owner's secrets not yet added)."""
    return [k for k in row["login"] or () if not os.environ.get(k, "").strip()]

_passed_over = set()

def usable(row):
    """A row is used unless its login is unset: then the cell gets what it would without the row, said once a run."""
    if not login_unset(row): return True
    if row["city"] not in _passed_over:
        _passed_over.add(row["city"])
        log(f"  {row['city']} buildings: {' and '.join(login_unset(row))} not set, skipping (OSM heights)")
    return False

def building_source(cell):
    city = next((b for b in CITY_BUILDINGS if in_feed(b, cell.lat, cell.lon) and usable(b)), None)
    return city["city"] if city else "IGN" if in_france(cell.lat, cell.lon) else "OSM"

FETCH_BUILDINGS = dict({b["city"]: (lambda r, b=b: combined((b["footprints"] or osm_footprints)(r), b["fetch"](r), b["combine"] == "metres"))
                        if b["combine"] else b["fetch"]
                        for b in CITY_BUILDINGS}, IGN=ign_buildings, OSM=osm_buildings)
COMBINE = {b["city"] for b in CITY_BUILDINGS if b["combine"]}
CREDIT = {b["city"]: b["credit"] or b["city"] for b in CITY_BUILDINGS}
# The cities whose rows read Overture's buildings, alone, after the city's own ("Copenhagen+Overture") or as footprints:
# tiles.yml installs DuckDB for these.
OVERTURE = {b["city"] for b in CITY_BUILDINGS if "Overture" in (b["credit"] or "") or b["footprints"]}

def combined_name(source, heights=True, added=False):
    """What sources/ names a combine row's cell: "<city>+OSM", or "<credit>+OSM" ("Overture+OSM",
    "GoogleOpenBuildings+OSM") where the row's heights reached it, "OvertureFootprints" first where Overture's footprints
    are in it (osm_and_overture); "OSM" where neither."""
    return "+".join(["OvertureFootprints"] * added + [CREDIT[source]] * heights + ["OSM"])

# The sources whose word on a cell is a survey's: every row but the estimated-height ones (a `credit`: Overture's,
# Google's), and IGN. OSM alone is not. The one place that says so: sources/ carries it to the app as "survey".
# A row crediting its own city and an estimate ("Copenhagen+Overture") is a survey's too.
def surveyed(row): return not row["credit"] or row["credit"].startswith(row["city"] + "+")
SURVEY = {n for b in CITY_BUILDINGS if surveyed(b) for n in (b["city"], CREDIT[b["city"]])} | {"IGN"}

def from_survey(name):
    """Whether a sources/ building name ("Berlin", "IGN", "London+OSM"; not "OSM", "Overture+OSM") is a survey's."""
    return name.removesuffix("+OSM") in SURVEY

def next_source(source, cell):
    """A city feed or IGN answering nothing for a cell hands it on; an error does not."""
    if source == "IGN": return "OSM"
    if source == "OSM": return None
    return "IGN" if in_france(cell.lat, cell.lon) else "OSM"
