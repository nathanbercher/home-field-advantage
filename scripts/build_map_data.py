"""Build the two files the Scouting Map reads, and report how shapes match the county table.

data_clean/county_shapes.geojson  Census 2025 county outlines (1:20,000,000), keyed by GEOID
data_clean/app_team_pins.csv      US pro teams with the center point of their venue county

Run with: .venv/bin/python -I scripts/build_map_data.py
"""
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path("/Users/nathanbercher/fda1-housing")
SHAPES_ZIP = ROOT / "data_raw" / "cb_2025_us_county_20m_2026-12-07.zip"
KML = {"k": "http://www.opengis.net/kml/2.2"}


def ring(boundary, clockwise):
    """One ring as [lon, lat] pairs, turned the way the map library expects."""
    text = boundary.find("k:LinearRing/k:coordinates", KML).text
    points = [[round(float(v), 4) for v in pair.split(",")[:2]] for pair in text.split()]
    # twice the signed area: negative means the ring runs clockwise
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:]))
    return points if (area < 0) == clockwise else points[::-1]


def features():
    with zipfile.ZipFile(SHAPES_ZIP) as z:
        root = ET.fromstring(z.read("cb_2025_us_county_20m.kml"))
    for place in root.iterfind(".//k:Placemark", KML):
        code = place.find(".//k:SimpleData[@name='GEOID']", KML).text  # text, leading zeros kept
        polygons = [
            [ring(p.find("k:outerBoundaryIs", KML), True)]
            + [ring(inner, False) for inner in p.findall("k:innerBoundaryIs", KML)]
            for p in place.iterfind(".//k:Polygon", KML)
        ]
        yield {"type": "Feature", "properties": {"GEOID": code},
               "geometry": {"type": "MultiPolygon", "coordinates": polygons}}


shapes = list(features())
out = ROOT / "data_clean" / "county_shapes.geojson"
out.write_text(json.dumps({"type": "FeatureCollection", "features": shapes}, separators=(",", ":")))

table = pd.read_csv(ROOT / "data_clean" / "app_county_factors.csv", dtype={"GEOID": str})
codes = pd.Series([f["properties"]["GEOID"] for f in shapes])
assert codes.is_unique and table["GEOID"].is_unique
empty = [f["properties"]["GEOID"] for f in shapes if not f["geometry"]["coordinates"]]
matched = table["GEOID"].isin(codes)
extra = codes[~codes.isin(table["GEOID"])]
print(f"table rows {len(table)}, shapes {len(codes)}, rows out {len(table)}, matched {matched.sum()}")
print(f"table counties with no shape {(~matched).sum()} {table.loc[~matched, 'GEOID'].head(3).tolist()}")
print(f"shapes with no table county {len(extra)} {extra.head(3).tolist()}; empty outlines {len(empty)}")

# filter step: only teams with a US venue county can be pinned
teams = pd.read_csv(ROOT / "data_clean" / "pro_teams_2026_located.csv", dtype={"county_fips": str})
pins = teams.dropna(subset=["county_fips"])
pins = pins[["team", "league", "county_fips", "county_name", "center_lat", "center_lon"]]
assert pins["county_fips"].isin(table["GEOID"]).all() and pins[["center_lat", "center_lon"]].notna().all().all()
pins.to_csv(ROOT / "data_clean" / "app_team_pins.csv", index=False)
print(f"teams {len(teams)} -> pinned {len(pins)} in {pins['county_fips'].nunique()} counties")
print(f"geojson bytes {out.stat().st_size}")
