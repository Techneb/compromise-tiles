"""python3 test_coverage.py — the coverage feed's reading of the previous feed, on a local HTTP server; no network."""
import http.server, json, os, tempfile, threading
from coverage import load_previous

cuts = [1]   # /cut.json comes cut once, then whole
class Store(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/cut.json":  # a Content-Length longer than the body: http.client.IncompleteRead
            body, short = b'{"cells": [[1, 2]]}', bool(cuts and cuts.pop())
            self.send_response(200); self.send_header("Content-Length", str(len(body) + 10 * short)); self.end_headers()
            self.wfile.write(body); return
        body = {"/feed.json": b'{"cells": []}', "/challenge.json": b"<html>Just a moment...</html>"}.get(self.path)
        self.send_response(200 if body else 404); self.end_headers(); self.wfile.write(body or b"")
    def log_message(self, *a): pass

server = http.server.HTTPServer(("127.0.0.1", 0), Store)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}"

assert load_previous(url + "/feed.json") == {"cells": []}
assert load_previous(url + "/absent.json") == {}   # 404: no feed yet, start empty
assert load_previous(url + "/cut.json", wait=0) == {"cells": [[1, 2]]}   # a cut download is tried again (Aix-en-Provence)
try:  # a 200 that is not the feed (a challenge page, a cut body) must not reset every record (#76)
    load_previous(url + "/challenge.json", wait=0); raise AssertionError("an unreadable feed from the store started empty")
except json.JSONDecodeError: pass
d = tempfile.mkdtemp()
assert load_previous(os.path.join(d, "none.json")) == {}   # a local file: absent or unreadable still starts empty
open(os.path.join(d, "bad.json"), "w").write("{")
assert load_previous(os.path.join(d, "bad.json")) == {}
server.shutdown()

# A départements entry's cell whose record holds no commune code (its commune call failed) is left out of the
# per-commune areas; it used to raise StopIteration and stop the feed job (#76).
import subprocess, sys
cities, prev, feed = (os.path.join(d, n) for n in ("cities.json", "prev.json", "feed.json"))
json.dump([{"city": "Petite couronne", "box": [48.80, 2.20, 48.82, 2.24], "departements": ["92"]}], open(cities, "w"))
json.dump({"dates": ["2026-10-05"], "communes": {"92012": "Boulogne-Billancourt"},
           "cells": [[24401, 1101, 0, 30, 30, -1, 0, ""], [24402, 1102, 0, 30, 30, -1, 0, "92012"]]}, open(prev, "w"))
subprocess.run([sys.executable, "coverage.py", "--out", os.path.join(d, "none"), "--cities", cities, "--previous", prev, "--write", feed],
               check=True, capture_output=True)
areas = json.load(open(feed))["areas"]
assert [(a["name"], a["tiled"]) for a in areas] == [("Boulogne-Billancourt", 1)], areas

# A record of a cell no area builds (outside its boundary, or of an area moved since) leaves the feed, and an area
# totals the cells it builds, a cell another area took first left to it, never its box (coherence review, 2026-10-11).
json.dump({"type": "Polygon", "coordinates": [[[2.20, 48.80], [2.21, 48.80], [2.21, 48.81], [2.20, 48.81], [2.20, 48.80]]]},
          open(os.path.join(d, "west.geojson"), "w"))
json.dump([{"city": "West", "box": [48.80, 2.20, 48.81, 2.22], "boundary": "west.geojson"},
           {"city": "Overlap", "box": [48.80, 2.20, 48.81, 2.22]}], open(cities, "w"))
json.dump({"dates": ["2026-10-05"], "communes": {},
           "cells": [[24401, 1101, 0, 30, 30, -1, 0, ""],     # inside West's boundary: West's
                     [24401, 1107, 0, 30, 30, -1, 0, ""],     # past it, in both boxes: Overlap's
                     [25000, 1500, 0, 30, 30, -1, 0, ""]],    # no area builds it
           "venueCells": [[2440, 110, 12, 0, 0], [2500, 150, 12, 0, 0]]}, open(prev, "w"))
