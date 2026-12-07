"""Add each state's 2024 population and the county's share of it to county_table.csv.

Keeps STATE and POPESTIMATE2024 from the 51 state rows (SUMLEV 040) of the population
file as state_population, left-joins onto the county_table spine on the first two
characters of GEOID = STATE, and adds county_share_of_state (percent).
Saves data_clean/county_table_state.csv.
Run with: .venv/bin/python -I scripts/add_state_share.py
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
SRC = f"{ROOT}/data_raw/co-est2024-alldata_2026-11-03.csv"
SPINE = f"{ROOT}/data_clean/county_table.csv"
OUT = f"{ROOT}/data_clean/county_table_state.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
WHOLE = ["POPESTIMATE2024", "NPOPCHG2024", "BIRTHS2024", "DEATHS2024", "DOMESTICMIG2024", "INTERNATIONALMIG2024"]

p = pd.read_csv(SRC, dtype=str, encoding="latin-1", keep_default_na=False)
st = p[p["SUMLEV"] == "040"][["STATE", "POPESTIMATE2024"]].rename(columns={"POPESTIMATE2024": "state_population"})
print(f"filter SUMLEV 040: rows before {len(p):,}, after {len(st)}; STATE unique {st['STATE'].is_unique}, lengths {st['STATE'].str.len().unique().tolist()}")
st["state_population"] = st["state_population"].astype("int64")

t = pd.read_csv(SPINE, dtype={"GEOID": str, "USPS": str, "NAME": str})
t["state_code"] = t["GEOID"].str[:2]
m = t.merge(st, left_on="state_code", right_on="STATE", how="left", indicator=True)
matched = int((m["_merge"] == "both").sum())
sp_only = m[m["_merge"] == "left_only"]
s_only = st[~st["STATE"].isin(t["state_code"])]
print(f"join: spine rows in {len(t):,}, state rows in {len(st)}, rows out {len(m):,}, matched {matched:,}")
print(f"  unmatched spine rows {len(sp_only)} (states {sp_only['USPS'].unique().tolist()}; e.g. {sp_only['NAME'].head(3).tolist()}); unmatched state rows {len(s_only)} {s_only['STATE'].tolist()}")
m["county_share_of_state"] = m["POPESTIMATE2024"] / m["state_population"] * 100
out = m.drop(columns=["state_code", "STATE", "_merge"])
sums = m.groupby("state_code")["county_share_of_state"].sum(min_count=1).dropna()
dev = (sums - 100).abs()
print(f"\nshares sum per state: {len(sums)} states, min {sums.min():.10f}, max {sums.max():.10f}, largest deviation from 100 {dev.max():.2e}; states off by more than 1e-6: {(dev > 1e-6).sum()}")
chk = m.dropna(subset=["state_population"]).groupby("state_code").agg(c=("POPESTIMATE2024", "sum"), s=("state_population", "first"))
print(f"county sums equal state population in {(chk['c'] == chk['s']).sum()} of {len(chk)} states")

out["county_share_of_state"] = out["county_share_of_state"].round(6)
out[WHOLE + ["state_population"]] = out[WHOLE + ["state_population"]].astype("Int64")
out.to_csv(OUT, index=False)
print(f"saved: rows {len(out):,}, columns {out.shape[1]}, POPESTIMATE2024 total {int(out['POPESTIMATE2024'].sum()):,}")

cols = ["GEOID", "NAME", "USPS", "POPESTIMATE2024", "state_population", "county_share_of_state"]
print("\nBenton / Washington AR:\n", out[out["GEOID"].isin(["05007", "05143"])][cols].to_string(index=False))
nodc = out[out["GEOID"].str[:2] != "11"]
print("\ntop 5 share outside DC:\n", nodc.nlargest(6, "county_share_of_state")[cols].to_string(index=False))
print("DC row:", out[out["GEOID"].str[:2] == "11"][cols].values.tolist())
one = m.groupby("state_code").size(); print("states with a single county row:", one[one == 1].index.tolist())

HEAD = "## County table with state share (county_table_state.csv)"
log = open(LOG).read()
if HEAD in log:
    open(LOG, "w").write(log[:log.index(HEAD)].rstrip("\n") + "\n")
with open(LOG, "a") as f:
    f.write(f"\n{HEAD}\n\n")
    f.write(f"1. SUMLEV: filter, keep state rows (SUMLEV 040) with STATE and POPESTIMATE2024 (renamed state_population); rows before {len(p):,}, after {len(st)}, removed {len(p) - len(st):,}.\n")
    f.write(f"2. GEOID: left join of county_table ({len(t):,} rows, spine) with the state rows ({len(st)}) on first two characters of GEOID = STATE, state_population added; rows out {len(out):,}, matched {matched:,}, unmatched spine rows {len(sp_only)} (all PR), unmatched state rows {len(s_only)}.\n")
    f.write(f"3. state_population, POPESTIMATE2024: new column county_share_of_state = county population / state population x 100, rounded to 6 decimals; {matched:,} rows given a value, {len(sp_only)} rows missing.\n")
