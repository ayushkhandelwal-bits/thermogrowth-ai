"""4 · Customers & MRO – which existing customers will reorder, lapse or buy more?"""
import streamlit as st

from components import state, ui
from views import customer_intelligence, mro_intelligence

ui.page(4, "Customers & MRO", "Repeat-purchase prediction, retention, cross-sell and customer segments", state.filters().describe())
t = st.tabs(["Reorder predictions", "Repeat demand & retention", "Cross-sell", "Customer segments", "Industries"])
with t[0]:
    mro_intelligence.render({"Repeat purchase prediction": t[0], "Repeat demand analytics": t[1], "Retention & inactivity": t[1]})
with t[2]:
    customer_intelligence.render({"Cross-selling intelligence": t[2], "Customer segmentation": t[3], "Industry intelligence": t[4]})
