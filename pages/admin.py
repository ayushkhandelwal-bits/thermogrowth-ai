"""About, data & governance – why the tool exists, where the data comes from and how AI is controlled."""
import streamlit as st

from components import ui
from views import data_management, problem_solution, product_intelligence, revops_program

ui.header("About, data & governance", "Problem framework, public company context, data quality, architecture, AI governance and the 90-day plan")
t = st.tabs(["About & problem framework", "Public company & products", "Data management", "Architecture", "AI governance", "90-day roadmap"])
with t[0]:
    problem_solution.render()
with t[1]:
    product_intelligence.render({"Public business context": t[1], "Product catalogue": t[1]})
with t[2]:
    inner = st.tabs(["Inventory & quality", "Controls", "Simulation assumptions", "Schema & SQL", "Activity log"])
    data_management.render({"Inventory & quality": inner[0], "Controls": inner[1], "Simulation assumptions": inner[2],
                            "Schema & SQL": inner[3], "Activity log": inner[4], "Architecture": t[3]})
with t[4]:
    revops_program.render({"AI governance": t[4], "30-60-90 day roadmap": t[5]})
