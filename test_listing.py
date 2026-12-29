"""python3 test_listing.py — the keys a run lists, on a made-up store, no bucket needed."""
import json
from builder.cells import FINE, area, cells_in
from listing import bands, listed_layers, listing, ranges

assert listed_layers(["buildings"]) == ["buildings-v2", "sources"]
assert listed_layers(["terraces-v2", "venues"]) == ["buildings-v2", "sources", "terraces-v2", "venues"]
assert listed_layers(["streets", "communes", "sources"]) == ["numbers", "sources", "streets"]


class Store:
    """bucket.range over made-up (key, etag, modified), in the store's text order."""
    def __init__(self, keys): self.keys, self.read = sorted(keys), 0
    def range(self, lo, hi):
        got = [(k, f'"{k}"', "2026-12-01T00:00:00Z" if k.endswith("7.json") else "2026-12-28T10:00:00Z") for k in self.keys if lo < k <= hi]
        self.read += len(got)
        return got


# North, south, across the equator, and rows of another length whose text sorts among them.
cities = [{"city": "Paris", "box": [48.85, 2.33, 48.87, 2.34]}, {"city": "Sydney", "box": [-33.9, 151.2, -33.85, 151.21]},
          {"city": "Quito", "box": [-0.03, -78.5, 0.03, -78.49]}, {"city": "Reach", "box": [19.98, 1.0, 20.02, 1.01]}, {"city": "Point", "lat": 5.0, "lon": 5.0}]
keys = lambda es, layer="sources": {f"tiles/{layer}/{c.key}.json" for e in es for c in cells_in(*area(e, 0.5))}
far = {f"tiles/sources/{r},9.json" for r in (24000, 25000, 2442, 244, -16000, -169, 9000, 12000)}
for e in cities:
    store = Store(keys(cities) | keys(cities, "terraces-v2") | far)
    got = listing(store, ["sources"], [e], workers=2)
    assert keys([e]) <= set(got) and not any(k.startswith("tiles/terraces-v2/") for k in got), e["city"]
    assert store.read < len(keys([e])) + 20, (e["city"], store.read)   # little more than the city's own rows
store = Store(keys(cities) | far)
assert keys(cities) <= set(listing(store, ["sources"], cities)) and store.read == len(listing(store, ["sources"], cities)), "a key read twice"

# A coarser layer whole; rebuild_before leaves out the older buildings-v2/ tiles alone.
assert ranges(["venues"], cities) == [("tiles/venues/", "tiles/venues/~")]
store = Store(keys(cities[:1], "buildings-v2") | keys(cities[:1]))
got = listing(store, ["buildings-v2", "sources"], cities[:1], "2026-12-28")
assert keys(cities[:1]) <= set(got) and {k for k in got if "v2" in k} == {k for k in keys(cities[:1], "buildings-v2") if not k.endswith("7.json")}

# The real list: a few cities by their rows, every city by whole layers cut in ranges that follow each other.
real = json.load(open("cities.json"))
some = [e for e in real if e["city"] in ("Wakefield", "Singapore", "Quito")]
held = {r for a, b in bands(some) for r in range(min(a, b), max(a, b) + 1)}
assert some and all({int(c.key.split(",")[0]) for c in cells_in(*e["box"])} <= held for e in some)
whole = ranges(["sources"], real)
assert whole[0][0] == "tiles/sources/" and whole[-1][1] == "tiles/sources/~" and all(a[1] == b[0] and a[0] < a[1] for a, b in zip(whole, whole[1:]))
assert len(whole) < 1000, len(whole)
print("ok")
