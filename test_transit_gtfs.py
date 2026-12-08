"""python3 test_transit_gtfs.py — transit/ from a city's GTFS feed (GTFS_FEEDS) instead of OpenStreetMap; no network.

fixtures/memphis-gtfs.zip: MATA's GTFS feed (gtfs.mata.cadavl.com, fetched 2026-12-07) cut to two routes, the Main
Street trolley (100) and the Airport bus (28): one weekday trip per stop pattern, their stops and shapes, no times.
fixtures/fresno-gtfs.zip, virginia-beach-gtfs.zip, oklahoma-city-gtfs.zip: FAX's, HRT's and EMBARK's feeds (fetched
2026-12-07) cut alike to one route each: one trip per stop pattern, their stops and shapes, no times.
fixtures/palermo-gtfs.zip: AMAT Palermo's feed of 27/10–30/11/2026 (opendata.comune.palermo.it, fetched 2026-12-08)
cut alike to the 101 bus and TRAM1."""
import csv, io, os, tempfile, zipfile
import make_tiles
from builder import gtfs
from builder.gtfs import gtfs_lines, GTFS_FEEDS
from make_tiles import transit_tiles, cells_in, index, MAIN, read, path

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "memphis-gtfs.zip")
with open(FIXTURE, "rb") as f: raw = f.read()

# Memphis: each route's two directions, as their stops differ (the trolley's at Jefferson one way, Court the other); a
# stop within 60 m of the one before is one. Lines are in transit_lines()'s shape, longest first; the agency is the
# network; route_color the colour.
lines = gtfs_lines(raw)
assert [(l["mode"], l["ref"], len(l["stops"]), l.get("colour"), l.get("network")) for l in lines] == [
    ("bus", "28", 34, "#0080FF", "MATA"), ("bus", "28", 33, "#0080FF", "MATA"), ("bus", "100", 13, "#008000", "Trolly"),
    ("bus", "100", 13, "#008000", "Trolly")], \
    [(l["mode"], l["ref"], len(l["stops"]), l.get("colour"), l.get("network")) for l in lines]
trolley = lines[2]
assert trolley["stops"][0] == "WILLIAM HUDSON TRANSIT CENTER" and trolley["stops"][-1] == "CENTRAL STATION", trolley["stops"]
assert "HOLMES ROAD at TCHULAHOMA ROAD" in lines[1]["stops"], lines[1]["stops"]     # the feed's double space is one
assert all(len(l["points"]) == len(l["stops"]) for l in lines)
lat, lon = trolley["points"][0]
assert 35.13 < lat < 35.16 and -90.06 < lon < -90.04, trolley["points"][0]                # downtown Memphis
# The shape: shapes.txt's points in sequence, one run, simplified at 10 m.
assert len(trolley["shape"]) == 1 and 2 < len(trolley["shape"][0]) < 200, trolley["shape"]
assert abs(trolley["shape"][0][0][0] - lat) < 0.01 and "operator" not in trolley

# Into tiles as OpenStreetMap's lines go: each line whole in every ~4 km cell a stop of it falls in.
tiles = transit_tiles(cells_in(35.0, -90.2, 35.3, -89.7, scale=MAIN), lines)
here = f"{index(35.14, MAIN)},{index(-90.05, MAIN)}"
assert "100" in [r["ref"] for r in tiles[here]], (here, sorted(tiles))
row = next(r for r in tiles[here] if r["ref"] == "100")
assert set(row) == {"mode", "ref", "colour", "network", "stops", "points", "shape"} and len(row["points"]) == 26, row
print("ok (gtfs Memphis)")

# Fresno, Virginia Beach and Oklahoma City, each feed cut the same way to one route over the city's tiled districts:
# FAX's Q (01, through Downtown and the Tower District), HRT's 020 (Virginia Beach Boulevard, through Town Center to
# the Oceanfront) and EMBARK's Downtown Loop streetcar (DL, through Bricktown).
def fixture(name):
    with open(os.path.join(os.path.dirname(FIXTURE), name), "rb") as f: return gtfs_lines(f.read())
