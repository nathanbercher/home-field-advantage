"""Main page: rank counties, map them and compare two of them."""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from scoring import (NO_PICK, PICK_POINTS, complete_counties, draft_points, rank_counties,
                     whole_percents)
from scouting_map import county_map
from theme import GOLD, INK, MEDALS, TURF, WHITE, podium, scoreboard

DATA = Path(__file__).parent.parent / "data_clean"
TABLE = DATA / "app_county_factors.csv"
WEIGHT_LABELS = {
    "rent": "Rent (lower is better)",
    "jobs": "Job outlook (more finance firms is better)",
    "weather": "Comfortable weather (more months is better)",
    "family": "Distance to family (closer is better)",
    "teams": "Pro teams nearby (more is better)",
}
# short names that fit the pick dropdowns and still say which way is better
DRAFT_LABELS = {
    "rent": "Cheaper rent",
    "jobs": "More finance firms",
    "weather": "Nicer weather",
    "family": "Closer to family",
    "teams": "More pro teams",
}
PICKS = ["1st pick", "2nd pick", "3rd pick", "4th pick", "5th pick"]
SLOTS = [f"pick_{n}" for n in range(1, 6)]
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


@st.cache_resource
def load_map_files():
    # both files are saved in the repo, so nothing is downloaded while the app runs
    shapes = json.loads((DATA / "county_shapes.geojson").read_text())
    pins = pd.read_csv(DATA / "app_team_pins.csv", dtype={"county_fips": str})
    return shapes, pins


def seed_sliders():
    """Set the sliders to match the draft."""
    points = draft_points([st.session_state[slot] for slot in SLOTS])
    for key, value in points.items():
        st.session_state[f"weight_{key}"] = 2 * value


def make_pick(index):
    """A factor can be drafted once: if it already had a pick, the two picks trade places."""
    new = st.session_state[SLOTS[index]]
    for other, slot in enumerate(SLOTS):
        if other != index and new != NO_PICK and st.session_state[slot] == new:
            st.session_state[slot] = st.session_state["drafted"][index]
    seed_sliders()


table = load()
counties = complete_counties(table)
names = dict(zip(table["GEOID"], table["NAME"] + ", " + table["USPS"]))

st.title("Home Field Advantage")
st.write("Where could you live? Draft what matters to you and see which counties come out on top.")

with st.sidebar:
    st.header("Draft Day")
    st.caption("Draft what matters most first. A factor you leave undrafted does not count.")
    for index, (slot, label) in enumerate(zip(SLOTS, PICKS)):
        unit = "point" if PICK_POINTS[index] == 1 else "points"
        st.selectbox(f"{label} ({PICK_POINTS[index]} {unit})", [NO_PICK, *WEIGHT_LABELS],
                     format_func=lambda k: DRAFT_LABELS.get(k, "No pick"), key=slot,
                     on_change=make_pick, args=(index,))
    picks = [st.session_state[slot] for slot in SLOTS]
    st.session_state["drafted"] = picks

    fine_tune = st.toggle("Fine-tune with sliders", key="fine_tune", on_change=seed_sliders)
    if fine_tune:
        st.caption("The sliders start from your draft and replace it. Changing a pick resets them.")
        weights = {key: st.slider(label, 0, 10, key=f"weight_{key}")
                   for key, label in WEIGHT_LABELS.items()}
    else:
        weights = draft_points(picks)
    total = sum(weights.values())

    st.subheader("Weights from your sliders" if fine_tune else "Weights from your draft")
    shares = whole_percents(weights)
    lines = ["| Factor | Pick | Weight |", "|---|---|---|"]
    for key in sorted(weights, key=weights.get, reverse=True):
        pick = PICKS[picks.index(key)].split()[0] if key in picks else "Undrafted"
        lines.append(f"| {COMPARE[key][0]} | {pick} | {shares[key]}% |")
    st.markdown("\n".join(lines))

    st.header("Your details")
    codes = sorted(names, key=names.get)
    family = st.selectbox("County where your family lives (type to search)", codes,
                          format_func=names.get, key="family")
    low, high = st.slider("Comfortable temperature range (°F)", 0, 100, key="temps")
    st.caption("A month counts if its average temperature, day and night together "
               "(1991-2020), is in this range.")

if total == 0:
    st.warning("Move at least one slider above 0 to rank the counties." if fine_tune
               else "Draft at least one factor to rank the counties.")
    st.stop()

home = table.loc[table["GEOID"] == family].iloc[0]
ranked = rank_counties(counties, weights, home["center_lat"], home["center_lon"], low, high)
if weights["weather"] and ranked["comfortable_months"].nunique() == 1:
    st.info("Every county has the same number of comfortable months in this range, "
            "so weather does not change the ranking.")

top = ranked.head(25).copy()
top.insert(0, "rank", range(1, len(top) + 1))

