"""Build data_clean/county_table.csv: gazetteer spine left-joined with 2024 county population.

Steps (each logged in output/cleaning_log.md):
  1. filter co-est2024-alldata to SUMLEV 050 (county rows);
  2. new text column key = STATE + COUNTY;
  3. keep six 2024 columns;
  4. left join onto the gazetteer (GEOID, USPS, NAME) on GEOID = key.
Run with: .venv/bin/python -I scripts/make_county_table.py
"""
import io
import zipfile

import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
POP = f"{ROOT}/data_raw/co-est2024-alldata_2026-11-03.csv"
GAZ = f"{ROOT}/data_raw/2025_Gaz_counties_national_2026-10-22.zip"
OUT = f"{ROOT}/data_clean/county_table.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
KEEP = ["POPESTIMATE2024", "NPOPCHG2024", "BIRTHS2024", "DEATHS2024",
        "DOMESTICMIG2024", "INTERNATIONALMIG2024"]

pop = pd.read_csv(POP, dtype=str, encoding="latin-1", keep_default_na=False)
pop_total = lambda d: pd.to_numeric(d["POPESTIMATE2024"]).sum()
print(f"population file: rows {len(pop):,}, columns {pop.shape[1]}, POPESTIMATE2024 total {pop_total(pop):,}")
print("  SUMLEV 040 (state rows):", (pop.SUMLEV == "040").sum(), f"total {pop_total(pop[pop.SUMLEV == '040']):,}")

before = len(pop)
cty = pop[pop["SUMLEV"] == "050"].copy()
print(f"filter SUMLEV 050: rows before {before:,}, after {len(cty):,}, columns {cty.shape[1]}, total {pop_total(cty):,}")

cty["key"] = cty["STATE"] + cty["COUNTY"]
assert cty["key"].str.len().eq(5).all() and cty["key"].is_unique
cty = cty[["key"] + KEEP]
print(f"key + six columns kept: rows {len(cty):,}, columns {cty.shape[1]}, total {pop_total(cty):,}")

z = zipfile.ZipFile(GAZ)
gaz = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), sep="|", dtype=str, encoding="latin-1")
gaz.columns = gaz.columns.str.strip()
gaz = gaz[["GEOID", "USPS", "NAME"]]
assert gaz["GEOID"].is_unique

out = gaz.merge(cty, left_on="GEOID", right_on="key", how="left", indicator=True)
matched = (out["_merge"] == "both").sum()
unm_spine = out[out["_merge"] == "left_only"]
unm_pop = cty[~cty["key"].isin(gaz["GEOID"])]
out = out.drop(columns=["key", "_merge"])
out[KEEP] = out[KEEP].apply(lambda c: pd.to_numeric(c).astype("Int64"))
print(f"join: spine rows in {len(gaz):,}, population rows in {len(cty):,}, rows out {len(out):,}, matched {matched:,}")
print(f"  unmatched spine rows {len(unm_spine):,} (states {unm_spine.USPS.unique().tolist()}; e.g. {unm_spine.NAME.head(3).tolist()})")
print(f"  unmatched population rows {len(unm_pop):,}")
out.to_csv(OUT, index=False)
print(f"saved {OUT}: rows {len(out):,}, columns {out.shape[1]}, total {int(out['POPESTIMATE2024'].sum()):,}")

with open(LOG, "a") as f:
    f.write("\n## County table (county_table.csv)\n\n")
    f.write(f"1. SUMLEV: filter, keep county rows (SUMLEV 050); rows before {before:,}, after {len(cty):,}, removed {before - len(cty):,}.\n")
    f.write(f"2. STATE, COUNTY: new text column key (STATE + COUNTY), 5 characters; {len(cty):,} rows given a key.\n")
    f.write(f"3. columns: kept key and six 2024 columns of the population file; no rows affected.\n")
    f.write(f"4. GEOID: left join of the gazetteer ({len(gaz):,} rows, spine) with the county rows ({len(cty):,} rows) on GEOID = key; rows out {len(out):,}, matched {matched:,}, unmatched spine rows {len(unm_spine):,} (all {unm_spine.USPS.unique().tolist()}), unmatched population rows {len(unm_pop):,}.\n")
