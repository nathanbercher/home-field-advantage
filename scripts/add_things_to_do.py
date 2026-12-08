"""Join 2023 County Business Patterns arts, entertainment and recreation onto county_table.csv.

Steps (each logged in output/cleaning_log.md):
  1. filter the CBP county file to NAICS 71 (naics = 71----);
  2. filter out any statewide rows (fipscty = 999), which are not counties;
  3. new text column key = fipstate + fipscty;
  4. new column arts_establishments = est as a whole number;
  5. left join onto county_table (spine) on GEOID = key;
  6. new column things_to_do_per_10k = arts_establishments / POPESTIMATE2024 x 10,000.
Counties with no NAICS 71 row stay missing: CBP drops cells with fewer than
three establishments, so a missing value is not a zero.
Run with: .venv/bin/python -I scripts/add_things_to_do.py
"""
import zipfile

import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
SRC = f"{ROOT}/data_raw/cbp23co_2026-12-07.zip"
SPINE = f"{ROOT}/data_clean/county_table.csv"
OUT = f"{ROOT}/data_clean/county_table_things_to_do.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
HEAD = "## County table with Things to Do (county_table_things_to_do.csv)"

with zipfile.ZipFile(SRC) as z, z.open("cbp23co.txt") as f:
    cbp = pd.read_csv(f, dtype=str, keep_default_na=False, encoding="latin-1")
total = lambda d: pd.to_numeric(d["est"]).sum()

arts = cbp[cbp["naics"] == "71----"].copy()
print(f"filter NAICS 71: rows before {len(cbp):,}, after {len(arts):,}, columns {arts.shape[1]}, est total {total(arts):,}")

cty = arts[arts["fipscty"] != "999"].copy()
print(f"filter statewide rows: before {len(arts):,}, after {len(cty):,}, columns {cty.shape[1]}, est total {total(cty):,}")

cty["key"] = cty["fipstate"] + cty["fipscty"]
cty["arts_establishments"] = pd.to_numeric(cty["est"]).astype("Int64")
assert cty["key"].str.len().eq(5).all() and cty["key"].is_unique

t = pd.read_csv(SPINE, dtype={"GEOID": str, "USPS": str, "NAME": str})
assert t["GEOID"].is_unique
for c in t.columns[3:]:
    t[c] = t[c].astype("Int64")
m = t.merge(cty[["key", "est", "arts_establishments"]], left_on="GEOID", right_on="key",
            how="left", indicator=True, validate="one_to_one")
matched = int((m["_merge"] == "both").sum())
sp_only = m[m["_merge"] == "left_only"]
cbp_only = cty[~cty["key"].isin(t["GEOID"])]
pr = int((sp_only["USPS"] == "PR").sum())
out = m.drop(columns=["key", "_merge"])
assert len(out) == len(t)
print(f"join: spine rows in {len(t):,}, CBP rows in {len(cty):,}, rows out {len(out):,}, matched {matched:,}")
print(f"  unmatched spine rows {len(sp_only)} (PR {pr}, other {len(sp_only) - pr})")
print("  examples:", sp_only[["GEOID", "NAME", "USPS"]].head(3).values.tolist())
print(f"  unmatched CBP rows {len(cbp_only)}", cbp_only["key"].head(3).tolist())

out["things_to_do_per_10k"] = (out["arts_establishments"] / out["POPESTIMATE2024"] * 10000).astype("Float64").round(4)
out.to_csv(OUT, index=False)
got = int(out["things_to_do_per_10k"].notna().sum())
print(f"saved: rows {len(out):,}, columns {out.shape[1]}, POPESTIMATE2024 total {int(out['POPESTIMATE2024'].sum()):,}, "
      f"arts_establishments total {int(out['arts_establishments'].sum()):,}")
print(f"counties with a value {got:,}, missing {len(out) - got:,}")
print("rate 25th / median / 75th:", out["things_to_do_per_10k"].quantile([.25, .5, .75]).round(2).tolist())
for code in ["05007", "05143"]:
    r = out[out["GEOID"] == code].iloc[0]
    print(code, r[["NAME", "USPS", "POPESTIMATE2024", "arts_establishments", "things_to_do_per_10k"]].to_dict())

# how many counties could still be ranked once this factor is required
app = pd.read_csv(f"{ROOT}/data_clean/app_county_factors.csv", dtype={"GEOID": str})
temps = [c for c in app.columns if c.startswith("temp_f_")]
ok = app.dropna(subset=["rent_2026_09", "finance_est_per_10k", "teams_within_100mi", "center_lat", "center_lon"] + temps)
have = ok["GEOID"].isin(out.loc[out["things_to_do_per_10k"].notna(), "GEOID"])
print(f"ranked now {len(ok):,}, ranked with Things to Do {int(have.sum()):,}, newly left out {int((~have).sum())}")
vals = out.loc[out["GEOID"].isin(ok.loc[have, "GEOID"]), "things_to_do_per_10k"]
print("among rankable counties 25th / median / 75th:", vals.quantile([.25, .5, .75]).round(2).tolist())

log = open(LOG).read()
if HEAD in log:
    log = log[:log.index(HEAD)]
with open(LOG, "w") as f:
    f.write(log.rstrip("\n") + f"\n\n{HEAD}\n\n")
    f.write(f"1. naics (CBP): filter, keep NAICS 71 rows (71----); rows before {len(cbp):,}, after {len(arts):,}, removed {len(cbp) - len(arts):,}.\n")
    f.write(f"2. fipscty (CBP): filter, drop statewide rows (999); rows before {len(arts):,}, after {len(cty):,}, removed {len(arts) - len(cty)}.\n")
    f.write(f"3. fipstate, fipscty: new text column key (state + county), 5 characters, unique; {len(cty):,} rows given a key.\n")
    f.write(f"4. est: new whole-number column arts_establishments, est kept; {len(cty):,} rows converted, no codes found.\n")
    f.write(f"5. GEOID: left join of county_table ({len(t):,} rows, spine) with the NAICS 71 county rows ({len(cty):,}) on GEOID = key; rows out {len(out):,}, matched {matched:,}, unmatched spine rows {len(sp_only):,} ({pr} PR, {len(sp_only) - pr:,} other), unmatched CBP rows {len(cbp_only)}.\n")
    f.write(f"6. arts_establishments, POPESTIMATE2024: new column things_to_do_per_10k, rounded to 4 decimals; {got:,} rows given a value, {len(out) - got:,} rows missing (not set to zero).\n")
