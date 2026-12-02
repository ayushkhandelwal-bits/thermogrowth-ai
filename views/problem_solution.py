"""View: problem solution (sections: single section).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import pandas as pd
import streamlit as st
import config
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from src import analytics as an

SECTIONS = []


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    st.markdown(f"<div class='tg-insight tg-warn'>These are <b>potential</b> challenges common to industrial B2B manufacturers, framed as hypotheses to "
                f"investigate. They are <b>not</b> verified claims that Tempsens currently experiences them. {config.DISCLAIMER}</div>", unsafe_allow_html=True)
    st.markdown("""
    **Operating principle:** Marketing generates demand → Analytics evaluates demand quality → Sales converts opportunities →
    Orders generate revenue → Customer intelligence drives retention and expansion.
    """)
    k = an.kpis(fd, m, f)
    fn = an.lead_funnel(fd["leads"], m["opportunities"])
    cp = an.channel_performance(fd, m)
    lost = fd["opps"][fd["opps"].outcome == "Lost"].lost_reason.value_counts()
    pred = state.mro_pred()
    PROBLEMS = [
        dict(n=1, title="Marketing and sales operate with disconnected information",
             problem="Marketing may track enquiries, campaigns and engagement while sales tracks technical discussions, quotations and orders. Without common identifiers and integrated reporting, management may struggle to connect marketing activity with commercial outcomes.",
             why="Budget decisions based on clicks or enquiry counts can favour channels that produce volume but not orders.",
             data="Campaigns, touchpoints, leads (with campaign_id), opportunities (with lead_id), orders (with opportunity_id).",
             method="Customer-level integration · campaign attribution · lead-source tracking · common KPI definitions.",
             solution="Unified Marketing-to-Revenue Intelligence", module="Cockpit · 1 · Demand",
             impact="Improved visibility into marketing effectiveness and qualified pipeline contribution.", complexity="Medium",
             limits="Requires consistent lead-source capture in CRM; offline influence is hard to record.",
             output=lambda: f"In the demo, {inr(fd['orders'][fd['orders'].source_channel != an.NO_CAMPAIGN].revenue.sum())} of revenue traces back to a campaign lead."),
        dict(n=2, title="Lead quantity does not necessarily represent lead quality",
             problem="Large numbers of enquiries do not guarantee high-value industrial opportunities.",
             why="Sales time spent on low-intent enquiries delays response to high-value ones.",
             data="Lead attributes at enquiry time, customer history, engagement, historical outcomes.",
             method="Lead classification · customer segmentation · historical conversion analysis · predictive lead scoring (LR / RF / XGBoost, temporal split).",
             solution="AI-based Lead Prioritisation", module="2 · Leads & handoff",
             impact="Better sales prioritisation and more efficient resource allocation.", complexity="Medium",
             limits="Model quality depends on outcome labelling discipline; scores are associations, not causes.",
             output=lambda: f"Demo qualified-lead rate {pct(k['Qualified lead rate'])}; lead-to-order conversion {pct(k['Lead-to-order conversion'])}."),
        dict(n=3, title="Sales opportunities get delayed or lost",
             problem="Industrial opportunities involve technical discussions, approvals, quotations and negotiations – each a point where deals stall.",
             why="Long, opaque cycles make forecasting unreliable and hide fixable process issues (e.g. slow quotations).",
             data="Opportunity stage history, quotations (revisions, discounts, dates), lost reasons, interactions.",
             method="Stage duration · funnel conversion · quotation tracking · lost-opportunity Pareto.",
             solution="Sales Funnel and Quotation Intelligence", module="3 · Pipeline",
             impact="Visibility into bottlenecks and potential conversion improvements.", complexity="Low–Medium",
             limits="Lost reasons are only as good as what sales records.",
             output=lambda: f"Demo: largest funnel drop at '{fn.iloc[1:].sort_values('drop_off_pct', ascending=False).iloc[0].stage}'; top loss reason '{lost.index[0] if len(lost) else '—'}'."),
        dict(n=4, title="Existing customers may represent untapped opportunities",
             problem="Historical purchasing information may not always be used systematically to identify repeat-order or cross-selling opportunities.",
             why="MRO replenishment is predictable; missed reorder windows can leak to competitors.",
             data="Purchase history by customer and product, product-industry mapping.",
             method="Purchase-history analysis · segmentation · reorder-interval modelling · product-affinity analysis.",
             solution="MRO and Cross-selling Intelligence", module="4 · Customers & MRO",
             impact="Proactive engagement and potential expansion revenue.", complexity="Medium",
             limits="Installed-base and consumption data would improve predictions substantially.",
             output=lambda: f"Demo: {pred[pred.status.isin(['Due within 30 days', 'Overdue'])].customer_id.nunique()} customers with due or overdue reorder windows."),
        dict(n=5, title="Marketing expenditure may not be linked to long-term business outcomes",
             problem="Channel performance can be judged on clicks and leads without considering downstream orders and profitability.",
             why="Long project cycles mean today's exhibition may produce orders a year later.",
             data="Spend, touchpoints, opportunities, orders, gross profit; experiment results.",
             method="Multi-touch attribution · channel funnel tracking · revenue & GP contribution · incrementality testing.",
             solution="Marketing ROI and Channel Intelligence", module="1 · Demand",
             impact="More informed marketing investment decisions.", complexity="Medium–High",
             limits="Attribution ≠ causation; incrementality needs controlled experiments.",
             output=lambda: f"Demo: attributed ROI ranges from {cp.roi_pct.min():.0f}% to {cp.roi_pct.max():.0f}% across channels."),
        dict(n=6, title="Management may lack a unified forward-looking view",
             problem="Historical dashboards describe performance but do not necessarily give a coherent view of future opportunities.",
             why="Resource allocation needs 'what if' evidence, not just 'what happened'.",
             data="Revenue history, open pipeline, MRO predictions, baseline conversion rates.",
             method="Pipeline forecasting · demand modelling · scenario analysis · predictive analytics.",
             solution="Revenue Forecasting and Strategy Simulator", module="5 · Plan",
             impact="More informed growth planning and resource allocation.", complexity="Medium",
             limits="Scenario outputs depend on assumptions; short histories widen forecast intervals.",
             output=lambda: f"Demo: open pipeline {inr(k['Open pipeline'])}, weighted {inr(k['Weighted pipeline'])} (planning estimate)."),
    ]
    for p in PROBLEMS:
        with st.container(border=True):
            st.markdown(f"#### Problem {p['n']}: {p['title']}")
            c1, c2, c3, c4 = st.columns(4)
            c1.markdown(f"<div class='tg-q'><div class='tg-q-h'>Business problem</div>{p['problem']}<br><br><b>Why it matters:</b> {p['why']}</div>", unsafe_allow_html=True)
            c2.markdown(f"<div class='tg-q'><div class='tg-q-h'>Analytical approach</div>{p['method']}<br><br><b>Data required:</b> {p['data']}</div>", unsafe_allow_html=True)
            c3.markdown(f"<div class='tg-q'><div class='tg-q-h'>Proposed solution</div><b>{p['solution']}</b><br>Module: {p['module']}<br><br>"
                        f"<b>Illustrative output:</b> {p['output']()}</div>", unsafe_allow_html=True)
            c4.markdown(f"<div class='tg-q'><div class='tg-q-h'>Expected business impact</div>{p['impact']}<br><br><b>Implementation complexity:</b> {p['complexity']}"
                        f"<br><b>Data limitations:</b> {p['limits']}</div>", unsafe_allow_html=True)
    st.markdown("#### How the app is organised around one agenda")
    st.dataframe(pd.DataFrame([(lab, q) for lab, _, q in ui.AGENDA], columns=["page", "question it answers"]), hide_index=True, width="stretch")
    st.markdown("#### Success criteria")
    st.dataframe(pd.DataFrame([
        ("1 · Understand the business", "Public product portfolio (3 verticals), industries, Project/OEM vs MRO engines with sourced disclosures", "About › Public company & products"),
        ("2 · Connect marketing and sales", "Campaign → touchpoint → lead → opportunity → quotation → order → revenue keys", "Cockpit · 1 Demand · 2 Leads · 3 Pipeline"),
        ("3 · Generate business intelligence", "Conversion gaps, channel effectiveness, product-industry opportunities, MRO due lists", "1–4 funnel pages"),
        ("4 · Simulate strategic decisions", "Seven strategy levers, saved scenarios, comparison, sensitivity, recommendations", "5 · Plan"),
        ("5 · Leverage AI meaningfully", "Explainable lead scoring (SHAP), temporal validation, data-grounded copilot", "2 · Leads & handoff · Cockpit Copilot"),
    ], columns=["capability", "how it is demonstrated", "where"]), hide_index=True, width="stretch")
