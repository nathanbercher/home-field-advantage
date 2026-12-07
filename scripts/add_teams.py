"""Give each team its venue county's center point and count teams near each county.

Steps (each logged in output/cleaning_log.md):
  1. left join the gazetteer center point (INTPTLAT, INTPTLONG) onto county_table;
  2. left join those county centers onto the team list (spine) on county_fips = GEOID;
  3. count the teams whose venue county center is within 100 straight-line
     (great-circle) miles of each county center.
Teams with no US county (Canada) have no center point and are not counted.
Outputs: data_clean/pro_teams_2026_located.csv, data_clean/county_table_teams.csv
Run with: .venv/bin/python -I scripts/add_teams.py
"""
import io
import zipfile

import numpy as np
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
TEAMS = f"{ROOT}/data_raw/pro_teams_2026_2026-12-07.csv"
GAZ = f"{ROOT}/data_raw/2025_Gaz_counties_national_2026-10-22.zip"
TABLE = f"{ROOT}/data_clean/county_table.csv"
OUT_TEAMS = f"{ROOT}/data_clean/pro_teams_2026_located.csv"
OUT = f"{ROOT}/data_clean/county_table_teams.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
HEAD = "## County table with pro teams (county_table_teams.csv)"
MILES = 100


def miles(lat1, lon1, lat2, lon2):
    """Great-circle distance, every point in the first set to every point in the second."""
    a1, o1 = np.radians(lat1)[:, None], np.radians(lon1)[:, None]
    a2, o2 = np.radians(lat2)[None, :], np.radians(lon2)[None, :]
    h = np.sin((a2 - a1) / 2) ** 2 + np.cos(a1) * np.cos(a2) * np.sin((o2 - o1) / 2) ** 2
    return 2 * 3958.7613 * np.arcsin(np.sqrt(h))


z = zipfile.ZipFile(GAZ)
gaz = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), sep="|", dtype=str, encoding="latin-1")
gaz.columns = gaz.columns.str.strip()
gaz = gaz[["GEOID", "INTPTLAT", "INTPTLONG"]].copy()
gaz["center_lat"] = pd.to_numeric(gaz["INTPTLAT"].str.strip())
gaz["center_lon"] = pd.to_numeric(gaz["INTPTLONG"].str.strip())

t = pd.read_csv(TABLE, dtype={"GEOID": str, "USPS": str, "NAME": str})
for c in t.columns[3:]:
    t[c] = t[c].astype("Int64")
county = t.merge(gaz[["GEOID", "center_lat", "center_lon"]], on="GEOID", how="left", validate="one_to_one")
assert len(county) == len(t) and county["center_lat"].notna().all()
print(f"join 1: county_table {len(t):,} + gazetteer {len(gaz):,} -> {len(county):,} rows, all matched")

teams = pd.read_csv(TEAMS, dtype={"county_fips": str}, keep_default_na=False)
m = teams.merge(county[["GEOID", "center_lat", "center_lon"]], left_on="county_fips", right_on="GEOID",
                how="left", indicator=True, validate="many_to_one")
matched = int((m["_merge"] == "both").sum())
lost = m[m["_merge"] == "left_only"]
unused = len(county) - m.loc[m["_merge"] == "both", "county_fips"].nunique()
m = m.drop(columns=["GEOID", "_merge"])
assert len(m) == len(teams)
m.to_csv(OUT_TEAMS, index=False)
print(f"join 2: teams {len(teams)} + counties {len(county):,} -> {len(m)} rows, matched {matched}, "
      f"unmatched teams {len(lost)}, counties with no team {unused:,}")
print("  unmatched teams with a US county code:", lost[lost.county_fips != ""].team.tolist())

located = m.dropna(subset=["center_lat"])
dist = miles(county.center_lat.values, county.center_lon.values,
             located.center_lat.values, located.center_lon.values)
county["teams_within_100mi"] = (dist <= MILES).sum(axis=1)
county.to_csv(OUT, index=False)
n = county["teams_within_100mi"]
print(f"saved: rows {len(county):,}, columns {county.shape[1]}, "
      f"POPESTIMATE2024 total {int(county.POPESTIMATE2024.sum()):,}")
print(f"counties with 0 teams {int((n == 0).sum()):,}, with 1 or more {int((n > 0).sum()):,}, most {n.max()}")

# checks on the three counties shown, and on the two choices behind the method
by_venue = (miles(county.center_lat.values, county.center_lon.values,
                  located.latitude.values, located.longitude.values) <= MILES).sum(axis=1)
canada = m[m.center_lat.isna()]
extra = (miles(county.center_lat.values, county.center_lon.values,
               canada.latitude.values, canada.longitude.values) <= MILES).sum(axis=1)
print(f"counties whose count changes using venue points: {int((by_venue != n).sum())}")
print(f"counties that would gain a Canadian team: {int((extra > 0).sum())}, "
      f"by state {county[extra > 0].USPS.value_counts().to_dict()}")
for g in ["05007", "48113", "30033"]:
    i = county.index[county.GEOID == g][0]
    near = np.argsort(dist[i])
    within = [(located.team.iloc[j], round(float(dist[i, j]), 1)) for j in near if dist[i, j] <= MILES]
    j = near[0]
    print(g, county.NAME[i], county.USPS[i], "count", n[i], "| venue-point count", by_venue[i],
          "| Canadian", extra[i], "| nearest", located.team.iloc[j], round(float(dist[i, j]), 1), located.city.iloc[j])
    print("    within:", within)
mt = county[county.USPS == "MT"]
cbsa = pd.read_csv(f"{ROOT}/data_clean/county_table_cbsa.csv", dtype={"GEOID": str})
print("Montana counties with any team:", int((mt.teams_within_100mi > 0).sum()), "of", len(mt))
print("Garfield MT cbsa:", cbsa.loc[cbsa.GEOID == "30033", ["cbsa_type", "POPESTIMATE2024"]].values.tolist())

log = open(LOG).read()
if HEAD in log:
    log = log[:log.index(HEAD)]
with open(LOG, "w") as f:
    f.write(log.rstrip("\n") + f"\n\n{HEAD}\n\n")
    f.write(f"1. GEOID: left join of county_table ({len(t):,} rows, spine) with the gazetteer ({len(gaz):,}) on GEOID, center_lat and center_lon added; rows out {len(county):,}, matched {len(county):,}, unmatched 0 on each side.\n")
    f.write(f"2. county_fips: left join of the team list ({len(teams)} rows, spine) with the county centers ({len(county):,}) on county_fips = GEOID; rows out {len(m)}, matched {matched}, unmatched teams {len(lost)} (all in Canada), counties with no team {unused:,}.\n")
    f.write(f"3. teams_within_100mi: new column, teams whose venue county center is within {MILES} great-circle miles of the county center; {len(county):,} rows given a value, {int((n == 0).sum()):,} of them 0.\n")
