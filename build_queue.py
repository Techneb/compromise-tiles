"""The tile build queue (QUEUE.md): dispatches the next entry of build-queue.json as a Tiles run once no Tiles run is
waiting, and writes the queue's state to the job summary. Run by .github/workflows/queue.yml after every Tiles run,
every 30 minutes and by hand; `python3 build_queue.py --dry-run` prints what it would dispatch. Stdlib and the gh CLI.
On an error it opens or comments on the one issue titled "Build queue stalled"; the next clean run closes it."""
import datetime
import json
import os
import subprocess
import sys
import urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY", "Techneb/compromise-tiles")
QUEUE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build-queue.json")
WAITING = {"queued", "pending", "waiting", "requested"}
TILES_CAP = 8_500_000_000   # bytes under tiles/ in the store: past it the queue stops and says so (R2's free 10 GB)
STALL = datetime.timedelta(minutes=60)
ISSUE = "Build queue stalled"


def parse(iso):
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))


def title(name):
    """The run name tiles.yml gives a dispatch labelled `name`."""
    return f"Tiles · {name}"


def run_of(entry, runs):
    """The Tiles run that built this entry: its recorded id, else the newest run carrying its name; None if not yet dispatched."""
    if entry.get("run"):
        return next((r for r in runs if r["id"] == entry["run"]), {"id": entry["run"], "status": "?", "conclusion": None})
    return next((r for r in runs if r.get("display_title") == title(entry["name"])), None)


def sent_upto(entries, runs):
    """How many entries were sent: through the last one with a run. Entries go out in order, so an earlier entry whose
    run fell out of the 100 runs read (about three weeks) still counts as sent and is never dispatched twice."""
    return max((i + 1 for i, e in enumerate(entries) if run_of(e, runs)), default=0)


def next_entry(entries, runs):
    """The first entry after the last one sent, or None when the queue is empty."""
    i = sent_upto(entries, runs)
    return entries[i] if i < len(entries) else None


def slot_free(runs):
    """True when no Tiles run is waiting: tiles.yml's concurrency keeps one building and one waiting, and a new
    dispatch would cancel the waiting one."""
    return not any(r["status"] in WAITING for r in runs)


def stalled_since(entries, runs, now):
    """When the last Tiles run ended, if an entry waits, no Tiles run is queued or building, and that was over STALL ago."""
    if next_entry(entries, runs) is None or not runs or any(r["status"] != "completed" for r in runs):
        return None
    last = max(runs, key=lambda r: r["updated_at"])["updated_at"]
    return last if now - parse(last) > STALL else None


def state(run):
    if run is None:
        return "queued"
    if run["status"] == "completed":
        return {"success": "done", "cancelled": "cancelled"}.get(run["conclusion"], "failed")
    return "building" if run["status"] == "in_progress" else "waiting"


def summary(entries, held, runs):
    """The queue as a markdown table, for the job summary (this replaces the queue page that a cloud session kept)."""
    lines = ["| # | Entry | Layers | Cities | State | Run |", "|---|---|---|---|---|---|"]
    sent = sent_upto(entries, runs)
    for i, e in enumerate(entries, 1):
        r = run_of(e, runs)
        link = f"[{r['id']}](https://github.com/{REPO}/actions/runs/{r['id']})" if r else ""
        st = state(r) if r or i > sent else "sent (run older than the last 100)"
        lines.append(f"| {i} | {e['name']} | {e['layers']} | {e['only'] or 'every city'} | {st} | {link} |")
    for h in held:
        lines.append(f"| held | {h['name']} | {h['layers']} | {h['only']} | held: {h['why']} | |")
    return "\n".join(lines) + "\n"


def dispatch_fields(entry):
    """The dispatch's -f fields. `rebuild_before` (a date) re-cuts the stored buildings older than it: a source swap
    (Oakland's lidar, 2026-12-15: 3,170 of 4,126 cells kept the old heights, skipped as already in the store)."""
    fields = [f"inputs[layers]={entry['layers']}", f"inputs[only]={entry['only']}", f"inputs[label]={entry['name']}"]
    if entry.get("rebuild_before"): fields.append(f"inputs[rebuild_before]={entry['rebuild_before']}")
    return [x for f in fields for x in ("-f", f)]


