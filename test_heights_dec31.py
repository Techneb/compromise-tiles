"""python3 test_heights_dec31.py — DGT's LiDAR for Lisbon, Almada and Oeiras, Overture's estimates for Gentofte, and for
Copenhagen only where neither a mapper nor the city gives a height (2026-12-31); no network."""
import os
from builder import patch
from builder.shapes import building
import make_tiles as mt
from builder.buildings_measured import DGT_LOGIN, portugal
from builder.buildings_table import OVERTURE, from_survey, overture_heights, then_estimated

row = {b["city"]: b for b in mt.CITY_BUILDINGS}
at = lambda lat, lon: mt.building_source(mt.cells_in(lat, lon, lat, lon)[0])
for city in ("Lisbon", "Almada", "Oeiras"):
    assert row[city]["fetch"] is portugal and row[city]["combine"] == "metres" and row[city]["login"] == DGT_LOGIN, city
before = {k: os.environ.get(k) for k in DGT_LOGIN}
os.environ.update(dict.fromkeys(DGT_LOGIN, "x"))
assert at(38.7130, -9.1450) == "Lisbon" and at(38.6797, -9.1574) == "Almada" and at(38.6910, -9.3108) == "Oeiras"
assert at(38.7735, -9.2215) == "Amadora"
for k, v in before.items(): os.environ.pop(k) if v is None else os.environ.update({k: v})
assert at(55.7310, 12.5770) == "Gentofte" and row["Gentofte"]["credit"] == "Overture"
assert at(55.6761, 12.5683) == "Copenhagen" == at(55.6780, 12.5320)
assert mt.combined_name("Copenhagen") == "Copenhagen+Overture+OSM" and from_survey("Copenhagen+Overture+OSM") and from_survey("Copenhagen+OSM")
# DuckDB is installed for every row that reads Overture (heights-dk failed without it, 2026-12-31), and for no other.
assert {"Copenhagen", "Gentofte"} <= OVERTURE and "Lisbon" not in OVERTURE
assert OVERTURE >= {b["city"] for b in mt.CITY_BUILDINGS if b["fetch"] is overture_heights or b["footprints"]}
assert not from_survey("Overture+OSM") and not from_survey("HDB+GoogleOpenBuildings+OSM")

# Five squares in a row: a mapper's height, a mapper's levels, one the city measures, one only Overture knows, one nobody does.
square = lambda i: [{"latitude": 55.6 + a, "longitude": 12.5 + i * .001 + o} for a, o in ((0, 0), (0, .0002), (.0002, .0002), (.0002, 0))]
osm = [dict(building(square(0), 20.0), tagged="height"), dict(building(square(1), 9.0), tagged="levels")] + [building(square(i)) for i in (2, 3, 4)]
city, estimates = [building(square(2), 14.0)], [building(square(i), 5.0) for i in range(4)]
patch(osm_footprints=lambda r: osm, overture_heights=lambda r: estimates)
got = mt.combined(osm, then_estimated(lambda r: city)((0, 0, 0, 0)), True)
assert [b["height"] for b in got] == [20.0, 9.0, 14.0, 5.0, 15.0] and [bool(b.get("guessed")) for b in got] == [False] * 4 + [True], got
print("ok")
