"""6 · Act – who is fixing what, by when, and did it work?"""
import streamlit as st

from components import ui
from views import action_centre, revops_cadence

ui.page(6, "Act", "Owned actions with deadlines, approvals and before/after measurement – run through a daily-to-quarterly cadence")
t = st.tabs(["Action register", "Update & measure", "New action", "Daily review", "Weekly review", "Monthly review", "Quarterly review"])
with t[0]:
    action_centre.render({"Action register": t[0], "Update & measure": t[1], "Create action": t[2]})
with t[3]:
    revops_cadence.render({"Daily": t[3], "Weekly": t[4], "Monthly": t[5], "Quarterly": t[6]})