def gh(*args):
    return subprocess.check_output(["gh", "api", *args], text=True)


def tiles_runs():
    return json.loads(gh(f"repos/{REPO}/actions/workflows/tiles.yml/runs?per_page=100"))["workflow_runs"]


def tiles_bytes():
    # Cloudflare answers Python's default user agent with a 403 (2026-12-14).
    req = urllib.request.Request("https://tiles.alephb.uk/stats.json", headers={"User-Agent": "compromise-tiles-queue/1.0"})
    with urllib.request.urlopen(req, timeout=60) as f:
        d = json.load(f)
    return d["bytes"] - d["other"]["bytes"]


def file_issue(problem, since):
    """The one issue (data-check.yml's pattern): opened on a problem, commented on while it lasts, closed by a clean run."""
    url = f"https://github.com/{REPO}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}"
    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    number = subprocess.check_output(
        ["gh", "issue", "list", "-R", REPO, "--state", "open", "--search", f'"{ISSUE}" in:title', "--json", "number,title",
         "--jq", f'[.[] | select(.title == "{ISSUE}")][0].number // empty'], text=True).strip()
    if problem and number:
        subprocess.check_call(["gh", "issue", "comment", number, "-R", REPO, "--body", f"{day}: {problem} ([run]({url}))"])
    elif problem:
        subprocess.check_call(["gh", "issue", "create", "-R", REPO, "--title", ISSUE, "--body", f"{problem}\n\nSince {since}. [Run]({url})."])
    elif number:
        subprocess.check_call(["gh", "issue", "close", number, "-R", REPO, "--comment", f"{day}: the queue runs again ([run]({url}))."])


def main(dry_run):
    now = datetime.datetime.now(datetime.timezone.utc)
    say, entries, held, runs = [], [], [], []
    try:
        step(dry_run, say, entries, held, runs)
    except Exception as e:  # any failure (a 403, gh down) is the issue's, not only a red run's
        say.append(f"::error title=Queue failed::{type(e).__name__}: {str(e)[:300]}")
    errors = [s.split("::", 2)[2] for s in say if s.startswith("::error")]
    report = "\n".join(say) + "\n\n" + summary(entries, held, runs)
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(report)
    if not dry_run:
        try:
            file_issue("; ".join(errors), stalled_since(entries, runs, now) or now.isoformat(timespec="minutes"))
        except Exception as e:
            print(f"::warning title=Issue not updated::{type(e).__name__}")
    return 1 if errors else 0


def step(dry_run, say, entries, held, runs):
    """One pass: fills say, entries, held and runs in place, so main can report what was read before a failure."""
    queue = json.load(open(QUEUE, encoding="utf-8"))
    entries += queue["entries"]
    held += queue.get("held", [])
    runs += tiles_runs()
    nxt = next_entry(entries, runs)
    if nxt is None:
        say.append("Queue empty: nothing to dispatch.")
    elif not slot_free(runs):
        say.append(f"A Tiles run is already waiting: {nxt['name']} goes next.")
    else:
        size = tiles_bytes()
        if size > TILES_CAP:
            say.append(f"::error title=Queue stopped::tiles/ is {size} bytes, over {TILES_CAP}: {nxt['name']} not dispatched.")
        elif dry_run:
            say.append(f"Would dispatch {nxt['name']}: layers={nxt['layers']} only={nxt['only']}")
        else:
            gh("-X", "POST", f"repos/{REPO}/actions/workflows/tiles.yml/dispatches", "-f", "ref=master", *dispatch_fields(nxt))
            say.append(f"Dispatched {nxt['name']} (tiles/ {size} bytes).")


if __name__ == "__main__":
    sys.exit(main("--dry-run" in sys.argv[1:]))
