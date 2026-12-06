# Convivium

A plan for a working monastery and school in the Northeast: a farm, workshops in old crafts (fermentation, pottery, carpentry), a coffee roastery and bar, and a retreat house, within reach of New York and Boston. The idea leans on Ivan Illich's *Tools for Conviviality*: a place where people learn by making things together, closer to a small, self-built university than a resort.

This repository holds the site search, the financing research and a property shortlist.

## What's here

| Path | What it is |
|---|---|
| `site/` | The interactive map, a static page deployed to Vercel |
| `docs/financing-stacks.md` | How to stack cheap financing in Vermont, Maine and the Hudson Valley, with a $700k–$1M worked example |
| `docs/financing-playbook.md` | Every cheap or unusual financing route found: grants, FSA loans, easements, tax credits, community capital |
| `docs/shortlist.md` | Candidate properties with links (December 2026) |
| `data/` | Scored counties and hexagons, rail stations, state policy table, data dictionary, Michelin changes |
| `scripts/` | Python that built the data |

## The map

The country is split into H3 hexagons about 10 miles across (resolution 5, about 30,000 cells). Each cell gets a 0–100 score on eleven signals, and you set the weights:

- **Market reach**: college-educated adults within about 4 hours' drive
- **Rail access**: distance to the nearest Amtrak station
- **Michelin scene** and **Michelin momentum** (new listings and stars in the last year)
- **Craft brewing** nearby
- **Rural, near a metro** (USDA rural–urban codes)
- **Educated locals**, **land affordability**, **growing season**
- **Zoning friendliness** and **farm financing** (hand-coded state tables)

The full definitions, sources and caveats are in the page's data dictionary and `data/metadata.json`. The Michelin guide doesn't cover Vermont, Maine, Minnesota, Wisconsin or Connecticut, so those signals understate them.

Views can be shared: the weights and filters are saved in the URL.

## Deploying to Vercel

The site is static, with no build step.

1. Push this repository to GitHub.
2. In Vercel, choose **Add New → Project**, import the repository, and leave the framework preset as **Other**. `vercel.json` already points Vercel at `site/`.
3. Deploy. Later pushes redeploy automatically.

Or from a terminal: `npm i -g vercel`, then `vercel --prod` in the repository root.

To preview locally: `cd site && python3 -m http.server`, then open http://localhost:8000.

## Rebuilding the site data

`python3 scripts/export_site.py site/data` regenerates the compact files the page loads (`hexes.json`, `basemap.json`, `metadata.json`, `policy.json`, about 420 KB gzipped) from the files in `data/`.

The other scripts rebuild `data/` from raw downloads (Michelin, breweries, county data, Amtrak stations, Natural Earth). Each takes the raw folder and an output folder as arguments, for example `python3 scripts/build.py raw out`; copy the results into `data/`. The raw downloads aren't included.

## Data sources

- Michelin restaurants: [ngshiheng/michelin-my-maps](https://github.com/ngshiheng/michelin-my-maps), compared across December 2025 and December 2026
- Breweries: Open Brewery DB
- County demographics and rural–urban codes: USDA ERS and Census data, via public GitHub mirrors
- Amtrak stations: datanews/amtrak-geojson
- Basemap: Natural Earth (public domain)
- Land values: USDA NASS 2026 state averages
- State zoning and financing tables: compiled by hand from state statutes and program pages (see `scripts/state_policy.py`)

## Caveats

This is a research tool, not legal or financial advice. Listings, loan terms and program deadlines change; check each one before relying on it.