subprocess.run([sys.executable, "coverage.py", "--out", os.path.join(d, "none"), "--cities", cities, "--previous", prev, "--write", feed],
               check=True, capture_output=True)
f = json.load(open(feed))
assert [c[:2] for c in f["cells"]] == [[24401, 1101], [24401, 1107]], f["cells"]
assert [v[:2] for v in f["venueCells"]] == [[2440, 110]], f["venueCells"]
assert [(a["city"], a["tiled"], a["passing"]) for a in f["areas"]] == [("West", 1, 1), ("Overlap", 1, 1)], f["areas"]

# A cell the first area's box holds but whose commune is a later area's is that area's (Boulogne in Paris's box).
json.dump([{"city": "Paris", "box": [48.80, 2.20, 48.82, 2.24]},
           {"city": "Petite couronne", "box": [48.80, 2.20, 48.82, 2.24], "departements": ["92"]}], open(cities, "w"))
json.dump({"dates": [], "communes": {"75056": "Paris", "92012": "Boulogne-Billancourt"},
           "cells": [[24401, 1101, 0, 30, 30, -1, 0, "75056"], [24402, 1102, 0, 30, 30, -1, 0, "92012"]]}, open(prev, "w"))
subprocess.run([sys.executable, "coverage.py", "--out", os.path.join(d, "none"), "--cities", cities, "--previous", prev, "--write", feed],
               check=True, capture_output=True)
areas = json.load(open(feed))["areas"]
assert [(a["name"], a["tiled"]) for a in areas] == [("Paris", 1), ("Boulogne-Billancourt", 1)], areas

# The buildings floor waived (owner, 2026-12-08; MeetCore's floorWaived): a cell whose buildings tile is a survey's word
# (its sources/ "survey") and that holds under five venues passes under the floor, open land; per cell, never per city.
from coverage import floor_waived
assert floor_waived(1, 0) and floor_waived(1, 4)
assert not floor_waived(1, 5)                              # five venues and few footprints: missing data
assert not floor_waived(1, None)                           # no venue tile counted the cell
assert not floor_waived(0, 0) and not floor_waived(None, 0)   # OSM alone or estimated; a tile from before the flag
json.dump([{"city": "Parkside", "box": [48.80, 2.20, 48.81, 2.22]}], open(cities, "w"))
row = lambda kx, buildings, venues, *survey: [24401, kx, 0, buildings, buildings, -1, 0, "", venues, 0, *survey]
json.dump({"dates": ["2026-12-08"], "communes": {}, "venueCells": [[2440, 110, 12, 0, 0]],
           "cells": [row(1100, 30, 9, 0),     # over the floor
                     row(1101, 3, 0, 1),      # a park: a survey's three footprints, no venue
                     row(1102, 0, 4, 1),      # a survey's empty tile, four venues
                     row(1103, 3, 5, 1),      # five venues: held to the floor
                     row(1104, 3, 0, 0),      # OSM alone
                     row(1105, 3, 0),         # a tile from before the flag
                     [24401, 1106, 2, 0, 0, 0, -1, "", 0, 0, 1],   # no buildings tile: nothing to waive
                     row(1110, 3, 0, 1)]},    # no venue tile over it (2 km cell 2440,111): venues unknown
          open(prev, "w"))
subprocess.run([sys.executable, "coverage.py", "--out", os.path.join(d, "none"), "--cities", cities, "--previous", prev, "--write", feed],
               check=True, capture_output=True)