def medal_rows(row):
    """Paint the first three rows gold, silver and bronze."""
    if row["rank"] > 3:
        return [""] * len(row)
    return [f"background-color: {MEDALS[int(row['rank']) - 1]}; color: {INK}"] * len(row)


st.header("League Standings")
st.html(podium([(names[code], fit) for code, fit in zip(top["GEOID"][:3], top["fit_score"][:3])]))

ten = top.head(10)
leaders = pd.DataFrame({"County": [f"{rank}. {names[code]}" for rank, code in zip(ten["rank"], ten["GEOID"])],
                        "Fit score": ten["fit_score"].to_numpy()})
base = alt.Chart(leaders).encode(
    y=alt.Y("County:N", sort=None, title="County", axis=alt.Axis(labelLimit=280)),
    x=alt.X("Fit score:Q", scale=alt.Scale(domain=[0, 100]), title="Fit score (0-100)"),
)
bars = base.mark_bar().encode(
    color=alt.Color("County:N", legend=None,
                    scale=alt.Scale(domain=list(leaders["County"]),
                                    range=(MEDALS + [TURF] * 7)[:len(leaders)])),
    tooltip=["County", alt.Tooltip("Fit score:Q", format=".1f")],
)
values = base.mark_text(align="left", dx=4, color=WHITE).encode(text=alt.Text("Fit score:Q", format=".1f"))
st.altair_chart((bars + values).properties(title="Top 10 counties by fit score", height=360),
                use_container_width=True)

st.subheader("Top 25 counties")
number = st.column_config.NumberColumn
standings = top[["rank", "NAME", "USPS", "fit_score", "rent_2026_09", "finance_est_per_10k",
                 "comfortable_months", "family_miles", "teams_within_100mi"]]
st.dataframe(
    standings.style.apply(medal_rows, axis=1),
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

st.header("Scouting Map")
shapes, pins = load_map_files()
st.plotly_chart(county_map(shapes, table, ranked, pins), theme=None,
                config={"scrollZoom": False, "displaylogo": False})
st.caption("Darker means a better fit with your current weights. Hover a county for its score and "
           "rank, or a red pin for its teams. Pins sit at the center of the venue's county. Puerto "
           "Rico is outside this map view and has no ranked county. Teams in Canada are not shown.")

st.header("Head-to-Head Matchup")
ranked_codes = sorted(counties["GEOID"], key=names.get)
left, right = st.columns(2)
first = left.selectbox("First county (type to search)", ranked_codes,
                       format_func=names.get, key="h2h_first")
second = right.selectbox("Second county (type to search)", ranked_codes,
                         format_func=names.get, key="h2h_second")

if first == second:
    st.info("Pick two different counties to compare them.")
else:
    by_code = ranked.set_index("GEOID")
    pair = [by_code.loc[first], by_code.loc[second]]
    labels = [names[first], names[second]]
    rows, bars = [], []
    for key, (factor, column, show) in COMPARE.items():
        scores = [p[f"score_{key}"] for p in pair]
        win = None if scores[0] == scores[1] else int(scores[1] > scores[0])
        rows.append((factor, [show.format(p[column]) for p in pair], scores, win))
        bars += [{"Factor": factor, "County": name, "Score": score}
                 for name, score in zip(labels, scores)]
    fits = [p["fit_score"] for p in pair]
    win = None if abs(fits[0] - fits[1]) < 1e-9 else int(fits[1] > fits[0])

    st.html(scoreboard(labels, fits, win, rows))
    st.caption("A gold box with a star marks the winner of each row. Scores run from 0 to 100, "
               "and the overall fit score uses your current weights.")
    # altair keeps the axis fixed at 0-100 and does not zoom when the page is scrolled
    chart = alt.Chart(pd.DataFrame(bars)).mark_bar().encode(
        x=alt.X("Factor:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("County:N", sort=labels),
        y=alt.Y("Score:Q", scale=alt.Scale(domain=[0, 100]), title="Score (0-100)"),
        color=alt.Color("County:N", scale=alt.Scale(domain=labels, range=[GOLD, WHITE]),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=["County", "Factor", alt.Tooltip("Score:Q", format=".0f")],
    )
    st.altair_chart(chart, use_container_width=True)

st.caption(f"{len(counties):,} counties are ranked. {len(table) - len(counties):,} of "
           f"{len(table):,} are left out because a value is blank, mostly rent.")
st.caption("Sources: rent, Zillow Observed Rent Index, September 2026 (Zillow). Finance firms, "
           "Census County Business Patterns 2023, per 2024 residents. Temperatures, NOAA "
           "nClimDiv 1991-2020. Teams, Wikipedia league pages, US venues only. Distances are "
           "straight lines between county centers. County outlines, Census Bureau 2025.")
