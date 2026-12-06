"""Build a light reference basemap for the contiguous US from Natural Earth
(public domain): state lines, major highways, rivers, lakes, cities.
argv[1] = folder with Natural Earth GeoJSON, argv[2] = output JSON path."""
import json, sys
from shapely.geometry import shape, mapping, box

SRC, OUT = sys.argv[1], sys.argv[2]
BBOX = box(-125.5, 24.0, -66.5, 49.6)


def load(name):
    return json.load(open(f"{SRC}/{name}.geojson"))["features"]


def rnd(c):
    if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
        return [round(c[0], 3), round(c[1], 3)]
    return [rnd(x) for x in c]


def collect(feats, keep, tol):
    out = []
    for f in feats:
        if not keep(f["properties"]):
            continue
        g = shape(f["geometry"])
        if not g.intersects(BBOX):
            continue
        g = g.intersection(BBOX).simplify(tol, preserve_topology=False)
        if g.is_empty:
            continue
        m = mapping(g)
        out.append({"type": "Feature", "properties": {}, "geometry": {"type": m["type"], "coordinates": rnd(m["coordinates"])}})
    return out


states = collect(load("ne_50m_admin_1_states_provinces_lines"),
                 lambda p: p.get("ADM0_A3") in ("USA",), 0.01)
roads = collect(load("ne_10m_roads"),
                lambda p: p.get("sov_a3") == "USA" and p.get("type") in ("Major Highway", "Beltway"), 0.02)
rivers = collect(load("ne_10m_rivers_lake_centerlines"),
                 lambda p: (p.get("scalerank") or 99) <= 6 and p.get("featurecla", "").startswith("River"), 0.02)
lakes = collect(load("ne_10m_lakes"), lambda p: (p.get("scalerank") or 99) <= 6, 0.02)
cities = []
for f in load("ne_10m_populated_places_simple"):
    p = f["properties"]
    if p.get("adm0_a3") != "USA" or (p.get("pop_max") or 0) < 40000:
        continue
    lon, lat = p["longitude"], p["latitude"]
    if BBOX.contains(shape({"type": "Point", "coordinates": [lon, lat]})):
        cities.append({"name": p["name"], "lat": round(lat, 3), "lon": round(lon, 3), "pop": int(p["pop_max"])})
cities.sort(key=lambda c: -c["pop"])
json.dump({"states": states, "roads": roads, "rivers": rivers, "lakes": lakes, "cities": cities,
           "attribution": "Made with Natural Earth (public domain). Built by basemap.py."},
          open(OUT, "w"), separators=(",", ":"))
print(len(states), len(roads), len(rivers), len(lakes), len(cities))
