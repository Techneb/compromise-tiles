"""Building heights measured from lidar point clouds (2026-12-07): USGS 3DEP's Entwine Point Tiles for US cities, NYU's
2015 survey of central Dublin. Each is gridded at 1 m into a chunk of heights above ground (decimetres, VOID where
none), as buildings_measured's rasters are, and read on OSM's footprints by raster_height (its 90th percentile, its
4-pixel and 2 m rules). numpy, laspy and lazrs are in requirements.txt: this module is imported only when one of its
rows is built (buildings_table.point_cloud)."""
import array, concurrent.futures, functools, io, json, math, os, re, shutil, tempfile, warnings, zipfile
import numpy as np
import laspy
from builder.buildings_measured import kept, LIDAR_KEPT, on_osm, raster_height, VOID
from builder.net import get, log, Ranged, SourceError
from builder.projections import helmert, tm_constants, to_tm, WGS84_ELLIPSOID

NOISE = (7,)          # ASPRS low noise; not high noise (18), which Minneapolis's 2022 survey gives the IDS Center's roof
GROUND = 2            # ASPRS ground
NEAR = 10             # percentile of the cells around taken as the ground where the classes do not say
WEB_MERCATOR = 6_378_137.0
READ = laspy.DecompressionSelection.XY_RETURNS_CHANNEL | laspy.DecompressionSelection.Z | laspy.DecompressionSelection.CLASSIFICATION

