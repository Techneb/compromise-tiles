"""One DGT login check (2026-12-18): log in, find one Braga sheet in the catalogue, download its MDS and MDT, stop.
Run by dgt-check.yml with DGT_USERNAME and DGT_PASSWORD; prints nothing of the login (redact)."""
import sys
from builder.buildings_measured import dgt_downloads, dgt_get, dgt_login, portugal_chunk, pt_tm06
from builder.formats import geotiff
from builder.net import redact

def main():
    e, n = pt_tm06(41.5499, -8.4270)                      # Braga's Sé
    e0, n0 = int(e // 1000 * 1000), int(n // 1000 * 1000)
    try:
        dgt_login(); print("login: ok")
        urls = dgt_downloads(e0, n0); print(f"catalogue: {sorted(urls)} for the sheet at {e0},{n0}")
        for kind, url in sorted(urls.items()):
            west, north, width, height, values = dgt_get(url, geotiff)
            valid = [v for v in values if v > -900]
            print(f"{kind}: {width}x{height}, corner {west},{north}, {len(valid)} valid, {min(valid):.1f}–{max(valid):.1f} m")
        heights = [v for v in portugal_chunk(2 * e0, 2 * n0) if v > 0]   # the build's own path: placed, MDS less MDT
        print(f"heights: {len(heights)} pixels above ground, highest {max(heights) / 10:.1f} m")
    except Exception as e:  # noqa: BLE001 — the check's whole answer
        print("FAILED:", redact(f"{type(e).__name__}: {e}")); sys.exit(1)

if __name__ == "__main__": main()
