"""Plotly chart helpers with a consistent, restrained enterprise style."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from config import COLORS, SERIES, VERTICAL_COLORS

FONT = "Inter, Segoe UI, Helvetica, Arial, sans-serif"


def style(fig: go.Figure, title: str, x: str | None = None, y: str | None = None, height: int = 360,
          legend: bool = True) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=COLORS["navy"]), x=0, xanchor="left"),
        font=dict(family=FONT, size=12, color="#334155"), height=height,
        margin=dict(l=10, r=10, t=50, b=10 if not legend else 40), paper_bgcolor="white", plot_bgcolor="white",
        colorway=SERIES, showlegend=legend,
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="left", x=0, title=None, font=dict(size=11)),
        hoverlabel=dict(bgcolor="white", font_size=12),
    )
    fig.update_xaxes(title_text=x, showgrid=False, linecolor=COLORS["grid"], ticks="outside", tickcolor=COLORS["grid"])
    fig.update_yaxes(title_text=y, gridcolor=COLORS["grid"], zerolinecolor=COLORS["grid"])
    return fig


def bar(df, x, y, title, xlab=None, ylab=None, color=None, horizontal=False, height=360, text_fmt=None, barmode="relative",
        color_map=None):
    if horizontal:
        fig = px.bar(df, x=y, y=x, color=color, orientation="h", color_discrete_map=color_map or VERTICAL_COLORS,
                     color_discrete_sequence=SERIES, barmode=barmode)
        fig.update_yaxes(categoryorder="total ascending")
        style(fig, title, ylab, xlab, height, legend=color is not None)
    else:
        fig = px.bar(df, x=x, y=y, color=color, color_discrete_map=color_map or VERTICAL_COLORS, color_discrete_sequence=SERIES,
                     barmode=barmode)
        style(fig, title, xlab, ylab, height, legend=color is not None)
    if text_fmt:
        fig.update_traces(texttemplate=text_fmt, textposition="outside", cliponaxis=False)
    return fig


def line(df, x, y, title, xlab=None, ylab=None, color=None, height=360, markers=True):
    fig = px.line(df, x=x, y=y, color=color, markers=markers, color_discrete_sequence=SERIES,
                  color_discrete_map=VERTICAL_COLORS)
    return style(fig, title, xlab, ylab, height, legend=color is not None or isinstance(y, list))


def donut(labels, values, title, height=330):
    fig = go.Figure(go.Pie(labels=labels, values=values, hole=0.6, marker=dict(colors=SERIES),
                           textinfo="percent", hovertemplate="%{label}: %{value:,.0f} (%{percent})<extra></extra>"))
    return style(fig, title, height=height)


def funnel(stages, values, title, height=360, texts=None):
    fig = go.Figure(go.Funnel(y=stages, x=values, textinfo="value+percent initial", marker=dict(color=COLORS["teal"]),
                              connector=dict(line=dict(color=COLORS["grid"]))))
    return style(fig, title, height=height, legend=False)


def heatmap(m: pd.DataFrame, title, zlab, height=520, fmt=".0f"):
    fig = go.Figure(go.Heatmap(z=m.values, x=list(m.columns), y=list(m.index), colorscale=[[0, "#F1F7F6"], [1, COLORS["teal"]]],
                               colorbar=dict(title=zlab), hovertemplate="%{y} × %{x}<br>" + zlab + ": %{z:" + fmt + "}<extra></extra>",
                               texttemplate="%{z:" + fmt + "}", textfont=dict(size=10)))
    fig.update_xaxes(tickangle=-35)
    return style(fig, title, height=height, legend=False)


def pareto(df, cat, val, title, height=380):
    d = df.sort_values(val, ascending=False).copy()
    d["cum_pct"] = d[val].cumsum() / d[val].sum() * 100
    fig = go.Figure()
    fig.add_bar(x=d[cat], y=d[val], name=val.replace("_", " ").title(), marker_color=COLORS["teal"])
    fig.add_scatter(x=d[cat], y=d.cum_pct, name="Cumulative %", yaxis="y2", mode="lines+markers", line=dict(color=COLORS["amber"]))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 105], title="Cumulative %", showgrid=False))
    fig.add_hline(y=80, line_dash="dot", line_color=COLORS["slate"], yref="y2")
    return style(fig, title, None, val.replace("_", " ").title(), height)


def waterfall(labels, values, title, ylab="₹", height=380):
    fig = go.Figure(go.Waterfall(x=labels, y=values, measure=["absolute"] + ["relative"] * (len(values) - 2) + ["total"],
                                 increasing=dict(marker_color=COLORS["teal"]), decreasing=dict(marker_color=COLORS["red"]),
                                 totals=dict(marker_color=COLORS["navy"]), connector=dict(line=dict(color=COLORS["grid"]))))
    return style(fig, title, None, ylab, height, legend=False)


def actual_vs_forecast(actual: pd.Series, fc: pd.DataFrame, title, backtest: pd.DataFrame | None = None, height=400):
    fig = go.Figure()
    fig.add_scatter(x=actual.index, y=actual.values, name="Actual (simulated)", mode="lines+markers", line=dict(color=COLORS["navy"]))
    if backtest is not None:
        fig.add_scatter(x=backtest.index, y=backtest.forecast, name="Hold-out prediction", mode="lines+markers",
                        line=dict(color=COLORS["amber"], dash="dot"))
    fig.add_scatter(x=list(fc.index) + list(fc.index[::-1]), y=list(fc.hi) + list(fc.lo[::-1]), fill="toself",
                    fillcolor="rgba(15,118,110,0.12)", line=dict(width=0), name="95% interval", hoverinfo="skip")
    fig.add_scatter(x=fc.index, y=fc.forecast, name="Forecast", mode="lines+markers", line=dict(color=COLORS["teal"]))
    return style(fig, title, "Month", "Revenue (₹)", height)


def tornado(df, title, height=380):
    fig = go.Figure()
    fig.add_bar(y=df.lever, x=df.low, orientation="h", name="Low case", marker_color=COLORS["red"])
    fig.add_bar(y=df.lever, x=df.high, orientation="h", name="High case", marker_color=COLORS["teal"])
    fig.update_layout(barmode="overlay")
    return style(fig, title, "Change vs current scenario (₹)", None, height)


def grouped_bar(df, x, ys: list, title, xlab=None, ylab=None, height=360, names=None):
    fig = go.Figure()
    for i, y in enumerate(ys):
        fig.add_bar(x=df[x], y=df[y], name=(names[i] if names else y), marker_color=SERIES[i % len(SERIES)])
    fig.update_layout(barmode="group")
    return style(fig, title, xlab, ylab, height)
