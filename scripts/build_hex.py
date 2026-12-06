"""Hex-grid (H3 resolution 5, ~10 mi across) version of the site score.
Distance-based signals are computed per hex; county-level signals are taken
from the county containing the hex centre. Inputs: argv[1] data dir,
argv[2] output dir (which already holds counties_scored.json from build.py)."""
import json, sys
import numpy as np, pandas as pd, h3
from shapely.geometry import shape, Point
from shapely import STRtree

DATA, OUT = sys.argv[1], sys.argv[2]
R = 3958.8


def hav(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2[None, :] - lat1[:, None]) / 2) ** 2 + np.cos(lat1[:, None]) * np.cos(lat2[None, :]) * np.sin((lon2[None, :] - lon1[:, None]) / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def chunked(fn, lat, lon, chunk=2000):
    out = []
    for i in range(0, len(lat), chunk):
        out.append(fn(lat[i:i + chunk], lon[i:i + chunk]))
    return np.concatenate(out)


def pct(s):
    return (pd.Series(s).rank(pct=True) * 100).round(1).values


# ---- counties (signals already computed at county level) ----
cty = pd.DataFrame(json.load(open(f"{OUT}/counties_scored.json"))["rows"])
cty = cty.set_index("fips")
geo = json.load(open(f"{DATA}/counties.json"))
geoms, gfips = [], []
for f in geo["features"]:
    if f["id"] in cty.index:
        geoms.append(shape(f["geometry"]))
        gfips.append(f["id"])
tree = STRtree(geoms)

# ---- hex grid covering the contiguous US counties ----
cells = set()
for g in geoms:
    for poly in (g.geoms if g.geom_type == "MultiPolygon" else [g]):
        ext = [(y, x) for x, y in poly.exterior.coords]
        cells |= set(h3.polygon_to_cells(h3.LatLngPoly(ext), 5))
        # small counties may contain no hex centre; that is fine at this resolution
cells = sorted(cells)
ll = np.array([h3.cell_to_latlng(c) for c in cells])
lat, lon = ll[:, 0], ll[:, 1]

# county lookup for each hex centre
pts = [Point(x, y) for y, x in ll]
idx = tree.query(pts, predicate="within")
fips_of = np.array([None] * len(cells), dtype=object)
fips_of[idx[0]] = np.array(gfips, dtype=object)[idx[1]]
keep = np.array([f is not None for f in fips_of])
cells = [c for c, k in zip(cells, keep) if k]
lat, lon, fips_of = lat[keep], lon[keep], fips_of[keep]
print("hexes:", len(cells))

# ---- distance-based signals per hex ----
# market reach: educated adults by county population centre, 2-4 h fade
cen = pd.read_csv(f"{DATA}/centers.csv")
cen["fips"] = cen.fips.map(lambda f: f"{int(f):05d}")
cc = cty.join(cen.set_index("fips")[["pclat10", "pclon10"]], how="inner")
educ = (pd.to_numeric(cc["pop"]).fillna(0) * pd.to_numeric(cc["ba"]).fillna(0) / 100).values
clat, clon = cc.pclat10.values, cc.pclon10.values
reach = chunked(lambda a, b: (np.clip((4 - hav(a, b, clat, clon) * 1.3 / 50) / 2, 0, 1) @ educ), lat, lon)

st = json.load(open(f"{OUT}/stations.json"))["rows"]
s_lat = np.array([s["lat"] for s in st]); s_lon = np.array([s["lon"] for s in st])
rail_d = chunked(lambda a, b: hav(a, b, s_lat, s_lon).min(axis=1), lat, lon)
rail_i = chunked(lambda a, b: hav(a, b, s_lat, s_lon).argmin(axis=1), lat, lon)

m = pd.read_csv(f"{DATA}/michelin.csv")
m = m[m.Location.str.contains("USA", na=False)].dropna(subset=["Latitude", "Longitude"])
mw = m.Award.map({"3 Stars": 8, "2 Stars": 6, "1 Star": 4, "Bib Gourmand": 2, "Selected Restaurants": 1}).fillna(1).values + 3 * (m.GreenStar.fillna(0).values > 0)
mich = chunked(lambda a, b: (hav(a, b, m.Latitude.values, m.Longitude.values) <= 95) @ mw, lat, lon)

b = pd.read_csv(f"{DATA}/breweries.csv")
b = b[(b.country == "United States") & b.brewery_type.isin(["micro", "brewpub", "nano", "taproom", "regional", "proprietor", "bar", "beergarden"])].dropna(subset=["latitude", "longitude"])
brew = chunked(lambda a, b_: (hav(a, b_, b.latitude.values, b.longitude.values) <= 30).sum(axis=1), lat, lon)

# ---- zoning friendliness (state level) ----
policy = json.load(open(f"{OUT}/state_policy.json"))["rows"]
zmap = {z["state"]: z["zoning_score"] for z in policy}
fmap = {z["state"]: z["finance_score"] for z in policy}

c = cty.loc[fips_of]
hexes = pd.DataFrame({
    "hex": cells, "lat": lat.round(3), "lon": lon.round(3), "fips": fips_of,
    "eligible": c.eligible.values,
    "s_market": pct(np.log1p(reach)),
    "s_rail": np.clip((50 - rail_d) / 40 * 100, 0, 100).round(1),
    "s_michelin": pct(np.log1p(mich)),
    "s_craft": pct(np.log1p(brew)),
    "s_rural": c.s_rural.values, "s_educated": c.s_educated.values,
    "s_affordable": c.s_affordable.values, "s_climate": c.s_climate.values,
    "s_zoning": [zmap.get(s, 50) for s in c.state.values],
    "s_finance": [fmap.get(s, 25) for s in c.state.values],
    "rail_miles": rail_d.round(1), "station_i": rail_i,
})
for k in [x for x in hexes.columns if x.startswith("s_")]:
    hexes[k] = pd.to_numeric(hexes[k]).round(0).astype("Int64")
hexes = hexes.replace({np.nan: None})
json.dump({"rows": hexes.to_dict(orient="records"), "meta": [
    {"label": "build_hex.py", "value": open(__file__).read(), "type": "code", "lang": "python"},
    {"label": "Inputs", "value": "counties_scored.json (build.py), stations.json, Michelin Guide (ngshiheng/michelin-my-maps), Open Brewery DB, state_policy.json, plotly county GeoJSON; H3 resolution 5 cells."},
]}, open(f"{OUT}/hexes_scored.json", "w"), separators=(",", ":"))
print(hexes.eligible.sum(), "eligible")
