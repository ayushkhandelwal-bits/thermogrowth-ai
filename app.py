"""ThermoGrowth AI – Streamlit entry point.

Run:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

import config

st.set_page_config(page_title=f"{config.APP_NAME}", page_icon="🌡️", layout="wide", initial_sidebar_state="expanded")

from components import filters, state  # noqa: E402

PAGES = {
    "Overview": [
        st.Page("pages/executive_dashboard.py", title="Executive Command Centre", icon=":material/space_dashboard:", default=True),
        st.Page("pages/problem_solution.py", title="Problem & Solution Framework", icon=":material/lightbulb:"),
        st.Page("pages/product_intelligence.py", title="Business Context & Products", icon=":material/precision_manufacturing:"),
    ],
    "Demand": [
        st.Page("pages/marketing_analytics.py", title="Marketing Channel Intelligence", icon=":material/campaign:"),
        st.Page("pages/customer_intelligence.py", title="Customer & Industry Intelligence", icon=":material/factory:"),
        st.Page("pages/lead_scoring.py", title="Lead Management & AI Scoring", icon=":material/person_search:"),
    ],
    "Revenue engines": [
        st.Page("pages/sales_funnel.py", title="Sales Funnel & Quotations", icon=":material/filter_alt:"),
        st.Page("pages/project_oem.py", title="Project / OEM Intelligence", icon=":material/engineering:"),
        st.Page("pages/mro_intelligence.py", title="MRO & Repeat Purchase", icon=":material/autorenew:"),
        st.Page("pages/revenue_forecasting.py", title="Forecasting & Financials", icon=":material/query_stats:"),
    ],
    "RevOps execution": [
        st.Page("pages/revops_governance.py", title="Funnel Governance & SLAs", icon=":material/rule:"),
        st.Page("pages/revops_cadence.py", title="Operating Cadence", icon=":material/event_repeat:"),
        st.Page("pages/action_centre.py", title="Action Centre", icon=":material/task_alt:"),
        st.Page("pages/pipeline_planning.py", title="Pipeline Planning & Deal Risk", icon=":material/target:"),
        st.Page("pages/feedback_loop.py", title="Marketing ↔ Sales Feedback", icon=":material/sync_alt:"),
        st.Page("pages/revops_program.py", title="90-Day Roadmap & AI Governance", icon=":material/verified_user:"),
    ],
    "Decide": [
        st.Page("pages/strategy_simulator.py", title="Strategy Simulator", icon=":material/tune:"),
        st.Page("pages/ai_copilot.py", title="AI Revenue Copilot", icon=":material/smart_toy:"),
    ],
    "Admin": [
        st.Page("pages/data_management.py", title="Data Management & Architecture", icon=":material/database:"),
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
