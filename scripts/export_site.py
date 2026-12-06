"""Write the compact data files the static site loads (site/data/*.json)."""
import csv, json, os, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else "site/data"
os.makedirs(OUT, exist_ok=True)
KEYS = ["s_market","s_rail","s_michelin","s_craft","s_rural","s_educated",
        "s_affordable","s_climate","s_zoning","s_finance","s_momentum"]
counties = json.load(open("data/counties_scored.json"))["rows"]
cidx = {c["fips"]: i for i, c in enumerate(counties)}
stations = json.load(open("data/stations.json"))["rows"]
cols = {k: [] for k in ["lat","lon","county","eligible","station","rail_mi"] + KEYS}
for h in csv.DictReader(open("data/hexes_scored.csv")):
    f = h["fips"].zfill(5)
    if f not in cidx: continue
    cols["lat"].append(round(float(h["lat"]), 3)); cols["lon"].append(round(float(h["lon"]), 3))
    cols["county"].append(cidx[f]); cols["eligible"].append(int(h["eligible"]))
    cols["station"].append(int(h["station_i"])); cols["rail_mi"].append(round(float(h["rail_miles"])))
    for k in KEYS: cols[k].append(int(round(float(h[k] or 0))))
json.dump({"keys": KEYS, "cols": cols,
           "counties": [[c["county"], c["state"]] for c in counties],
           "stations": [[s["name"], round(s["lat"], 3), round(s["lon"], 3)] for s in stations]},
          open(f"{OUT}/hexes.json", "w"), separators=(",", ":"))
bm = json.load(open("data/basemap.json"))
json.dump({k: bm[k] for k in ["states","rivers","lakes","cities","attribution"]},
          open(f"{OUT}/basemap.json", "w"), separators=(",", ":"))
json.dump(json.load(open("data/metadata.json"))["rows"], open(f"{OUT}/metadata.json","w"), separators=(",",":"))
json.dump(json.load(open("data/state_policy.json"))["rows"], open(f"{OUT}/policy.json","w"), separators=(",",":"))
