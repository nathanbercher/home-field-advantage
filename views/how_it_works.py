"""Screen that explains the factors, the weights, the fit score and the limits."""
from pathlib import Path

import pandas as pd
import streamlit as st

from scoring import (FACTORS, MATCHUPS, MONTHS, bracket_points, bracket_records,
                     complete_counties, rank_counties, weight_percent)

DATA = Path(__file__).parent.parent / "data_clean"
# the worked example: one set of answers to the 10 matchups, in the order they are asked
EXAMPLE_ANSWERS = dict(zip(MATCHUPS, [
    "rent", "rent", "rent", "jobs", "jobs",
    "family", "family", "rent", "jobs", "fun",
]))
EXAMPLE_RECORDS = bracket_records(EXAMPLE_ANSWERS)
EXAMPLE_WEIGHTS = bracket_points(EXAMPLE_RECORDS)
EXAMPLE_COUNTY, EXAMPLE_FAMILY = "48113", "05007"
EXAMPLE_LOW, EXAMPLE_HIGH = 55, 75
SHOW = {"rent": "${:,.0f} a month", "jobs": "{:.1f} per 10,000 residents", "weather": "{:.0f} months",
        "family": "{:,.0f} miles", "teams": "{:.0f} teams", "fun": "{:.1f} per 10,000 residents"}


@st.cache_data
def load():
    table = pd.read_csv(DATA / "app_county_factors.csv", dtype={"GEOID": str})
    sources = pd.read_csv(DATA / "factor_sources.csv", dtype=str)
    pins = pd.read_csv(DATA / "app_team_pins.csv", dtype={"county_fips": str})
    return table, sources, pins


