"""Main page: rank counties, map them and compare two of them."""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from scoring import (MATCHUPS, bracket_points, bracket_records, complete_counties, rank_counties,
                     weight_percent)
from scouting_map import county_map
from theme import GOLD, GOLD_RAMP, INK, MEDALS, PANEL, WHITE, confetti, matchup_card, podium, scoreboard

DATA = Path(__file__).parent.parent / "data_clean"
TABLE = DATA / "app_county_factors.csv"
# one trade-off per matchup: the first choice is a win for the first factor, the second for the second.
# Amounts only make the choice concrete and are not scored ("a day's drive" is about 500 miles,
# "a flight away" about 1,050).
QUESTIONS = {
    ("rent", "jobs"): "Would you rather keep rent around $1,250, or pay $1,850 to live where there are "
                      "more finance companies to work for?",
    ("rent", "family"): "Would you rather pay $1,250 in rent and need a flight to see family, or pay "
                        "$1,850 and be a day's drive away?",
    ("rent", "teams"): "Would you rather pay $1,250 with no pro teams around, or $1,850 and have four "
                       "teams to cheer for?",
    ("jobs", "weather"): "Would you rather have more finance companies to choose from, or one more month "
                         "of nice weather each year?",
    ("jobs", "teams"): "Would you rather live near lots of finance companies with no games to go to, or "
                       "near fewer with four pro teams to follow?",
    ("weather", "family"): "Would you rather get an extra month of nice weather a flight away from "
                           "family, or be just a day's drive from them?",
    ("family", "teams"): "Would you rather be a day's drive from family with no pro teams around, or a "
                         "flight away with four teams nearby?",
    ("rent", "fun"): "Would you rather save $600 a month in a quieter county, or spend it to live in a "
                     "county with lots of activities to do?",
    ("jobs", "fun"): "Would you rather live in a county with more finance companies, or one with more "
                     "activities to do?",
    ("weather", "fun"): "Would you rather get an extra month of nice weather, or live in a county with "
                        "more activities to do?",
}
# what each answer button says
BUTTONS = {
    "rent": "Cheaper rent",
    "jobs": "More finance firms",
    "weather": "Better weather",
    "family": "Closer to family",
    "teams": "More teams",
    "fun": "More activities",
}
# factor: (icon, name in the Priority Playoffs, what counts as better)
CONTENDERS = {
    "rent": ("💵", "Rent", "Lower rent"),
    "jobs": ("💼", "Job outlook", "More finance firms"),
    "weather": ("☀️", "Comfortable weather", "More comfortable months"),
    "family": ("🏠", "Family distance", "Closer to family"),
    "teams": ("🏟️", "Pro teams nearby", "More pro teams"),
    "fun": ("🎟️", "Things to Do", "More activities"),
}
# factor: (label in Head-to-Head, column holding the raw value, how to write it)
COMPARE = {
    "rent": ("Rent", "rent_2026_09", "${:,.0f} per month"),
    "jobs": ("Job outlook", "finance_est_per_10k", "{:.1f} finance firms per 10k people"),
    "weather": ("Weather", "comfortable_months", "{:.0f} comfortable months of 12"),
    "family": ("Family", "family_miles", "{:,.0f} miles away"),
    "teams": ("Pro teams", "teams_within_100mi", "{:.0f} teams within 100 miles"),
    "fun": ("Things to Do", "things_to_do_per_10k", "{:.1f} arts and recreation businesses per 10k people"),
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
        st.session_state["slide"] = 0


def go_back():
    st.session_state["bracket_step"] -= 1


def start_over():
    st.session_state["bracket_answers"] = {}
    st.session_state["bracket_step"] = 0


def turn_slide(by):
    st.session_state["slide"] += by


table = load()
counties = complete_counties(table)
names = dict(zip(table["GEOID"], table["NAME"] + ", " + table["USPS"]))

st.title("Home Field Advantage")
st.write("Where could you live? Win your Priority Playoffs and see which counties come out on top.")

with st.sidebar:
    st.header("Your details")
    codes = sorted(names, key=names.get)
    family = st.selectbox("County where your family lives (type to search)", codes,
                          format_func=names.get, key="family")
    low, high = st.slider("Comfortable temperature range (°F)", 0, 100, key="temps")
    st.caption("A month counts if its average temperature, day and night together "
               "(1991-2020), is in this range.")
    st.header("View")
    st.toggle("Slideshow view", key="slideshow",
              help="On: results one slide at a time. Off: one long page.")

finished = st.session_state["bracket_step"] == len(MATCHUPS)
slideshow = finished and st.session_state["slideshow"]
step = st.session_state["bracket_step"]
answers = st.session_state["bracket_answers"]


def playoff_controls():
    back, restart, _ = st.columns([1, 1, 4])
    back.button("← Back", on_click=go_back, disabled=step == 0, use_container_width=True)
    restart.button("Start Over", on_click=start_over, disabled=not answers, use_container_width=True)


if not slideshow:
    st.header("Priority Playoffs")
    st.progress(step / len(MATCHUPS),
                text=f"All {len(MATCHUPS)} matchups played" if finished
                else f"Matchup {step + 1} of {len(MATCHUPS)}")

if not finished:
    a, b = MATCHUPS[step]
    st.html(matchup_card(step + 1, CONTENDERS[a], CONTENDERS[b], QUESTIONS[a, b]))
    with st.container(key="picks"):
        for column, answer, side in zip(st.columns(2), [a, b], ["left", "right"]):
            label = BUTTONS[answer]
            chosen = answers.get(step) == answer  # marked when the visitor comes back to a matchup
            column.button(f"✓ {label}" if chosen else label, key=f"pick_{side}", on_click=choose,
                          args=(step, answer), type="primary" if chosen else "secondary",
                          use_container_width=True)

if not slideshow:
    playoff_controls()

if not finished:
    st.caption(f"A win is worth 1 point. The county rankings appear after matchup {len(MATCHUPS)}.")
    st.stop()

records = bracket_records({MATCHUPS[number]: answer for number, answer in answers.items()})
weights = bracket_points(records)  # one point per win
if st.session_state.pop("celebrate", False):
    st.html(confetti())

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


def show_playoff_results():
    """The finished bracket and the weight each factor earned."""
    st.html('<div class="champion">🏆 Playoffs complete!</div>')
    st.subheader("Playoff Standings")
    lines = ["| Factor | W–L | Weight |", "|---|---|---|"]
    for key in sorted(weights, key=weights.get, reverse=True):
        lines.append(f"| {CONTENDERS[key][1]} | {'–'.join(map(str, records[key]))} "
                     f"| {weight_percent(weights[key])} |")
    st.markdown("\n".join(lines))
    st.caption(f"Weight = points ÷ {len(MATCHUPS)}.")


def show_rankings():
    """Podium and the top 25 table."""
    st.header("League Standings")
    st.html(podium([(names[code], fit) for code, fit in zip(top["GEOID"][:3], top["fit_score"][:3])]))

    st.subheader("Top 25 counties")
    number = st.column_config.NumberColumn
    standings = top[["rank", "NAME", "USPS", "fit_score", "rent_2026_09", "finance_est_per_10k",
                     "comfortable_months", "family_miles", "teams_within_100mi", "things_to_do_per_10k"]]
    st.dataframe(
        standings.style.apply(medal_rows, axis=1),
        hide_index=True,
        height=35 * ((10 if slideshow else len(top)) + 1) + 3,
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
            "things_to_do_per_10k": number("Things to do per 10k people", format="%.1f"),
        },
    )

    with st.expander("Factor scores for these counties (0-100, best county = 100)"):
        st.dataframe(
            top[["rank", "NAME", "USPS", "score_rent", "score_jobs", "score_weather",
                 "score_family", "score_teams", "score_fun"]],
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
                "score_fun": number("Things to Do", format="%.0f"),
            },
        )