f = json.load(open(feed))
assert (f["areas"][0]["tiled"], f["areas"][0]["passing"]) == (8, 3), f["areas"]
from coverage import cell_km2
assert f["areas"][0]["km2"] == round(3 * cell_km2(24401), 2), f["areas"]   # area_covered_km2 follows
assert [c[10:] for c in f["cells"]] == [[0], [1], [1], [1], [0], [], [1], [1]], f["cells"]   # the flag is kept, absent where unknown
# The feed's other readers ask the feed's own rule (counts.py's passing_cells).
from coverage import feed_passing
from counts import passing_cells
assert feed_passing(f) == {(24401, 1100), (24401, 1101), (24401, 1102)} == passing_cells(feed), feed_passing(f)
# A build's sources/ tiles set the flag of the cells it wrote; the fragment carries it to the feed.
built = os.path.join(d, "built")
for layer in ("buildings-v2", "sources"): os.makedirs(os.path.join(built, layer))
open(os.path.join(built, "buildings-v2", "24401,1105.json"), "w").write("[[9.0,0,0,1,0,1,1]]")
json.dump([{"buildings": "London+OSM", "permits": None, "survey": True}], open(os.path.join(built, "sources", "24401,1105.json"), "w"))
json.dump([{"buildings": "OSM", "survey": True}], open(os.path.join(built, "sources", "24401,1199.json"), "w"))   # no record: left alone
sfrag = os.path.join(d, "sfrag", "fragment.json"); os.makedirs(os.path.dirname(sfrag))
subprocess.run([sys.executable, "coverage.py", "--out", built, "--cities", cities, "--previous", prev, "--fragment", sfrag],
               check=True, capture_output=True)
assert json.load(open(sfrag))["survey"] == {"24401,1105": 1}, json.load(open(sfrag))
subprocess.run([sys.executable, "coverage.py", "--fragments", os.path.dirname(sfrag), "--cities", cities, "--previous", prev, "--write", feed],
               check=True, capture_output=True)
f = json.load(open(feed))
assert f["areas"][0]["passing"] == 4 and [c[10:] for c in f["cells"] if c[1] == 1105] == [[1]], f["areas"]

# cityHeights from the cells (2026-12-10), not from the entry's name: an entry is on a city's heights when a
# CITY_BUILDINGS survey row holds its cells with a buildings tile (HEIGHTS_SHARE of them), whatever it is called.
# Brussels' communes are entries of their own under the one "Brussels" row; an entry named as a row whose cells
# the row does not hold is not; a cell a row holds whose tile is not a survey's (sources/ "survey" 0) does not count.
from coverage import HEIGHTS_SHARE
import make_tiles as mt
ks = [(25414, kx) for kx in range(2183, 2187)]   # four cells in a row, in Ixelles
assert all(mt.building_source(mt.Cell(*k)) == "Brussels" for k in ks) and 0.5 <= HEIGHTS_SHARE <= 1
box = lambda keys: [min(k[0] for k in keys) / 500, min(k[1] for k in keys) / 500, (max(k[0] for k in keys) + 0.5) / 500, (max(k[1] for k in keys) + 0.5) / 500]
json.dump([{"city": "A commune", "box": box(ks[:2])}, {"city": "Half OSM", "box": box(ks)},
           {"city": "Berlin", "box": [10.0, 10.0, 10.002, 10.004]}, {"city": "Mesa", "box": [20.0, 20.0, 20.002, 20.002]}], open(cities, "w"))
tile = lambda k, *survey: [k[0], k[1], 0, 30, 30, -1, 0, "", 0, 0, *survey]
json.dump({"dates": ["2026-12-10"], "communes": {}, "venueCells": [],
           "cells": [tile(ks[0], 1), tile(ks[1]),             # a survey's, and a tile from before the flag
                     tile(ks[2], 0), tile(ks[3], 0),          # held by the row, drawn by OSM alone
                     tile((5000, 5000)), tile((5000, 5001)),  # "Berlin" by name, far from Berlin's row
                     [10000, 10000, 2, 0, 0, 0, -1, "", 0, 0]]},   # "Mesa": tiled, no buildings tile yet
          open(prev, "w"))
slim_out = os.path.join(d, "slim-heights")
subprocess.run([sys.executable, "coverage.py", "--out", os.path.join(d, "none"), "--cities", cities, "--previous", prev, "--write", feed,
                "--slim", slim_out], check=True, capture_output=True)
