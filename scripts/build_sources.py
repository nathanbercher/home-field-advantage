"""Build data_clean/factor_sources.csv: what each factor is, its source and its date.

Links and retrieval dates come from data_raw/manifest.csv. Data dates come from
the raw files themselves (column names, links, file contents). The descriptions
and publisher names are written here; each is checked against its link.
Run with: .venv/bin/python -I scripts/build_sources.py
"""
import csv
import datetime
import html
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/Users/nathanbercher/fda1-housing")
sys.path.insert(0, str(ROOT))
from scoring import FACTORS, MONTHS  # noqa: E402

RAW = ROOT / "data_raw"
OUT = ROOT / "data_clean" / "factor_sources.csv"
with open(RAW / "manifest.csv", newline="") as f:
    FILES = {r["file_name"]: r for r in csv.DictReader(f)}


def link(name, must_contain):
    url = FILES[name]["url"]
    assert must_contain in url, (name, url)
    return url


def retrieved(name):
    return FILES[name]["pulled_at"][:10]


# rent: the month is the last column of the Zillow file. The copy used is byte for
# byte the same as the one downloaded from Zillow, so Zillow's link is given.
rent_file = "zillow_zori_county_2026-11-03.csv"
zillow_file = "County_zori_uc_sfrcondomfr_sm_month_2026-10-22.csv"
assert FILES[rent_file]["sha256"] == FILES[zillow_file]["sha256"]
last = pd.read_csv(RAW / rent_file, nrows=0).columns[-1]
rent_date = datetime.date.fromisoformat(last).strftime("%B %Y")

# jobs: the business year is in the Census link, the resident year in the column used
cbp_file = "cbp23co_2026-12-07.zip"
cbp_url = link(cbp_file, "census.gov")
cbp_year = re.search(r"/datasets/(\d{4})/", cbp_url).group(1)
pop_year = "2024"
assert "POPESTIMATE" + pop_year in pd.read_csv(ROOT / "data_clean" / "county_table.csv", nrows=0).columns

# weather: confirm that the app's temperatures are the 1991-2020 averages of the file
first_year, last_year = 1991, 2020
temp_file = "climdiv-tmpccy-v1.0.0-20261105_2026-12-07.txt"
temps = pd.read_fwf(RAW / temp_file, header=None, dtype=str,
                    colspecs=[(0, 2), (2, 5), (7, 11)] + [(11 + 7 * i, 18 + 7 * i) for i in range(12)],
                    names=["state", "county", "year"] + MONTHS)
temps = temps[temps["year"].astype(int).between(first_year, last_year)]
benton = temps[(temps["state"] == "03") & (temps["county"] == "007")][MONTHS].astype(float).mean()
app = pd.read_csv(ROOT / "data_clean" / "app_county_factors.csv", dtype={"GEOID": str})
assert np.allclose(benton.values, app.loc[app["GEOID"] == "05007", MONTHS].values[0], atol=0.006)

# county center points: the year is in the Census link
gaz_file = "2025_Gaz_counties_national_2026-10-22.zip"
gaz_year = re.search(r"/(\d{4})_Gazetteer/", link(gaz_file, "census.gov")).group(1)

# teams: seasons from the team list, each confirmed in its league page
teams = pd.read_csv(RAW / "pro_teams_2026_2026-12-07.csv", dtype=str)
pages = {"NFL": "National_Football_League", "NBA": "National_Basketball_Association",
         "MLB": "Major_League_Baseball", "NHL": "National_Hockey_League", "MLS": "Major_League_Soccer"}
unconfirmed = []
for league, season in teams[["league", "season"]].drop_duplicates().values:
    page = (RAW / f"wikipedia_{pages[league]}_2026-12-07.html").read_text(encoding="utf-8")
    text = html.unescape(re.sub(r"<[^>]+>", "", page)).replace("–", "-").replace("\xa0", " ")
    if not re.search(rf"\b{season} (?:{league} )?season", text):
        unconfirmed.append(f"{league} {season}")
by_season = teams.groupby("season", sort=True)["league"].unique()
seasons = "; ".join(f"{s} season ({', '.join(sorted(l))})" for s, l in by_season.items())
team_pull = retrieved("pro_teams_2026_2026-12-07.csv")


def better(key):
    return "Higher" if FACTORS[key][1] else "Lower"


rows = [
    {"key": "rent", "factor": "Rent", "better": better("rent"),
     "measures": "The typical monthly asking rent in the county",
     "unit": "Dollars per month",
     "source": "Zillow Observed Rent Index (ZORI)", "source_url": link(zillow_file, "zillowstatic.com"),
     "data_date": rent_date, "retrieved": retrieved(zillow_file)},
    {"key": "jobs", "factor": "Job outlook", "better": better("jobs"),
     "measures": "How many finance and insurance business locations there are for the county's size",
     "unit": "Locations per 10,000 residents",
     "source": "U.S. Census Bureau, County Business Patterns and Population Estimates",
     "source_url": cbp_url,
     "data_date": f"Businesses {cbp_year}; residents {pop_year}", "retrieved": retrieved(cbp_file)},
    {"key": "weather", "factor": "Comfortable weather", "better": better("weather"),
     "measures": "How many months have an average temperature inside the range you pick",
     "unit": "Months out of 12",
     "source": "NOAA nClimDiv county temperatures",
     "source_url": link(temp_file, "ncei.noaa.gov"),
     "data_date": f"Averages of {first_year}-{last_year}", "retrieved": retrieved(temp_file)},
    {"key": "family", "factor": "Distance to family", "better": better("family"),
     "measures": "How far the county is from the county where your family lives",
     "unit": "Straight-line miles",
     "source": "U.S. Census Bureau Gazetteer (county center points)",
     "source_url": link(gaz_file, "census.gov"),
     "data_date": gaz_year, "retrieved": retrieved(gaz_file)},
    {"key": "teams", "factor": "Pro teams", "better": better("teams"),
     "measures": "How many NFL, NBA, MLB, NHL and MLS teams play within 100 miles",
     "unit": "Teams",
     "source": "Wikipedia league pages; U.S. Census Bureau Geocoder and Gazetteer",
     "source_url": link("wikipedia_National_Football_League_2026-12-07.html", "wikipedia.org"),
     "data_date": f"{seasons}; county center points {gaz_year}", "retrieved": team_pull},
]
# things to do: the same Census file as job outlook, industry code 71
rows.append(
    {"key": "fun", "factor": "Things to Do", "better": better("fun"),
     "measures": "How many arts, entertainment and recreation business locations there are for the county's size",
     "unit": "Locations per 10,000 residents",
     "source": "U.S. Census Bureau, County Business Patterns (NAICS 71) and Population Estimates",
     "source_url": cbp_url,
     "data_date": f"Businesses {cbp_year}; residents {pop_year}", "retrieved": retrieved(cbp_file)})
out = pd.DataFrame(rows)
out.to_csv(OUT, index=False)
blank = [(r["factor"], c) for r in rows for c, v in r.items() if not str(v).strip()]
print(f"saved {OUT.name}: rows {len(out)}, columns {out.shape[1]}")
print("blank fields:", blank or "none")
print("seasons not confirmed in the league page:", unconfirmed or "none")
for r in rows:
    print(f"  {r['factor']} | {r['better']} | {r['data_date']} | retrieved {r['retrieved']}")
