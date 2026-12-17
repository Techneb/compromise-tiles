"""Geofabrik's extracts and osmium-tool: which region holds an area, and its features."""
import datetime, email.utils, json, math, os, re, subprocess, time, urllib.error, urllib.parse, urllib.request
from builder.cells import bounds, contains, padded
from builder.net import download, kept, log, SourceError, TIMEOUT, UA
from builder.shapes import outer_rings

GEOFABRIK = "https://download.geofabrik.de/index-v1.json"
GRID = 100  # the in-memory index's buckets: 1/100°, ~1 km
_regions = None
# The store's copies of Geofabrik's files, at geofabrik/<its path> (store_key): tiles.yml copies up each one a job fetched
# from Geofabrik, its mirror or the day before's. 2026-11-19/20: Geofabrik refused every connection from part of GitHub's
# runners (~170 city jobs lost, the plan job's index among them).
STORE_COPY = "https://tiles.alephb.uk/"
STALE_COPY_DAYS = 30   # the oldest copy taken when Geofabrik refuses: a week-old extract beats a city with no tiles

# openstreetmap.fr's extracts: the same ODbL OSM data, cut by its own region polygons, renewed every 1 to 4 days, and
# about half our cities by name (2026-11-21: 74 of 191 extracts, 171 of 358 cities; no US state, Berlin, Baltics, Balkans).
MIRROR = "https://download.openstreetmap.fr/extracts/"
# The regions openstreetmap.fr names in their own language (its europe/spain/ listing, 2026-11-23), by Geofabrik's path.
MIRROR_NAMES = {"europe/spain/cataluna": "catalunya", "europe/spain/islas_baleares": "illes_balears",
                "europe/spain/madrid": "comunidad_de_madrid", "europe/spain/murcia": "region_de_murcia",
                "europe/spain/navarra": "comunidad_foral_de_navarra", "europe/spain/pais_vasco": "euskadi",
                "europe/spain/valencia": "comunitat_valenciana"}
# openstreetmap.fr files US states under its own regions and has only these (listing of 2026-12-17): without them a US
# mirror path 404s, and a city new since the store's crop has no fallback while Geofabrik refuses (us-eight-1, 2026-12-17).
US_MIRROR_REGIONS = {"illinois": "us-midwest", "michigan": "us-midwest", "florida": "us-south", "georgia": "us-south",
                     "texas": "us-south", "virginia": "us-south", "california": "us-west", "colorado": "us-west"}

def mirror(url):
    """openstreetmap.fr's copy of a Geofabrik extract: its path without the region's own folder, "_" for "-" below the
    continent (europe/netherlands/zuid-holland/zuid-holland-latest → europe/netherlands/zuid_holland-latest); None for the index."""
    *folders, name = urllib.parse.urlsplit(url).path.strip("/").split("/")
    if not name.endswith("-latest.osm.pbf"): return None
    if folders and name == folders[-1] + "-latest.osm.pbf": folders.pop()
    continent, *rest = folders + [name.removesuffix("-latest.osm.pbf")]   # its continents keep the "-" (north-america/)
    parts = [continent] + [part.replace("-", "_") for part in rest]
    parts[-1] = MIRROR_NAMES.get("/".join(parts), parts[-1])
    if parts[:2] == ["north-america", "us"]:
        if parts[-1] not in US_MIRROR_REGIONS: return None
        parts[1] = US_MIRROR_REGIONS[parts[-1]]
    return MIRROR + "/".join(parts) + "-latest.osm.pbf"

def store_key(url): return "geofabrik/" + urllib.parse.urlsplit(url).path.lstrip("/")

def copy_age(url):
    """Days since the store's copy at `url` was written (HEAD, its Last-Modified); None when the store has none."""
    try:
        request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return (time.time() - email.utils.parsedate_to_datetime(response.headers["Last-Modified"]).timestamp()) / 86_400
    except Exception:  # noqa: BLE001 — no copy, or none we can date: not one to take
        return None

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args): return None   # the redirect comes back as an HTTPError carrying its Location
NO_REDIRECT = urllib.request.build_opener(_NoRedirect)

