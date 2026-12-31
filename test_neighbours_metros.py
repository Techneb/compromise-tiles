"""python3 test_neighbours_metros.py — the municipalities round four metropolises, each tiled whole or its built-up part
(2026-12-31), and their heights rows; no network."""
import json
from shapely.geometry import shape
from builder.cells import bounds, contains
import make_tiles as mt
from builder.buildings_table import in_feed

# The metropolis: {city: (outline slug, a point in the town, the combine of its heights row)}.
NEW = {
    "Chicago": {
        "Cicero": ("cicero-il", (41.8447, -87.7598), "metres"),
        "Berwyn": ("berwyn-il", (41.8362, -87.7898), "metres"),
        "Riverside (Illinois)": ("riverside-il", (41.827, -87.817), "metres"),
        "River Forest": ("river-forest-il", (41.895, -87.8178), "metres"),
        "Glenview": ("glenview-il", (42.07, -87.795), "metres"),
        "Skokie": ("skokie-il", (42.034, -87.733), "metres"),
        "Winnetka": ("winnetka-il", (42.1058, -87.734), "metres"),
        "Maywood": ("maywood-il", (41.885, -87.844), "metres"),
        "Franklin Park": ("franklin-park-il", (41.933, -87.871), "metres"),
        "Des Plaines": ("des-plaines-il", (42.04, -87.887), "metres"),
        "Burbank (Illinois)": ("burbank-il", (41.748, -87.77), "metres"),
        "La Grange": ("la-grange-il", (41.813, -87.87), "metres"),
        "Oak Lawn": ("oak-lawn-il", (41.719, -87.748), "metres"),
        "Calumet Park": ("calumet-park-il", (41.663, -87.663), "metres"),
        "Elmhurst": ("elmhurst-il", (41.895, -87.94), "metres"),
        "Calumet City": ("calumet-city-il", (41.614, -87.545), "metres"),
    },
    "Montréal": {
        "Dorval": ("dorval-qc", (45.439, -73.734), None),
        "Pointe-Claire": ("pointe-claire-qc", (45.4487, -73.8167), None),
        "Dollard-des-Ormeaux": ("dollard-des-ormeaux-qc", (45.49, -73.82), None),
        "Kirkland": ("kirkland-qc", (45.45, -73.8667), None),
        "Beaconsfield": ("beaconsfield-qc", (45.43, -73.865), None),
        "Sainte-Anne-de-Bellevue": ("sainte-anne-de-bellevue-qc", (45.406, -73.945), None),
        "Montréal-Est": ("montreal-est-qc", (45.632, -73.5067), None),
        "Saint-Lambert": ("saint-lambert-qc", (45.5, -73.508), None),
        "Brossard": ("brossard-qc", (45.46, -73.465), None),
        "Boucherville": ("boucherville-qc", (45.592, -73.436), None),
        "Saint-Bruno-de-Montarville": ("saint-bruno-de-montarville-qc", (45.531, -73.343), None),
        "Sainte-Julie": ("sainte-julie-qc", (45.583, -73.333), None),
        "La Prairie": ("la-prairie-qc", (45.418, -73.498), None),
        "Candiac": ("candiac-qc", (45.383, -73.517), None),
        "Delson": ("delson-qc", (45.375, -73.545), None),
        "Sainte-Catherine": ("sainte-catherine-qc", (45.402, -73.576), None),
        "Saint-Constant": ("saint-constant-qc", (45.37, -73.57), None),
        "Châteauguay": ("chateauguay-qc", (45.36, -73.748), None),
        "Repentigny": ("repentigny-qc", (45.742, -73.45), None),
        "Terrebonne": ("terrebonne-qc", (45.693, -73.633), None),
        "Rosemère": ("rosemere-qc", (45.637, -73.798), None),
        "Sainte-Thérèse": ("sainte-therese-qc", (45.639, -73.828), None),
        "Boisbriand": ("boisbriand-qc", (45.613, -73.838), None),
        "Blainville": ("blainville-qc", (45.67, -73.88), None),
        "Saint-Eustache": ("saint-eustache-qc", (45.565, -73.905), None),
        "Deux-Montagnes": ("deux-montagnes-qc", (45.538, -73.9), None),
    },
    "Rio de Janeiro": {
        "São Gonçalo": ("sao-goncalo", (-22.8268, -43.0539), "floors"),
        "Duque de Caxias": ("duque-de-caxias", (-22.7858, -43.3117), "floors"),
        "São João de Meriti": ("sao-joao-de-meriti", (-22.8039, -43.3722), "floors"),
        "Nilópolis": ("nilopolis", (-22.8078, -43.4139), "floors"),
        "Nova Iguaçu": ("nova-iguacu", (-22.7592, -43.4511), "floors"),
        "Mesquita": ("mesquita", (-22.7828, -43.4317), "floors"),
        "Belford Roxo": ("belford-roxo", (-22.7642, -43.3995), "floors"),
    },
    "Mexico City": {
        "Tlalnepantla de Baz": ("tlalnepantla", (19.5406, -99.1951), "floors"),
        "Ecatepec de Morelos": ("ecatepec", (19.6018, -99.0507), "floors"),
        "Huixquilucan": ("huixquilucan", (19.3965, -99.282), "floors"),
        "Atizapán de Zaragoza": ("atizapan", (19.5593, -99.251), "floors"),
        "Cuautitlán Izcalli": ("cuautitlan-izcalli", (19.646, -99.211), "floors"),
        "Cuautitlán": ("cuautitlan", (19.67, -99.179), "floors"),
        "Coacalco de Berriozábal": ("coacalco", (19.633, -99.094), "floors"),
        "Tultitlán": ("tultitlan", (19.645, -99.169), "floors"),
        "Chimalhuacán": ("chimalhuacan", (19.4168, -98.954), "floors"),
        "Los Reyes La Paz": ("la-paz-mx", (19.36, -98.98), "floors"),
        "Chicoloapan": ("chicoloapan", (19.414, -98.901), "floors"),
        "Ixtapaluca": ("ixtapaluca", (19.3186, -98.8822), "floors"),
        "Valle de Chalco Solidaridad": ("valle-de-chalco", (19.291, -98.939), "floors"),
        "Chalco": ("chalco", (19.2645, -98.8975), "floors"),
    },
}
entries = json.load(open("cities.json"))
names = [e["city"] for e in entries]
by = {e["city"]: e for e in entries}
probes = json.load(open("probes.json"))
counts = {c["city"]: c for c in json.load(open("counts-cities.json"))}
outline = {e["city"]: json.load(open(e["boundary"])) for e in entries if e.get("boundary")}
towns = [(c, *v) for group in NEW.values() for c, v in group.items()]

