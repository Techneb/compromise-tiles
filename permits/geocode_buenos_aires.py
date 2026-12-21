#!/usr/bin/env python3
"""Buenos Aires' sidewalk-dining permits → permits/buenos-aires.geojson, a hand-refreshed snapshot.

The Gobierno de la Ciudad de Buenos Aires publishes its permits to use the sidewalk for dining tables (data.buenosaires
.gob.ar, "Permisos de uso del espacio público – área gastronómica", CC BY 2.5 AR) with a street and a house number,
never a point. Like Houston's, the addresses are placed ONCE, here, by the city's own USIG normaliser (one request
each, six at a time: it takes seconds to answer; in CABA only), into a static GeoJSON the tile build reads whole through the `geojson` shape. Kept: the permits
granted (Estado vereda OTORGADO) whose end date (Fecha de Vencimiento) is today or later, one point per distinct
address. The feed names only the holder (a company or a person): nothing but the point and the kind is written.

    python3 permits/geocode_buenos_aires.py [--out permits/buenos-aires.geojson]
"""

import argparse
import concurrent.futures
import csv
import datetime
import io
import json
import time
import urllib.parse
import urllib.request

FEED = ("https://cdn.buenosaires.gob.ar/datosabiertos/datasets/atencion-ciudadana/permisos-uso-espacio-publico-area-"
        "gastronomica/permisos-uso-espacio-publico-gastronomicos.csv")
USIG = "https://servicios.usig.buenosaires.gob.ar/normalizar/"
AGENT = "compromise-tiles/1.0 (+https://github.com/Techneb/compromise-tiles)"


def get(url, tries=3):
    """The body of `url`; both hosts drop a connection now and then, so a failed request is tried again."""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=60) as r:
                return r.read()
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(5)


def kept(rows, today):
    """The distinct (street, number) of the granted permits still valid on `today`, in the feed's order."""
    out, seen = [], set()
    for r in rows:
        if r["Estado vereda"].strip() != "OTORGADO":
            continue
        try:
            ends = datetime.datetime.strptime(r["Fecha de Vencimiento"].strip(), "%d/%m/%Y").date()
        except ValueError:
            continue
        address = (" ".join(r["Dirección"].split()), r["Altura"].strip())
        if ends >= today and address[0] and address[1].isdigit() and address not in seen:
            seen.add(address)
            out.append(address)
    return out


def place(street, number):
    """USIG's first street-and-number match in CABA as (lat, lon), or None (also when USIG keeps failing)."""
    q = urllib.parse.urlencode({"direccion": f"{street} {number}", "geocodificar": "TRUE", "srid": "4326"})
    try:
        found = json.loads(get(f"{USIG}?{q}")).get("direccionesNormalizadas", [])
    except (OSError, ValueError):
        return None
    for d in found:
        c = d.get("coordenadas") or {}
        if d.get("cod_partido") == "caba" and d.get("tipo") == "calle_altura" and c.get("x") and c.get("y"):
            return float(c["y"]), float(c["x"])
    return None


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", default="permits/buenos-aires.geojson")
    out = a.parse_args().out
    rows = csv.DictReader(io.StringIO(get(FEED).decode("latin-1")), delimiter=";")
    addresses = kept(rows, datetime.date.today())
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        points = list(pool.map(lambda a: place(*a), addresses))
    features, dropped = [], points.count(None)
    for point in points:
        if point is None:
            continue
        lat, lon = point
        features.append({"type": "Feature", "properties": {"kind": "TERRASSE"},
                         "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}})
    doc = {"type": "FeatureCollection", "_source": {
        "feed": FEED, "dataset": "https://data.buenosaires.gob.ar/dataset/permisos-uso-espacio-publico-area-gastronomica",
        "publisher": "Gobierno de la Ciudad de Buenos Aires", "licence": "CC BY 2.5 AR",
        "downloaded": datetime.date.today().isoformat(),
        "kept": "permits with Estado Vereda OTORGADO and a Fecha de Vencimiento today or later, one point per distinct "
                "street address; no name (the feed names only the holder)",
        "geocoder": "USIG normalizar (servicios.usig.buenosaires.gob.ar), street and number matches in CABA only",
        "refresh": "by hand, when the feed changes: python3 permits/geocode_buenos_aires.py"},
        "features": features}
    with open(out, "w") as f:
        json.dump(doc, f, sort_keys=True, ensure_ascii=False)
    print(f"{len(features)} of {len(addresses)} addresses written to {out}, {dropped} unplaced")


if __name__ == "__main__":
    main()
