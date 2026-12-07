"""Join USDA ERS unemployment and income columns onto data_clean/county_table.csv.

Reads the first sheet of data_raw/Unemployment2023_2026-11-03.xlsx (names on row 5,
FIPS_Code as text), labels each row US / state / county, keeps the county rows
(filter), then left-joins four columns onto the county_table spine on
GEOID = FIPS_Code. Saves data_clean/county_table_labor.csv and appends the steps to
output/cleaning_log.md. Run with: .venv/bin/python -I scripts/add_labor_income.py
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
SRC = f"{ROOT}/data_raw/Unemployment2023_2026-11-03.xlsx"
SPINE = f"{ROOT}/data_clean/county_table.csv"
OUT = f"{ROOT}/data_clean/county_table_labor.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
COLS = ["Metro_2023", "Civilian_labor_force_2023", "Unemployment_rate_2023", "Median_Household_Income_2022"]

u = pd.read_excel(SRC, sheet_name=0, header=4, dtype={"FIPS_Code": str})
level = pd.Series("county", index=u.index)
level[u["FIPS_Code"].str.endswith("000")] = "state"
level[u["FIPS_Code"] == "00000"] = "US"
n = level.value_counts()
print(f"USDA rows {len(u):,}, columns {u.shape[1]}: US {n['US']}, state {n['state']}, county {n['county']:,}")

us = u[level == "US"].iloc[0]
states = u[level == "state"]
cty = u[level == "county"][["FIPS_Code", "State", "Area_Name"] + COLS]
print(f"filter to county rows: before {len(u):,}, after {len(cty):,}")
assert cty["FIPS_Code"].is_unique

t = pd.read_csv(SPINE, dtype={"GEOID": str, "USPS": str, "NAME": str})
m = t.merge(cty, left_on="GEOID", right_on="FIPS_Code", how="left", indicator=True)
matched = int((m["_merge"] == "both").sum())
sp_only = m[m["_merge"] == "left_only"]
us_only = cty[~cty["FIPS_Code"].isin(t["GEOID"])]
print(f"join: spine rows in {len(t):,}, USDA county rows in {len(cty):,}, rows out {len(m):,}, matched {matched:,}")
print(f"  unmatched spine rows {len(sp_only)}:", sp_only[["GEOID", "USPS", "NAME"]].values.tolist())
print(f"  unmatched USDA rows {len(us_only)}:", us_only[["FIPS_Code", "Area_Name"]].values.tolist())

out = m.drop(columns=["FIPS_Code", "State", "Area_Name", "_merge"])
for c in ["Metro_2023", "Civilian_labor_force_2023", "Median_Household_Income_2022"]:
    out[c] = out[c].astype("Int64")
for c in ["POPESTIMATE2024", "NPOPCHG2024", "BIRTHS2024", "DEATHS2024", "DOMESTICMIG2024", "INTERNATIONALMIG2024"]:
    out[c] = out[c].astype("Int64")
r = out["Unemployment_rate_2023"].dropna()
assert ((r * 10).round() - r * 10).abs().lt(1e-6).all()  # source rates have one decimal
out["Unemployment_rate_2023"] = out["Unemployment_rate_2023"].round(1)
print("missing after join:", out[COLS].isna().sum().to_dict())
print(f"rows {len(out):,}, columns {out.shape[1]}, POPESTIMATE2024 total {int(out['POPESTIMATE2024'].sum()):,}")
out.to_csv(OUT, index=False)

show = ["FIPS_Code", "Area_Name"] + COLS
print("\nBenton and Washington, AR:\n", u[u["FIPS_Code"].isin(["05007", "05143"])][show].to_string(index=False))
print("\nArkansas:\n", u[u["FIPS_Code"] == "05000"][show].to_string(index=False))
print("\nUnited States:\n", u[u["FIPS_Code"] == "00000"][show].to_string(index=False))
j = out.dropna(subset=["Median_Household_Income_2022"])
print("\nhighest income (joined table):", j.loc[j["Median_Household_Income_2022"].idxmax(), ["GEOID", "NAME", "USPS", "Median_Household_Income_2022"]].tolist())
print("lowest income (joined table):", j.loc[j["Median_Household_Income_2022"].idxmin(), ["GEOID", "NAME", "USPS", "Median_Household_Income_2022"]].tolist())
ci = cty.dropna(subset=["Median_Household_Income_2022"])
print("highest income (all USDA county rows):", ci.loc[ci["Median_Household_Income_2022"].idxmax(), ["FIPS_Code", "Area_Name", "Median_Household_Income_2022"]].tolist())
print("lowest income (all USDA county rows):", ci.loc[ci["Median_Household_Income_2022"].idxmin(), ["FIPS_Code", "Area_Name", "Median_Household_Income_2022"]].tolist())

HEAD = "## County table with labor and income (county_table_labor.csv)"
log = open(LOG).read()
if HEAD in log:
    open(LOG, "w").write(log[:log.index(HEAD)].rstrip("\n") + "\n")
with open(LOG, "a") as f:
    f.write("\n## County table with labor and income (county_table_labor.csv)\n\n")
    f.write(f"1. FIPS_Code (USDA): filter, keep county rows (drop 1 US row and {n['state']} state rows); rows before {len(u):,}, after {len(cty):,}, removed {len(u) - len(cty):,}.\n")
    f.write(f"2. GEOID: left join of county_table ({len(t):,} rows, spine) with USDA county rows ({len(cty):,}) on GEOID = FIPS_Code, four columns added; rows out {len(out):,}, matched {matched:,}, unmatched spine rows {len(sp_only)}, unmatched USDA rows {len(us_only)}.\n")
