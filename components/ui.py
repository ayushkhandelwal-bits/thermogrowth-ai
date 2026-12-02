"""Shared UI primitives: page header, demo banner, KPI cards, insight panels, chart/data blocks."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

import config


def inr(x, digits: int = 2) -> str:
    if x is None or (isinstance(x, (float, np.floating)) and np.isnan(x)):
        return "—"
    x = float(x)
    sign = "−" if x < 0 else ""
    x = abs(x)
    if x >= 1e7:
        return f"{sign}₹{x / 1e7:,.{digits}f} Cr"
    if x >= 1e5:
        return f"{sign}₹{x / 1e5:,.1f} L"
    return f"{sign}₹{x:,.0f}"


def num(x, d=0) -> str:
    if x is None or (isinstance(x, (float, np.floating)) and np.isnan(x)):
        return "—"
    return f"{x:,.{d}f}"


def pct(x, d=1) -> str:
    if x is None or (isinstance(x, (float, np.floating)) and np.isnan(x)):
        return "—"
    return f"{x:.{d}f}%"


import inspect as _inspect
import re as _re

_ARROW = {"delta_arrow": "off"} if "delta_arrow" in _inspect.signature(st.metric).parameters else {}


def _md_bold(text: str) -> str:
    return _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def inject_css():
    css_path = config.ASSETS_DIR / "styles.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)


def demo_banner():
    st.markdown(f"<div class='tg-banner'>⚠ {config.DEMO_LABEL}</div>", unsafe_allow_html=True)


def header(title: str, subtitle: str = "", filters_text: str | None = None):
    inject_css()
    demo_banner()
    st.markdown(f"<div class='tg-title'>{title}</div>", unsafe_allow_html=True)
    if subtitle:
        st.markdown(f"<div class='tg-sub'>{subtitle}</div>", unsafe_allow_html=True)
    if filters_text:
        st.caption(f"Filters: {filters_text}")


def kpi_row(items: list[tuple], cols: int = 5):
    """items: (label, value_str, help_text, delta_str|None)"""
    for i in range(0, len(items), cols):
        cs = st.columns(cols)
        for c, it in zip(cs, items[i:i + cols]):
            label, val = it[0], it[1]
            help_ = it[2] if len(it) > 2 else None
            delta = it[3] if len(it) > 3 else None
            with c:
                st.metric(label, val, delta=delta, help=help_, border=True, delta_color="off", **_ARROW)


def three_questions(what: str, why: str, next_: str):
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(f"<div class='tg-q'><div class='tg-q-h'>What is happening?</div>{what}</div>", unsafe_allow_html=True)
    with c2:
        st.markdown(f"<div class='tg-q'><div class='tg-q-h'>Why might it be happening?</div>{why}</div>", unsafe_allow_html=True)
    with c3:
        st.markdown(f"<div class='tg-q'><div class='tg-q-h'>What should we consider next?</div>{next_}</div>", unsafe_allow_html=True)


def insight(text: str, kind: str = "info"):
    st.markdown(f"<div class='tg-insight tg-{kind}'>{_md_bold(text)}</div>", unsafe_allow_html=True)


def chart(fig, data: pd.DataFrame | None = None, key: str | None = None, caption: str | None = None):
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False})
    if caption:
        st.caption(caption)
    if data is not None:
        with st.expander("View underlying data"):
            st.dataframe(data, width="stretch", hide_index=True)
            st.download_button("Download CSV", data.to_csv(index=False).encode(), file_name=f"{key or 'data'}.csv",
                               mime="text/csv", key=f"dl_{key}")


def label(kind: str) -> str:
    colors = {"Historical actuals": "#1E3A5F", "Synthetic baseline": "#64748B", "Scenario assumptions": "#B7791F",
              "Model predictions": "#0F766E", "Scenario outputs": "#0F766E", "Public data": "#1E3A5F", "Simulated": "#B7791F"}
    return f"<span class='tg-tag' style='background:{colors.get(kind, '#64748B')}'>{kind}</span>"


def tags(*kinds):
    st.markdown(" ".join(label(k) for k in kinds), unsafe_allow_html=True)


def empty_state(msg="No records match the current filters. Widen the date range or clear filters in the sidebar."):
    st.info(msg)


# ------------------------------------------------------------------ agenda / golden thread
AGENDA = [
    ("Cockpit", "pages/overview.py", "Where is revenue leaking, why, who owns the fix – and did it work?"),
    ("1 · Demand", "pages/demand.py", "Which channels bring enquiries that actually turn into orders?"),
    ("2 · Leads & handoff", "pages/leads.py", "Do good leads reach Sales fast – and does Sales accept them?"),
    ("3 · Pipeline", "pages/pipeline.py", "Where do opportunities stall or get lost – and which deals are at risk?"),
    ("4 · Customers & MRO", "pages/customers.py", "Which existing customers will reorder, lapse or buy more?"),
    ("5 · Plan", "pages/plan.py", "Can we hit the target – and which levers move it most?"),
    ("6 · Act", "pages/actions.py", "Who is fixing what, by when – and did it work?"),
]


def agenda(step: int):
    """Funnel stepper shown on every page so the user always sees where the page sits in the agenda."""
    chips = []
    for i, (lab, _, _) in enumerate(AGENDA):
        on = i == step
        chips.append(f"<span class='tg-step{' tg-step-on' if on else ''}'>{lab}</span>")
    st.markdown("<div class='tg-agenda'>" + "<span class='tg-arrow'>→</span>".join(chips) + "</div>"
                f"<div class='tg-question'>❓ {AGENDA[step][2]}</div>", unsafe_allow_html=True)


def page(step: int, title: str, subtitle: str, filters_text: str | None = None):
    header(title, subtitle, filters_text)
    agenda(step)
