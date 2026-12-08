"""County fit score app. Run with: streamlit run app.py"""
from pathlib import Path

import pandas as pd
import streamlit as st

from scoring import complete_counties, rank_counties

TABLE = Path(__file__).parent / "data_clean" / "app_county_factors.csv"
WEIGHT_LABELS = {
    "rent": "Rent (lower is better)",
    "jobs": "Job outlook (more finance firms is better)",
    "weather": "Comfortable weather (more months is better)",
    "family": "Distance to family (closer is better)",
    "teams": "Pro teams nearby (more is better)",
}


@st.cache_data
def load():
    # GEOID is the 5-digit county code: read it as text so the leading zeros stay
    return pd.read_csv(TABLE, dtype={"GEOID": str})


st.set_page_config(page_title="Where could you live?", layout="wide")
table = load()
counties = complete_counties(table)
names = dict(zip(table["GEOID"], table["NAME"] + ", " + table["USPS"]))

st.title("Where could you live?")

with st.sidebar:
    st.header("What matters to you")
    weights, shares = {}, {}
    for key, label in WEIGHT_LABELS.items():
        weights[key] = st.slider(label, 0, 10, 5, key=f"weight_{key}")
        shares[key] = st.empty()
    total = sum(weights.values())
    for key, slot in shares.items():
        share = weights[key] / total * 100 if total else 0
        slot.caption(f"{share:.0f}% of the fit score")

    st.header("Your details")
    codes = sorted(names, key=names.get)
    family = st.selectbox("County where your family lives (type to search)", codes,
                          index=codes.index("05007"), format_func=names.get, key="family")
    low, high = st.slider("Comfortable temperature range (°F)", 0, 100, (55, 75), key="temps")
    st.caption("A month counts if its average temperature, day and night together "
               "(1991-2020), is in this range.")

if total == 0:
    st.warning("Move at least one weight above 0 to rank the counties.")
    st.stop()

home = table.loc[table["GEOID"] == family].iloc[0]
ranked = rank_counties(counties, weights, home["center_lat"], home["center_lon"], low, high)
if weights["weather"] and ranked["comfortable_months"].nunique() == 1:
    st.info("Every county has the same number of comfortable months in this range, "
            "so weather does not change the ranking.")

top = ranked.head(25).copy()
top.insert(0, "rank", range(1, len(top) + 1))

st.subheader("Top 25 counties")
number = st.column_config.NumberColumn
st.dataframe(
    top[["rank", "NAME", "USPS", "fit_score", "rent_2026_09", "finance_est_per_10k",
         "comfortable_months", "family_miles", "teams_within_100mi"]],
    hide_index=True,
    height=35 * (len(top) + 1) + 3,
    column_config={
        "rank": number("Rank", width=50),
        "NAME": "County",
        "USPS": st.column_config.TextColumn("State", width=50),
        "fit_score": number("Fit (0-100)", format="%.1f"),
        "rent_2026_09": number("Rent ($/month)", format="$%.0f"),
        "finance_est_per_10k": number("Finance firms per 10k people", format="%.1f"),
        "comfortable_months": number("Nice months (of 12)", format="%d"),
        "family_miles": number("To family (miles)", format="%.0f"),
        "teams_within_100mi": number("Teams within 100 mi", format="%d"),
    },
)

with st.expander("Factor scores for these counties (0-100, best county = 100)"):
    st.dataframe(
        top[["rank", "NAME", "USPS", "score_rent", "score_jobs", "score_weather",
             "score_family", "score_teams"]],
        hide_index=True,
        column_config={
            "rank": number("Rank", width=50),
            "NAME": "County",
            "USPS": st.column_config.TextColumn("State", width=50),
            "score_rent": number("Rent", format="%.0f"),
            "score_jobs": number("Job outlook", format="%.0f"),
            "score_weather": number("Weather", format="%.0f"),
            "score_family": number("Family", format="%.0f"),
            "score_teams": number("Pro teams", format="%.0f"),
        },
    )

st.caption(f"{len(counties):,} counties are ranked. {len(table) - len(counties):,} of "
           f"{len(table):,} are left out because a value is blank, mostly rent.")
st.caption("Sources: rent, Zillow Observed Rent Index, September 2026 (Zillow). Finance firms, "
           "Census County Business Patterns 2023, per 2024 residents. Temperatures, NOAA "
           "nClimDiv 1991-2020. Teams, Wikipedia league pages, US venues only. Distances are "
           "straight lines between county centers.")
