"""python3 test_portugal_dgt.py — DGT's lidar for Braga, Coimbra and Faro (2026-12-18): the sheet grid, the rows passed over
without the login, the login and download flow on fakes, and the login in no log line or error; no network."""
import array, json, os, struct, urllib.parse, urllib.request
import builder.buildings_measured as bm
import builder.buildings_table as bt
import make_tiles as mt
from builder import patch
from builder.net import redact, SourceError

real_get = bm.get
for k in bm.DGT_LOGIN: os.environ.pop(k, None)
LANDMARKS = {"Braga": (41.5503, -8.42), "Coimbra": (40.2111, -8.4292), "Faro": (37.0154, -7.9351)}

# The grid: PT-TM06 at the corners of DGT's own items (their STAC geometry, 2026-12-18), and each landmark's sheet as the
# live search named it.
for (lon, lat), corner in (((-8.6574326, 41.1709905), (-44000, 167000)), ((-8.6454465, 41.1620401), (-43000, 166000)),
                           ((-8.0735412, 41.1541597), (5000, 165000))):
    e, n = bm.pt_tm06(lat, lon)
    assert abs(e - corner[0]) < 0.5 and abs(n - corner[1]) < 0.5, (lat, lon, e, n)
def sheet_of(lat, lon):
    e, n = bm.pt_tm06(lat, lon)
    return int(e // 1000 * 1000), int(n // 1000 * 1000)
assert {c: bm.dgt_sheet(*sheet_of(*p)) for c, p in LANDMARKS.items()} == {"Braga": "176510", "Coimbra": "174361", "Faro": "217006"}
assert bm.dgt_sheet(-44000, 166000) == "156467" and bm.dgt_sheet(5000, 165000) == "205466"
print("ok (the sheet grid)")

# The rows: Braga, Coimbra and Faro behind the login, held to their outlines; Funchal none (DGT has no Madeira lidar).
row = {b["city"]: b for b in mt.CITY_BUILDINGS}
assert "Funchal" not in row and mt.building_source(mt.cells_in(32.6497, -16.9086, 32.6497, -16.9086)[0]) == "OSM"
for city in LANDMARKS: assert row[city]["fetch"] is bm.portugal and row[city]["login"] == ("DGT_USERNAME", "DGT_PASSWORD"), city

# No login: each row passed over (OSM, as before the rows), one neutral line a city, nothing asked.
logged = []
def no_network(*a, **k): raise AssertionError("asked DGT without the login")
patch(get=no_network, log=logged.append)
bt._passed_over.clear()
for _ in range(2):
    for city, (lat, lon) in LANDMARKS.items():
        assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == "OSM", city
os.environ["DGT_USERNAME"] = "someone"   # one of the two is not enough
assert mt.building_source(mt.cells_in(41.5503, -8.42, 41.5503, -8.42)[0]) == "OSM"
del os.environ["DGT_USERNAME"]
assert logged == [f"  {c} buildings: DGT_USERNAME and DGT_PASSWORD not set, skipping (OSM heights)" for c in LANDMARKS], logged
print("ok (no login: OSM heights, said once)")

# With the login: the rows hold their cells, and a footprint reads MDS less MDT through the login and the search.
USER, PASSWORD = "dgt-user-s3cret", "dgt-pass-s3cret&=x"
os.environ.update(DGT_USERNAME=USER, DGT_PASSWORD=PASSWORD)
for city, (lat, lon) in LANDMARKS.items():
    assert mt.building_source(mt.cells_in(lat, lon, lat, lon)[0]) == city, city

def sheet_tiff(e0, n0, value):
    """A DGT sheet: a classic TIFF, 2000 px of float32 at 0.5 m in one strip, its tie point the north-west corner."""
    ifd = 8 + 2 + 10 * 12 + 4
    scale, tie, data = ifd, ifd + 24, ifd + 72
    tags = [(256, 3, 1, 2000), (257, 3, 1, 2000), (258, 3, 1, 32), (259, 3, 1, 1), (273, 4, 1, data), (278, 3, 1, 2000),
            (279, 4, 1, 16_000_000), (339, 3, 1, 3), (33550, 12, 3, scale), (33922, 12, 6, tie)]
    out = b"II*\0" + struct.pack("<IH", 8, len(tags))
    out += b"".join(struct.pack("<HHI", t, k, n) + struct.pack("<HH" if k == 3 else "<I", *((v, 0) if k == 3 else (v,)))
                    for t, k, n, v in tags) + struct.pack("<I", 0)
    out += struct.pack("<3d", 0.5, 0.5, 0.0) + struct.pack("<6d", 0, 0, 0, e0 + 0.25, n0 + 1000 - 0.25, 0)   # the first pixel's centre, as DGT's files give it
    return out + array.array("f", [value]) * 4_000_000

LOGIN_PAGE = (b'<html><form id="kc-form-login" class="pf-v5-c-form" onsubmit="login.disabled = true; return true;" '
              b'action="https://auth.cdd.dgterritorio.gov.pt/realms/dgterritorio/login-actions/authenticate?session_code=a&amp;tab_id=b" '
              b'method="post"><input id="username" name="username"/></form></html>')
AUTHENTICATE = "https://auth.cdd.dgterritorio.gov.pt/realms/dgterritorio/login-actions/authenticate?session_code=a&tab_id=b"
e0, n0 = sheet_of(*LANDMARKS["Braga"])
asked, logins, expired = [], [], [1]
def fake_dgt(url, data=None, parse=None, opener=None, **k):
    asked.append(url)
    if url == bm.DGT + "/auth/login": assert opener; return LOGIN_PAGE
    if url == AUTHENTICATE:
        assert opener and k.get("waits") == ()   # the form's code is single-use: never posted twice
        logins.append(urllib.parse.parse_qs(data.decode()))
        return b"<html><body>Centro de Dados</body></html>"
    if url == bm.DGT + "/dgt-be/v1/search":
        point = json.loads(data)["filter"]["args"][0]["args"][1]["coordinates"]
        assert abs(bm.pt_tm06(point[1], point[0])[0] - (e0 + 500)) < 0.01 and opener is None   # the search is public
        items = [{"id": f"{c}-50cm-{s}-07-2025", "collection": f"{c}-50cm", "properties": {"datetime": d},
                  "assets": {"data": {"href": f"{bm.DGT}/dgt-be/v1/download/{c}{s}{d[:4]}"}}}
                 for c in ("MDS", "MDT") for s, d in ((bm.dgt_sheet(e0, n0), "2026-04-23"), (bm.dgt_sheet(e0, n0), "2024-01-01"),
                                                     (bm.dgt_sheet(e0 + 1000, n0), "2026-04-23"))]
        return parse(json.dumps({"features": items}).encode())
    assert opener, url   # a download goes through the session
    if expired: expired.pop(); raise SourceError("cdd.dgterritorio.gov.pt: HTTP 401")   # the session ended once
    assert url in (f"{bm.DGT}/dgt-be/v1/download/MDS{bm.dgt_sheet(e0, n0)}2026", f"{bm.DGT}/dgt-be/v1/download/MDT{bm.dgt_sheet(e0, n0)}2026"), url
    return parse(sheet_tiff(e0, n0, 130.0 if "MDS" in url else 110.0))
patch(get=fake_dgt)
bm._dgt.clear(); bm._portugal.clear()
lat, lon = LANDMARKS["Braga"]
square = [{"latitude": lat + a, "longitude": lon + o} for a, o in ((0, 0), (0, 1e-4), (1e-4, 1e-4), (1e-4, 0))]
assert bm.portugal_height(square) == 20.0
assert logins == [{"username": [USER], "password": [PASSWORD]}] * 2, logins   # in again after the 401, the form each time
assert asked.count(bm.DGT + "/dgt-be/v1/search") == 1 and bm.portugal_height(square) == 20.0 and asked.count(bm.DGT + "/dgt-be/v1/search") == 1
print("ok (login, search and download, on fakes)")

# A download sent to the login page is a 401, not the login page's HTML; any other redirect is followed.
handler, request = bm._NoLoginPage(), urllib.request.Request(f"{bm.DGT}/dgt-be/v1/download/x")
try:
    handler.redirect_request(request, None, 302, "Found", {}, "https://cdd.dgterritorio.gov.pt/auth/login")
    raise AssertionError("followed the redirect to the login page")
except urllib.error.HTTPError as e: assert e.code == 401
assert handler.redirect_request(request, None, 302, "Found", {}, "https://store.example.org/sheet.tif").full_url == "https://store.example.org/sheet.tif"
print("ok (the session's end, a 401)")

# The login never reaches a log line or an error: a refused login, an error echoing the request, a download's error.
assert redact(f"a {USER} b {PASSWORD} c {urllib.parse.quote_plus(PASSWORD)}") == "a *** b *** c ***"
def refused(url, data=None, parse=None, opener=None, **k):
    return LOGIN_PAGE if url == bm.DGT + "/auth/login" else LOGIN_PAGE + b'<span id="input-error">Invalid</span>'
def echoing(url, data=None, parse=None, opener=None, **k):
    if url == bm.DGT + "/auth/login": return LOGIN_PAGE
    raise SourceError(f"auth.cdd.dgterritorio.gov.pt: HTTP 500 for {data!r} {USER} {PASSWORD}")
def failing_download(url, data=None, parse=None, opener=None, **k):
    if url == bm.DGT + "/auth/login": return LOGIN_PAGE
    if url == AUTHENTICATE: return b"<html>ok</html>"
    raise SourceError(f"cdd.dgterritorio.gov.pt: HTTP 403 {USER}:{PASSWORD}")
errors = []
for fake in (refused, echoing, failing_download):
    patch(get=fake); bm._dgt.clear()
    try: bm.dgt_get(f"{bm.DGT}/dgt-be/v1/download/x", bm.geotiff); raise AssertionError(fake.__name__)
    except SourceError as e: errors.append(str(e))
assert len(errors) == 3 and "refused" in errors[0] and all("***" in e for e in errors[1:]), errors
patch(log=logged.append, get=real_get)
for city in LANDMARKS: bt.usable(row[city])
assert not any(USER in t or PASSWORD in t or "s3cret" in t for t in errors + [str(x) for x in logged]), (errors, logged)
for k in bm.DGT_LOGIN: os.environ.pop(k)
print("ok (the login in no log line or error)")


# Braga's GeoTIFF corner is the first pixel's centre (login check, 2026-12-18): half_metres puts it on the sheet's grid.
from builder.buildings_measured import half_metres, placed
grid = half_metres((-24999.75, 208999.75, 2000, 2000, [1.0] * 4))
assert grid[:2] == (-50000.0, 418000.0)
assert placed("DGT LiDAR", grid, -50000, 416000, 2000)[:4] == (-50000, 418000, 2000, 2000)
# Coimbra's and Faro's give the corner itself (the run of 2026-12-19): kept, not moved.
grid = half_metres((-24000.0, 48000.0, 2000, 2000, [1.0] * 4))
assert grid[:2] == (-48000, 96000)
assert placed("DGT LiDAR", grid, -48000, 94000, 2000)[:4] == (-48000, 96000, 2000, 2000)
grid = half_metres((22000.0, -286000.0, 2000, 2000, [1.0] * 4))
assert placed("DGT LiDAR", grid, 44000, -574000, 2000)[:4] == (44000, -572000, 2000, 2000)
print("ok half_metres")