def tiled(city, line):
    """The line has a stop in one of the city's cities.json boxes."""
    import json
    with open(os.path.join(os.path.dirname(FIXTURE), "..", "cities.json")) as f: boxes = [e["box"] for e in json.load(f) if e["city"] == city]
    return any(s <= lat <= n and w <= lon <= e for lat, lon in line["points"] for s, w, n, e in boxes)
fresno, beach, okc = fixture("fresno-gtfs.zip"), fixture("virginia-beach-gtfs.zip"), fixture("oklahoma-city-gtfs.zip")
assert [(l["mode"], l["ref"], len(l["stops"]), l.get("colour"), l.get("network")) for l in fresno] == [
    ("bus", "01", 27, "#007DB0", "Fresno Area Express"), ("bus", "01", 26, "#007DB0", "Fresno Area Express")], fresno
assert fresno[0]["stops"][0] == "Clovis Station" and fresno[0]["stops"][-1] == "Woodward Station", fresno[0]["stops"]
assert [(l["mode"], l["ref"], len(l["stops"]), l.get("colour"), l.get("network")) for l in beach] == [
    ("bus", "020", 73, "#990000", "Hampton Roads Transit (HRT)"), ("bus", "020", 70, "#990000", "Hampton Roads Transit (HRT)")], beach
assert beach[0]["stops"][-1] == "DNTC" and beach[1]["stops"][0] == "DNTC", (beach[0]["stops"], beach[1]["stops"])
# The streetcar is route_type 0, a tram; a loop, it starts and ends at one stop; its three trips are one line.
assert [(l["mode"], l["ref"], len(l["stops"]), l.get("colour"), l.get("network")) for l in okc] == [
    ("tram", "DL", 23, "#D41367", "EMBARK")], okc
assert okc[0]["stops"][0] == okc[0]["stops"][-1] == "Dewey Ave" and "East Bricktown" in okc[0]["stops"], okc[0]["stops"]
for city, found in (("Fresno", fresno), ("Virginia Beach", beach), ("Oklahoma City", okc)):
    assert all(tiled(city, l) and len(l["shape"]) == 1 and len(l["points"]) == len(l["stops"]) for l in found), city
    assert GTFS_FEEDS[city].startswith("https://"), city
okc_tiles = transit_tiles(cells_in(35.4572, -97.5201, 35.4712, -97.5029, scale=MAIN), okc)       # Bricktown's box
assert okc_tiles and all([r["ref"] for r in rows] == ["DL"] for rows in okc_tiles.values()), okc_tiles
print("ok (gtfs Fresno, Virginia Beach, Oklahoma City)")

# The OpenStreetMap path's filters, on a made-up feed: a night bus (N5), a coach (route_type 200 and by reach), an
# intercity train (Amtrak), a funicular (no transit/ mode) and a route with neither name are left out; a stop within
# 60 m of the one before is one; a subway with only a long name is named by it; an extended type is its mode.
def feed(routes, patterns, stops):
    """A GTFS zip: routes [(id, short, long, type, agency)], patterns {route id: [stop id, …]}, stops {id: (name, lat, lon)}."""
    def text(rows):
        b = io.StringIO(); csv.writer(b, lineterminator="\n").writerows(rows); return b.getvalue()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("agency.txt", text([["agency_id", "agency_name"], ["a", "City Transit"], ["b", "Amtrak"]]))
        z.writestr("routes.txt", text([["route_id", "agency_id", "route_short_name", "route_long_name", "route_type", "route_color"]]
                                      + [[r[0], r[4], r[1], r[2], r[3], ""] for r in routes]))
        z.writestr("trips.txt", "﻿" + text([["route_id", "service_id", "trip_id"]] + [[r, "x", "t" + r] for r in patterns]))
        z.writestr("stop_times.txt", text([["trip_id", "stop_id", "stop_sequence"]]
                                          + [["t" + r, s, n] for r, ss in patterns.items() for n, s in reversed(list(enumerate(ss)))]))
        z.writestr("stops.txt", text([["stop_id", "stop_name", "stop_lat", "stop_lon"]] + [[k, *v] for k, v in stops.items()]))
    return out.getvalue()
