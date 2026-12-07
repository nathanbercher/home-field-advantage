"""Show the first 20 rows of the county table. Run with: streamlit run app.py"""
from pathlib import Path

import pandas as pd
import streamlit as st

TABLE = Path(__file__).parent / "data_clean" / "county_table.csv"

# GEOID is the 5-digit county code: read it as text so the leading zeros stay
table = pd.read_csv(TABLE, dtype={"GEOID": str})

st.title("County table")
st.dataframe(table.head(20), hide_index=True)
