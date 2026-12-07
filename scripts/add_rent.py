"""Join the latest Zillow county rent onto data_clean/county_table.csv.

Builds a 5-character text key from StateCodeFIPS + MunicipalCodeFIPS (text in the
2026-11-03 file), keeps RegionName and the last month's column renamed rent_2026_09,
and left-joins onto the county_table spine on GEOID = key. Saves
data_clean/county_table_rent.csv and writes its two steps to output/cleaning_log.md.
Run with: .venv/bin/python -I scripts/add_rent.py
"""
import numpy as np
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
SRC = f"{ROOT}/data_raw/zillow_zori_county_2026-11-03.csv"
SPINE = f"{ROOT}/data_clean/county_table.csv"
OUT = f"{ROOT}/data_clean/county_table_rent.csv"
LOG = f"{ROOT}/output/cleaning_log.md"

z = pd.read_csv(SRC, dtype=str)
last = z.columns[-1]
z["key"] = z["StateCodeFIPS"] + z["MunicipalCodeFIPS"]
assert z["key"].str.len().eq(5).all() and z["key"].is_unique
z = z[["key", "RegionName", last]].rename(columns={last: "rent_2026_09", "RegionName": "zillow_name"})
z["rent_2026_09"] = z["rent_2026_09"].astype(float)
print(f"Zillow rows {len(z):,}; last month column {last}; key unique; blank rents {z['rent_2026_09'].isna().sum()}")

t = pd.read_csv(SPINE, dtype={"GEOID": str, "USPS": str, "NAME": str})
m = t.merge(z, left_on="GEOID", right_on="key", how="left", indicator=True)
matched = int((m["_merge"] == "both").sum())
sp_only = m[m["_merge"] == "left_only"]
z_only = z[~z["key"].isin(t["GEOID"])]
print(f"join: spine rows in {len(t):,}, Zillow rows in {len(z):,}, rows out {len(m):,}, matched {matched:,}")
print(f"  unmatched spine rows {len(sp_only):,}; examples {sp_only[['GEOID','USPS','NAME']].head(3).values.tolist()}")
print(f"  unmatched Zillow rows {len(z_only)}: {z_only[['key','zillow_name']].values.tolist()}")
out = m.drop(columns=["key", "zillow_name", "_merge"])
WHOLE = ["POPESTIMATE2024", "NPOPCHG2024", "BIRTHS2024", "DEATHS2024", "DOMESTICMIG2024", "INTERNATIONALMIG2024"]
out[WHOLE] = out[WHOLE].astype("Int64")
out.to_csv(OUT, index=False)
print(f"saved: rows {len(out):,}, columns {out.shape[1]}, POPESTIMATE2024 total {int(out['POPESTIMATE2024'].sum()):,}")

w = out[out["rent_2026_09"].notna()]
no = out[out["rent_2026_09"].isna()]
print(f"\ncounties with a rent {len(w):,}; without {len(no):,} (of which with a population {no['POPESTIMATE2024'].notna().sum():,})")
print(f"mean rent {w['rent_2026_09'].mean():,.2f}; median rent {w['rent_2026_09'].median():,.2f}")
print(f"population-weighted mean rent {np.average(w['rent_2026_09'], weights=w['POPESTIMATE2024']):,.2f}")
tot = out["POPESTIMATE2024"].sum()
print(f"population in counties with a rent {int(w['POPESTIMATE2024'].sum()):,} of {int(tot):,} = {w['POPESTIMATE2024'].sum() / tot:.2%}")
print(f"median population with rent {w['POPESTIMATE2024'].median():,.1f}; without rent {no['POPESTIMATE2024'].median():,.1f}")

HEAD = "## County table with rent (county_table_rent.csv)"
log = open(LOG).read()
if HEAD in log:
    log = log[:log.index(HEAD)].rstrip("\n") + "\n"
    open(LOG, "w").write(log)
with open(LOG, "a") as f:
    f.write(f"\n{HEAD}\n\n")
    f.write(f"1. StateCodeFIPS, MunicipalCodeFIPS (Zillow): new text column key (state code + county code), 5 characters, unique; {len(z):,} rows given a key; RegionName and {last} (renamed rent_2026_09) kept.\n")
    f.write(f"2. GEOID: left join of county_table ({len(t):,} rows, spine) with Zillow rows ({len(z):,}) on GEOID = key, rent_2026_09 added; rows out {len(out):,}, matched {matched:,}, unmatched spine rows {len(sp_only):,}, unmatched Zillow rows {len(z_only)}.\n")