def previous_extract(url):
    """The dated file the day before the one Geofabrik's -latest redirects to (illinois-261120 → illinois-261119); None
    for a file with no dated copies, or Geofabrik not answering. 2026-11-21: during Geofabrik's nightly update -latest
    pointed for hours at a dated file not served yet (404, or a hang) while the day before's was (16 cities lost)."""
    if not url.endswith("-latest.osm.pbf"): return None
    try: NO_REDIRECT.open(urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA}), timeout=TIMEOUT)
    except urllib.error.HTTPError as redirect: location = redirect.headers.get("Location") or ""
    except Exception: return None  # noqa: BLE001 — refused or down: the store's copy is next
    else: return None
    dated = re.search(r"-(\d{6})\.osm\.pbf$", location)
    if not dated: return None
    day = datetime.datetime.strptime(dated[1], "%y%m%d") - datetime.timedelta(days=1)
    return location[:dated.start(1)] + day.strftime("%y%m%d") + ".osm.pbf"

def geofabrik(url, folder, max_days=6, rect=None):
    """A Geofabrik file (the index or an extract) in `folder`, and where it came from: "disk", "store", "geofabrik" or
    "mirror" (the last two copied up by tiles.yml). The store's copy from today first (Geofabrik asked once a day per file,
    not once per job), then Geofabrik (download()'s backoff), then, Geofabrik failing, the day before's file, the mirror's,
    and a store copy up to STALE_COPY_DAYS old. The store's copies are crops (crop()): with `rect`, the area the caller
    reads, a crop that does not hold it is dropped for the whole file, the store's copies skipped."""
    file, source = fetched(url, folder, max_days)
    if holds(file, rect): return file, source
    log(f"  {url.rsplit('/', 1)[1]}: the copy is cropped short of this area, the whole file instead")
    os.remove(file)
    return fetched(url, folder, max_days, store=False)

def fetched(url, folder, max_days, store=True):
    file = os.path.join(folder, url.rsplit("/", 1)[1])
    if kept(file, max_days): return file, "disk"
    copy = STORE_COPY + store_key(url)
    age = copy_age(copy) if store else None
    if age is not None and age < 1: return download(copy, folder, max_days), "store"
    try: return download(url, folder, max_days), "geofabrik"
    except SourceError as refused:
        previous = previous_extract(url)
        if previous:
            try:
                os.replace(download(previous, folder, max_days), file)   # under the -latest name the build and the store expect
                log(f"  {url.rsplit('/', 1)[1]}: not served yet, the day before's {previous.rsplit('/', 1)[1]}")
                return file, "geofabrik"   # copied up: a day older than -latest, and a refused sibling's best
            except SourceError: pass
        if mirror(url):
            try:
                os.replace(download(mirror(url), folder, max_days), file)
                log(f"  {url.rsplit('/', 1)[1]}: Geofabrik refused, openstreetmap.fr's copy")
                return file, "mirror"
            except SourceError: pass
        age = copy_age(copy) if store else None   # asked again: a sibling job may have copied it up during the backoff (Leeds after Bradford, 2026-11-18)
        if age is None or age > STALE_COPY_DAYS: raise SourceError(f"{refused}; the store has no copy from the last {STALE_COPY_DAYS} days") from refused
        log(f"  {url.rsplit('/', 1)[1]}: Geofabrik refused, the store's copy from {age:.1f} days ago")
        return download(copy, folder, max_days), "store"

# The store keeps each extract cropped to its cities (owner, 2026-12-05: 50.5 GB of whole regions for 3.7 GB of tiles):
# every cities.json entry the extract holds (geofabrik_pbf of its box's centre), its box padded by CROP_PAD, boxes that
# meet merged into theirs. The pad holds what a build reads past its box: the venue cells and the 600 m reach, streets
# and buildings padded 500 m. The smart strategy keeps whole every boundary, multipolygon and route relation with a
# member inside, so areas() and transit() read them as from the whole file (a line's far stops included).
# ponytail: a small commune reaching more than CROP_PAD past its box is not counted (venues_in raises, every cell keeps
# its buildings); widen CROP_PAD if a log says so.
CROP_PAD = 10_000   # metres
CROP_MARK = "compromise-crop "   # the crop's header generator: the mark, then its boxes as JSON