got = json.load(open(os.path.join(slim_out, "summary.json")))["cities"]
assert got["A commune"]["cityHeights"], got["A commune"]
assert not got["Half OSM"]["cityHeights"], got["Half OSM"]          # its own two cells: none a survey's
assert not got["Berlin"]["cityHeights"], got["Berlin"]              # the name no longer decides
assert got["Mesa"]["cityHeights"], got["Mesa"]                      # no buildings tile yet: what its row will build
assert [(a["city"], a["buildingCells"], a["cityHeightCells"]) for a in json.load(open(feed))["areas"]] == \
    [("A commune", 2, 2), ("Half OSM", 2, 0), ("Berlin", 2, 0), ("Mesa", 0, 0)]
# The rows' boundaries are cut once a row of cells (crossings): the same answer as the generator's building_source.
from coverage import city_height_cells
for s0, w0 in ((50.80, 4.30), (51.45, -0.40), (52.48, 13.30), (40.70, -74.02)):   # Brussels' edge, London's, Berlin, New York
    sample = [(int(c.key.split(",")[0]), int(c.key.split(",")[1]), c) for c in mt.cells_in(s0, w0, s0 + 0.03, w0 + 0.05)]
    want = sum(mt.building_source(c) in mt.SURVEY - {"IGN"} for _, _, c in sample)
    assert city_height_cells((s0, w0, s0 + 0.03, w0 + 0.05), sample, {}) == want, (s0, w0, want)

# transit/: lines per city and mode, a line counted once however many cells it is written in; a fragment carries it,
# and the feed keeps the previous run's entry of a city this run did not rebuild.
json.dump([{"city": "Paris", "box": [48.80, 2.20, 48.90, 2.48], "streets": True},
           {"city": "Montréal", "box": [45.41, -73.95, 45.70, -73.47], "streets": True},
           {"city": "London", "box": [51.3, -0.5, 51.7, 0.3], "streets": True}, {"city": "Azor", "box": [32.0, 34.8, 32.03, 34.82]}], open(cities, "w"))
os.makedirs(os.path.join(d, "out", "transit"))
m1 = {"mode": "subway", "ref": "1", "stops": ["A", "B"], "points": [], "shape": []}
for k, lines in {"1222,57": [m1], "1222,58": [m1, {**m1, "mode": "tram", "ref": "T3a"}],
                 "1135,-1846": [{**m1, "ref": "2"}], "0,0": [m1]}.items():   # Montréal's cell (negative key); 0,0 no city's
    json.dump(lines, open(os.path.join(d, "out", "transit", k + ".json"), "w"))
frag = os.path.join(d, "frag", "fragment.json"); os.makedirs(os.path.dirname(frag))
json.dump({"dates": [], "cells": [], "transit": {"London": {"modes": {"subway": 11}, "lines": 11, "tiles": 40, "bytes": 1, "built": "2026-10-01"},
                                                  "Paris": {"modes": {}, "lines": 0, "tiles": 0, "bytes": 0, "built": "2026-10-01"},
                                                  "Azor": {"modes": {"bus": 1}, "lines": 1, "tiles": 1, "bytes": 1, "built": "2026-10-01"}}}, open(prev, "w"))
subprocess.run([sys.executable, "coverage.py", "--out", os.path.join(d, "out"), "--cities", cities, "--previous", prev, "--fragment", frag],
               check=True, capture_output=True)
subprocess.run([sys.executable, "coverage.py", "--fragments", os.path.dirname(frag), "--cities", cities, "--previous", prev, "--write", feed],
               check=True, capture_output=True)