def holding(lat, lon):
    return [e["city"] for e in entries if e.get("boundary") and e["box"][0] <= lat <= e["box"][2]
            and e["box"][1] <= lon <= e["box"][3] and contains(outline[e["city"]], lat, lon)]

for city, slug, (lat, lon), kind in towns:
    e = by[city]
    assert names.count(city) == 1 and e["streets"] is True and e["boundary"] == f"boundaries/{slug}.geojson", city
    (s, w, n, east), box = bounds(outline[city]), e["box"]
    assert all(0 <= d < 1.1e-4 for d in (s - box[0], w - box[1], box[2] - n, box[3] - east)), city
    assert holding(lat, lon) == [city], (city, holding(lat, lon))
    assert (counts[city]["lat"], counts[city]["lon"]) == (lat, lon), city
    # No new outline overlaps a tiled one by more than 3e-6 deg² (two surveys' lines meeting).
    g = shape(outline[city]).buffer(0)
    for o in entries:
        b = o["box"]
        if o["city"] == city or not o.get("boundary") or b[0] > box[2] or b[2] < box[0] or b[1] > box[3] or b[3] < box[1]: continue
        assert shape(outline[o["city"]]).buffer(0).intersection(g).area < 3e-6, (city, o["city"])
    # Its own heights row takes its cells before any older row's box.
    first = next((b for b in mt.CITY_BUILDINGS if in_feed(b, lat, lon)), None)
    rows = [b for b in mt.CITY_BUILDINGS if b["city"] == city]
    assert len(rows) == 1 and first is rows[0] and rows[0]["boundary"] == outline[city], city
    assert rows[0]["combine"] == kind and f"buildings/{city}" in probes, city
print("ok", len(towns))
