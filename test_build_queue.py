"""build_queue.py's pure logic (no network): which entry goes next, when the slot is free, and the queue file's shape."""
import json

import build_queue as q

E = [{"name": "a", "layers": "buildings", "only": "X", "run": 1},
     {"name": "b", "layers": "sources", "only": "Y"},
     {"name": "c", "layers": "sources", "only": ""}]


def run(i, status="completed", conclusion="success", name=None, updated="2026-12-14T10:00:00Z"):
    return {"id": i, "status": status, "conclusion": conclusion, "display_title": q.title(name) if name else "Tiles", "updated_at": updated}


def test_next_skips_recorded_and_named_runs():
    assert q.next_entry(E, [run(1)])["name"] == "b"
    assert q.next_entry(E, [run(1), run(2, name="b")])["name"] == "c"
    assert q.next_entry(E, [run(1), run(2, name="b"), run(3, name="c")]) is None


def test_an_entry_whose_run_aged_out_is_not_sent_again():
    # b's run is older than the runs read, but c's is there: b was sent before c.
    assert q.next_entry(E, [run(3, name="c")]) is None
    assert "sent (run older" in q.summary(E, [], [run(3, name="c")])


def test_a_failed_run_still_counts_as_dispatched():
    assert q.next_entry(E, [run(2, conclusion="failure", name="b")])["name"] == "c"


def test_slot():
    assert q.slot_free([run(1), run(2, status="in_progress")])
    assert not q.slot_free([run(2, status="in_progress"), run(3, status="pending")])
    assert not q.slot_free([run(3, status="queued")])


def test_states_and_summary():
    assert q.state(None) == "queued"
    assert q.state(run(1, status="in_progress")) == "building"
    assert q.state(run(1, status="pending")) == "waiting"
    assert q.state(run(1, conclusion="failure")) == "failed"
    s = q.summary(E, [{"name": "h", "layers": "buildings", "only": "Z", "why": "server down"}], [run(1)])
    assert "| 1 | a | buildings | X | done |" in s and "| 3 | c | sources | every city | queued |" in s and "held: server down" in s


def test_stalled_since():
    now = q.parse("2026-12-14T11:30:00Z")
    assert q.stalled_since(E, [run(1)], now) == "2026-12-14T10:00:00Z", "b waits and the last run ended 90 min ago"
    assert q.stalled_since(E, [run(1, updated="2026-12-14T11:00:00Z")], now) is None, "30 min is not a stall"
    assert q.stalled_since(E, [run(1), run(2, status="in_progress")], now) is None, "a run is building"
    assert q.stalled_since(E, [run(1), run(2, name="b"), run(3, name="c")], now) is None, "nothing waits"
    assert q.stalled_since(E, [], now) is None, "no run to date it from"


def test_queue_file():
    d = json.load(open(q.QUEUE, encoding="utf-8"))
    names = [e["name"] for e in d["entries"]]
    assert len(names) == len(set(names)), "entry names must be unique: the run name finds them"
    cities = {c["city"] for c in json.load(open("cities.json", encoding="utf-8"))}
    for e in d["entries"] + d["held"]:
        assert set(e) <= {"name", "layers", "only", "run", "why", "rebuild_before"} and e["layers"], e
        unknown = [c for c in e["only"].split(",") if c and c not in cities]
        assert not unknown, (e["name"], unknown)
    assert all(h.get("why") for h in d["held"])


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
    print("ok")


def test_dispatch_fields_carry_rebuild_before_only_when_set():
    assert "inputs[rebuild_before]=2026-12-15" in q.dispatch_fields({"name": "n", "layers": "buildings", "only": "X", "rebuild_before": "2026-12-15"})
    assert not any("rebuild_before" in f for f in q.dispatch_fields(E[1]))