t = json.load(open(feed))["transit"]
assert sorted(t) == ["London", "Montréal", "Paris"], t   # Azor, not flagged, dropped
assert t["London"]["lines"] == 11 and t["London"]["built"] == "2026-10-01", t
assert (t["Paris"]["modes"], t["Paris"]["lines"], t["Paris"]["tiles"]) == ({"subway": 1, "tram": 1}, 2, 2), t
assert (t["Montréal"]["modes"], t["Montréal"]["tiles"]) == ({"subway": 1}, 1), t
assert t["Paris"]["bytes"] == sum(os.path.getsize(os.path.join(d, "out", "transit", k + ".json")) for k in ("1222,57", "1222,58"))
# A build job (CITY set) owns every tile it wrote, edge cells and 0,0 included.
subprocess.run([sys.executable, "coverage.py", "--out", os.path.join(d, "out"), "--cities", cities, "--previous", prev, "--fragment", frag],
               check=True, capture_output=True, env={**os.environ, "CITY": "Paris"})
assert sorted(json.load(open(frag))["transit"]) == ["Paris"] and json.load(open(frag))["transit"]["Paris"]["tiles"] == 4

# The site's slim copies: areas.json (the areas, transit and the squares' index) and one file per 1° square, keyed as
# the cells are (truncated: -0.5° and 0.5° share square 0), holding its cells, their commune names and the venue cells
# one 2 km cell past its edge.
from coverage import slim
feed = {"updated": "2026-10-13", "dates": ["2026-10-01"], "communes": {"1": "A", "2": "B"}, "areas": [{"city": "A"}], "transit": {"A": {}},
        "cells": [[24401, 1101, 0, 30, 30, 0, 0, "1", 2, 1], [24401, -250, 0, 1, 1, -1, -1, "", 0, 0], [24401, 250, 0, 1, 1, -1, -1, "", 0, 0],
                  [-11754, -23303, 0, 1, 1, -1, -1, "", 0, 0]],
        "venueCells": [[2440, 110, 5, 1, 0], [2449, 110, 3, 0, 0], [2450, 110, 3, 0, 0], [2470, 110, 1, 0, 0]]}
out = os.path.join(d, "slim"); slim(feed, out)
a = json.load(open(os.path.join(out, "areas.json")))
assert a == {"updated": "2026-10-13", "areas": [{"city": "A"}], "transit": {"A": {}}, "blocks": {"48,2": 1, "48,0": 2, "-23,-46": 1}}, a
assert sorted(os.listdir(os.path.join(out, "coverage"))) == ["-23,-46.json", "48,0.json", "48,2.json"]
sq = json.load(open(os.path.join(out, "coverage", "48,2.json")))
assert sq["cells"] == feed["cells"][:1] and sq["communes"] == {"1": "A"} and sq["dates"] == feed["dates"], sq
assert [v[0] for v in sq["venueCells"]] == [2440, 2449, 2450], sq["venueCells"]   # 2450 is 49°'s, one cell past 48°'s edge

# summary.json: one record per city of cities.json, its areas summed; transit only where lines were built.
from coverage import summary
feed = {"updated": "2026-10-15", "transit": {"Paris": {"lines": 1599}, "Elsewhere": {"lines": 3}},
        "areas": [{"name": "Intra-muros", "city": "Paris", "tiled": 10, "passing": 9, "places": 50, "seats": 5, "terracesKnown": 4,
                   "km2": 1.25, "goingOut": 8, "lastBuilt": "2026-10-12", "box": [48.8, 2.2, 48.9, 2.4]},
                  {"name": "Petite couronne", "city": "Paris", "tiled": 5, "passing": 1, "places": 0, "seats": 0, "terracesKnown": 0,
                   "km2": 0.5, "goingOut": 0, "lastBuilt": "2026-10-14", "box": [48.7, 2.1, 48.85, 2.6]}]}
