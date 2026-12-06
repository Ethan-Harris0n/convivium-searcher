"""Michelin momentum: what the US Michelin Guide added in the last 12 months
near each hex cell. Compares two versions of ngshiheng/michelin-my-maps
(Dec 1 2025 commit 6cf511a vs Dec 2 2026 commit ca4e182), matched by guide URL.
argv: old.csv new.csv hexes_scored.csv out_hexes.csv out_changes.json"""
import json, sys
import numpy as np, pandas as pd

OLD, NEW, HEX, OUT, CHG = sys.argv[1:6]
R = 3958.8
rank = {"Selected Restaurants": 0, "Bib Gourmand": 1, "1 Star": 2, "2 Stars": 3, "3 Stars": 4}
new_pts = {"Selected Restaurants": 1, "Bib Gourmand": 2, "1 Star": 4, "2 Stars": 6, "3 Stars": 8}

o = pd.read_csv(OLD); n = pd.read_csv(NEW)
o = o[o.Location.str.contains("USA", na=False)].set_index("Url")
n = n[n.Location.str.contains("USA", na=False)].dropna(subset=["Latitude", "Longitude"]).set_index("Url")
rows = []
for url, r in n.iterrows():
    pts, what = 0, []
    if url not in o.index:
        pts += new_pts.get(r.Award, 1); what.append("New: " + str(r.Award))
        if r.GreenStar > 0:
            pts += 3; what.append("Green Star")
    else:
        old = o.loc[url]
        d = rank.get(r.Award, 0) - rank.get(old.Award, 0)
        if d > 0:
            pts += 2 * d; what.append(f"Up: {old.Award} to {r.Award}")
        if r.GreenStar > 0 and not old.GreenStar > 0:
            pts += 3; what.append("New Green Star")
    if pts:
        rows.append({"name": r.Name, "location": r.Location.replace(", USA", ""), "change": "; ".join(what),
                     "points": pts, "lat": r.Latitude, "lon": r.Longitude})
chg = pd.DataFrame(rows).sort_values("points", ascending=False)

h = pd.read_csv(HEX, dtype={"fips": str})
lat1, lon1 = np.radians(h.lat.values), np.radians(h.lon.values)
lat2, lon2 = np.radians(chg.lat.values), np.radians(chg.lon.values)
tot = np.zeros(len(h))
for i in range(0, len(h), 3000):
    a = np.sin((lat2[None, :] - lat1[i:i+3000, None]) / 2) ** 2 + np.cos(lat1[i:i+3000, None]) * np.cos(lat2[None, :]) * np.sin((lon2[None, :] - lon1[i:i+3000, None]) / 2) ** 2
    d = 2 * R * np.arcsin(np.sqrt(a))
    tot[i:i+3000] = (d <= 95) @ chg.points.values
h["michelin_new_pts"] = tot.astype(int)
h["s_momentum"] = np.round(100 * np.log1p(tot) / np.log1p(tot.max()), 0).astype(int)
h.to_csv(OUT, index=False)
json.dump({"rows": chg.drop(columns=["lat", "lon"]).to_dict(orient="records"), "meta": [
    {"label": "momentum.py", "value": open(__file__).read(), "type": "code", "lang": "python"},
    {"label": "Inputs", "value": "ngshiheng/michelin-my-maps data/michelin_my_maps.csv at commits 6cf511a (2025-12-01) and ca4e182 (2026-12-02)"}]},
    open(CHG, "w"))
print(len(chg), "changes;", (tot > 0).mean().round(3), "of cells have some")
