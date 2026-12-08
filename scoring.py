"""Factor values, 0-100 factor scores and the fit score used by app.py."""
import numpy as np
import pandas as pd

MONTHS = [f"temp_f_{m:02d}" for m in range(1, 13)]
NEEDED = ["rent_2026_09", "finance_est_per_10k", "teams_within_100mi", "center_lat", "center_lon",
          "things_to_do_per_10k"] + MONTHS
# factor: (column holding the value, True if a higher value is better)
FACTORS = {
    "rent": ("rent_2026_09", False),
    "jobs": ("finance_est_per_10k", True),
    "weather": ("comfortable_months", True),
    "family": ("family_miles", False),
    "teams": ("teams_within_100mi", True),
    "fun": ("things_to_do_per_10k", True),  # shown as "Things to Do"
}
# Priority Playoffs: 10 of the 15 possible pairs, asked in this order. Rent and job outlook play
# 4 matchups each (they matter most to the project's question); the other four factors play 3.
MATCHUPS = [
    ("rent", "jobs"), ("rent", "family"), ("rent", "teams"), ("jobs", "weather"), ("jobs", "teams"),
    ("weather", "family"), ("family", "teams"), ("rent", "fun"), ("jobs", "fun"), ("weather", "fun"),
]


def bracket_records(answers):
    """answers: {(a, b): the factor chosen, or None if unanswered}. Returns [wins, losses] per factor."""
    records = {factor: [0, 0] for factor in FACTORS}
    for (a, b), answer in answers.items():
        if answer is not None:
            records[answer][0] += 1
            records[b if answer == a else a][1] += 1
    return records


def bracket_points(records):
    """A win is 1 point. A factor's weight is its points out of all the matchups."""
    return {factor: wins for factor, (wins, losses) in records.items()}


def weight_percent(points):
    """Points out of all the matchups as a percent, such as 40% or 0%."""
    return f"{points / len(MATCHUPS) * 100:.1f}".removesuffix(".0") + "%"


def complete_counties(table):
    """Leave out every county with a blank factor value."""
    return table.dropna(subset=NEEDED).reset_index(drop=True)


def miles_from(table, lat, lon):
    """Straight-line (great-circle) miles from one point to each county center."""
    a1, o1 = np.radians(lat), np.radians(lon)
    a2, o2 = np.radians(table["center_lat"]), np.radians(table["center_lon"])
    h = np.sin((a2 - a1) / 2) ** 2 + np.cos(a1) * np.cos(a2) * np.sin((o2 - o1) / 2) ** 2
    return 2 * 3958.7613 * np.arcsin(np.sqrt(h))


def comfortable_months(table, low, high):
    """Months whose average temperature is between low and high, ends included."""
    return ((table[MONTHS] >= low) & (table[MONTHS] <= high)).sum(axis=1)


def percentile_score(values, higher_is_better):
    """Share of counties a county beats, scaled so the best is 100 and the worst 0.

    Equal values get equal scores. If every county is equal, all of them are best.
    """
    v = values if higher_is_better else -values
    beaten = v.rank(method="min") - 1
    most = beaten.max()
    if most == 0:
        return pd.Series(100.0, index=values.index)
    return beaten / most * 100


def rank_counties(counties, weights, family_lat, family_lon, low, high):
    """Add factor values, factor scores and fit score; best fit first."""
    out = counties.copy()
    out["family_miles"] = miles_from(out, family_lat, family_lon)
    out["comfortable_months"] = comfortable_months(out, low, high)
    for name, (column, higher) in FACTORS.items():
        out[f"score_{name}"] = percentile_score(out[column], higher)
    total = sum(weights.values())
    out["fit_score"] = sum(out[f"score_{n}"] * weights[n] for n in FACTORS) / total
    return out.sort_values(["fit_score", "GEOID"], ascending=[False, True]).reset_index(drop=True)
