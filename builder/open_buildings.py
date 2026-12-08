"""Google's Open Buildings 2.5D Temporal: estimated building heights on OSM's footprints, where Overture holds none."""
import array, json, re, urllib.parse
from builder.buildings_measured import cog_corner, cog_window, kept, LIDAR_KEPT, on_osm, raster_height, ranged, VOID
from builder.net import get, SourceError
from builder.projections import wgs84_to_tm

# Google Open Buildings 2.5D Temporal (2026-12-07; owner, B (estimated heights): the second source after Overture's): a
# yearly raster, 2016–2023, of building presence and height over Africa, South Asia, South-East Asia, Latin America and
# the Caribbean, inferred from Sentinel-2 at an effective 4 m, given at 0.5 m. Licence: "CC BY-4.0" or "ODbL v1.0",
# the user's choice; used under CC BY 4.0, with Google's and the Copernicus Sentinel credits (README). On the public
# bucket open-buildings-temporal-data: one manifest a (S2 cell, UTM zone, year), v1/manifests/<token>_EPSG_<epsg>_<date>.json,
# listing its GeoTIFFs (25,000 px squares of 12.5 km in WGS84 / UTM, overlapping; each holds its S2 cell's pixels and
# -99 elsewhere). A file: classic TIFF COG, three float32 bands stored apart (building_fractional_count,
# building_height, building_presence), 512 px DEFLATE tiles with the floating-point predictor, -99 where none.
# Google: "The building height raster should be only used in conjunction with the building presence raster", "pixels
# with low confidence in building presence raster should be masked": a pixel's height counts where its presence is
# GOB_PRESENCE or more (the report's thresholds, Sirko et al. 2023 table 11: 0.34 to 0.45 by region). Heights are capped
# at 100 m. The newest year is read; the grid counts half metres, as Florence's.
GOB_BUCKET = "https://storage.googleapis.com/open-buildings-temporal-data/"
GOB_LIST = "https://storage.googleapis.com/storage/v1/b/open-buildings-temporal-data/o?prefix=v1/manifests/&fields=items(name),nextPageToken&maxResults=1000"
GOB_GRID = (0.5, 3)      # half-metre pixels, three bands
GOB_HEIGHT, GOB_PRESENCE_BAND = 1, 2
GOB_PRESENCE = 0.4       # the presence a pixel's height needs
GOB_NODATA = -99.0
GOB_CHUNK = 2000         # half metres a chunk's side (1 km; ~1–3 MB a file and band)
GOB_HEAD = 65_535        # the bytes a file's tags lie in (its 7,203-tile index takes 58 KB)
_gob, _gob_files = {}, {}

def gob_range(url, start, end): return ranged(url, start, end)

def utm_zone(lat, lon):
    """The WGS84 / UTM zone of a point as its EPSG code (32614: 14 north, 32723: 23 south)."""
    return (32600 if lat >= 0 else 32700) + int((lon + 180) // 6) % 60 + 1

def gob_grid_point(epsg):
    """(lat, lon) → that zone's UTM, in half metres."""
    lon0, south = (epsg % 100) * 6 - 183, epsg >= 32700
    return lambda lat, lon: tuple(2 * v for v in wgs84_to_tm(lat, lon, lon0, false_northing=10_000_000 if south else 0))

def newest_manifests(names, epsg):
    """Of the manifests' names, the newest year's of each S2 cell in the zone."""
    newest = {}
    for name in names:
        m = re.fullmatch(r"v1/manifests/(\w+)_EPSG_(\d+)_(\d{4}_\d\d_\d\d)\.json", name)
        if m and int(m[2]) == epsg and m[3] > newest.get(m[1], ""): newest[m[1]] = m[3]
    return [f"v1/manifests/{token}_EPSG_{epsg}_{date}.json" for token, date in sorted(newest.items())]

def manifest_files(manifest):
    """A manifest's GeoTIFFs: [(url, west, north, width, height)], the corner in half metres, the size in pixels."""
    prefix = manifest["uriPrefix"].replace("gs://open-buildings-temporal-data/", GOB_BUCKET)
    out = []
    for tileset in manifest["tilesets"]:
        for source in tileset["sources"]:
            a, d = source["affineTransform"], source["dimensions"]
            if (a["scaleX"], a["scaleY"]) != (0.5, -0.5): raise SourceError(f"{manifest['name']}: not a 0.5 m grid")
            out.append((prefix + source["uris"][0], round(2 * a["translateX"]), round(2 * a["translateY"]), d["width"], d["height"]))
    return out

def gob_files(epsg):
    """Every GeoTIFF of the zone's newest manifests, read once a run (the bucket's listing, then a ~1 MB manifest each)."""
    if "names" not in _gob_files:
        names, token = [], None
        while True:
            page = get(GOB_LIST + (f"&pageToken={urllib.parse.quote(token)}" if token else ""), parse=json.loads)
            names += [item["name"] for item in page.get("items", [])]
            if not (token := page.get("nextPageToken")): break
        _gob_files["names"] = names
    if epsg not in _gob_files:
        _gob_files[epsg] = [f for name in newest_manifests(_gob_files["names"], epsg)
                            for f in manifest_files(get(GOB_BUCKET + name, parse=json.loads))]
    return _gob_files[epsg]

def presence_masked(heights, presences):
    """A file's heights where its presence is GOB_PRESENCE or more, None where it is lower or has no data; GOB_NODATA
    (left for another file) where the file has none."""
    return [GOB_NODATA if p <= GOB_NODATA else h if p >= GOB_PRESENCE and h > GOB_NODATA else None for h, p in zip(heights, presences)]

def gob_chunk(epsg, e0, n0):
    """Heights above ground in one chunk (south-west corner e0, n0 in the zone's half metres), decimetres, VOID where
    no file has a building: each file the chunk reaches read for its height and presence, the first with data wins."""
    def read():
        c = GOB_CHUNK
        out = [GOB_NODATA] * (c * c)
        for url, west, north, width, height in gob_files(epsg):
            if west >= e0 + c or west + width <= e0 or north <= n0 or north - height >= n0 + c: continue
            if tuple(round(2 * v) for v in cog_corner(url, gob_range, GOB_HEAD, GOB_GRID)) != (west, north):
                raise SourceError(f"{url}: not where its manifest puts it")
            x0, y0 = e0 - west, north - n0 - c
            heights, presences = (cog_window(url, x0, y0, c, gob_range, GOB_HEAD, GOB_NODATA, GOB_GRID, band)
                                  for band in (GOB_HEIGHT, GOB_PRESENCE_BAND))
            for p, h in enumerate(presence_masked(heights, presences)):
                if out[p] == GOB_NODATA: out[p] = h
        return array.array("h", (VOID if h is None or h == GOB_NODATA or h < 0.5 else min(32767, round(h * 10)) for h in out))
    return kept(_gob, (epsg, e0, n0), read, LIDAR_KEPT)

def gob_height(outline):
    """A footprint's height from the raster (raster_height: the 90th percentile of its pixels with a building), in its
    first corner's UTM zone."""
    epsg = utm_zone(outline[0]["latitude"], outline[0]["longitude"])
    return raster_height(outline, gob_grid_point(epsg), GOB_CHUNK, lambda e0, n0: gob_chunk(epsg, e0, n0))

open_buildings = on_osm(gob_height)
