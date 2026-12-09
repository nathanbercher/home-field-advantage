"""The app, one screen at a time: playoffs, rankings, comparison, chart, map and how it works."""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from scoring import (MATCHUPS, bracket_points, bracket_records, complete_counties, rank_counties,
                     weight_percent)
from scouting_map import county_map
from theme import GOLD, INK, MEDALS, TURF, WHITE, confetti, matchup_card, podium, scoreboard
from views.how_it_works import show_how_it_works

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
        st.session_state["screen"] = 1  # the playoffs screen shows the results


def go_back():
    st.session_state["bracket_step"] -= 1


def start_over():
    """Back to the first step with no answers. The details a visitor picked stay."""
    st.session_state["bracket_answers"] = {}
    st.session_state["bracket_step"] = 0
    st.session_state["screen"] = 0
    st.session_state["reading"] = False


def open_reading():
    st.session_state["reading"] = True


def close_reading():
    st.session_state["reading"] = False


def turn_page(by):
    st.session_state["screen"] += by


table = load()
counties = complete_counties(table)
names = dict(zip(table["GEOID"], table["NAME"] + ", " + table["USPS"]))

st.title("Home Field Advantage")
st.write("Where could you live? Win your Priority Playoffs and see which counties come out on top.")

finished = st.session_state["bracket_step"] == len(MATCHUPS)
step = st.session_state["bracket_step"]
answers = st.session_state["bracket_answers"]

# the details are picked on the first screen and kept while other screens show
family = st.session_state["family"]
low, high = st.session_state["temps"]

with st.sidebar:
    st.header("Restart")
    st.button("Start Over", key="start_over_side", on_click=start_over,
              disabled=not answers and st.session_state["screen"] == 0, use_container_width=True,
              help="Clear your answers and go back to the first step.")
    st.header("Help")
    st.button("How this works", key="open_reading_side", on_click=open_reading,
              disabled=st.session_state["reading"], use_container_width=True,
              help="The data, the sources, how your answers become weights and the fit score.")


def show_details():
    """First step: the two things that are about the visitor and not about a trade-off."""
    st.header("Your Details")
    st.write("Two quick details before the playoffs. They decide how far each county is from your family "
             "and how many of its months feel comfortable to you.")
    codes = sorted(names, key=names.get)
    st.selectbox("County where your family lives (type to search)", codes,
                 format_func=names.get, key="family")
    st.slider("Comfortable temperature range (°F)", 0, 100, key="temps")
    st.caption("A month counts if its average temperature, day and night together "
               "(1991-2020), is in this range.")
    st.caption("When you are ready, press Next to start the Priority Playoffs.")
    st.button("How this works", key="open_reading_main", on_click=open_reading,
              help="Read about the data, the sources and the fit score before you start.")


def playoff_controls():
    back, _ = st.columns([1, 5])
    back.button("← Back", on_click=go_back, disabled=step == 0, use_container_width=True)


if finished:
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


def show_playoffs():
    """The matchup on screen, or the finished bracket once all are answered."""
    if finished:
        show_playoff_results()
    else:
        st.header("Priority Playoffs")
        a, b = MATCHUPS[step]
        st.html(matchup_card(step + 1, CONTENDERS[a], CONTENDERS[b], QUESTIONS[a, b]))
        with st.container(key="picks"):
            for column, answer, side in zip(st.columns(2), [a, b], ["left", "right"]):
                label = BUTTONS[answer]
                chosen = answers.get(step) == answer  # marked when the visitor comes back to a matchup
                column.button(f"✓ {label}" if chosen else label, key=f"pick_{side}", on_click=choose,
                              args=(step, answer), type="primary" if chosen else "secondary",
                              use_container_width=True)
    playoff_controls()
    if not finished:
        st.caption(f"A win is worth 1 point. The county rankings appear after matchup {len(MATCHUPS)}.")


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
        height=35 * 11 + 3,  # ten rows; the rest scroll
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


def show_top_ten():
    """Bar chart of the ten best fit scores."""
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


screens = [("Your details", show_details),
           ("Playoff results" if finished else f"Priority Playoffs, matchup {step + 1} of {len(MATCHUPS)}",
            show_playoffs),
          ("League Standings", show_rankings), ("Head-to-Head Matchup", show_head_to_head),
          ("Top 10 chart", show_top_ten), ("Scouting Map", show_map), ("How this works", show_how_it_works)]
if st.session_state["reading"]:
    # a shortcut to the explanation from any step; Back returns to the step the visitor left
    st.button("◀ Back", key="close_reading", on_click=close_reading)
    with st.container(key="screen_help"):
        show_how_it_works()
    st.stop()

page = st.session_state["screen"]
if not finished:
    page = min(page, 1)  # the screens after the playoffs need all the answers
previous, counter, following = st.columns([1, 4, 1], vertical_alignment="bottom")
previous.button("◀ Previous", on_click=turn_page, args=(-1,), disabled=page == 0,
                use_container_width=True)
counter.progress((page + 1) / len(screens),
                 text=f"Step {page + 1} of {len(screens)}: {screens[page][0]}")
following.button("Next ▶", on_click=turn_page, args=(1,), disabled=(page == 1 and not finished) or page == len(screens) - 1,
                 use_container_width=True)
# a new key for each screen makes it glide in again
with st.container(key=f"screen_{page}"):
    screens[page][1]()
    if screens[page][1] is show_map:
        show_sources()
