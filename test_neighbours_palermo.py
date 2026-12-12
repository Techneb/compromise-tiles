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

# Heights: Palermo's Carta Tecnica Comunale stops at the Comune's line. Regione Siciliana's 1:2000 DBTRS (SITR, CART
# 2000; CC BY 4.0 on its download page), Catania's source, covers ten of the eleven: each its own row, held to its
# outline and named for its own credit, before Palermo's. Monreale's town is outside the survey (166 units, in its
# hamlets): OSM's heights.
import make_tiles as mt
from builder.buildings_table import dbtrs_height
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
order = [b["city"] for b in mt.CITY_BUILDINGS]
measured = [c for c in NEW if c != "Monreale"]
ring = row[measured[0]]["fetch"]
for city in measured:
    b = row[city]
    assert b["fetch"] is ring and b["boundary"] == outline[city] and b["combine"] is None and b["credit"] is None, city
    assert (b["lat"][0], b["lon"][0], b["lat"][1], b["lon"][1]) == tuple(entries[names.index(city)]["box"]), city
    assert order.index(city) < order.index("Palermo"), city
    assert mt.CREDIT[city] == city
assert "Monreale" not in row and len(set(order)) == len(order)
assert row["Catania"]["fetch"].__code__ is ring.__code__   # one DBTRS fetch, two caps
at = lambda lat, lon: mt.building_source(mt.cells_in(lat, lon, lat, lon)[0])
assert at(*NEW["Monreale"][1]) == "OSM"
assert at(38.1112, 13.3524) == "Palermo"   # Palermo's own town hall still reads the Comune's survey
# Eaves minus ground, metres. Over 45 m is the flagged guess: in these comuni, units of 5–160 m² read 90–257 m
# (quota errors); the tallest plausible read 36–42 m. Catania's row keeps no cap.
assert dbtrs_height({"quotaterra": 12.5, "quotagrond": 30.0}, 45) == 17.5
assert dbtrs_height({"quotaterra": 12.0, "quotagrond": 257.5}, 45) is None
assert dbtrs_height({"quotaterra": 0, "quotagrond": 9.0}, 45) == 9.0
assert dbtrs_height({"quotaterra": None, "quotagrond": 9.0}, 45) is None and dbtrs_height({"quotaterra": 3, "quotagrond": None}) is None
assert dbtrs_height({"quotaterra": 12.0, "quotagrond": 257.5}) == 245.5
# A probe cell at each row's town hall, or beside it where the hall's cell centre is past the outline (Isola delle
# Femmine's, in the harbour); each probe cell takes its own row.
probes = json.load(open("probes.json"))
for city in measured:
    lat, lon = NEW[city][1]
    ky, kx = map(int, probes[f"buildings/{city}"]["key"].split(","))
    assert abs(ky - int(lat * 500)) <= 1 and abs(kx - int(lon * 500)) <= 1, city
    assert (ky, kx) == (int(lat * 500), int(lon * 500)) or city == "Isola delle Femmine", city
    assert mt.building_source(mt.Cell(ky, kx)) == city, city
print("ok (Palermo's neighbours' heights rows)")
