"""3 · Pipeline – where do opportunities stall or get lost, and which deals are at risk?"""
import streamlit as st

from components import state, ui
from views import pipeline_planning, project_oem, sales_funnel

ui.page(3, "Pipeline", "Stage conversion, quotations, lost deals, deal risk and velocity – for Project/OEM and MRO", state.filters().describe())
t = st.tabs(["Stage funnel", "Quotations", "Lost deals", "Deals at risk", "Project / OEM pipeline", "Velocity", "Rep performance"])
with t[0]:
    sales_funnel.render({"Stage funnel": t[0], "Quotation analysis": t[1], "Lost opportunity analysis": t[2], "Sales performance": t[6]})
with t[3]:
    pipeline_planning.render({"Deal risk": t[3], "Pipeline velocity": t[5]})
with t[3]:
    alerts = st.expander("Project/OEM alerts – stuck evaluation, delayed quotation, low engagement, approaching close, missing information",
                         expanded=False)
with t[4]:
    project_oem.render({"Project pipeline": t[4], "Forecast scenarios": t[4], "Project intelligence alerts": alerts})
