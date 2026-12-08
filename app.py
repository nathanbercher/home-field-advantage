"""Home Field Advantage, a county fit score app. Run with: streamlit run app.py"""
import streamlit as st

from theme import CSS

# starting value of every control on the main page
DEFAULTS = {
    "pick_1": "rent", "pick_2": "jobs", "pick_3": "weather", "pick_4": "family", "pick_5": "teams",
    "fine_tune": False,
    # sliders start at twice the draft points, which gives the same weights
    "weight_rent": 10, "weight_jobs": 8, "weight_weather": 6, "weight_family": 4, "weight_teams": 2,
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
