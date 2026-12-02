"""ThermoGrowth AI – Streamlit entry point.

Run:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

import config

st.set_page_config(page_title=f"{config.APP_NAME}", page_icon="🌡️", layout="wide", initial_sidebar_state="expanded")

from components import filters, state  # noqa: E402

PAGES = {
    "Revenue cockpit": [
        st.Page("pages/overview.py", title="Revenue Cockpit", icon=":material/space_dashboard:", default=True),
    ],
    "Follow the funnel": [
        st.Page("pages/demand.py", title="1 · Demand", icon=":material/campaign:"),
        st.Page("pages/leads.py", title="2 · Leads & handoff", icon=":material/rule:"),
        st.Page("pages/pipeline.py", title="3 · Pipeline", icon=":material/filter_alt:"),
        st.Page("pages/customers.py", title="4 · Customers & MRO", icon=":material/autorenew:"),
    ],
    "Decide & act": [
        st.Page("pages/plan.py", title="5 · Plan", icon=":material/target:"),
        st.Page("pages/actions.py", title="6 · Act", icon=":material/task_alt:"),
    ],
    "About": [
        st.Page("pages/admin.py", title="About, data & governance", icon=":material/database:"),
    ],
}

pg = st.navigation(PAGES)

with st.sidebar:
    st.markdown(f"<div class='tg-brand'>🌡️ {config.APP_NAME}</div><div class='tg-brand-sub'>{config.APP_TAGLINE}</div>",
                unsafe_allow_html=True)

model = state.model()
filters.render(model)
with st.sidebar:
    st.caption("Independent prototype · public product info + simulated commercial data · not an official Tempsens application.")

pg.run()
