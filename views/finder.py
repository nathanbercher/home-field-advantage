"""Main page: rank counties, map them and compare two of them."""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from scoring import MATCHUPS, TIE, bracket_points, bracket_records, complete_counties, rank_counties
from scouting_map import county_map
from theme import GOLD, INK, MEDALS, TURF, WHITE, matchup_card, podium, scoreboard

DATA = Path(__file__).parent.parent / "data_clean"
TABLE = DATA / "app_county_factors.csv"
# one trade-off per matchup: the first choice is a win for the first factor, the second for the second.
# The amounts are about the 25th and 75th percentiles of the ranked counties; they are not scored.
QUESTIONS = {
    ("rent", "jobs"): "Would you rather pay $1,250 a month where there are 10 finance firms per 10,000 "
                      "people, or $1,850 where there are 15?",
    ("rent", "weather"): "Would you rather pay $1,250 a month and get 4 comfortable months a year, or "
                         "$1,850 and get 5?",
    ("rent", "family"): "Would you rather pay $1,250 a month and live 1,050 miles from family, or "
                        "$1,850 and live 500 miles away?",
    ("rent", "teams"): "Would you rather pay $1,250 a month with no pro teams within 100 miles, or "
                       "$1,850 with 4 teams?",
    ("jobs", "weather"): "Would you rather have 15 finance firms per 10,000 people and 4 comfortable "
                         "months, or 10 firms and 5 months?",
    ("jobs", "family"): "Would you rather have 15 finance firms per 10,000 people 1,050 miles from "
                        "family, or 10 firms 500 miles away?",
    ("jobs", "teams"): "Would you rather have 15 finance firms per 10,000 people and no pro teams "
                       "nearby, or 10 firms and 4 teams?",
    ("weather", "family"): "Would you rather have 5 comfortable months 1,050 miles from family, or "
                           "4 months 500 miles away?",
    ("weather", "teams"): "Would you rather have 5 comfortable months and no pro teams nearby, or "
                          "4 months and 4 teams?",
    ("family", "teams"): "Would you rather live 500 miles from family with no pro teams nearby, or "
                         "1,050 miles away with 4 teams?",
}
# what each answer button says
BUTTONS = {
    "rent": "Cheaper rent",
    "jobs": "More finance firms",
    "weather": "Better weather",
    "family": "Closer to family",
    "teams": "More teams",
    TIE: "Tie",
}
# factor: (icon, name in the Priority Bracket, what counts as better)
CONTENDERS = {
    "rent": ("💵", "Rent", "Lower rent"),
    "jobs": ("💼", "Job outlook", "More finance firms"),
    "weather": ("☀️", "Comfortable weather", "More comfortable months"),
    "family": ("🏠", "Family distance", "Closer to family"),
    "teams": ("🏟️", "Pro teams nearby", "More pro teams"),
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


@st.cache_resource
def load_map_files():
    # both files are saved in the repo, so nothing is downloaded while the app runs
    shapes = json.loads((DATA / "county_shapes.geojson").read_text())
    pins = pd.read_csv(DATA / "app_team_pins.csv", dtype={"county_fips": str})
    return shapes, pins


def choose(step, answer):
    """Record the answer to one matchup and move to the next."""
    st.session_state["bracket_answers"][step] = answer
    st.session_state["bracket_step"] = step + 1
    if step + 1 == len(MATCHUPS):
        st.session_state["celebrate"] = True


def go_back():
    st.session_state["bracket_step"] -= 1


def start_over():
    st.session_state["bracket_answers"] = {}
    st.session_state["bracket_step"] = 0


table = load()
counties = complete_counties(table)
names = dict(zip(table["GEOID"], table["NAME"] + ", " + table["USPS"]))

st.title("Home Field Advantage")
st.write("Where could you live? Settle your Priority Bracket and see which counties come out on top.")

with st.sidebar:
    st.header("Your details")
    codes = sorted(names, key=names.get)
    family = st.selectbox("County where your family lives (type to search)", codes,
                          format_func=names.get, key="family")
    low, high = st.slider("Comfortable temperature range (°F)", 0, 100, key="temps")
    st.caption("A month counts if its average temperature, day and night together "
               "(1991-2020), is in this range.")

st.header("Priority Bracket")
step = st.session_state["bracket_step"]
answers = st.session_state["bracket_answers"]
finished = step == len(MATCHUPS)
st.progress(step / len(MATCHUPS),
            text=f"All {len(MATCHUPS)} matchups played" if finished
            else f"Matchup {step + 1} of {len(MATCHUPS)}")

if not finished:
    a, b = MATCHUPS[step]
    st.html(matchup_card(step + 1, CONTENDERS[a], CONTENDERS[b], QUESTIONS[a, b]))
    with st.container(key="picks"):
        for column, answer, side in zip(st.columns(3), [a, TIE, b], ["left", "tie", "right"]):
            label = BUTTONS[answer]
            chosen = answers.get(step) == answer  # marked when the visitor comes back to a matchup
            column.button(f"✓ {label}" if chosen else label, key=f"pick_{side}", on_click=choose,
                          args=(step, answer), type="primary" if chosen else "secondary",
                          use_container_width=True)

back, restart, _ = st.columns([1, 1, 4])
back.button("← Back", on_click=go_back, disabled=step == 0, use_container_width=True)
restart.button("Start Over", on_click=start_over, disabled=not answers, use_container_width=True)

if not finished:
    st.caption("A win is worth 1 point and a tie gives each side 0.5. The county rankings appear "
               f"after matchup {len(MATCHUPS)}.")
    st.stop()

records = bracket_records({MATCHUPS[number]: answer for number, answer in answers.items()})
weights = bracket_points(records)  # points out of 10, so each point is 10% of the fit score
if st.session_state.pop("celebrate", False):
    st.balloons()
st.html('<div class="champion">🏆 Bracket complete!</div>')
st.subheader("Bracket Standings")
lines = ["| Factor | W–L–T | Weight |", "|---|---|---|"]
for key in sorted(weights, key=weights.get, reverse=True):
    lines.append(f"| {CONTENDERS[key][1]} | {'–'.join(map(str, records[key]))} "
                 f"| {weights[key] / len(MATCHUPS):.0%} |")
st.markdown("\n".join(lines))
st.caption("Weight = points ÷ 10.")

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
