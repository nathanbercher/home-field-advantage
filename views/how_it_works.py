"""Page that explains the factors, the weights, the fit score and the limits."""
from pathlib import Path

import pandas as pd
import streamlit as st

from scoring import FACTORS, MONTHS, complete_counties, rank_counties

DATA = Path(__file__).parent.parent / "data_clean"
# the worked example: slider settings chosen so the percentages come out round
EXAMPLE_WEIGHTS = {"rent": 8, "jobs": 5, "weather": 4, "family": 2, "teams": 1}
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
         "You choose how much each of five things counts, and each county gets a fit score "
         "from 0 to 100. Treat it as a way to find places worth a closer look.")

st.header("The five factors")
# a markdown table wraps between words, so narrow columns stay readable
lines = ["| Factor | What it measures | Unit | Better when | Source | Data date |", "|---|---|---|---|---|---|"]
lines += [f"| {r.factor} | {r.measures} | {r.unit} | {r.better} | {r.source} | {r.data_date} |"
          for r in sources.itertuples()]
st.markdown("\n".join(lines))
st.markdown("Source links: " + " · ".join(
    f"[{r.factor}]({r.source_url}) (retrieved {r.retrieved})" for r in sources.itertuples()))

st.header("From sliders to weights")
st.write("Each slider goes from 0 to 10. A factor's weight is its slider divided by the total of "
         "all five sliders, shown as a percent. Only the sizes compared with each other matter: "
         "setting every slider to 2 gives the same result as setting every slider to 8. A slider "
         "at 0 means that factor does not count.")
st.latex(r"\text{weight} = \frac{\text{that factor's slider}}{\text{total of all five sliders}} "
         r"\times 100\%")
total = sum(EXAMPLE_WEIGHTS.values())
st.write(f"For example, with these settings the sliders add up to {total}:")
st.table(pd.DataFrame(
    [[labels[k], w, f"{w} ÷ {total} = {w / total:.0%}"] for k, w in EXAMPLE_WEIGHTS.items()],
    columns=["Factor", "Slider", "Weight"]).set_index("Factor"))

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
st.caption("w is a slider setting and s is that factor's score.")

st.subheader(f"Worked example: {names[EXAMPLE_COUNTY]}")
home = table.loc[table["GEOID"] == EXAMPLE_FAMILY].iloc[0]
ranked = rank_counties(counties, EXAMPLE_WEIGHTS, home["center_lat"], home["center_lon"],
                       EXAMPLE_LOW, EXAMPLE_HIGH)
county = ranked.loc[ranked["GEOID"] == EXAMPLE_COUNTY].iloc[0]
st.write(f"Family lives in {names[EXAMPLE_FAMILY]}, a comfortable month is "
         f"{EXAMPLE_LOW} to {EXAMPLE_HIGH}°F, and the sliders are set as above. "
         f"{len(counties):,} counties are being compared. These settings are fixed for the "
         "example and do not follow your sliders.")
rows = []
for key, (column, higher) in FACTORS.items():
    values = ranked[column] if higher else -ranked[column]
    mine = county[column] if higher else -county[column]
    beats, most = int((values < mine).sum()), int((values < values.max()).sum())
    score = county[f"score_{key}"]
    weight = EXAMPLE_WEIGHTS[key] / total
    rows.append([labels[key], SHOW[key].format(county[column]),
                 f"{beats:,} ÷ {most:,}" if most else "all tied", f"{score:.1f}",
                 f"{weight:.0%}", f"{score * weight:.1f}"])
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