def show_head_to_head():
    """Two counties side by side on a scoreboard."""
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


def show_report_card():
    """The top 10 counties against all six factors, each box shaded by its 0-100 score."""
    rows = []
    for _, county in top.head(10).iterrows():
        for key, (factor, column, show) in COMPARE.items():
            rows.append({"County": f"{county['rank']}. {names[county['GEOID']]}",
                         "Factor": f"{factor}|{weight_percent(weights[key])} weight",
                         "Score": county[f"score_{key}"], "Value": show.format(county[column])})
    base = alt.Chart(pd.DataFrame(rows)).encode(
        x=alt.X("Factor:N", sort=None, title=None,
                # on a narrow screen the factor names turn upright so that all six still show
                axis=alt.Axis(orient="top", labelExpr="split(datum.label, '|')", labelOverlap=False,
                              labelAngle=alt.expr("width < 500 ? -90 : 0"),
                              labelAlign=alt.expr("width < 500 ? 'left' : 'center'"),
                              labelBaseline=alt.expr("width < 500 ? 'middle' : 'bottom'"),
                              domain=False, ticks=False)),
        y=alt.Y("County:N", sort=None, title=None,
                axis=alt.Axis(labelLimit=240, domain=False, ticks=False)),
        # set here so that hovering the number shows the same details as hovering the box
        tooltip=["County", alt.Tooltip("Value:N", title="Value"), alt.Tooltip("Score:Q", format=".0f")],
    )
    # one gold ramp, dim to bright; the gap between boxes is drawn in the panel color
    boxes = base.mark_rect(stroke=PANEL, strokeWidth=2, cornerRadius=4).encode(
        color=alt.Color("Score:Q", scale=alt.Scale(domain=[0, 25, 50, 75, 100], range=GOLD_RAMP),
                        legend=alt.Legend(title="Score (0-100)", orient="bottom",
                                          gradientLength=alt.expr("min(220, width - 20)"))),
    )
    scores = base.mark_text(fontSize=14, fontWeight="bold").encode(
        text=alt.Text("Score:Q", format=".0f"),
        color=alt.condition(alt.datum.Score >= 50, alt.value(INK), alt.value(WHITE)),
    )
    st.header("Report Card")
    st.altair_chart((boxes + scores).properties(height=400), use_container_width=True)
    st.caption("How each of your top 10 counties scores on every factor: brighter gold is better, and "
               "100 is the best county. A factor with 0% weight did not count toward the ranking. "
               "Hover a box for the real value.")


