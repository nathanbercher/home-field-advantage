"""County fit score app. Run with: streamlit run app.py"""
from pathlib import Path

import altair as alt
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
# factor: (label in Head-to-Head, column holding the raw value, how to write it)
COMPARE = {
    "rent": ("Rent", "rent_2026_09", "${:,.0f} per month"),
    "jobs": ("Job outlook", "finance_est_per_10k", "{:.1f} finance firms per 10k people"),
    "weather": ("Weather", "comfortable_months", "{:.0f} comfortable months of 12"),
    "family": ("Family", "family_miles", "{:,.0f} miles away"),
    "teams": ("Pro teams", "teams_within_100mi", "{:.0f} teams within 100 miles"),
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

st.subheader("Head-to-Head")
ranked_codes = sorted(counties["GEOID"], key=names.get)
left, right = st.columns(2)
first = left.selectbox("First county (type to search)", ranked_codes,
                       index=ranked_codes.index("05007"), format_func=names.get, key="h2h_first")
second = right.selectbox("Second county (type to search)", ranked_codes,
                         index=ranked_codes.index("48113"), format_func=names.get, key="h2h_second")

if first == second:
    st.info("Pick two different counties to compare them.")
else:
    by_code = ranked.set_index("GEOID")
    pair = [by_code.loc[first], by_code.loc[second]]
    labels = [names[first], names[second]]
    rows, winners, bars = [], [], []
    for key, (factor, column, show) in COMPARE.items():
        values = [p[column] for p in pair]
        scores = [p[f"score_{key}"] for p in pair]
        win = None if scores[0] == scores[1] else int(scores[1] > scores[0])
        winners.append(win)
        rows.append([factor, show.format(values[0]), show.format(values[1]),
                     f"{scores[0]:.0f}", f"{scores[1]:.0f}", "Tie" if win is None else labels[win]])
        bars += [{"Factor": factor, "County": name, "Score": score}
                 for name, score in zip(labels, scores)]
    fits = [p["fit_score"] for p in pair]
    win = None if abs(fits[0] - fits[1]) < 1e-9 else int(fits[1] > fits[0])
    winners.append(win)
    rows.append(["Overall fit score", "", "", f"{fits[0]:.1f}", f"{fits[1]:.1f}",
                 "Tie" if win is None else labels[win]])

    columns = ["Factor", labels[0], labels[1], f"{labels[0]} score", f"{labels[1]} score", "Winner"]
    comparison = pd.DataFrame(rows, columns=columns)

    def highlight(row):
        """Shade the winning county's value and score in one row."""
        styles = [""] * len(columns)
        win = winners[row.name]
        if win is not None:
            for position in (1 + win, 3 + win, 5):
                if row.iloc[position]:  # the overall row has no raw value to shade
                    styles[position] = "background-color: rgba(46, 160, 67, 0.35)"
        return styles

    st.dataframe(comparison.style.apply(highlight, axis=1), hide_index=True)
    st.caption("Green marks the winner of each row. Scores run from 0 to 100, and the overall "
               "fit score uses your current weights.")
    # altair keeps the axis fixed at 0-100 and does not zoom when the page is scrolled
    chart = alt.Chart(pd.DataFrame(bars)).mark_bar().encode(
        x=alt.X("Factor:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("County:N", sort=labels),
        y=alt.Y("Score:Q", scale=alt.Scale(domain=[0, 100]), title="Score (0-100)"),
        color=alt.Color("County:N", sort=labels, legend=alt.Legend(orient="top", title=None)),
        tooltip=["County", "Factor", alt.Tooltip("Score:Q", format=".0f")],
    )
    st.altair_chart(chart, use_container_width=True)

st.caption(f"{len(counties):,} counties are ranked.{len(table) - len(counties):,} of "
           f"{len(table):,} are left out because a value is blank, mostly rent.")
st.caption("Sources: rent, Zillow Observed Rent Index, September 2026 (Zillow). Finance firms, "
           "Census County Business Patterns 2023, per 2024 residents. Temperatures, NOAA "
           "nClimDiv 1991-2020. Teams, Wikipedia league pages, US venues only. Distances are "
           "straight lines between county centers.")
