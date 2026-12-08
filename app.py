"""Home Field Advantage, a county fit score app. Run with: streamlit run app.py"""
import streamlit as st

from theme import CSS

# starting value of everything a visitor can change on the main page
DEFAULTS = {
    "bracket_step": 0,  # the matchup on screen, counted from 0; 10 means the playoffs are finished
    "bracket_answers": {},  # matchup number: the factor chosen
    "slideshow": True,  # results one slide at a time; off shows one long page
    "slide": 0,
    "family": "05007",  # Benton County, AR
    "temps": (55, 75),
    "h2h_first": "05007",
    "h2h_second": "48113",  # Dallas County, TX
}

st.set_page_config(page_title="Home Field Advantage", page_icon="🏟️", layout="wide")
st.html(CSS)

# assigning each value again keeps a visitor's choices when they change pages
for key, value in DEFAULTS.items():
    st.session_state[key] = st.session_state.get(key, value)

page = st.navigation([
    st.Page("views/finder.py", title="Find counties", default=True),
    st.Page("views/how_it_works.py", title="How this works", url_path="how-this-works"),
])
page.run()
