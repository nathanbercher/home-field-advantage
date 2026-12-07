"""Build data_raw/pro_teams_2026_2026-12-07.csv: NFL, NBA, MLB, NHL and MLS teams.

Sources (saved as sent; a file already on disk is reused, never overwritten):
  1. the five Wikipedia league pages: team, city, venue and the venue's article;
  2. the Wikipedia API: latitude and longitude of each venue article;
  3. the U.S. Census Geocoder: the county that contains each point.
Venues outside the United States get no county, so county_fips is blank.
Run with: .venv/bin/python -I scripts/build_pro_teams.py
"""
import csv
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlencode

import requests

ROOT = Path("/Users/nathanbercher/fda1-housing")
sys.path.insert(0, str(ROOT / "scripts"))
from wiki_tables import team_table  # noqa: E402

RAW = ROOT / "data_raw"
DAY = "2026-12-07"
OUT = RAW / f"pro_teams_2026_{DAY}.csv"
GEO = RAW / f"census_geocoder_{DAY}"
MANIFEST = RAW / "manifest.csv"
LEAGUES = [  # league, season, page, team column, city column, venue column
    ("NFL", "2026", "National_Football_League", "Team", "City", "Stadium"),
    ("NBA", "2026-27", "National_Basketball_Association", "Team", "Location", "Arena"),
    ("MLB", "2026", "Major_League_Baseball", "Team", "City", "Stadium"),
    ("NHL", "2026-27", "National_Hockey_League", "Team", "City", "Arena"),
    ("MLS", "2026", "Major_League_Soccer", "Club", "Location", "Stadium"),
]


def log_file(path, url, rows):
    """Add one manifest row for a file that is not listed yet."""
    name = str(path.relative_to(RAW))
    with open(MANIFEST, newline="") as f:
        if any(r and r[0] == name for r in csv.reader(f)):
            return
    when = datetime.datetime.fromtimestamp(path.stat().st_mtime).astimezone()
    with open(MANIFEST, "a", newline="") as f:
        csv.writer(f, lineterminator="\n").writerow(
            [name, url, when.strftime("%Y-%m-%dT%H:%M:%S%z"), path.stat().st_size,
             hashlib.sha256(path.read_bytes()).hexdigest(), rows])


def fetch(path, url):
    if not path.exists():
        r = requests.get(url, headers={"User-Agent": "course-data-project/1.0"}, timeout=60)
        r.raise_for_status()
        path.write_bytes(r.content)
    return path


# 1. teams from the league pages
teams = []
for league, season, page, team_col, city_col, venue_col in LEAGUES:
    path = RAW / f"wikipedia_{page}_{DAY}.html"
    url = f"https://en.wikipedia.org/wiki/{page}"
    head, rows = team_table(fetch(path, url), team_col, venue_col)
    for r in rows:
        venue, links = r[head.index(venue_col)]
        city, _, state = r[head.index(city_col)][0].partition(", ")
        teams.append({"league": league, "season": season,
                      "team": re.sub(r"[*†]+$", "", r[head.index(team_col)][0]).strip(),
                      "venue": venue, "city": city, "state_or_province": state,
                      "article": links[0]})
    log_file(path, url, len(rows))
    print(f"{league}: {len(rows)} teams")

# 2. venue coordinates
titles = sorted({t["article"] for t in teams})
coords = {}
for i in range(0, len(titles), 50):
    batch = titles[i:i + 50]
    url = "https://en.wikipedia.org/w/api.php?" + urlencode(
        {"action": "query", "prop": "coordinates", "colimit": "max", "redirects": 1,
         "format": "json", "formatversion": 2, "titles": "|".join(batch)}, quote_via=quote)
    path = RAW / f"wikipedia_venue_coordinates_{i // 50 + 1}_{DAY}.json"
    q = json.loads(fetch(path, url).read_text())["query"]
    log_file(path, url, len(q["pages"]))
    step = {x["from"]: x["to"] for k in ("normalized", "redirects") for x in q.get(k, [])}
    found = {p["title"]: p["coordinates"][0] for p in q["pages"] if p.get("coordinates")}
    for title in batch:
        final = title
        while final in step:
            final = step[final]
        if final in found:
            coords[title] = (found[final]["lat"], found[final]["lon"])
missing = [t for t in titles if t not in coords]
if missing:
    sys.exit(f"no coordinates for: {missing}")
print(f"venues: {len(titles)}, all with coordinates")

# 3. county of each venue
GEO.mkdir(exist_ok=True)
county = {}
for title in titles:
    lat, lon = coords[title]
    url = ("https://geocoding.geo.census.gov/geocoder/geographies/coordinates?" + urlencode(
        {"x": lon, "y": lat, "benchmark": "Public_AR_Current", "vintage": "Current_Current",
         "layers": "Counties", "format": "json"}))
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")
    path = GEO / f"{slug}_{DAY}.json"
    found = json.loads(fetch(path, url).read_text())["result"]["geographies"].get("Counties", [])
    assert len(found) <= 1, title
    log_file(path, url, len(found))
    county[title] = (found[0]["GEOID"], found[0]["NAME"]) if found else ("", "")

for t in teams:
    t["latitude"], t["longitude"] = coords[t["article"]]
    t["county_fips"], t["county_name"] = county[t.pop("article")]

cols = ["league", "season", "team", "venue", "city", "state_or_province",
        "latitude", "longitude", "county_fips", "county_name"]
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(teams)
log_file(OUT, "built by scripts/build_pro_teams.py (sources: see the note beside it)", len(teams))

blank = [t for t in teams if not t["county_fips"]]
print(f"saved {OUT.name}: rows {len(teams)}, columns {len(cols)}")
print("example row:", teams[0])
print(f"no county: {len(blank)}:", [(t['league'], t['team'], t['state_or_province']) for t in blank])
