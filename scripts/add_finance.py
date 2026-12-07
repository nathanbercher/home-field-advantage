"""Join 2023 County Business Patterns finance establishments onto county_table.csv.

Steps (each logged in output/cleaning_log.md):
  1. filter the CBP county file to NAICS 52 (naics = 52----);
  2. filter out the statewide rows (fipscty = 999), which are not counties;
  3. new text column key = fipstate + fipscty;
  4. new column finance_establishments = est as a whole number;
  5. left join onto county_table (spine) on GEOID = key;
  6. new column finance_est_per_10k = finance_establishments / POPESTIMATE2024 x 10,000.
Counties with no NAICS 52 row stay missing: CBP drops cells with fewer than
three establishments, so a missing value is not a zero.
Run with: .venv/bin/python -I scripts/add_finance.py
"""
import zipfile

import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
SRC = f"{ROOT}/data_raw/cbp23co_2026-12-07.zip"
SPINE = f"{ROOT}/data_clean/county_table.csv"
OUT = f"{ROOT}/data_clean/county_table_finance.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
HEAD = "## County table with finance establishments (county_table_finance.csv)"

with zipfile.ZipFile(SRC) as z, z.open("cbp23co.txt") as f:
    cbp = pd.read_csv(f, dtype=str, keep_default_na=False, encoding="latin-1")
total = lambda d: pd.to_numeric(d["est"]).sum()

fin = cbp[cbp["naics"] == "52----"].copy()
print(f"filter NAICS 52: rows before {len(cbp):,}, after {len(fin):,}, columns {fin.shape[1]}, est total {total(fin):,}")

cty = fin[fin["fipscty"] != "999"].copy()
state_est = total(fin) - total(cty)
print(f"filter statewide rows: before {len(fin):,}, after {len(cty):,}, columns {cty.shape[1]}, est total {total(cty):,}")

cty["key"] = cty["fipstate"] + cty["fipscty"]
cty["finance_establishments"] = pd.to_numeric(cty["est"]).astype("Int64")
assert cty["key"].str.len().eq(5).all() and cty["key"].is_unique

t = pd.read_csv(SPINE, dtype={"GEOID": str, "USPS": str, "NAME": str})
assert t["GEOID"].is_unique
for c in t.columns[3:]:
    t[c] = t[c].astype("Int64")
m = t.merge(cty[["key", "est", "finance_establishments"]], left_on="GEOID", right_on="key",
            how="left", indicator=True, validate="one_to_one")
matched = int((m["_merge"] == "both").sum())
sp_only = m[m["_merge"] == "left_only"]
cbp_only = cty[~cty["key"].isin(t["GEOID"])]
pr = int((sp_only["USPS"] == "PR").sum())
out = m.drop(columns=["key", "_merge"])
assert len(out) == len(t)
print(f"join: spine rows in {len(t):,}, CBP rows in {len(cty):,}, rows out {len(out):,}, matched {matched:,}")
print(f"  unmatched spine rows {len(sp_only)} (PR {pr}, other {len(sp_only) - pr})")
print("  examples:", sp_only[sp_only.USPS != "PR"][["GEOID", "NAME", "USPS"]].head(3).values.tolist(),
      sp_only[sp_only.USPS == "PR"][["GEOID", "NAME"]].head(1).values.tolist())
print(f"  unmatched CBP rows {len(cbp_only)}")

out["finance_est_per_10k"] = (out["finance_establishments"] / out["POPESTIMATE2024"] * 10000).astype("Float64").round(4)
out.to_csv(OUT, index=False)
got = int(out["finance_est_per_10k"].notna().sum())
print(f"saved: rows {len(out):,}, columns {out.shape[1]}, POPESTIMATE2024 total {int(out['POPESTIMATE2024'].sum()):,}")
print(f"counties with a rate {got:,}, missing {len(out) - got}")
print("rate min / median / max:", out["finance_est_per_10k"].min(), out["finance_est_per_10k"].median(), out["finance_est_per_10k"].max())
b = out[out["GEOID"] == "05007"].iloc[0]
print("Benton:", b[["NAME", "USPS", "POPESTIMATE2024", "finance_establishments", "finance_est_per_10k"]].to_dict())

log = open(LOG).read()
if HEAD in log:
    log = log[:log.index(HEAD)]
with open(LOG, "w") as f:
    f.write(log.rstrip("\n") + f"\n\n{HEAD}\n\n")
    f.write(f"1. naics (CBP): filter, keep NAICS 52 rows (52----); rows before {len(cbp):,}, after {len(fin):,}, removed {len(cbp) - len(fin):,}.\n")
    f.write(f"2. fipscty (CBP): filter, drop statewide rows (999); rows before {len(fin):,}, after {len(cty):,}, removed {len(fin) - len(cty)} ({state_est:,} establishments).\n")
    f.write(f"3. fipstate, fipscty: new text column key (state + county), 5 characters, unique; {len(cty):,} rows given a key.\n")
    f.write(f"4. est: new whole-number column finance_establishments, est kept; {len(cty):,} rows converted, no codes found.\n")
    f.write(f"5. GEOID: left join of county_table ({len(t):,} rows, spine) with the NAICS 52 county rows ({len(cty):,}) on GEOID = key; rows out {len(out):,}, matched {matched:,}, unmatched spine rows {len(sp_only)} ({pr} PR, {len(sp_only) - pr} other), unmatched CBP rows {len(cbp_only)}.\n")
    f.write(f"6. finance_establishments, POPESTIMATE2024: new column finance_est_per_10k, rounded to 4 decimals; {got:,} rows given a value, {len(out) - got} rows missing (not set to zero).\n")