got = summary(feed, [{"city": "Paris", "streets": True}, {"city": "Paris"}, {"city": "Périgny", "boundary": "boundaries/perigny.geojson"}])
assert got["updated"] == "2026-10-15" and set(got["cities"]) == {"Paris", "Périgny"}, got
assert set(summary(dict(feed, areas=feed["areas"] + [{"name": "Pantin", "city": "Pantin", "box": [1, 2, 3, 4]}]), [])["cities"]) == {"Paris", "Pantin"}
# A départements entry's commune (no entry of its own) is held to its commune, so it has an outline.
assert summary(dict(feed, areas=feed["areas"] + [{"name": "Pantin", "city": "Pantin"}]), [{"city": "Paris"}])["cities"]["Pantin"]["outline"]
p = got["cities"]["Paris"]
assert (p["areas"], p["tiled"], p["passing"], p["places"], p["km2"], p["built"], p["streets"], p["outline"], p["transit"], p["permits"]) == \
    (["Intra-muros", "Petite couronne"], 15, 10, 50, 1.8, "2026-10-14", True, False, 1599, True), p
q = got["cities"]["Périgny"]
assert p["box"] == [48.7, 2.1, 48.9, 2.6], p
assert q["areas"] == [] and q["box"] is None and q["outline"] and not q["streets"] and "transit" not in q and not q["cityHeights"], q
assert not q["estimatedHeights"], q
# A city on Overture's estimated heights (2026-12-07) has no city heights feed: its own flag says the heights are estimated.
canberra = summary(feed, [{"city": "Canberra"}])["cities"]["Canberra"]
assert canberra["estimatedHeights"] and not canberra["cityHeights"], canberra
mesa = summary(feed, [{"city": "Mesa"}])["cities"]["Mesa"]   # measured point clouds since #250
assert mesa["cityHeights"] and not mesa["estimatedHeights"], mesa
out = os.path.join(d, "slim2"); slim(dict(feed, cells=[], venueCells=[], communes={}, dates=[]), out, [{"city": "Paris"}])
assert json.load(open(os.path.join(out, "summary.json")))["cities"]["Paris"]["goingOut"] == 8

# Per-layer tiles and dates (2026-10-15): the areas' cell layers merged, the fragments' counted layers beside them.
from coverage import layer_counts, span
feed["areas"][0].update(goingOutShare=0.5, layers={"terraces-v2": span(["2026-10-12", "2026-10-01", None]), "venues": None})
feed["areas"][1]["layers"] = {"terraces-v2": span(["2026-10-14"])}
feed["transit"]["Paris"]["modes"] = {"bus": 1599}
feed["built"] = {"Paris": {"streets": {"tiles": 7, "date": "2026-09-30"}}}
p = summary(feed, [{"city": "Paris"}])["cities"]["Paris"]
assert p["layers"] == {"streets": {"tiles": 7, "oldest": "2026-09-30", "newest": "2026-09-30"},
                       "terraces-v2": {"tiles": 3, "oldest": "2026-10-01", "newest": "2026-10-14"}}, p["layers"]
assert p["goingOutCovered"] == 4 and p["permitFeed"] == "parisdata.opendatasoft.com" and p["transitModes"] == {"bus": 1599}, p
# A city whose permit feeds are its boroughs' (London): each row names the city it is part of, so the city reads permits,
# with each feed's host once; a borough row never makes a record of its own.
import coverage
rows = coverage.PERMIT_CITIES
coverage.PERMIT_CITIES = [dict(city="Camden", host="a.gov.uk", part_of="London"), dict(city="Harrow", host="raw.example", part_of="London"),
                          dict(city="Merton", host="raw.example", part_of="London")]
got = summary(dict(feed, areas=[{"name": "Greater London", "city": "London"}]), [{"city": "London"}])["cities"]
coverage.PERMIT_CITIES = rows
assert set(got) == {"London"} and got["London"]["permits"] and got["London"]["permitFeed"] == "a.gov.uk, raw.example", got
o = tempfile.mkdtemp(); os.makedirs(os.path.join(o, "streets")); os.makedirs(os.path.join(o, "venues"))
for n in ("1,1", "1,2"): open(os.path.join(o, "streets", n + ".json"), "w").write("[]")
open(os.path.join(o, "venues", "1,1.json"), "w").write("[]")
assert layer_counts(o, "2026-10-15") == {"streets": {"tiles": 2, "date": "2026-10-15"}}
print("ok")
