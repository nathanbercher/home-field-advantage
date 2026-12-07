"""Aggregate FEMA declarations to one row per county key and join onto county_table.csv.

FEMA rows with county code 000 (statewide declarations) are filtered out; the rest are
grouped on key = fipsStateCode + fipsCountyCode (text) into fema_declaration_rows (count
of rows), fema_distinct_disasters (distinct disasterNumber) and fema_latest_declaration
(latest declarationDate, as YYYY-MM-DD). Left-joined onto the county_table spine on
GEOID = key; counties with no declaration get 0 in the two counts and a blank date.
Saves data_clean/county_table_fema.csv. Run with: .venv/bin/python -I scripts/add_fema.py
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
SRC = f"{ROOT}/data_raw/fema_disaster_declarations_2026-11-03.csv"
SPINE = f"{ROOT}/data_clean/county_table.csv"
OUT = f"{ROOT}/data_clean/county_table_fema.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
WHOLE = ["POPESTIMATE2024", "NPOPCHG2024", "BIRTHS2024", "DEATHS2024", "DOMESTICMIG2024", "INTERNATIONALMIG2024"]

fe = pd.read_csv(SRC, dtype=str, keep_default_na=False)
fe["key"] = fe["fipsStateCode"] + fe["fipsCountyCode"]
assert fe["key"].str.len().eq(5).all()
cty = fe[fe["fipsCountyCode"] != "000"].copy()
print(f"filter county code != 000: rows before {len(fe):,}, after {len(cty):,}")
cty["date"] = cty["declarationDate"].str[:10]
agg = cty.groupby("key").agg(
    fema_declaration_rows=("disasterNumber", "size"),
    fema_distinct_disasters=("disasterNumber", "nunique"),
    fema_latest_declaration=("date", "max"),
).reset_index()
print(f"aggregate: rows before {len(cty):,}, after {len(agg):,} (one per key, unique {agg['key'].is_unique}); declaration rows total {agg['fema_declaration_rows'].sum():,}")

t = pd.read_csv(SPINE, dtype={"GEOID": str, "USPS": str, "NAME": str})
m = t.merge(agg, left_on="GEOID", right_on="key", how="left", indicator=True)
matched = int((m["_merge"] == "both").sum())
sp_only = m[m["_merge"] == "left_only"]
f_only = agg[~agg["key"].isin(t["GEOID"])]
print(f"join: spine rows in {len(t):,}, aggregated FEMA rows in {len(agg):,}, rows out {len(m):,}, matched {matched:,}")
print(f"  unmatched spine rows {len(sp_only)}; unmatched FEMA keys {len(f_only)}")
out = m.drop(columns=["key", "_merge"])
out[WHOLE] = out[WHOLE].astype("Int64")
for c in ["fema_declaration_rows", "fema_distinct_disasters"]:
    out[c] = out[c].fillna(0).astype("Int64")
out.to_csv(OUT, index=False)
print(f"saved: rows {len(out):,}, columns {out.shape[1]}, POPESTIMATE2024 total {int(out['POPESTIMATE2024'].sum()):,}, declaration rows total {int(out['fema_declaration_rows'].sum()):,}")

print("\ncounties with no declaration:", [f"{n} ({s})" for n, s in sp_only[["NAME", "USPS"]].values])
top = out.nlargest(6, "fema_declaration_rows")[["GEOID", "NAME", "USPS", "fema_declaration_rows", "fema_distinct_disasters", "fema_latest_declaration"]]
print("\ntop by declaration rows:\n", top.to_string(index=False))
print("\nmedians over all", len(out), "rows: declaration rows", out["fema_declaration_rows"].median(), "; distinct disasters", out["fema_distinct_disasters"].median())
print("\nBenton / Washington AR:\n", out[out["GEOID"].isin(["05007", "05143"])][["GEOID", "NAME", "fema_declaration_rows", "fema_distinct_disasters", "fema_latest_declaration"]].to_string(index=False))

HEAD = "## County table with FEMA declarations (county_table_fema.csv)"
log = open(LOG).read()
if HEAD in log:
    open(LOG, "w").write(log[:log.index(HEAD)].rstrip("\n") + "\n")
with open(LOG, "a") as f:
    f.write(f"\n{HEAD}\n\n")
    f.write(f"1. fipsCountyCode (FEMA): filter, keep rows where the county code is not 000 (statewide); rows before {len(fe):,}, after {len(cty):,}, removed {len(fe) - len(cty):,}.\n")
    f.write(f"2. fipsStateCode, fipsCountyCode: new text column key (state + county), 5 characters; {len(cty):,} rows given a key, grouped to {len(agg):,} rows with declaration row count, distinct disaster numbers and latest declaration date.\n")
    f.write(f"3. GEOID: left join of county_table ({len(t):,} rows, spine) with the aggregated FEMA rows ({len(agg):,}) on GEOID = key, three columns added; rows out {len(out):,}, matched {matched:,}, unmatched spine rows {len(sp_only)} (counts set to 0, date left blank), unmatched FEMA keys {len(f_only)}.\n")