stops = {"s1": ("Alpha", 35.10, -90.00), "s2": ("Alpha bay", 35.1003, -90.00), "s3": ("Gamma", 35.15, -90.00),
         "far": ("Nashville", 36.16, -86.78)}
made = feed([("1", "N5", "", 3, "a"), ("2", "X", "", 200, "a"), ("3", "", "Lakeshore", 2, "b"), ("4", "F", "", 7, "a"),
             ("5", "", "", 3, "a"), ("6", "", "Red Line", 1, "a"), ("7", "42", "", 3, "a"), ("8", "9", "", 704, "a"),
             ("9", "C", "", 3, "a")],
            {"1": ["s1", "s3"], "2": ["s1", "s3"], "3": ["s1", "s3"], "4": ["s1", "s3"], "5": ["s1", "s3"],
             "6": ["s1", "s2", "s3"], "7": ["s1", "s3"], "8": ["s1", "s3"], "9": ["s1", "far"]},
            stops)
kept = gtfs_lines(made)
assert [(l["mode"], l["ref"], l["stops"], l["shape"]) for l in kept] == [
    ("subway", "Red Line", ["Alpha", "Gamma"], []), ("bus", "42", ["Alpha", "Gamma"], []), ("bus", "9", ["Alpha", "Gamma"], [])], kept
print("ok (gtfs filters)")

# do_transit: a city in GTFS_FEEDS gets its feed's lines, fetched once with the zip parsed inside the retry; any other
# city (or none) gets OpenStreetMap's, exactly as before. A feed that fails fails the cells, as OSM's does.
assert GTFS_FEEDS["Memphis"] == "https://gtfs.mata.cadavl.com/MATA/GTFS/GTFS_MATA.zip"
class FakeOSM:
    def transit(self): return [dict(mode="tram", ref="T1", stops=["A", "B"], points=[(48.85, 2.30), (48.86, 2.30)], shape=[])]
asked = []
def fake_get(url, data=None, parse=None, **k):
    asked.append(url); return parse(raw)
real_get, make_tiles.extract._osm = gtfs.get, FakeOSM()
gtfs.get = fake_get
try:
    with tempfile.TemporaryDirectory() as out:
        failures = []
        make_tiles.do_transit(cells_in(48.84, 2.29, 48.87, 2.31, scale=MAIN), out, failures, "Paris")
        assert asked == [] and failures == [] and [r["ref"] for r in read(path(out, "transit", cells_in(48.85, 2.30, 48.85, 2.30, scale=MAIN)[0]))] == ["T1"]
        make_tiles.do_transit(cells_in(48.84, 2.29, 48.87, 2.31, scale=MAIN), out, failures)
        assert asked == [] and failures == []
        memphis = cells_in(35.13, -90.07, 35.16, -90.03, scale=MAIN)
        make_tiles.do_transit(memphis, out, failures, "Memphis")
        assert asked == [GTFS_FEEDS["Memphis"]] and failures == [], (asked, failures)
        assert "100" in [r["ref"] for r in read(path(out, "transit", next(c for c in memphis if c.key == here)))]
        def dead(url, data=None, parse=None, **k): raise make_tiles.SourceError("gtfs.mata.cadavl.com: HTTP 503")
        gtfs.get = dead
        make_tiles.do_transit(memphis, out, failures, "Memphis")
        assert len(failures) == len(memphis) and failures[0][1:] == ("transit", "gtfs.mata.cadavl.com: HTTP 503"), failures
finally:
    gtfs.get = real_get
print("ok (gtfs or OpenStreetMap)")

