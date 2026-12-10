"""python3 test_events.py — the events tiles from a made-up Discovery answer (its documented shape), no network."""
import datetime, json, os, subprocess, sys, tempfile
from events import DEEP, PAGE, circle, fetch, queries, row, tiles

answer = json.load(open("fixtures/ticketmaster-events.json", encoding="utf-8"))
events = answer["_embedded"]["events"]

# On sale, at a known time and place: the one without a time, the cancelled one and the one without a point are left out.
assert [bool(row(e)) for e in events] == [True, True, False, False, False, True, True]
assert row(events[0]) == {"id": "Z698xZ2qZa001", "name": "Orchestre de Test", "start": "2026-12-10T19:00:00Z",
                          "coordinate": {"latitude": 48.8719, "longitude": 2.3316}, "venue": "Salle Exemple", "kind": "music",
                          "url": "https://www.ticketmaster.fr/fr/manifestation/orchestre-de-test-billet/idmanif/100001",
                          "source": "ticketmaster"}
# No venue name, a segment outside the four kinds: both keys absent.
assert "venue" not in row(events[5]) and "kind" not in row(events[5])
# A link that is not https, or a point at 0,0, is no row.
assert row({**events[0], "url": "http://x"}) is None
assert row({**events[0], "_embedded": {"venues": [{"location": {"latitude": "0", "longitude": "0"}}]}}) is None

# By ~4 km cell, by start then id, an id once.
cells = tiles(events)
assert {k: [r["id"][-1] for r in v] for k, v in cells.items()} == {"1221,58": ["6", "1"], "1221,56": ["2"]}
# Truncation toward zero, as the other layers' keys (Valencia's longitude).
assert list(tiles([{**events[0], "_embedded": {"venues": [{"location": {"latitude": "39.4567", "longitude": "-0.3733"}}]}}])) == ["986,-9"]

# One circle around every box of a city; one query a day.
lat, lon, radius = circle([[48.815, 2.224, 48.902, 2.47]])
assert (round(lat, 4), round(lon, 4), radius) == (48.8585, 2.347, 11)
qs = list(queries([[48.815, 2.224, 48.902, 2.47]], datetime.date(2026, 12, 31), 2))
assert [q["startDateTime"] for q in qs] == ["2026-12-31T00:00:00Z", "2027-01-01T00:00:00Z"] and qs[0]["endDateTime"] == "2026-12-31T23:59:59Z"
assert qs[0]["latlong"] == "48.8585,2.3470" and qs[0]["radius"] == 11

# Every page, never past the API's deep-paging limit; the key travels in the URL only.
asked = []
def pages(total):
    def get(url):
        asked.append(url)
        return {"_embedded": {"events": [{"id": len(asked)}]}, "page": {"totalPages": total}}
    return get
asked.clear(); assert len(fetch(qs[0], "K", pages(3))) == 3 and "page=2" in asked[-1] and "apikey=K" in asked[0]
asked.clear(); assert len(fetch(qs[0], "K", pages(40))) == DEEP // PAGE
asked.clear(); assert fetch(qs[0], "K", lambda url: {"page": {"totalPages": 0}}) == []

# The command: saved answers to out/events/<key>.json; without a key, nothing and exit 0.
with tempfile.TemporaryDirectory() as tmp:
    saved = os.path.join(tmp, "saved"); os.mkdir(saved)
    json.dump(answer, open(os.path.join(saved, "0.json"), "w"))
    out = subprocess.run([sys.executable, "events.py", "build", "--out", tmp, "--pages", saved], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "3 events in 2 cells (of 7 read)", out.stdout
    assert json.load(open(os.path.join(tmp, "events", "1221,58.json"), encoding="utf-8")) == cells["1221,58"]
    env = {k: v for k, v in os.environ.items() if k != "TICKETMASTER_KEY"}
    none = subprocess.run([sys.executable, "events.py", "build", "--out", os.path.join(tmp, "x"), "--only", "Paris"], capture_output=True, text=True, env=env)
    assert none.returncode == 0 and "not set" in none.stdout and not os.path.exists(os.path.join(tmp, "x"))
print("ok")
