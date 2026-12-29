# The build queue

Tile builds that would not fit one dispatch, or that wait on each other, go through a queue (2026-12-14). It
replaces a queue a cloud session kept in its own container, whose restarts left it idle.

- `build-queue.json` holds the entries, in order. Each one is a Tiles dispatch: `layers` and `only`, as typed by hand.
- `.github/workflows/queue.yml` runs `build_queue.py` after every Tiles run (tiles.yml's last job, `queue`, dispatches it: GitHub starts no `workflow_run` from a run the queue itself dispatched), every 30 minutes, and by hand. If no Tiles
  run is waiting, it dispatches the first entry that has no run yet, named `Tiles · <entry>` (tiles.yml's `label`
  input). `tiles.yml`'s concurrency keeps one run building and one waiting, and a new dispatch would cancel the one waiting.
- The queue knows an entry was sent by that run name, or by the `run` id written beside the entries dispatched by hand
  before the workflow existed. A failed run still counts as sent: queue a retry as a new entry
  (`retry-<what>`, only the cities that failed), with a name not used before.
- An entry may add `rebuild_before` (a date): the stored `buildings-v2/` tiles of its cities older than that date are
  built again, for a new height source; a run cut by the time limit is retried with the same date and resumes.
- It stops with an error, dispatching nothing, when `tiles/` in the store passes 8.5 GB (R2's free 10 GB); the size is listed once a week
  (`stats.py`), so it can be a week old.
- Any error (that one, a refused request) opens the one issue titled "Build queue stalled", or comments on it while it
  lasts; the next clean run closes it.
- With every entry sent it does nothing. The job summary of each Queue run shows the whole queue, with each
  entry's state and run.
- A held line waits, with its reason, until someone moves it into the entries.

## Adding a build

R2 bills writes and listings together past a million a month: a weekly run makes some 145,000, a new city about four a cell
(December 2026's new cities: 11.8 million). Spread a run that rewrites many tiles over several months.

Append an entry to `build-queue.json` on master, with a name not used before (`test_build_queue.py` checks the
names, the layers and that every city in `only` is in `cities.json`). Queue a city's build only once the pull request
that adds it is merged: the run builds from master. The new layer string for a whole new city is
`buildings,terraces-v2,venues,streets,streets-main,places,boundaries,transit,sources`.

A queued run builds 16 cities at once (the weekly one 8), so a large batch of cities ends sooner than the same cities in small
runs. England's lidar rows stay at three cities a run. A waiting run keeps the code it was sent with: after a change to
the build, cancel it and send it again under the same label.

An urgent entry may go ahead of the waiting ones, but below the last one sent: the queue takes the first entry after the
last one that has a run, so one put above that is never built.

## Checks after a build

- After a new row's first build, delete its `skip` entry in `probes.json` and run `check_data.py pick`: the data check
  passes over the row until then (105 rows had stayed off, 2026-12-28).
- After a rebuild for heights, compare the share of buildings with a height, and the cells that went down, with a
  `coverage.json` saved before it: a green run can still have lost some (Sheffield, 2026-12-28).
- After the first build of new neighbours, check the probes of new building rows; re-pick a hand-placed probe that
  lands under half cover.
- After a build that fails on more than 5 % of its cells, read the job's Failures. A source server that refused
  (England's lidar answering 429, Geofabrik, a city portal timing out) is retried as a new entry, one city at a time if
  it keeps refusing. A missing package or another code error is fixed first.
- Long runs: Auckland's builds reach the 290-minute job cap (Geofabrik and LINZ timeouts); the cells a run does not
  reach keep their last tile.

## Ledger: the dispatches before the queue workflow

The container's queue, 2026-12-08 to 2026-12-14, with each run's outcome on 2026-12-14. Later runs are the Tiles
runs named `Tiles · <entry>`.

| Dispatched | Entry | Run | Outcome |
|---|---|---|---|
| 2026-12-08T09:36Z | batch1 | [48031074956](https://github.com/Techneb/compromise-tiles/actions/runs/48031074956) | success |
| 2026-12-08T11:11Z | batch2 | [48047201240](https://github.com/Techneb/compromise-tiles/actions/runs/48047201240) | success |
| 2026-12-08T14:02Z | batch3 | [48076762870](https://github.com/Techneb/compromise-tiles/actions/runs/48076762870) | failure |
| 2026-12-08T19:03Z | palermo-transit | [48137433018](https://github.com/Techneb/compromise-tiles/actions/runs/48137433018) | cancelled |
| 2026-12-09T12:17Z | palermo-transit2 | [48300050049](https://github.com/Techneb/compromise-tiles/actions/runs/48300050049) | success |
| 2026-12-09T12:18Z | lisbon-terraces | [48300125517](https://github.com/Techneb/compromise-tiles/actions/runs/48300125517) | success |
| 2026-12-09T13:47Z | batch4 | [48316206838](https://github.com/Techneb/compromise-tiles/actions/runs/48316206838) | success |
| 2026-12-09T15:18Z | pass2 | [48334650078](https://github.com/Techneb/compromise-tiles/actions/runs/48334650078) | failure |
| 2026-12-09T21:23Z | retries | [48408501069](https://github.com/Techneb/compromise-tiles/actions/runs/48408501069) | cancelled |
| 2026-12-10T00:44Z | toulouse-europe | [48442329645](https://github.com/Techneb/compromise-tiles/actions/runs/48442329645) | success |
| 2026-12-10T09:16Z | retries | [48512782994](https://github.com/Techneb/compromise-tiles/actions/runs/48512782994) | success |
| 2026-12-10T09:16Z | batch6 | [48512865618](https://github.com/Techneb/compromise-tiles/actions/runs/48512865618) | success |
| 2026-12-10T10:26Z | brussels-communes | [48524910847](https://github.com/Techneb/compromise-tiles/actions/runs/48524910847) | success |
| 2026-12-10T12:19Z | fr-east-communes | [48544302033](https://github.com/Techneb/compromise-tiles/actions/runs/48544302033) | success |
| 2026-12-10T13:56Z | fr-west-communes | [48561832207](https://github.com/Techneb/compromise-tiles/actions/runs/48561832207) | cancelled |
| 2026-12-10T15:27Z | fr-west+strasbourg | [48580459268](https://github.com/Techneb/compromise-tiles/actions/runs/48580459268) | success |
| 2026-12-10T15:39Z | survey4 | [48583103766](https://github.com/Techneb/compromise-tiles/actions/runs/48583103766) | failure |
| 2026-12-10T17:35Z | london-terraces | [48605928395](https://github.com/Techneb/compromise-tiles/actions/runs/48605928395) | success |
| 2026-12-10T19:26Z | batch3-retry | [48628110659](https://github.com/Techneb/compromise-tiles/actions/runs/48628110659) | success |
| 2026-12-10T21:36Z | batch5-1 | [48653113979](https://github.com/Techneb/compromise-tiles/actions/runs/48653113979) | cancelled |
| 2026-12-10T23:38Z | london-sources | [48674324352](https://github.com/Techneb/compromise-tiles/actions/runs/48674324352) | success |
| 2026-12-11T01:27Z | fr-rings | [48690201383](https://github.com/Techneb/compromise-tiles/actions/runs/48690201383) | success |
| 2026-12-11T03:39Z | gdl-neighbours | [48707364907](https://github.com/Techneb/compromise-tiles/actions/runs/48707364907) | success |
| 2026-12-11T09:10Z | eu-neighbours | [48751561775](https://github.com/Techneb/compromise-tiles/actions/runs/48751561775) | failure |
| 2026-12-11T09:20Z | us-neighbours | [48753104076](https://github.com/Techneb/compromise-tiles/actions/runs/48753104076) | failure |
| 2026-12-11T12:05Z | fr-ring2 | [48778977123](https://github.com/Techneb/compromise-tiles/actions/runs/48778977123) | success |
| 2026-12-11T14:14Z | eng-salford | [48800116029](https://github.com/Techneb/compromise-tiles/actions/runs/48800116029) | failure |
| 2026-12-11T16:49Z | eng-trafford | [48829231292](https://github.com/Techneb/compromise-tiles/actions/runs/48829231292) | cancelled |
| 2026-12-11T18:37Z | eng-gateshead | [48849321126](https://github.com/Techneb/compromise-tiles/actions/runs/48849321126) | cancelled |
| 2026-12-11T18:39Z | us-alexandria-retry | [48849685040](https://github.com/Techneb/compromise-tiles/actions/runs/48849685040) | failure |
| 2026-12-11T18:44Z | survey4-retry | [48850617741](https://github.com/Techneb/compromise-tiles/actions/runs/48850617741) | cancelled |
| 2026-12-11T19:29Z | eng-salford | [48858650503](https://github.com/Techneb/compromise-tiles/actions/runs/48858650503) | success |
| 2026-12-11T20:41Z | survey4-retry | [48871314978](https://github.com/Techneb/compromise-tiles/actions/runs/48871314978) | failure |
| 2026-12-11T22:12Z | us-alexandria-retry2 | [48886717494](https://github.com/Techneb/compromise-tiles/actions/runs/48886717494) | success |
| 2026-12-12T00:03Z | eng-trafford | [48902837320](https://github.com/Techneb/compromise-tiles/actions/runs/48902837320) | success |
| 2026-12-12T01:38Z | eng-gateshead | [48914087029](https://github.com/Techneb/compromise-tiles/actions/runs/48914087029) | success |
| 2026-12-12T03:29Z | eng-wirral | [48925317977](https://github.com/Techneb/compromise-tiles/actions/runs/48925317977) | success |
| 2026-12-12T11:06Z | eng-sefton | [48966715446](https://github.com/Techneb/compromise-tiles/actions/runs/48966715446) | success |
| 2026-12-12T11:13Z | batch5-1 | [48967335839](https://github.com/Techneb/compromise-tiles/actions/runs/48967335839) | cancelled |
| 2026-12-12T11:14Z | palermo-neighbours | [48967455917](https://github.com/Techneb/compromise-tiles/actions/runs/48967455917) | success |
| 2026-12-12T12:43Z | lille-neighbours | [48975572242](https://github.com/Techneb/compromise-tiles/actions/runs/48975572242) | success |
| 2026-12-13T02:07Z | batch5-1 | [49054656851](https://github.com/Techneb/compromise-tiles/actions/runs/49054656851) | failure |
| 2026-12-13T02:09Z | batch5-2 | [49054861024](https://github.com/Techneb/compromise-tiles/actions/runs/49054861024) | cancelled |
| 2026-12-13T02:15Z | batch5-3 | [49055346877](https://github.com/Techneb/compromise-tiles/actions/runs/49055346877) | cancelled |
| 2026-12-13T02:20Z | batch5-1 | [49055784623](https://github.com/Techneb/compromise-tiles/actions/runs/49055784623) | success |
| 2026-12-13T02:20Z | batch5-2 | [49055826744](https://github.com/Techneb/compromise-tiles/actions/runs/49055826744) | failure |
| 2026-12-13T09:04Z | batch5-3 | [49090480013](https://github.com/Techneb/compromise-tiles/actions/runs/49090480013) | success |
| 2026-12-13T09:04Z | batch5-4 | [49090522990](https://github.com/Techneb/compromise-tiles/actions/runs/49090522990) | success |
| 2026-12-13T11:02Z | batch5-5 | [49101470842](https://github.com/Techneb/compromise-tiles/actions/runs/49101470842) | success |
| 2026-12-13T12:47Z | batch5-6 | [49111363088](https://github.com/Techneb/compromise-tiles/actions/runs/49111363088) | success |
| 2026-12-13T14:24Z | batch5-7 | [49121157546](https://github.com/Techneb/compromise-tiles/actions/runs/49121157546) | success |
| 2026-12-13T15:44Z | auckland-retry | [49129513227](https://github.com/Techneb/compromise-tiles/actions/runs/49129513227) | success |
| 2026-12-13T17:27Z | all-sources | [49140470637](https://github.com/Techneb/compromise-tiles/actions/runs/49140470637) | failure |
| 2026-12-13T20:50Z | palermo-buildings | [49162088319](https://github.com/Techneb/compromise-tiles/actions/runs/49162088319) | success |
| 2026-12-14T08:59Z | barcelona-amb | [49249374809](https://github.com/Techneb/compromise-tiles/actions/runs/49249374809) | in_progress |
| 2026-12-14T08:59Z | retry-preston-isola | [49249449452](https://github.com/Techneb/compromise-tiles/actions/runs/49249449452) | pending |

`watch.json` (2026-12-14) lists rows whose feed was dead or short: once one answers cleanly on or after its
retry date, the weekly data check's report flags it `back` with the entry to add here; drop the row from
`watch.json` once the entry is queued.
