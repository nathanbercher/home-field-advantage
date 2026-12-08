"""The Scouting Map: counties shaded by fit score, with a pin on each pro team's venue county."""
import plotly.graph_objects as go

from theme import INK

# darker means a better fit; the steps sit closer together where most scores fall
SHADES = [[0.0, "#FFF7D6"], [0.2, "#F2E394"], [0.35, "#BDD66F"], [0.46, "#7ABD68"],
          [0.57, "#3C9858"], [0.7, "#136F40"], [0.8, "#08502D"], [1.0, "#021F10"]]
NOT_RANKED = "#C9C9C9"
PIN = "#D7263D"


def county_map(shapes, table, ranked, pins):
    """shapes: GeoJSON keyed by GEOID; ranked: best fit first; pins: one row per team."""
    outline = dict(marker_line_color="white", marker_line_width=0.3, geojson=shapes,
                   featureidkey="properties.GEOID")  # both sides are 5-digit text codes
    out = table[~table["GEOID"].isin(ranked["GEOID"])]
    figure = go.Figure()
    figure.add_choropleth(
        locations=out["GEOID"], z=[0] * len(out), customdata=out[["NAME", "USPS"]],
        colorscale=[[0, NOT_RANKED], [1, NOT_RANKED]], showscale=False,
        name="Not ranked (a value is blank)", showlegend=True,
        hovertemplate="<b>%{customdata[0]}, %{customdata[1]}</b><br>Fit score: none"
                      "<br>Rank: not ranked<extra></extra>", **outline)
    data = ranked[["NAME", "USPS"]].copy()
    data["rank"] = range(1, len(ranked) + 1)
    data["fun"] = ranked["things_to_do_per_10k"]
    figure.add_choropleth(
        locations=ranked["GEOID"], z=ranked["fit_score"], zmin=0, zmax=100, customdata=data,
        colorscale=SHADES, showlegend=False,
        colorbar=dict(title=dict(text="Fit score (0–100)", side="top"), orientation="h",
                      x=0.5, y=0, yanchor="top", len=0.7, thickness=14),
        hovertemplate="<b>%{customdata[0]}, %{customdata[1]}</b><br>Fit score: %{z:.1f}"
                      f"<br>Rank: %{{customdata[2]:,}} of {len(ranked):,}"
                      "<br>Things to Do: %{customdata[3]:.1f} per 10k people<extra></extra>", **outline)

    # teams that share a venue county share one pin, and its hover box lists them all
    spots = pins.assign(label=pins["team"] + " (" + pins["league"] + ")").groupby(
        ["county_fips", "county_name", "center_lat", "center_lon"], as_index=False)["label"].agg("<br>".join)
    figure.add_scattergeo(
        lat=spots["center_lat"], lon=spots["center_lon"], text=spots["label"], mode="markers",
        marker=dict(size=9, color=PIN, line=dict(color="white", width=1.5)),
        name="Pro team venue county", hovertemplate="%{text}<extra></extra>")

    figure.update_geos(scope="usa", visible=False, bgcolor="white")
    figure.update_layout(
        title=dict(text="Fit score by county", x=0.02, y=0.97),
        height=600, margin=dict(l=0, r=0, t=80, b=80), paper_bgcolor="white",
        font=dict(color=INK), hoverlabel=dict(bgcolor="white", font_color=INK),
        legend=dict(orientation="h", x=0, y=1.0, yanchor="bottom"))
    return figure
