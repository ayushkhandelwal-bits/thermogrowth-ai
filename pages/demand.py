"""1 · Demand – which channels bring enquiries that actually turn into orders?"""
import streamlit as st

from components import state, ui
from views import feedback_loop, marketing_analytics, product_intelligence

ui.page(1, "Demand", "Channels, campaigns and product-industry targeting – judged on orders and profit, not clicks", state.filters().describe())
t = st.tabs(["Channel performance", "Campaigns", "Attribution & incrementality", "Exhibitions", "Product × industry targeting",
             "Sales feedback to Marketing"])
with t[0]:
    marketing_analytics.render({"Channel performance": t[0], "Campaigns": t[1], "Attribution": t[2], "Incrementality test": t[2],
                                "Exhibition ROI": t[3]})
with t[4]:
    product_intelligence.render({"Opportunity matrix & finder": t[4], "Product performance": t[4]})
with t[5]:
    feedback_loop.render({"Sales → Marketing": t[5]})
