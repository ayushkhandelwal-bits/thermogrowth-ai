"""5 · Plan – can we hit the target, and which levers move it most?"""
import streamlit as st

from components import state, ui
from views import pipeline_planning, revenue_forecasting, strategy_simulator

ui.page(5, "Plan", "Work back from the target, forecast honestly, and test strategies before committing budget", state.filters().describe())
t = st.tabs(["Revenue target planner", "Forecast", "Pipeline & MRO forecasts", "Financials & unit economics", "Strategy simulator"])
with t[0]:
    pipeline_planning.render({"Revenue target planner": t[0]})
with t[1]:
    revenue_forecasting.render({"Revenue forecast": t[1], "Pipeline & MRO forecasts": t[2], "Financial analytics": t[3]})
with t[4]:
    top = st.container()
    inner = st.tabs(strategy_simulator.SECTIONS)
    with top:
        strategy_simulator.render(dict(zip(strategy_simulator.SECTIONS, inner)))
