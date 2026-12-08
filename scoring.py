"""Factor values, 0-100 factor scores and the fit score used by app.py."""
import numpy as np
import pandas as pd

MONTHS = [f"temp_f_{m:02d}" for m in range(1, 13)]
NEEDED = ["rent_2026_09", "finance_est_per_10k", "teams_within_100mi", "center_lat", "center_lon"] + MONTHS
# factor: (column holding the value, True if a higher value is better)
FACTORS = {
    "rent": ("rent_2026_09", False),
    "jobs": ("finance_est_per_10k", True),
    "weather": ("comfortable_months", True),
    "family": ("family_miles", False),
    "teams": ("teams_within_100mi", True),
}
# Draft Day: points for the 1st to 5th pick; an undrafted factor gets 0
PICK_POINTS = [5, 4, 3, 2, 1]
NO_PICK = "none"


def draft_points(picks):
    """picks: the factor taken with the 1st to 5th pick, or NO_PICK. Returns points per factor."""
    points = dict.fromkeys(FACTORS, 0)
    for factor, value in zip(picks, PICK_POINTS):
        if factor != NO_PICK:
            points[factor] = value
    return points


def whole_percents(weights):
    """Each weight as a whole percent of the total, rounded so that they add to exactly 100."""
    total = sum(weights.values())
    if not total:
        return dict.fromkeys(weights, 0)
    shares = {k: w * 100 // total for k, w in weights.items()}
    # the percents lost to rounding down go to the largest remainders
    by_remainder = sorted(weights, key=lambda k: weights[k] * 100 % total, reverse=True)
    for k in by_remainder[:100 - sum(shares.values())]:
        shares[k] += 1
    return shares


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
