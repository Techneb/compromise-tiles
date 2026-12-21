"""heights/singapore_hdb.py's join of HDB's two block datasets, and the Singapore row: no network, invented blocks."""
import sys
sys.path.insert(0, "heights")
import singapore_hdb as sg
from builder.buildings_measured import singapore_hdb_height
from builder.shapes import Floors
import make_tiles as mt

# Two towns, each with a street holding blocks 1 and 2 (the numbers repeat across towns, as HDB's do). Code A's blocks
# 1, 2, 3 are sure (only Town One's street holds 3); code B's 1, 2 lie by A's but every count ties between the towns'
# streets: B takes the street of the towns near it, Town One's. Code C (block 9) is on no street: left out.
rows = [("1", "ONE ST", "T1", 10), ("2", "ONE ST", "T1", 12), ("3", "ONE ST", "T1", 4),
        ("1", "TWO ST", "T2", 20), ("2", "TWO ST", "T2", 25)]
blocks = [("1", "A", (1.30, 103.80)), ("2", "A", (1.301, 103.80)), ("3", "A", (1.302, 103.80)),
          ("1", "B", (1.303, 103.80)), ("9", "C", (1.40, 103.90))]
assert sg.join(rows, blocks) == [(1.30, 103.80, 10), (1.301, 103.80, 12), (1.302, 103.80, 4), (1.303, 103.80, 10)], sg.join(rows, blocks)
print("ok (join)")

# A courtyard block: the outer ring's mean falls in the hole, the point moves to the widest span inside.
outer = [(0, 0), (10, 0), (10, 10), (0, 10)]
hole = [(2, 2), (2, 8), (8, 8), (8, 2)]
assert sg.inside_point([outer]) == (5, 5) and sg.inside_point([outer, hole]) == (5, 1), sg.inside_point([outer, hole])
print("ok (inside point)")

# The row: HDB's floors × 3 m on the snapshot's first block, credited with Google's raster; not a survey.
row = next(b for b in mt.CITY_BUILDINGS if b["city"] == "Singapore")
assert row["combine"] == "floors" and mt.CREDIT["Singapore"] == "HDB+GoogleOpenBuildings" and "Singapore" not in mt.SURVEY
with open("heights/singapore-hdb.csv") as f: lat, lon, n = f.readlines()[1].strip().split(",")
d = 0.0001
outline = [{"latitude": float(lat) + a, "longitude": float(lon) + b} for a, b in ((-d, -d), (-d, d), (d, d), (d, -d))]
height = singapore_hdb_height()(outline)
assert isinstance(height, Floors) and height == 3 * int(n), height
print("ok (Singapore row)")