# A chunk's grid: the 1 m pixels' highest first return (the surface), row 0 north, and the elevations that may be the
# ground by cell × cell square (every `every`-th of them), gathered a batch of points at a time so a 90-million-point
# tile never sits in memory whole.
class Raster:
    def __init__(self, e0, n0, size, cell, every=1):
        self.e0, self.n0, self.size, self.cell, self.every = e0, n0, size, cell, every
        self.surface = np.full(size * size, -np.inf, np.float32)
        self.ground = []   # (cell index, elevation) arrays, a batch each

    def add(self, x, y, z, first, ground):
        """Points in grid metres: `first` marks the first returns (the surface), `ground` those that may be the ground."""
        col, row = np.floor(x - self.e0).astype(np.int64), self.size - 1 - np.floor(y - self.n0).astype(np.int64)
        inside = (col >= 0) & (col < self.size) & (row >= 0) & (row < self.size)
        top = inside & first
        keep_max(self.surface, row[top] * self.size + col[top], z[top])
        low = np.flatnonzero(inside & ground)[::self.every]
        self.ground.append((row[low] // self.cell * (self.size // self.cell) + col[low] // self.cell, z[low].astype(np.float32)))

    def ground_cells(self, q):
        """Each cell's q-th percentile of its ground elevations (nearest rank), NaN where it has none."""
        across = self.size // self.cell
        index, z = (np.concatenate([g[i] for g in self.ground]) if self.ground else np.zeros(0) for i in (0, 1))
        out = np.full(across * across, np.nan)
        if len(z):
            order = np.lexsort((z, index))
            index, z = index[order], z[order]
            cells, starts, counts = np.unique(index, return_index=True, return_counts=True)
            out[cells] = z[starts + np.floor((counts - 1) * q / 100).astype(np.int64)]
        return out.reshape(across, across)

def keep_max(grid, index, values):
    """grid[i] = max(grid[i], every value at i). Sorted ascending, the last write to a pixel is its highest value."""
    order = np.argsort(values, kind="stable")
    grid[index[order]] = np.maximum(grid[index[order]], values[order])

def neighbours(cells):
    """The 8 neighbours of every cell, NaN past the edge."""
    padded = np.pad(cells, 1, constant_values=np.nan)
    h, w = cells.shape
    return [padded[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]

def filled(cells):
    """Every NaN cell given the mean of its known neighbours, ring by ring inward: the ground under a building is the
    ground around it. All NaN stays all NaN."""
    cells = cells.copy()
    while np.isnan(cells).any():
        around = np.stack(neighbours(cells))
        known = np.isfinite(around).sum(axis=0)
        fill = np.isnan(cells) & (known > 0)
        if not fill.any(): break
        cells[fill] = (np.nansum(around, axis=0)[fill] / known[fill])
    return cells

def low_near(cells, reach, q):
    """Each cell's q-th percentile of the known cells within `reach` each way, then the gaps filled: the ground where
    the survey classified none, the low end of the surface around (a roof wider than the window reads as ground). Not
    the lowest: one cell of reflections under the ground would sink the ground for 60 m around."""
    padded = np.pad(cells, reach, constant_values=np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(padded, (2 * reach + 1, 2 * reach + 1))
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)   # an all-NaN window is NaN, filled below
        return filled(np.nanpercentile(windows, q, axis=(2, 3)))

def decimetres(surface, ground):
    """Heights above ground as a chunk: array('h') of decimetres, VOID where either is missing or within 0.5 m."""
    h = surface - ground
    ok = np.isfinite(h) & (np.abs(h) >= 0.5)
    out = np.where(ok, np.clip(np.round(np.where(ok, h, 0) * 10), -32767, 32767), VOID).astype(np.int16)
    return array.array("h", out.tobytes())

def heights(raster, q, reach=None, pad=0):
    """A raster's heights above ground, cut to its inner (size − 2 pad) square: the ground each cell's q-th percentile
    of its ground elevations, the cells without filled from around (reach=None), else low_near's within `reach` cells."""
    cells = raster.ground_cells(q)
    cells = filled(cells) if reach is None else low_near(cells, reach, NEAR)
    ground = np.repeat(np.repeat(cells, raster.cell, axis=0), raster.cell, axis=1)
    inner = slice(pad, raster.size - pad)
    surface = raster.surface.reshape(raster.size, raster.size)[inner, inner]
    return decimetres(surface.astype(np.float64).ravel(), ground[inner, inner].ravel())

def las_points(las):
    """A point record's x, y, z, first-return and maybe-ground flags, low noise left out (a stray high return is one
    pixel, under a footprint's 90th percentile)."""
    cls = np.asarray(las.classification)
    clean = ~np.isin(cls, NOISE)
    first = np.asarray(las.return_number) == 1
    return (np.asarray(las.x)[clean], np.asarray(las.y)[clean], np.asarray(las.z)[clean], first[clean], (cls == GROUND)[clean])

# USGS 3DEP (public domain) on AWS: every project's point cloud as Entwine Point Tiles, an octree of LAZ nodes in Web
# Mercator (EPSG:3857), its hierarchy in JSON pages. Each level holds a sample of its node's square, on a grid of span ×
# span: a chunk takes every node whose square meets it, from the root down to the depth whose grid is EPT_SPACING or
# finer (~3–5 points a square metre in all; Minneapolis's 2022 survey holds ten times that, 3,400 nodes a chunk
# to the last level), on a grid of Web Mercator metres × cos(the city's latitude): ground metres within 0.2 % across
# a city. Ground is the median of class-2 returns in 10 m cells, a cell under a building filled from those around
# it; the chunk is read 50 m wider so its edge cells have ground beside them.
EPT = "https://s3-us-west-2.amazonaws.com/usgs-lidar-public/{}/"
EPT_CHUNK = 1000      # metres a chunk's side: 100–350 nodes, 10–25 s
EPT_PAD = 50          # metres read past each side, for the ground only
EPT_CELL = 10         # metres a ground cell's side
EPT_GROUND = 50       # percentile of a cell's class-2 returns taken as its ground: the median
EPT_THREADS = 16      # nodes fetched at once (S3 answers each in ~0.2 s)
EPT_SPACING = 0.7     # metres between a level's points at the deepest level read
_ept, _ept_chunks = {}, {}

def scaled_mercator(lat0):
    """(lat, lon) → Web Mercator metres × cos(lat0): about a ground metre near lat0."""
    k = math.cos(math.radians(lat0))
    return lambda lat, lon: (k * WEB_MERCATOR * math.radians(lon),
                             k * WEB_MERCATOR * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))

def ept_info(project):
    if ("info", project) not in _ept:
        info = get(EPT.format(project) + "ept.json", parse=json.loads)
        if info.get("dataType") != "laszip" or str(info.get("srs", {}).get("horizontal")) != "3857":
            raise SourceError(f"{project}: not LAZ nodes in Web Mercator ({info.get('dataType')}, {info.get('srs')})")
        _ept[("info", project)] = info
    return _ept[("info", project)]

def hierarchy_page(project, key):
    return get(EPT.format(project) + f"ept-hierarchy/{key}.json", parse=json.loads, gap=0)

def node_square(bounds, key):
    """A node's (west, south, east, north) in the cube's units."""
    d, x, y, _ = map(int, key.split("-"))
    w = (bounds[3] - bounds[0]) / 2 ** d
    return bounds[0] + x * w, bounds[1] + y * w, bounds[0] + (x + 1) * w, bounds[1] + (y + 1) * w

def meets(a, b): return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

def deepest(info, k):
    """The first depth whose grid (a node's width over the span, in ground metres) is EPT_SPACING or finer."""
    width = (info["bounds"][3] - info["bounds"][0]) * k / info["span"]
    return max(0, math.ceil(math.log2(width / EPT_SPACING)))

def ept_nodes(bounds, box, page, depth):
    """The keys of every node with points whose square meets the box, walking the hierarchy from the root down to
    `depth`; `page(key)` answers the hierarchy page a count of -1 points to (a node with points and a page of its own),
    asked only above `depth`."""
    counts, keys, stack = page("0-0-0-0"), [], ["0-0-0-0"]
    while stack:
        key = stack.pop()
        if key not in counts or not meets(node_square(bounds, key), box): continue
        d, x, y, z = map(int, key.split("-"))
        if counts[key] == -1 and d < depth: counts.update(page(key))
        if counts[key]: keys.append(key)
        if d < depth: stack += [f"{d + 1}-{2 * x + i}-{2 * y + j}-{2 * z + k}" for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    return keys

def ept_node(project, key):
    """One node's points (las_points), parsed inside the retry: a cut-short LAZ is asked again."""
    return get(EPT.format(project) + f"ept-data/{key}.laz", gap=0,
               parse=lambda body: las_points(laspy.read(io.BytesIO(body), decompression_selection=READ)))

def ept_raster(project, lat0, e0, n0):
    """The padded chunk's raster, from every node meeting it."""
    k, size = math.cos(math.radians(lat0)), EPT_CHUNK + 2 * EPT_PAD
    raster = Raster(e0 - EPT_PAD, n0 - EPT_PAD, size, EPT_CELL)
    box = tuple(v / k for v in (raster.e0, raster.n0, raster.e0 + size, raster.n0 + size))
    if ("pages", project) not in _ept: _ept[("pages", project)] = {}
    pages = _ept[("pages", project)]
    page = lambda key: pages[key] if key in pages else pages.setdefault(key, hierarchy_page(project, key))
    info = ept_info(project)
    keys = ept_nodes(info["bounds"], box, page, deepest(info, k))
    with concurrent.futures.ThreadPoolExecutor(EPT_THREADS) as pool:
        for x, y, z, first, ground in pool.map(lambda key: ept_node(project, key), keys):
            raster.add(x * k, y * k, z, first, ground)
    return raster

def ept_chunk(project, lat0, e0, n0):
    read = lambda: heights(ept_raster(project, lat0, e0, n0), EPT_GROUND, pad=EPT_PAD)
    return kept(_ept_chunks, (project, e0, n0), read, LIDAR_KEPT)

@functools.cache
def usgs_3dep(project, lat0):
    """A combine row's fetch: one 3DEP project's heights on OSM's footprints, on the grid scaled at lat0."""
    project_to = scaled_mercator(lat0)
    return on_osm(lambda outline: raster_height(outline, project_to, EPT_CHUNK, lambda e0, n0: ept_chunk(project, lat0, e0, n0)))

# Dublin: NYU's Aerial Laser and Photogrammetry Survey of Dublin City, 2015 (Laefer et al., CC BY 4.0), ~300 points a
# square metre over the centre, one LAZ a 500 m tile in TM65 / Irish Grid, each inside its tile's zip (up to 12 GB with
# the waveforms and imagery) on NYU's UltraViolet: the LAZ alone is read by HTTP range (~450 MB a full tile), gridded a
# batch at a time, then deleted. Its classes are not ASPRS's (2 covers roofs), so the ground is the lowest surface
# near: each 5 m cell's 10th percentile of every 20th return, then the 10th percentile of those cells within 60 m
# (low_near). Not the lowest return: ~4 % of a cell's points can lie 40–50 m under the ground (reflections), and
# read a lawn 70 m tall.
NYU_FILES = "https://ultraviolet.library.nyu.edu/api/records/aqjnq-6c976/files"
NYU_TILE = 500
NYU_CELL = 5
NYU_REACH = 12        # cells: 60 m each way
NYU_BATCH = 5_000_000 # points gridded at once
NYU_EVERY = 20        # one return in this many kept for the ground (~15 a square metre)
NYU_GROUND = 10       # percentile of a cell's returns taken as its ground
# TM65 / Irish Grid on the Airy Modified ellipsoid, and EPSG's TM75 → WGS84 shift (1954, ~1 m), reversed by negation.
AIRY_MODIFIED = (6_377_340.189, 1 / 299.3249646)
IRISH_GRID = tm_constants(*AIRY_MODIFIED, -8, 1.000035, 53.5, 200_000, 250_000)
TM75_TO_WGS84 = (482.5, -130.6, 564.6, -1.042, -0.214, -0.631, 8.15)
_nyu, _nyu_chunks = {}, {}

def irish_grid(lat, lon):
    """WGS84 → Irish Grid (east, north) metres: within 0.1 m of PROJ (EPSG:29902) over Dublin."""
    return to_tm(IRISH_GRID, *helmert(lat, lon, WGS84_ELLIPSOID, AIRY_MODIFIED, tuple(-v for v in TM75_TO_WGS84)))

def nyu_tiles(files):
    """The record's file listing → each tile zip's URL by its south-west corner."""
    out = {}
    for entry in files["entries"]:
        m = re.search(r"_manifest_T_(\d+)_(\d+)\.zip$", entry["key"])
        if m: out[(int(m[1]), int(m[2]))] = entry["links"]["content"]
    return out

def nyu_laz(url, folder):
    """The tile's LAZ, copied out of its zip by HTTP range into `folder`: its path, None if the zip has none."""
    with zipfile.ZipFile(Ranged(url, {})) as z:
        name = next((n for n in z.namelist() if re.search(r"_laz/T_\d+_\d+\.laz$", n)), None)
        if not name: return None
        path = os.path.join(folder, name.rsplit("/", 1)[1])
        with z.open(name) as src, open(path, "wb") as dst: shutil.copyfileobj(src, dst, 8 << 20)
    return path

def laz_raster(path, e0, n0, size):
    """A LAZ file's raster on the size × size square at (e0, n0), read NYU_BATCH points at a time; every return may
    be the ground."""
    raster = Raster(e0, n0, size, NYU_CELL, NYU_EVERY)
    with laspy.open(path, decompression_selection=READ) as f:
        for las in f.chunk_iterator(NYU_BATCH):
            x, y, z, first, _ = las_points(las)
            raster.add(x, y, z, first, np.ones_like(first))
    return raster

def nyu_url(e0, n0):
    """The zip of the tile whose south-west corner that is, None where the survey has none."""
    if "tiles" not in _nyu: _nyu["tiles"] = nyu_tiles(get(NYU_FILES, parse=json.loads))
    return _nyu["tiles"].get((e0, n0))

def nyu_chunk(e0, n0):
    def read():
        url = nyu_url(e0, n0)
        with tempfile.TemporaryDirectory() as folder:
            path = url and nyu_laz(url, folder)
            if not path: return array.array("h", [VOID]) * (NYU_TILE * NYU_TILE)
            log(f"    Dublin lidar: tile {e0},{n0}")
            return heights(laz_raster(path, e0, n0, NYU_TILE), NYU_GROUND, reach=NYU_REACH)
    return kept(_nyu_chunks, (e0, n0), read, LIDAR_KEPT)

def dublin_height(outline): return raster_height(outline, irish_grid, NYU_TILE, nyu_chunk)

dublin = on_osm(dublin_height)
