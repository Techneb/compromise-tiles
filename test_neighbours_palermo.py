"""python3 test_neighbours_palermo.py — eleven comuni beside Palermo, each tiled whole by its own entry (owner,
2026-12-12), and their heights rows; no network."""
import json
from shapely.geometry import shape
from shapely.validation import make_valid
from builder.cells import bounds, contains

# In cities.json and counts-cities.json order, right after Palermo's: city, slug, town hall. Outlines from ISTAT's
# Confini delle unità amministrative a fini statistici al 1° gennaio 2025 (non generalised), CC BY 4.0.
NEW = {"Bagheria": ("bagheria", (38.0789, 13.511)), "Monreale": ("monreale", (38.0824, 13.2919)),
       "Carini": ("carini", (38.1331, 13.1822)), "Misilmeri": ("misilmeri", (38.0352, 13.4512)),
       "Villabate": ("villabate", (38.0757, 13.4433)), "Ficarazzi": ("ficarazzi", (38.0878, 13.4633)),
       "Capaci": ("capaci", (38.1703, 13.2391)), "Belmonte Mezzagno": ("belmonte-mezzagno", (38.0483, 13.3901)),
       "Altofonte": ("altofonte", (38.0446, 13.2981)), "Isola delle Femmine": ("isola-delle-femmine", (38.1985, 13.2487)),
       "Torretta": ("torretta", (38.1313, 13.2329))}

# cities.json: right after Palermo's, each whole and held to its outline; each box holds its outline, rounded outward
# to 1e-4. Isola delle Femmine is two pieces as ISTAT draws it (the comune and its islet).
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
first = names.index("Palermo") + 1
assert names[first:first + len(NEW)] == list(NEW), names[first:first + len(NEW)]
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
for city, (slug, _) in NEW.items():
    e = entries[names.index(city)]
    assert e == {"city": city, "streets": True, "district": f"{city} (whole municipality)", "box": e["box"],
                 "boundary": f"boundaries/{slug}.geojson"}, city
    g = outline[city]
    assert list(g) == ["type", "coordinates"] and g["type"] == ("MultiPolygon" if city == "Isola delle Femmine" else "Polygon"), city
    s, w, n, e_ = bounds(g)
    box = e["box"]
    assert box[0] <= s and box[1] <= w and n <= box[2] and e_ <= box[3], city
    assert s - box[0] < 1e-4 and w - box[1] < 1e-4 and box[2] - n < 1e-4 and box[3] - e_ < 1e-4, city
    assert all(round(x, 4) == x for x in box), city

# Each town hall lies in its own outline and in no other tiled one (every entry whose box holds it: Palermo and the
# other new ones).
def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]
for city, (_, (lat, lon)) in NEW.items():
    assert holding(lat, lon) == [city], (city, holding(lat, lon))

# No new outline overlaps a tiled one by more than 3e-6 deg² (two surveys' lines meeting): Palermo's outline reached
# into Altofonte's, Belmonte Mezzagno's, Monreale's and Torretta's by more, so theirs were cut by it.
def meet(a, b):
    (s1, w1, n1, e1), (s2, w2, n2, e2) = bounds(a), bounds(b)
    return s1 <= n2 and s2 <= n1 and w1 <= e2 and w2 <= e1
solid = lambda city: make_valid(shape(outline[city]))
for city in NEW:
    for other in outline:
        if other != city and meet(outline[city], outline[other]):
            assert solid(city).intersection(solid(other)).area < 3e-6, (city, other)
print("ok (Palermo's neighbours' entries and outlines)")

# counts-cities.json: one line each, right after Palermo's, at the town hall.
counts = [json.loads(line.rstrip(",\n")) for line in open("counts-cities.json") if line.startswith("{")]
cnames = [c["city"] for c in counts]
first = cnames.index("Palermo") + 1
assert cnames[first:first + len(NEW)] == list(NEW), cnames[first:first + len(NEW)]
for city, (_, (lat, lon)) in NEW.items():
    assert counts[cnames.index(city)] == {"city": city, "country": "Italy", "lat": lat, "lon": lon}, city
print("ok (Palermo's neighbours' counts)")