def crop_boxes(rects):
    """[s, w, n, e] boxes holding each rect padded by CROP_PAD, boxes that meet merged until none do."""
    boxes = [list(padded(r, CROP_PAD)) for r in rects]
    merged = True
    while merged:
        merged = False
        for i, a in enumerate(boxes):
            j = next((j for j in range(i + 1, len(boxes)) if a[0] <= boxes[j][2] and boxes[j][0] <= a[2] and a[1] <= boxes[j][3] and boxes[j][1] <= a[3]), None)
            if j is not None:
                b = boxes.pop(j)
                boxes[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                merged = True; break
    return boxes

def crop(pbf, rects, out):
    """The extract `pbf` cut to crop_boxes(rects), written to `out` with the boxes in its header."""
    boxes = crop_boxes(rects)
    shape = out + ".geojson"
    with open(shape, "w") as f:
        # A Feature: the runners' osmium (1.16, Ubuntu 24.04) refuses a bare geometry, which 1.19 accepts (2026-12-07).
        json.dump({"type": "Feature", "properties": {}, "geometry": {"type": "MultiPolygon", "coordinates": [[[[w, s], [e, s], [e, n], [w, n], [w, s]]] for s, w, n, e in boxes]}}, f)
    try: osmium("extract", "-p", shape, "-s", "smart", "-S", "types=multipolygon,boundary,route,route_master", pbf,
                "--generator", CROP_MARK + json.dumps(boxes), "-o", out, "--overwrite")
    finally: os.remove(shape)

def crop_of(pbf):
    """A crop's boxes, from its header; None for a whole file."""
    generator = osmium("fileinfo", "-g", "header.option.generator", pbf).strip()
    return json.loads(generator[len(CROP_MARK):]) if generator.startswith(CROP_MARK) else None

def holds(pbf, rect):
    """The file holds the rect: a whole file, or a crop with a box around it (no rect asked: True)."""
    boxes = rect and crop_of(pbf)
    return not boxes or any(b[0] <= rect[0] and b[1] <= rect[1] and rect[2] <= b[2] and rect[3] <= b[3] for b in boxes)

def _index():
    global _regions
    if _regions is None:
        # tiles.yml's plan job fetches the index once for all its build jobs (2026-11-18: ~357 fetches a run, each
        # 3.8 MB, and Geofabrik began refusing part of GitHub's runners).
        path = os.environ.get("GEOFABRIK_INDEX")
        if path and os.path.exists(path):
            with open(path) as f: _regions = json.load(f)["features"]
        else:
            with open(geofabrik(GEOFABRIK, "extracts", max_days=1)[0]) as f: _regions = json.load(f)["features"]
    return _regions

def geofabrik_pbf(lat, lon):
    return smallest_region(_index(), lat, lon)["properties"]["urls"]["pbf"]

def extracts_holding(lat, lon):
    """Every extract whose region holds the point, the parents of its smallest one included."""
    return {f["properties"]["urls"]["pbf"] for f in _index() if "pbf" in f["properties"].get("urls", {}) and contains(f["geometry"], lat, lon)}

def smallest_region(regions, lat, lon):
    """The smallest region holding the point: the deepest in its chain of parents, and among
    equally deep ones (us and illinois, dach and switzerland) the one with the smallest box."""
    parents = {f["properties"]["id"]: f["properties"].get("parent") for f in regions}
    depth = lambda i: 0 if i is None else 1 + depth(parents.get(i))
    def size(f):
        s, w, n, e = bounds(f["geometry"])
        return (n - s) * (e - w)
    holding = [f for f in regions if "pbf" in f["properties"].get("urls", {}) and contains(f["geometry"], lat, lon)]
    if not holding: raise SourceError(f"no Geofabrik extract holds {lat},{lon}")
    return max(holding, key=lambda f: (depth(f["properties"]["id"]), -size(f)))

def buckets(s, w, n, e):
    return [(y, x) for y in range(math.floor(s * GRID), math.floor(n * GRID) + 1) for x in range(math.floor(w * GRID), math.floor(e * GRID) + 1)]

def osmium(*args):
    try: return subprocess.run(["osmium", *args], check=True, capture_output=True, text=True).stdout
    except subprocess.CalledProcessError as error: raise SourceError(f"osmium: {error.stderr.strip()[:200]}") from error

def features(pbf, kinds="point,polygon", ids=False):
    """An osmium file as GeoJSON features, points and areas only by default: a closed way also comes out as a
    line. Points include the nodes a way needed that carry tags of their own, so callers check tags. With
    ids=True each feature's properties also hold "@type" (node, way, relation) and "@id", an area's its way's or relation's."""
    export = osmium("export", pbf, "-f", "geojsonseq", "--geometry-types=" + kinds, *(["-a", "type,id"] if ids else []), "-o", "-")
    for line in export.split("\n"):  # not splitlines(): it breaks on the \x1e that opens each record
        if line.strip("\x1e"): yield json.loads(line.lstrip("\x1e"))

def mean_point(geometry):
    """(lat, lon): a point's own, an area's outer ring's mean vertex; None for an area with no ring."""
    if geometry["type"] == "Point": return geometry["coordinates"][1], geometry["coordinates"][0]
    ring = next(outer_rings(geometry), None)
    if not ring: return None
    return tuple(sum(v[k] for v in ring) / len(ring) for k in ("latitude", "longitude"))
