"""Join Census CBSA membership (list1_2023) onto data_clean/county_table.csv.

Reads data_raw/list1_2023_2026-11-03.xlsx (names on row 3, text), drops the note rows at
the end (rows with no state/county code), builds key = FIPS State Code + FIPS County Code
(text), keeps CBSA Title, Metropolitan/Micropolitan Statistical Area and Central/Outlying
County as cbsa_title, cbsa_type, central_outlying, and left-joins onto the county_table
spine on GEOID = key. Saves data_clean/county_table_cbsa.csv.
Run with: .venv/bin/python -I scripts/add_cbsa.py
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
SRC = f"{ROOT}/data_raw/list1_2023_2026-11-03.xlsx"
SPINE = f"{ROOT}/data_clean/county_table.csv"
LABOR = f"{ROOT}/data_clean/county_table_labor.csv"
OUT = f"{ROOT}/data_clean/county_table_cbsa.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
WHOLE = ["POPESTIMATE2024", "NPOPCHG2024", "BIRTHS2024", "DEATHS2024", "DOMESTICMIG2024", "INTERNATIONALMIG2024"]

raw = pd.read_excel(SRC, header=2, dtype=str)
lst = raw[raw["FIPS State Code"].notna() & raw["FIPS County Code"].notna()].copy()
print(f"CBSA list: rows read {len(raw):,}, county rows after dropping notes/blank {len(lst):,}")
lst["key"] = lst["FIPS State Code"] + lst["FIPS County Code"]
assert lst["key"].str.len().eq(5).all() and lst["key"].is_unique
small = lst[["key", "CBSA Title", "Metropolitan/Micropolitan Statistical Area", "Central/Outlying County"]].rename(columns={
    "CBSA Title": "cbsa_title", "Metropolitan/Micropolitan Statistical Area": "cbsa_type", "Central/Outlying County": "central_outlying"})

t = pd.read_csv(SPINE, dtype={"GEOID": str, "USPS": str, "NAME": str})
m = t.merge(small, left_on="GEOID", right_on="key", how="left", indicator=True)
matched = int((m["_merge"] == "both").sum())
sp_only = m[m["_merge"] == "left_only"]
c_only = small[~small["key"].isin(t["GEOID"])]
print(f"join: spine rows in {len(t):,}, CBSA rows in {len(small):,}, rows out {len(m):,}, matched {matched:,}")
print(f"  unmatched spine rows {len(sp_only):,}; unmatched CBSA rows {len(c_only)}")
out = m.drop(columns=["key", "_merge"])
out[WHOLE] = out[WHOLE].astype("Int64")
out.to_csv(OUT, index=False)
tot = out["POPESTIMATE2024"].sum()
print(f"saved: rows {len(out):,}, columns {out.shape[1]}, POPESTIMATE2024 total {int(tot):,}")

none = out[out["cbsa_title"].isna()]
print(f"\ncounties in no area: {len(none):,} (of which Puerto Rico {(none.USPS == 'PR').sum()}); their 2024 population {int(none['POPESTIMATE2024'].sum()):,} = {none['POPESTIMATE2024'].sum() / tot:.2%} of {int(tot):,}")
print("area type counts:", out["cbsa_type"].value_counts(dropna=False).to_dict())

b = lst[lst["key"] == "05007"].iloc[0]
mem = lst[lst["CBSA Code"] == b["CBSA Code"]]
print(f"\nBenton County, AR: CBSA {b['CBSA Code']} {b['CBSA Title']} ({b['Metropolitan/Micropolitan Statistical Area']}), CSA {b['CSA Title']}")
print("counties in it:", [f"{r['County/County Equivalent']}, {r['State Name']} ({r['Central/Outlying County']})" for _, r in mem.iterrows()])
print("CBSA code -> title unique:", lst.groupby("CBSA Code")["CBSA Title"].nunique().max() == 1)

lab = pd.read_csv(LABOR, dtype={"GEOID": str})[["GEOID", "Metro_2023"]]
x = out.merge(lab, on="GEOID", how="left")
x["area"] = x["cbsa_type"].map({"Metropolitan Statistical Area": "metropolitan", "Micropolitan Statistical Area": "micropolitan"}).fillna("no area")
ct = pd.crosstab(x["area"], x["Metro_2023"].fillna(-1).astype(int).map({0: "Metro_2023=0", 1: "Metro_2023=1", -1: "Metro_2023 blank"}))
print("\nUSDA Metro_2023 against area type (counties):\n", ct.to_string())
dis = x[((x["area"] == "metropolitan") & (x["Metro_2023"] == 0)) | ((x["area"] != "metropolitan") & (x["Metro_2023"] == 1))]
print("disagreements:", len(dis), dis[["GEOID", "NAME", "USPS", "area", "Metro_2023"]].head(5).values.tolist())

HEAD = "## County table with metro areas (county_table_cbsa.csv)"
log = open(LOG).read()
if HEAD in log:
    open(LOG, "w").write(log[:log.index(HEAD)].rstrip("\n") + "\n")
with open(LOG, "a") as f:
    f.write(f"\n{HEAD}\n\n")
    f.write(f"1. FIPS State Code, FIPS County Code (list1_2023): new text column key (state + county), 5 characters, unique; {len(lst):,} county rows given a key; {len(raw) - len(lst):,} note or blank rows not used.\n")
    f.write(f"2. GEOID: left join of county_table ({len(t):,} rows, spine) with the CBSA list ({len(small):,} rows) on GEOID = key, cbsa_title, cbsa_type and central_outlying added; rows out {len(out):,}, matched {matched:,}, unmatched spine rows {len(sp_only):,}, unmatched CBSA rows {len(c_only)}.\n")
