"""Build data_clean/app_county_factors.csv, one row per county, for app.py.

Temperatures: NOAA nClimDiv county monthly average temperature, 1991-2020.
NOAA uses its own state codes; county-to-climdivs gives the Census code for the
lower 48 and DC, and Alaska (50) and Hawaii (49) take the Census state codes.
The yearly rows are averaged to one row per county before the join.
Spine: county_table.csv. No row is removed here; app.py leaves out blanks.
Run with: .venv/bin/python -I scripts/build_app_data.py
"""
import csv
import datetime
import hashlib
from pathlib import Path

import pandas as pd

ROOT = Path("/Users/nathanbercher/fda1-housing")
RAW = ROOT / "data_raw"
CLEAN = ROOT / "data_clean"
TEMPS = RAW / "climdiv-tmpccy-v1.0.0-20261105_2026-12-07.txt"
XWALK = RAW / "county-to-climdivs_2026-12-07.txt"
README = RAW / "county-readme_2026-12-07.txt"
OUT = CLEAN / "app_county_factors.csv"
LOG = ROOT / "output" / "cleaning_log.md"
HEAD = "## App table (app_county_factors.csv)"
URL = "https://www.ncei.noaa.gov/monitoring-content/data/us/climdiv/monthly/current/"
MONTHS = [f"temp_f_{m:02d}" for m in range(1, 13)]


def log_file(path, url, rows):
    manifest = RAW / "manifest.csv"
    with open(manifest, newline="") as f:
        if any(r and r[0] == path.name for r in csv.reader(f)):
            return
    when = datetime.datetime.fromtimestamp(path.stat().st_mtime).astimezone()
    with open(manifest, "a", newline="") as f:
        csv.writer(f, lineterminator="\n").writerow(
            [path.name, url, when.strftime("%Y-%m-%dT%H:%M:%S%z"), path.stat().st_size,
             hashlib.sha256(path.read_bytes()).hexdigest(), rows])


# crosswalk: NOAA county id -> Census county code
lines = XWALK.read_text().split("POSTAL_FIPS_ID NCDC_FIPS_ID CLIMDIV_ID")[1].split("\n")
x = pd.DataFrame([l.split() for l in lines if l.strip()], columns=["fips", "noaa", "division"])
log_file(XWALK, URL + "county-to-climdivs.txt", len(x))
log_file(README, URL + "county-readme.txt", len(README.read_text(errors="replace").splitlines()))
lookup = dict(zip(x["noaa"], x["fips"]))

d = pd.read_fwf(TEMPS, header=None, dtype=str, names=["state", "county", "element", "year"] + MONTHS,
                colspecs=[(0, 2), (2, 5), (5, 7), (7, 11)] + [(11 + 7 * i, 18 + 7 * i) for i in range(12)])
log_file(TEMPS, URL + "climdiv-tmpccy-v1.0.0-20261105", len(d))
assert d["element"].eq("02").all()

recent = d[d["year"].astype(int).between(1991, 2020)].copy()
print(f"filter years 1991-2020: rows before {len(d):,}, after {len(recent):,}")
noaa = recent["state"] + recent["county"]
# ids the crosswalk leaves out (Alaska, Hawaii and a few others) keep their county
# digits; the state digits follow the crosswalk, where only DC breaks the pattern
same = x[x["fips"].str[2:] == x["noaa"].str[2:]]
states = dict(zip(same["noaa"].str[:2], same["fips"].str[:2]))
states.update({"50": "02", "49": "15"})
absent = sorted(set(noaa) - set(lookup))
print("ids not in the crosswalk, lower 48:", [i for i in absent if i[:2] not in ("49", "50")])
recent["GEOID"] = noaa.map(lookup).fillna(noaa.str[:2].map(states) + noaa.str[2:])
assert recent["GEOID"].notna().all(), sorted(noaa[recent["GEOID"].isna()].unique())
recent[MONTHS] = recent[MONTHS].apply(pd.to_numeric)
assert recent[MONTHS].gt(-99).all().all()
assert recent.groupby("GEOID").size().eq(30).all()
temps = recent.groupby("GEOID", as_index=False)[MONTHS].mean().round(2)
print(f"aggregate to one row per county: rows before {len(recent):,}, after {len(temps):,}")


def table(name, columns):
    t = pd.read_csv(CLEAN / name, dtype={"GEOID": str})
    assert t["GEOID"].is_unique
    return t[["GEOID"] + columns]


app = pd.read_csv(CLEAN / "county_table.csv", dtype={"GEOID": str})[["GEOID", "NAME", "USPS"]]
parts = {
    "rent": table("county_table_rent.csv", ["rent_2026_09"]),
    "finance firms": table("county_table_finance.csv", ["finance_est_per_10k"]),
    "teams and centers": table("county_table_teams.csv", ["center_lat", "center_lon", "teams_within_100mi"]),
    "temperatures": temps,
    "things to do": table("county_table_things_to_do.csv", ["things_to_do_per_10k"]),
}
notes = []
for label, part in parts.items():
    before = len(app)
    matched = int(app["GEOID"].isin(part["GEOID"]).sum())
    extra = part.loc[~part["GEOID"].isin(app["GEOID"]), "GEOID"].tolist()
    lost = app.loc[~app["GEOID"].isin(part["GEOID"])]
    app = app.merge(part, on="GEOID", how="left", validate="one_to_one")
    assert len(app) == before
    line = (f"{label}: rows in {before:,} and {len(part):,}, out {len(app):,}, matched {matched:,}, "
            f"unmatched spine {before - matched:,}, unmatched other {len(extra)}")
    notes.append(line)
    print(line)
    print("   examples spine:", lost[["GEOID", "NAME", "USPS"]].head(3).values.tolist(), "other:", extra[:3])
    if label == "temperatures":
        print("   unmatched spine by state:", lost.USPS.value_counts().to_dict())

app.to_csv(OUT, index=False)
print(f"saved: rows {len(app):,}, columns {app.shape[1]}")
need = ["rent_2026_09", "finance_est_per_10k", "teams_within_100mi", "center_lat",
        "things_to_do_per_10k"] + MONTHS
kept = app.dropna(subset=need)
print(f"app filter: rows before {len(app):,}, after {len(kept):,}, dropped {len(app) - len(kept):,}")
print("  blank rent", int(app.rent_2026_09.isna().sum()), "| blank finance", int(app.finance_est_per_10k.isna().sum()),
      "| blank weather", int(app[MONTHS].isna().any(axis=1).sum()),
      "| blank things to do", int(app.things_to_do_per_10k.isna().sum()))
gone = app[app[need].isna().any(axis=1)]
print("  dropped though rent present:", gone[gone.rent_2026_09.notna()][["GEOID", "NAME", "USPS"]].values.tolist())

log = LOG.read_text()
if HEAD in log:
    log = log[:log.index(HEAD)]
steps = [f"year (NOAA): filter, keep 1991-2020; rows before {len(d):,}, after {len(recent):,}, removed {len(d) - len(recent):,}.",
         f"state, county (NOAA): new Census county code GEOID from the crosswalk; {len(recent):,} rows given a code.",
         f"monthly temperatures: averaged by GEOID to 12 columns; rows before {len(recent):,}, after {len(temps):,}."]
steps += [f"GEOID: left join, {n}." for n in notes]
steps.append(f"app.py: filter, leave out counties with a blank factor; rows before {len(app):,}, after {len(kept):,}, removed {len(app) - len(kept):,}.")
LOG.write_text(log.rstrip("\n") + f"\n\n{HEAD}\n\n" + "".join(f"{i}. {s}\n" for i, s in enumerate(steps, 1)))
