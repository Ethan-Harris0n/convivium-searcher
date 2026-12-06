"""Score every contiguous-US county on signals relevant to a farm / roastery /
distillery / workshop / retreat community. Inputs live in the data directory
passed as argv[1]; outputs go to argv[2]."""
import json, sys, math
import numpy as np, pandas as pd
from shapely.geometry import shape, mapping

DATA, OUT = sys.argv[1], sys.argv[2]
R = 3958.8  # earth radius, miles


def hav(lat1, lon1, lat2, lon2):
    """Distance matrix in miles between arrays of points."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2[None, :] - lat1[:, None]
    dlon = lon2[None, :] - lon1[:, None]
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1[:, None]) * np.cos(lat2[None, :]) * np.sin(dlon / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def pct(s):
    return (s.rank(pct=True) * 100).round(1)


# ---------- counties ----------
jy = pd.read_csv(f"{DATA}/jy.csv")
jy = jy[jy.FIPS % 1000 != 0].copy()  # drop state / national rows
jy["fips"] = jy.FIPS.astype(int)
cen = pd.read_csv(f"{DATA}/centers.csv")[["fips", "pclat10", "pclon10", "clat10", "clon10"]]
c = jy.merge(cen, on="fips", how="inner")
c["lat"] = c.pclat10.fillna(c.clat10)
c["lon"] = c.pclon10.fillna(c.clon10)
c = c[(c.State != "AK") & (c.State != "HI") & (c.State != "PR")].dropna(subset=["lat", "lon"]).copy()
c["pop"] = pd.to_numeric(c.POP_ESTIMATE_2018, errors="coerce")
c["ba"] = pd.to_numeric(c["Percent of adults with a bachelor's degree or higher 2014-18"], errors="coerce")
c["density"] = pd.to_numeric(c["Density per square mile of land area - Population"], errors="coerce")
c["rucc"] = pd.to_numeric(c["Rural-urban_Continuum Code_2013"], errors="coerce")
c["income"] = pd.to_numeric(c.MEDHHINC_2018, errors="coerce")
temps = c[[f"{m} Temp AVG / F" for m in ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]]].apply(pd.to_numeric, errors="coerce")
c["grow_months"] = (temps >= 50).sum(axis=1).where(temps.notna().all(axis=1))
c["jan_f"] = temps.iloc[:, 0]
c = c.reset_index(drop=True)
lat, lon = c.lat.values, c.lon.values
D = hav(lat, lon, lat, lon)

# 1. Market reach: college-educated residents within ~4 hours' drive.
#    drive hours ~= straight miles * 1.3 / 50 mph. Full weight to 2 h, fading to 0 at 4 h.
hours = D * 1.3 / 50
w = np.clip((4 - hours) / 2, 0, 1)
educated = (c["pop"].fillna(0) * c.ba.fillna(0) / 100).values
c["reach_educated"] = (w @ educated).round(0)
c["s_market"] = pct(np.log1p(c.reach_educated))

# 2. Rail: distance to nearest intercity / long-haul commuter station.
st = json.load(open(f"{DATA}/amtrak.geojson"))
stations = [(f["properties"]["STNNAME"], f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]) for f in st["features"]]
stations += [  # stops opened after the station file was made, plus far commuter termini
    ("Northampton, Massachusetts", 42.3187, -72.6265), ("Holyoke, Massachusetts", 42.2046, -72.6032),
    ("Greenfield, Massachusetts", 42.5871, -72.5995), ("Wassaic, New York (Metro-North)", 41.8148, -73.5621),
    ("Wickford Junction, Rhode Island (MBTA)", 41.5812, -71.4917), ("Fitchburg, Massachusetts (MBTA)", 42.5813, -71.7922),
]
s_lat = np.array([s[1] for s in stations]); s_lon = np.array([s[2] for s in stations])
Ds = hav(lat, lon, s_lat, s_lon)
c["rail_miles"] = Ds.min(axis=1).round(1)
c["rail_station"] = [stations[i][0] for i in Ds.argmin(axis=1)]
c["s_rail"] = np.clip((50 - c.rail_miles) / 40 * 100, 0, 100).round(1)

# 3. Michelin food scene within ~2.5 h (95 straight miles).
m = pd.read_csv(f"{DATA}/michelin.csv")
m = m[m.Location.str.contains("USA", na=False)].dropna(subset=["Latitude", "Longitude"])
award_w = {"3 Stars": 8, "2 Stars": 6, "1 Star": 4, "Bib Gourmand": 2, "Selected Restaurants": 1}
m["w"] = m.Award.map(award_w).fillna(1) + 3 * (m.GreenStar.fillna(0) > 0)
Dm = hav(lat, lon, m.Latitude.values, m.Longitude.values)
near_m = Dm <= 95
c["michelin_points"] = (near_m * m.w.values).sum(axis=1)
c["michelin_count"] = near_m.sum(axis=1)
c["green_star_count"] = (near_m * (m.GreenStar.fillna(0).values > 0)).sum(axis=1)
c["s_michelin"] = pct(np.log1p(c.michelin_points))

# 4. Craft beverage scene: operating independent breweries within 30 miles.
b = pd.read_csv(f"{DATA}/breweries.csv")
b = b[(b.country == "United States") & b.brewery_type.isin(["micro", "brewpub", "nano", "taproom", "regional", "proprietor", "bar", "beergarden"])].dropna(subset=["latitude", "longitude"])
Db = hav(lat, lon, b.latitude.values, b.longitude.values)
c["breweries_30mi"] = (Db <= 30).sum(axis=1)
c["s_craft"] = pct(np.log1p(c.breweries_30mi))

# 5. Rural but connected: USDA Rural-Urban Continuum Code (2013).
rucc_score = {1: 0, 2: 25, 3: 45, 4: 90, 5: 70, 6: 100, 7: 75, 8: 85, 9: 60}
c["s_rural"] = c.rucc.map(rucc_score)

# 6. Educated locals (instructors, staff, neighbours): bachelor's share.
c["s_educated"] = pct(c.ba)

# 7. Land cost estimate: 2026 state farm real-estate value, scaled by county income vs national median.
state_val = {"CT":14600,"DE":9700,"ME":3400,"MD":9950,"MA":15200,"NH":6670,"NJ":17000,"NY":4500,"PA":8700,"RI":23600,"VT":4490,
    "MI":7000,"MN":6950,"WI":6700,"IL":9250,"IN":9150,"IA":10100,"MO":5200,"OH":9650,"KS":3200,"NE":4400,"ND":2450,"SD":3100,
    "KY":5600,"NC":5750,"TN":6500,"VA":6300,"WV":3640,"AL":4250,"FL":9150,"GA":4950,"SC":4900,"AR":4350,"LA":3950,"MS":3650,
    "OK":2620,"TX":3100,"AZ":4300,"CO":2360,"ID":4750,"MT":1260,"NV":1230,"NM":735,"UT":3650,"WY":1030,"CA":14100,"OR":3880,"WA":3800}
c["state_farm_value"] = c.State.map(state_val)
c.loc[c.State == "DC", "state_farm_value"] = 9950
nat_inc = c.income.median()
c["land_cost_index"] = (c.state_farm_value * (c.income / nat_inc)).round(0)
c["s_affordable"] = (100 - pct(c.land_cost_index)).round(1)

# 8. Growing season: months averaging 50F or warmer.
c["s_climate"] = pct(c.grow_months)

# Gate: too built-up for a farm.
c["eligible"] = (c.density <= 300).astype(int)

score_cols = ["s_market", "s_rail", "s_michelin", "s_craft", "s_rural", "s_educated", "s_affordable", "s_climate"]
for col in score_cols:
    c[col] = c[col].fillna(0)
rows = c.assign(fips=c.fips.map(lambda f: f"{f:05d}"), county=c.Area_Name, state=c.State)[
    ["fips", "county", "state", "eligible", *score_cols, "reach_educated", "rail_miles", "rail_station", "michelin_count",
     "green_star_count", "breweries_30mi", "rucc", "ba", "density", "pop", "land_cost_index", "grow_months"]]
rows = rows.replace({np.nan: None})
json.dump({"rows": rows.to_dict(orient="records"), "meta": [
    {"label": "build.py", "value": open(__file__).read(), "type": "code", "lang": "python"},
    {"label": "Inputs", "value": "USDA ERS county data via JieYingWu/COVID-19_US_County-level_Summaries (2018 population, education, income, RUCC 2013, NOAA normals); county population centers (btskinner/spatial); Amtrak stations (datanews/amtrak-geojson) + 6 added; Michelin Guide restaurants (ngshiheng/michelin-my-maps, fetched 2026-12-04); Open Brewery DB (fetched 2026-12-04); USDA NASS Land Values 2026 (state farm real estate $/acre)."},
]}, open(f"{OUT}/counties_scored.json", "w"))

# ---------- geometry, simplified ----------
g = json.load(open(f"{DATA}/counties.json"))
keep = set(rows.fips)
feats = []
for f in g["features"]:
    fid = f["id"]
    if fid not in keep:
        continue
    geom = shape(f["geometry"]).simplify(0.02, preserve_topology=True)
    gm = mapping(geom)
    def rnd(x):
        if isinstance(x, (list, tuple)):
            if x and isinstance(x[0], (int, float)):
                return [round(x[0], 3), round(x[1], 3)]
            return [rnd(y) for y in x]
        return x
    feats.append({"type": "Feature", "id": fid, "properties": {}, "geometry": {"type": gm["type"], "coordinates": rnd(gm["coordinates"])}})
json.dump({"type": "FeatureCollection", "features": feats}, open(f"{OUT}/counties_geo.json", "w"), separators=(",", ":"))

json.dump({"rows": [{"name": n, "lat": round(a, 4), "lon": round(o, 4)} for n, a, o in stations]}, open(f"{OUT}/stations.json", "w"))
print(len(rows), "counties;", rows.eligible.sum(), "eligible;", len(feats), "shapes")