def show_how_it_works():
    table, sources, pins = load()
    counties = complete_counties(table)
    names = dict(zip(table["GEOID"], table["NAME"] + ", " + table["USPS"]))
    labels = dict(zip(sources["key"], sources["factor"]))
    dates = dict(zip(sources["key"], sources["data_date"]))

    st.header("How this works")
    st.write("This app lines up US counties by how well they match what you say matters to you. "
             "You compare six things two at a time, and each county gets a fit score "
             "from 0 to 100. Treat it as a way to find places worth a closer look.")

    st.subheader("The six factors")
    # a markdown table wraps between words, so narrow columns stay readable
    lines = ["| Factor | What it measures | Unit | Better when | Source | Data date |", "|---|---|---|---|---|---|"]
    lines += [f"| {r.factor} | {r.measures} | {r.unit} | {r.better} | {r.source} | {r.data_date} |"
              for r in sources.itertuples()]
    st.markdown("\n".join(lines))
    st.markdown("Source links: " + " · ".join(
        f"[{r.factor}]({r.source_url}) (retrieved {r.retrieved})" for r in sources.itertuples()))

    st.subheader("New data joined to the county table")
    st.write("The county table has one row for each of "
             f"{len(table):,} counties, identified by its 5-digit county code (state code plus county code), "
             "read as text so that leading zeros are kept. Three sets of data were added to it by that code:")
    st.markdown(f"""
- **Finance and insurance businesses (NAICS 52).** Business counts from the Census Bureau's 2023
  County Business Patterns, joined by county code. {int(table["finance_est_per_10k"].notna().sum()):,}
  of {len(table):,} counties received a value.
- **Arts, entertainment and recreation businesses (NAICS 71).** Counts from the same 2023 file,
  joined the same way. {int(table["things_to_do_per_10k"].notna().sum()):,} of {len(table):,}
  counties received a value.
- **Pro team venues.** Each venue was matched to its county code and joined the same way.
  {len(pins)} teams with a venue in the United States were placed in {pins["county_fips"].nunique()}
  counties. Teams in Canada have no US county code, so they are not joined. Every county then got a
  count of the teams within 100 miles, and {int((table["teams_within_100mi"] > 0).sum()):,} have at
  least one.
""")
    st.caption("A county without a business count is left blank, not set to zero: the Census Bureau does not "
               "publish a count when a county has fewer than three such businesses, and Puerto Rico is "
               "not in the file.")

    st.subheader("From the Priority Playoffs to weights")
    st.write(f"The playoffs are {len(MATCHUPS)} matchups, shown one at a time. Six factors could be paired "
             "15 ways, so only some pairs face each other. Each matchup is a trade-off between two factors, "
             "such as lower rent against more pro teams, and you take one side. The amounts in a question "
             "only make the choice concrete: the app counts which side you took, not the dollars or teams. "
             f"A win is worth 1 point, so all the points add up to {len(MATCHUPS)}.")
    st.latex(r"\text{weight} = \frac{\text{that factor's points}}{10}")
    played = {key: sum(key in pair for pair in MATCHUPS) for key in FACTORS}
    st.markdown("**A factor that loses every matchup has 0 points and gets 0% weight,** so it does not "
                f"affect the ranking at all. Rent and job outlook each play {played['rent']} matchups, so each "
                f"can reach {weight_percent(played['rent'])}. The other four factors play {played['teams']}, so "
                f"the most any of them can get is {weight_percent(played['teams'])}.")
    st.write("Before the playoffs you pick the county where your family lives and the temperatures you "
             "find comfortable. Back lets you change an earlier answer. Start Over, in the sidebar, "
             "clears your answers and takes you back to the beginning from anywhere. After matchup "
             f"{len(MATCHUPS)} you see your playoff standings, and Next takes you through the county "
             "rankings, the Head-to-Head Matchup, the top 10 chart, the map and this explanation. "
             "For example, these answers:")

    st.table(pd.DataFrame(
        [[number, f"{labels[a]} vs {labels[b]}", labels[answer]]
         for number, ((a, b), answer) in enumerate(EXAMPLE_ANSWERS.items(), start=1)],
        columns=["Game", "Matchup", "Side taken"]).set_index("Game"))
    st.write("give these playoff standings:")
    st.table(pd.DataFrame(
        [[labels[k], "–".join(map(str, EXAMPLE_RECORDS[k])), f"{EXAMPLE_WEIGHTS[k]:g}",
          weight_percent(EXAMPLE_WEIGHTS[k])] for k in FACTORS],
        columns=["Factor", "W–L", "Points", "Weight"]).set_index("Factor"))

    st.subheader("From weights to a fit score")
    st.markdown("#### Step 1: score each factor from 0 to 100")
    st.write("For one factor at a time, the app compares every county with all the others. The score "
             "is a percentile: how many counties this one beats, measured against how many the best "
             "county beats. The best county scores 100, the worst scores 0, and tied counties share "
             "the same score. \"Beats\" means lower rent, more finance businesses, more comfortable "
             "months, a shorter distance to family, more teams or more things to do.")
    st.latex(r"\text{factor score} = \frac{\text{counties this county beats}}"
             r"{\text{counties the best county beats}} \times 100")
    st.markdown("#### Step 2: take the weighted average")
    st.write("Multiply each factor score by its weight, then add the six results.")
    st.latex(r"\text{fit score} = \frac{w_{1}s_{1} + w_{2}s_{2} + w_{3}s_{3} + w_{4}s_{4} + w_{5}s_{5} + w_{6}s_{6}}"
             r"{w_{1} + w_{2} + w_{3} + w_{4} + w_{5} + w_{6}}")
    st.caption("w is a factor's playoff points and s is that factor's score.")

    st.markdown(f"#### Worked example: {names[EXAMPLE_COUNTY]}")
    home = table.loc[table["GEOID"] == EXAMPLE_FAMILY].iloc[0]
    ranked = rank_counties(counties, EXAMPLE_WEIGHTS, home["center_lat"], home["center_lon"],
                           EXAMPLE_LOW, EXAMPLE_HIGH)
    county = ranked.loc[ranked["GEOID"] == EXAMPLE_COUNTY].iloc[0]
    st.write(f"Family lives in {names[EXAMPLE_FAMILY]}, a comfortable month is "
             f"{EXAMPLE_LOW} to {EXAMPLE_HIGH}°F, and the playoffs are answered as above. "
             f"{len(counties):,} counties are being compared. These settings are fixed for the "
             "example and do not follow your answers.")
    rows = []
    for key, (column, higher) in FACTORS.items():
        values = ranked[column] if higher else -ranked[column]
        mine = county[column] if higher else -county[column]
        beats, most = int((values < mine).sum()), int((values < values.max()).sum())
        score = county[f"score_{key}"]
        weight = EXAMPLE_WEIGHTS[key] / len(MATCHUPS)
        rows.append([labels[key], SHOW[key].format(county[column]),
                     f"{beats:,} ÷ {most:,}" if most else "all tied", f"{score:.1f}",
                     weight_percent(EXAMPLE_WEIGHTS[key]), f"{score * weight:.1f}"])
    st.table(pd.DataFrame(rows, columns=["Factor", "The county's value", "Beats ÷ best beats",
                                         "Score", "Weight", "Score × weight"]).set_index("Factor"))
    st.markdown(f"Adding the last column gives a **fit score of {county['fit_score']:.1f}** "
                "(the rows are rounded, so their sum can differ by a tenth).")

    st.subheader("Things to keep in mind")
    left_out = len(table) - len(counties)
    none_ranked = sorted(set(table["USPS"]) - set(counties["USPS"]))
    place = {"CT": "Connecticut", "PR": "Puerto Rico"}
    st.markdown(f"""
    - **Many counties are missing.** {left_out:,} of {len(table):,} counties are left out because at
      least one value is blank. {int(table["rent_2026_09"].isna().sum()):,} have no rent figure,
      {int(table["finance_est_per_10k"].isna().sum()):,} have no finance business figure,
      {int(table["things_to_do_per_10k"].isna().sum()):,} have no Things to Do figure and
      {int(table[MONTHS].isna().any(axis=1).sum()):,} have no temperatures. A county can be missing
      more than one. No county is ranked in {" or ".join(place.get(s, s) for s in none_ranked)}.
    - **Sports distances are straight lines.** Miles are measured in a straight line from a county's
      center point to the center point of the county where the team's venue is, not to the venue
      itself and not by road. Only teams playing in the United States are counted.
    - **Teams are as of the 2026 season.** The NBA and NHL lists are for the 2026-27 season, which
      began in 2026. Teams and venues can change.
    - **Family distance is a straight line** between the two county center points. Driving will
      usually be longer.
    - **Job outlook is not a forecast.** It counts finance and insurance business locations per
      resident. It does not show job openings or pay. The Census Bureau publishes no figure where a
      county has fewer than three such locations.
    - **Things to Do counts businesses, not quality.** It covers arts, entertainment and recreation
      businesses, such as museums, performing arts, fitness centers, golf courses, casinos and
      spectator sports, so it overlaps a little with Pro teams. Restaurants, bars and public parks
      that are not businesses are not counted. As with job outlook, there is no figure where a county
      has fewer than three.
    - **Rent is one month's typical figure,** not a quote for a particular home.
    - **Weather is a long-run average** of day and night temperatures, not a forecast.
    """)

    st.markdown("#### Years each source covers")
    st.table(pd.DataFrame({"Data": [labels[k] for k in sources["key"]],
                           "Years covered": [dates[k] for k in sources["key"]]}).set_index("Data"))