def show_map():
    """County map shaded by fit score."""
    st.header("Scouting Map")
    shapes, pins = load_map_files()
    st.plotly_chart(county_map(shapes, table, ranked, pins), theme=None,
                    config={"scrollZoom": False, "displaylogo": False})
    st.caption("Darker means a better fit with your current weights. Hover a county for its score and "
               "rank, or a red pin for its teams. Pins sit at the center of the venue's county. Puerto "
               "Rico is outside this map view and has no ranked county. Teams in Canada are not shown.")


def show_sources():
    """How many counties are ranked and where the data comes from."""
    st.caption(f"{len(counties):,} counties are ranked. {len(table) - len(counties):,} of "
               f"{len(table):,} are left out because a value is blank, mostly rent.")
    st.caption("Sources: rent, Zillow Observed Rent Index, September 2026 (Zillow). Finance firms, "
               "Census County Business Patterns 2023, per 2024 residents. Things to Do, arts, "
               "entertainment and recreation businesses from the same Census data. Temperatures, NOAA "
               "nClimDiv 1991-2020. Teams, Wikipedia league pages, US venues only. Distances are "
               "straight lines between county centers. County outlines, Census Bureau 2025.")


if not slideshow:
    # rankings first, then the comparison, then the charts
    show_playoff_results()
    show_rankings()
    show_head_to_head()
    show_report_card()
    show_map()
    show_sources()
else:
    slides = [("Playoff results", show_playoff_results), ("League Standings", show_rankings),
              ("Head-to-Head Matchup", show_head_to_head), ("Report Card", show_report_card),
              ("Scouting Map", show_map)]
    page = st.session_state["slide"]
    previous, counter, following = st.columns([1, 4, 1], vertical_alignment="bottom")
    previous.button("◀ Previous", on_click=turn_slide, args=(-1,), disabled=page == 0,
                    use_container_width=True)
    counter.progress((page + 1) / len(slides),
                     text=f"Slide {page + 1} of {len(slides)}: {slides[page][0]}")
    following.button("Next ▶", on_click=turn_slide, args=(1,), disabled=page == len(slides) - 1,
                     use_container_width=True)
    # a new key for each slide makes it slide in again
    with st.container(key=f"slide_{page}"):
        slides[page][1]()
        if page == 0:
            playoff_controls()
        if page == len(slides) - 1:
            show_sources()
