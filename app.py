"""Home Field Advantage, a county fit score app. Run with: streamlit run app.py"""
import streamlit as st

from theme import CSS

# starting value of everything a visitor can change
DEFAULTS = {
    "bracket_step": 0,  # the matchup on screen, counted from 0; 10 means the playoffs are finished
    "bracket_answers": {},  # matchup number: the factor chosen
    "reading": False,  # True while How this works is open from a shortcut
    "screen": 0,  # which of the six screens is showing, counted from 0
    "family": "05007",  # Benton County, AR
    "temps": (55, 75),
    "h2h_first": "05007",
    "h2h_second": "48113",  # Dallas County, TX
}

st.set_page_config(page_title="Home Field Advantage", page_icon="🏟️", layout="wide")
st.html(CSS)

# assigning each value again keeps a visitor's choices while their screen is off
for key, value in DEFAULTS.items():
    st.session_state[key] = st.session_state.get(key, value)

st.navigation([st.Page("views/finder.py")], position="hidden").run()
