"""python3 test_sources.py — sources/ tiles keep the published field a run does not build; no network."""
import json, os, tempfile
import make_tiles as mt
from builder import patch
from make_tiles import Cell, SourceError, cells_in, path, read

out = tempfile.mkdtemp()
a, b, c, d = cells_in(10.0, 10.0, 10.0, 10.006)[:4]   # outside France and every city feed: OSM's cells
store = {a.key: {"buildings": "OSM", "permits": None},   # whole
         b.key: {"permits": None},                       # lost its building source to a terraces run
         c.key: {},                                      # never built (404)
         d.key: SourceError("store: HTTP 503")}          # the store did not answer
asked = []
def fake(cell): asked.append(cell.key); return store[cell.key]
patch(published_source=fake)

# Without a store nothing is read, and a tile holds only what this run built (a local run, as before).
assert mt.published_sources(out, [a]) == {} and asked == []
patch(STORE="https://store.example/tiles/")

# A terraces run keeps the published building source, writes a new cell, and leaves an unread one alone.
published = mt.published_sources(out, [a, b, c, d])
for x in (a, b, c, d): mt.note_sources(out, x, published, permits="Paris")
assert read(path(out, "sources", a)) == [{"buildings": "OSM", "permits": "Paris"}]
assert read(path(out, "sources", b)) == [{"permits": "Paris"}]
assert read(path(out, "sources", c)) == [{"permits": "Paris"}]
assert not os.path.exists(path(out, "sources", d))   # not written, so the upload keeps the published tile

# A tile already in `out` (the buildings layer ran first in this run) is not asked of the store again.
asked.clear()
assert mt.published_sources(out, [a, b]) == {} and asked == []
mt.note_sources(out, a, {}, buildings="IGN")
assert read(path(out, "sources", a)) == [{"buildings": "IGN", "permits": "Paris"}]

# The sources layer: only the published tile without a building source gets one, and no building tile is written.
out = tempfile.mkdtemp()
patch(near_buildings=lambda cell, items: items)
patch(FETCH_BUILDINGS=dict(mt.FETCH_BUILDINGS, OSM=lambda rect: [{"outline": [], "height": 9}]))
failures = []
mt.do_sources([a, b, c, d], out, failures)
assert read(path(out, "sources", b)) == [{"permits": None, "buildings": "OSM", "survey": False}], read(path(out, "sources", b))
# A tile built before "survey" (2026-12-08) gets it from its name, nothing fetched: no survey holds this cell.
assert read(path(out, "sources", a)) == [{"buildings": "OSM", "permits": None, "survey": False}], read(path(out, "sources", a))
assert all(not os.path.exists(path(out, "sources", x)) for x in (c, d))   # never built, unread
assert not os.path.isdir(os.path.join(out, "buildings"))
assert [f[:2] for f in failures] == [(d.key, "sources")], failures

# "survey" for the tiles built before it, in a survey's cells (Berlin's row): the name decides where it is the
# survey's; a tile named OSM there is asked again when it is this build's, and left to its rebuild when it is older.
p, q, r, s, t = cells_in(52.52, 13.405, 52.52, 13.413)[:5]
assert all(mt.building_source(x) == "Berlin" for x in (p, q, r, s, t))
store.update({p.key: {"buildings": "Berlin", "permits": None, "built": mt.built_stamp(p)},
              q.key: {"buildings": "OSM", "built": mt.built_stamp(q)},        # the survey answered nothing then
              r.key: {"buildings": "OSM", "built": "2026-01-01 OSM"},         # built before Berlin's row: its rebuild says
              s.key: {"buildings": "Berlin", "survey": True},                 # says it already
              t.key: {"buildings": "Overture+OSM"}})                          # estimated heights, by its name
out, fetched = tempfile.mkdtemp(), []
patch(FETCH_BUILDINGS=dict(mt.FETCH_BUILDINGS, Berlin=lambda rect: fetched.append("Berlin") or [], OSM=lambda rect: fetched.append("OSM") or []))
failures = []
mt.do_sources([p, q, r, s, t], out, failures)
assert failures == []
assert read(path(out, "sources", p)) == [{"buildings": "Berlin", "permits": None, "built": mt.built_stamp(p), "survey": True}]
assert read(path(out, "sources", q)) == [{"buildings": "OSM", "built": mt.built_stamp(q), "survey": True}]   # open land, a survey's
assert read(path(out, "sources", t)) == [{"buildings": "Overture+OSM", "survey": False}]
assert not os.path.exists(path(out, "sources", r)) and not os.path.exists(path(out, "sources", s))
assert sorted(set(fetched)) == ["Berlin", "OSM"] and not os.path.isdir(os.path.join(out, "buildings"))

# A terraces layer before it in the same run (London, run 48605928395): its tiles in `out` do not hide the published
# entries from the sources layer, which still says "survey" over them; a never-built cell stays without a source.
out = tempfile.mkdtemp()
published = mt.published_sources(out, [a, c, p, q])
for x in (a, c, p, q): mt.note_sources(out, x, published, permits="London")
failures = []
mt.do_sources([a, c, p, q], out, failures)
assert failures == []
assert read(path(out, "sources", a)) == [{"buildings": "OSM", "permits": "London", "survey": False}], read(path(out, "sources", a))
assert read(path(out, "sources", p)) == [{"buildings": "Berlin", "permits": "London", "built": mt.built_stamp(p), "survey": True}], read(path(out, "sources", p))
assert read(path(out, "sources", q)) == [{"buildings": "OSM", "built": mt.built_stamp(q), "permits": "London", "survey": True}], read(path(out, "sources", q))
assert read(path(out, "sources", c)) == [{"permits": "London"}]

# No store: the sources layer fails its cells rather than writing half a tile.
failures = []; patch(STORE=None)
mt.do_sources([b], tempfile.mkdtemp(), failures)
assert failures and failures[0][1] == "sources"
print("ok")