# Palermo: the newest AMAT feed is found in the portal's catalogue (Turtle), by dc:modified, among the datasets whose
# title names AMAT and whose distribution is a zip under dataset/gtfs/; another dataset's zip is not one.
def dataset(n, title, modified, url):
    return (f'<https://opendata.comune.palermo.it/opendata-dataset.php?dataset={n}>\n  a dcat:Dataset, dcatapit:Dataset ;\n'
            f'  dc:title "{title}" ;\n  dc:modified "{modified}"^^xsd:date ;\n  dcat:distribution <{url}> .\n')
up = "https://opendata.comune.palermo.it/js/server/uploads/dataset/"
catalogue = "@prefix dcat: <http://www.w3.org/ns/dcat#> .\n\n" + "".join([
    dataset(1769, "AMAT PALERMO SPA - DATI DEL TRASPORTO PUBBLICO LOCALE - PERIODO dal  09/06/2025 al 30/06/2025", "2025-06-16", up + "gtfs/_16062025072354.zip"),
    dataset(1808, "AMAT PALERMO SPA - DATI DEL TRASPORTO PUBBLICO LOCALE - Periodo dal 27/10/2026 al 30/11/2026", "2026-11-02", up + "gtfs/_02112026091604.zip"),
    dataset(1294, "CARTA TECNICA COMUNALE - UNITA' VOLUMETRICHE", "2026-12-01", up + "shp/_09062021064719.zip"),
    dataset(1785, "Referendum popolare confermativo 2026 - Affluenza", "2026-12-02", up + "csv/_13042026112802.csv")])
assert gtfs.newest_amat(catalogue) == up + "gtfs/_02112026091604.zip", gtfs.newest_amat(catalogue)
try: gtfs.newest_amat(catalogue.split("<https://opendata.comune.palermo.it/opendata-dataset.php?dataset=1769>")[0]); assert False
except make_tiles.SourceError as e: assert "no AMAT GTFS" in str(e), e

# The feed's buses are taken, its trams are not (CC BY-SA 4.0): OpenStreetMap's trams and trains stay, its buses go.
with open(os.path.join(os.path.dirname(FIXTURE), "palermo-gtfs.zip"), "rb") as f: palermo_raw = f.read()
assert {(l["mode"], l["ref"]) for l in gtfs_lines(palermo_raw)} == {("bus", "101"), ("tram", "TRAM1")}
assert gtfs.GTFS_MODES_TAKEN == {"Palermo": ("bus",)} and callable(GTFS_FEEDS["Palermo"])
class PalermoOSM:
    def transit(self):
        at = [(38.1100, 13.3400), (38.1180, 13.3600)]
        return [dict(mode=m, ref=r, stops=["A", "B"], points=at, shape=[]) for m, r in
                (("tram", "1"), ("train", "A"), ("bus", "101"), ("bus", "806"))]
asked = []
def palermo_get(url, data=None, parse=None, **k):
    asked.append(url)
    return parse(catalogue.encode()) if url == gtfs.PALERMO_CATALOGUE else parse(palermo_raw)
real_get, make_tiles.extract._osm = gtfs.get, PalermoOSM()
gtfs.get = palermo_get
try:
    with tempfile.TemporaryDirectory() as out:
        failures, palermo = [], cells_in(38.10, 13.33, 38.13, 13.37, scale=MAIN)
        make_tiles.do_transit(palermo, out, failures, "Palermo")
        assert failures == [] and asked == [gtfs.PALERMO_CATALOGUE, up + "gtfs/_02112026091604.zip"], (failures, asked)
        cell = next(c for c in palermo if c.key == f"{index(38.1180, MAIN)},{index(13.3600, MAIN)}")
        rows = read(path(out, "transit", cell))
        assert sorted({(r["mode"], r["ref"]) for r in rows}) == [("bus", "101"), ("train", "A"), ("tram", "1")], rows
        assert next(r for r in rows if r["ref"] == "101")["network"] == "AMAT Palermo S.p.A.", rows
finally:
    gtfs.get = real_get
print("ok (gtfs Palermo: the newest AMAT feed, its buses with OpenStreetMap's trams and trains)")
