"""The Tiles run's verdict (tiles.yml's verdict job): the build jobs carry on past a failed city, and this decides the run's
colour. Green while failed cities stay within `--share` of the cities built (5 % on the weekly run: a few cities among
hundreds fail every week, and a run that is always red is ignored), red above it, or when the feed job or a store step
failed, or the store could not be listed (nothing is built then). Lists the failed cities for the job summary. Reads the run's jobs as JSON lines (gh api ... --jq '.jobs[]')."""
import argparse
import json
import sys

STORE_STEPS = ("Upload tiles to R2", "Delete emptied tiles from R2", "Smoke-read uploaded tiles")


def verdict(jobs, share):
    """(ok, markdown) for the run's jobs."""
    builds = [j for j in jobs if j["name"].startswith("build (")]
    failed = [j for j in builds if j["conclusion"] not in ("success", "skipped")]
    store = [j for j in failed if any(s["name"] in STORE_STEPS and s["conclusion"] == "failure" for s in j.get("steps", []))]
    feed, remote = ([j for j in jobs if j["name"] == name and j["conclusion"] == "failure"] for name in ("feed", "remote"))
    allowed = int(share * len(builds))
    ok = len(failed) <= allowed and not store and not feed and not remote
    lines = [f"## Verdict: {'green' if ok else 'red'}",
             f"{len(failed)} of {len(builds)} cities failed; up to {allowed} keep the run green."]
    lines += [f"- {j['name'][7:-1]}{' (store)' if j in store else ''}" for j in failed]
    if store:
        lines.append("A store step failed: red whatever the count.")
    if feed:
        lines.append("The feed job failed: red.")
    if remote:
        lines.append("The store could not be listed, so nothing was built: red.")
    return ok, "\n".join(lines) + "\n"


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("jobs")
    a.add_argument("--share", type=float, default=0)
    args = a.parse_args()
    ok, text = verdict([json.loads(line) for line in open(args.jobs, encoding="utf-8") if line.strip()], args.share)
    print(text)
    sys.exit(0 if ok else 1)
