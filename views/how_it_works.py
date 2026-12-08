"""Page that explains the factors, the weights, the fit score and the limits."""
from pathlib import Path

import pandas as pd
import streamlit as st

from scoring import (FACTORS, MONTHS, PICK_POINTS, complete_counties, draft_points, rank_counties,
                     whole_percents)

DATA = Path(__file__).parent.parent / "data_clean"
# the worked example: the factors taken with the 1st to 5th pick
EXAMPLE_PICKS = ["rent", "jobs", "weather", "family", "teams"]
EXAMPLE_WEIGHTS = draft_points(EXAMPLE_PICKS)
PICKS = ["1st", "2nd", "3rd", "4th", "5th"]
EXAMPLE_COUNTY, EXAMPLE_FAMILY = "48113", "05007"
EXAMPLE_LOW, EXAMPLE_HIGH = 55, 75
SHOW = {"rent": "${:,.0f} a month", "jobs": "{:.1f} per 10,000 residents", "weather": "{:.0f} months",
        "family": "{:,.0f} miles", "teams": "{:.0f} teams"}


@st.cache_data
def load():
    table = pd.read_csv(DATA / "app_county_factors.csv", dtype={"GEOID": str})
    sources = pd.read_csv(DATA / "factor_sources.csv", dtype=str)
    return table, sources


table, sources = load()
counties = complete_counties(table)
names = dict(zip(table["GEOID"], table["NAME"] + ", " + table["USPS"]))
labels = dict(zip(sources["key"], sources["factor"]))
dates = dict(zip(sources["key"], sources["data_date"]))

st.title("How this works")
st.write("This app lines up US counties by how well they match what you say matters to you. "
         "You draft five things in the order they matter to you, and each county gets a fit score "
         "from 0 to 100. Treat it as a way to find places worth a closer look.")

st.header("The five factors")
# a markdown table wraps between words, so narrow columns stay readable
lines = ["| Factor | What it measures | Unit | Better when | Source | Data date |", "|---|---|---|---|---|---|"]
lines += [f"| {r.factor} | {r.measures} | {r.unit} | {r.better} | {r.source} | {r.data_date} |"
          for r in sources.itertuples()]
st.markdown("\n".join(lines))
st.markdown("Source links: " + " · ".join(
    f"[{r.factor}]({r.source_url}) (retrieved {r.retrieved})" for r in sources.itertuples()))

st.header("From draft picks to weights")
st.write("On Draft Day you pick the five factors in order, starting with the one that matters most. "
         "Each pick is worth points. A factor you do not pick is undrafted, gets 0 points and does "
         "not count. A factor can be drafted only once, so picking it again makes the two picks "
         "trade places.")
st.table(pd.DataFrame({"Pick": PICKS + ["Undrafted"], "Points": PICK_POINTS + [0]}).set_index("Pick"))
st.write("A factor's weight is its points divided by the total points of your draft, shown as a "
         "percent, so the weights add to 100%. Percents are rounded to whole numbers in a way that "
         "keeps the total at exactly 100.")
st.latex(r"\text{weight} = \frac{\text{that factor's points}}{\text{total points drafted}} "
         r"\times 100\%")
total = sum(EXAMPLE_WEIGHTS.values())
shares = whole_percents(EXAMPLE_WEIGHTS)
st.write(f"For example, drafting all five in this order gives {total} points in total:")
st.table(pd.DataFrame(
    [[PICKS[i], labels[k], PICK_POINTS[i], f"{PICK_POINTS[i]} ÷ {total} = {shares[k]}%"]
     for i, k in enumerate(EXAMPLE_PICKS)],
    columns=["Pick", "Factor", "Points", "Weight"]).set_index("Pick"))
short = draft_points(EXAMPLE_PICKS[:3])
percents = ", ".join(f"{whole_percents(short)[k]}%" for k in EXAMPLE_PICKS[:3])
st.write(f"Drafting only the first three gives {sum(short.values())} points in total, so their "
         f"weights are {percents} and the other two are 0%.")

