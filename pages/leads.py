"""2 · Leads & handoff – do good leads reach Sales fast, and does Sales accept them?"""
import streamlit as st

from components import state, ui
from views import feedback_loop, lead_scoring, revops_governance

ui.page(2, "Leads & handoff", "Shared definitions, routing, Sales acceptance, SLAs and lead prioritisation", state.filters().describe())
t = st.tabs(["Funnel definitions", "Routing rules", "Sales acceptance", "SLAs & escalations", "Prioritised leads", "Scoring model & assignment"])
with t[0]:
    revops_governance.render({"Funnel definitions & MQL criteria": t[0], "Handoff rules": t[1], "Sales acceptance": t[2],
                              "SLA management": t[3], "Escalations & overdue": t[3]})
with t[4]:
    lead_scoring.render({"Lead workbench": t[4], "Model performance & explainability": t[5], "Assignment": t[5]})
    st.divider()
    st.markdown("#### Engagement signals for prioritisation (Marketing → Sales)")
    feedback_loop.render({"Marketing → Sales": t[4]})
