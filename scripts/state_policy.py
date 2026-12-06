"""State-level agritourism / on-farm business zoning index. Hand-coded from
sources listed in each row; writes argv[1]/state_policy.json."""
import json, sys

ALL = ["AL","AZ","AR","CA","CO","CT","DE","DC","FL","GA","ID","IL","IN","IA","KS","KY","LA","ME","MD","MA","MI","MN","MS","MO",
       "MT","NE","NV","NH","NJ","NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT","VA","WA","WV","WI","WY"]
NALC = "National Agricultural Law Center, States' Agritourism Statutes (updated 12/18/2025)"
VLS = "Vermont Law School, Defining and Regulating Agritourism (2021): states without an agritourism law"
strong = {
    "VT": ("Municipal bylaws may not prohibit an accessory on-farm business at a farm (24 V.S.A. § 4412(11)); events and farm stays included.", "Vermont Agency of Agriculture; 24 V.S.A. § 4412(11)"),
    "OH": ("Ohio's agricultural exemption from local zoning covers agritourism.", "National Agricultural Law Center, agritourism series"),
    "FL": ("2013 law bars local rules that prohibit agritourism on agricultural land.", "UF/IFAS EDIS WC285"),
}
partial = {
    "NY": ("Ag & Markets Law § 305-a bars local laws that unreasonably restrict farm operations, but only inside state agricultural districts.", "NYS Dept. of Agriculture and Markets, § 305-a review"),
    "WV": ("Agritourism does not change a property's agricultural status for zoning or tax purposes (W. Va. Code § 19-36-5).", "SARE, Agritourism Definitions by State (2023)"),
}
none = {"CA","DC","IL","IA","MA","MI","NV","NJ","NM","PA","RI","WY"}
rows = []
for s in ALL:
    if s in strong:
        rows.append({"state": s, "zoning_score": 100, "tier": "Protected", "basis": strong[s][0], "source": strong[s][1]})
    elif s in partial:
        rows.append({"state": s, "zoning_score": 75, "tier": "Partly protected", "basis": partial[s][0], "source": partial[s][1]})
    elif s in none:
        rows.append({"state": s, "zoning_score": 25, "tier": "No agritourism law", "basis": "No state agritourism statute as of 2021; zoning left entirely to towns and counties.", "source": VLS})
    else:
        rows.append({"state": s, "zoning_score": 50, "tier": "Liability law only", "basis": "Has an agritourism statute (mostly liability limits), but no state limit on local zoning was found.", "source": NALC})
AGGIE = {"AR","CO","ID","IL","IN","IA","KS","MN","MO","MT","NE","ND","OK","PA","SD","WI"}  # CDFA list of active Aggie Bond programs
BFTC = {"IA","KY","MN","NE","OH","PA"}  # state beginning-farmer tax credits (Ambrook, June 2025)
PACE = {"CA","CO","CT","DE","FL","GA","HI","KY","ME","MD","MA","MI","NH","NJ","NY","NC","OH","OR","PA","RI","SC","TX","UT","VT","VA","WA","WV","WI"}  # funded state PACE (AFT 2025 table)
for r in rows:
    s = r["state"]
    r["aggie_bond"] = s in AGGIE; r["bf_tax_credit"] = s in BFTC; r["pace_program"] = s in PACE
    r["finance_score"] = 25 + 25 * (r["aggie_bond"] + r["bf_tax_credit"] + r["pace_program"])
    r["finance_source"] = "CDFA (Aggie Bonds); Ambrook state tax credit list, June 2025; American Farmland Trust Status of State PACE Programs 2025"
json.dump({"rows": rows, "meta": [{"label": "state_policy.py", "value": open(__file__).read(), "type": "code", "lang": "python"}]},
          open(f"{sys.argv[1]}/state_policy.json", "w"), indent=0)
print(len(rows))