st.subheader("Fine-tuning with sliders")
st.write("If you switch on \"Fine-tune with sliders\", each factor gets a slider from 0 to 10 that "
         "starts at twice its draft points, so nothing changes until you move one. A weight is then "
         "its slider divided by the total of all five sliders. A slider at 0 means that factor does "
         "not count. Changing a pick resets the sliders to match the draft, and switching them off "
         "goes back to the draft.")

st.header("From weights to a fit score")
st.subheader("Step 1: score each factor from 0 to 100")
st.write("For one factor at a time, the app compares every county with all the others. The score "
         "is a percentile: how many counties this one beats, measured against how many the best "
         "county beats. The best county scores 100, the worst scores 0, and tied counties share "
         "the same score. \"Beats\" means lower rent, more finance businesses, more comfortable "
         "months, a shorter distance to family or more teams.")
st.latex(r"\text{factor score} = \frac{\text{counties this county beats}}"
         r"{\text{counties the best county beats}} \times 100")
st.subheader("Step 2: take the weighted average")
st.write("Multiply each factor score by its weight, then add the five results.")
st.latex(r"\text{fit score} = \frac{w_{1}s_{1} + w_{2}s_{2} + w_{3}s_{3} + w_{4}s_{4} + w_{5}s_{5}}"
         r"{w_{1} + w_{2} + w_{3} + w_{4} + w_{5}}")
st.caption("w is a factor's draft points (or its slider setting if you fine-tune) and s is that "
           "factor's score.")

st.subheader(f"Worked example: {names[EXAMPLE_COUNTY]}")
home = table.loc[table["GEOID"] == EXAMPLE_FAMILY].iloc[0]
ranked = rank_counties(counties, EXAMPLE_WEIGHTS, home["center_lat"], home["center_lon"],
                       EXAMPLE_LOW, EXAMPLE_HIGH)
county = ranked.loc[ranked["GEOID"] == EXAMPLE_COUNTY].iloc[0]
st.write(f"Family lives in {names[EXAMPLE_FAMILY]}, a comfortable month is "
         f"{EXAMPLE_LOW} to {EXAMPLE_HIGH}°F, and all five are drafted in the order above. "
         f"{len(counties):,} counties are being compared. These settings are fixed for the "
         "example and do not follow your draft.")
rows = []
for key, (column, higher) in FACTORS.items():
    values = ranked[column] if higher else -ranked[column]
    mine = county[column] if higher else -county[column]
    beats, most = int((values < mine).sum()), int((values < values.max()).sum())
    score = county[f"score_{key}"]
    weight = EXAMPLE_WEIGHTS[key] / total
    rows.append([labels[key], SHOW[key].format(county[column]),
                 f"{beats:,} ÷ {most:,}" if most else "all tied", f"{score:.1f}",
                 f"{shares[key]}%", f"{score * weight:.1f}"])
st.table(pd.DataFrame(rows, columns=["Factor", "The county's value", "Beats ÷ best beats",
                                     "Score", "Weight", "Score × weight"]).set_index("Factor"))
st.markdown(f"Adding the last column gives a **fit score of {county['fit_score']:.1f}** "
            "(the rows are rounded, so their sum can differ by a tenth).")

st.header("Things to keep in mind")
left_out = len(table) - len(counties)
none_ranked = sorted(set(table["USPS"]) - set(counties["USPS"]))
place = {"CT": "Connecticut", "PR": "Puerto Rico"}
st.markdown(f"""
- **Many counties are missing.** {left_out:,} of {len(table):,} counties are left out because at
  least one value is blank. {int(table["rent_2026_09"].isna().sum()):,} have no rent figure,
  {int(table["finance_est_per_10k"].isna().sum()):,} have no finance business figure and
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
- **Rent is one month's typical figure,** not a quote for a particular home.
- **Weather is a long-run average** of day and night temperatures, not a forecast.
""")

st.subheader("Years each source covers")
st.table(pd.DataFrame({"Data": [labels[k] for k in sources["key"]],
                       "Years covered": [dates[k] for k in sources["key"]]}).set_index("Data"))
