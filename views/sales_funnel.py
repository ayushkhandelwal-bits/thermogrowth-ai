"""View: sales funnel (sections: Stage funnel, Quotation analysis, Lost opportunity analysis, Sales performance).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from config import SERIES
from src import analytics as an

SECTIONS = ['Stage funnel', 'Quotation analysis', 'Lost opportunity analysis', 'Sales performance']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    ui.tags("Simulated")
    opps = fd["opps"]
    c1, c2 = st.columns(2)
    reps = m["sales_team"]
    rep_sel = c1.multiselect("Salesperson", reps.salesperson_id, format_func=lambda x: f"{x} – {reps.set_index('salesperson_id').salesperson_name[x]}", key="sf_rep")
    prod_sel = c2.multiselect("Product", sorted(opps.product_name.dropna().unique()), key="sf_prod")
    if rep_sel:
        opps = opps[opps.salesperson_id.isin(rep_sel)]
    if prod_sel:
        opps = opps[opps.product_name.isin(prod_sel)]
    if opps.empty:
        ui.empty_state()
        return
    quotes = fd["quotes"][fd["quotes"].opportunity_id.isin(opps.opportunity_id)] if (rep_sel or prod_sel) else fd["quotes"]
    dec = opps[opps.outcome.isin(["Won", "Lost"])]
    qd = quotes[quotes.quotation_status.isin(["Won", "Lost"])]
    vel = an.pipeline_velocity(opps)
    ui.kpi_row([
        ("Opportunities (created)", num(len(opps))), ("Win rate", pct(an.safe_div(dec.won.sum(), len(dec)) * 100), an.KPI_DEFINITIONS["Opportunity win rate"][0]),
        ("Quotation → order", pct(an.safe_div((qd.quotation_status == "Won").sum(), len(qd)) * 100), an.KPI_DEFINITIONS["Quotation conversion"][0]),
        ("Avg sales cycle (won)", f"{opps[opps.won == 1].cycle_days.mean():.0f} days"),
        ("Pipeline velocity", inr(vel["velocity_per_day"]) + "/day", an.KPI_DEFINITIONS["Pipeline velocity"][0]),
    ])
    if 'Stage funnel' in slots:
        with slots['Stage funnel']:
            sf = an.stage_funnel(opps, m["stage_history"])
            c1, c2 = st.columns(2)
            with c1:
                main = sf[sf.stage != "Lost / Cancelled"]
                ui.chart(ch.funnel(main.stage, main.opportunities, "Opportunities reaching each stage"), sf.round(1), "sf_funnel")
            with c2:
                ui.chart(ch.bar(main, "stage", "value", "Opportunity value reaching each stage", None, "₹", horizontal=False), None, "sf_val")
            c1, c2 = st.columns(2)
            with c1:
                ui.chart(ch.bar(main.dropna(subset=["avg_days_in_stage"]), "stage", "avg_days_in_stage", "Average stage duration", None, "Days"), None, "sf_dur")
            with c2:
                bt = opps.groupby("business_type").agg(win_rate=("won", lambda s: s[opps.loc[s.index, "outcome"].isin(["Won", "Lost"])].mean() * 100),
                                                        cycle=("cycle_days", "mean"), value=("opportunity_value", "mean")).reset_index()
                ui.chart(ch.bar(bt, "business_type", "cycle", "Average sales cycle by revenue engine (won + lost)", None, "Days"), bt.round(1), "sf_bt")
            st.dataframe(sf.round(1), hide_index=True, width="stretch")
            worst = sf.iloc[:6].dropna(subset=["drop_off_pct"]).sort_values("drop_off_pct", ascending=False).iloc[0]
            slow = main.sort_values("avg_days_in_stage", ascending=False).iloc[0]
            ui.three_questions(f"The biggest drop-off is after <b>{worst.stage}</b> ({worst.drop_off_pct:.0f}%); <b>{slow.stage}</b> takes longest "
                               f"({slow.avg_days_in_stage:.0f} days on average).",
                               "Project/OEM opportunities pass long technical evaluations with multiple approvers; MRO deals mainly fall out on price.",
                               "Inspect the lost-reason Pareto, set stage-age alerts for opportunities exceeding the median stage duration, and use the Deals at risk tab for stuck projects.")
    if 'Quotation analysis' in slots:
        with slots['Quotation analysis']:
            q = quotes.copy()
            if q.empty:
                ui.empty_state("No quotations in the selection.")
            else:
                ui.kpi_row([("Quotation value (net)", inr(q.net_quoted_value.sum())), ("Avg discount", pct(q.discount.mean() * 100)),
                            ("Avg revisions", num(q.revision_number.mean(), 1)), ("Median days to quotation", num(q.days_to_quote.median())),
                            ("Pending quotations", f"{(q.quotation_status == 'Pending').sum()} · {inr(q[q.quotation_status == 'Pending'].net_quoted_value.sum())}")])
                c1, c2 = st.columns(2)
                with c1:
                    q["discount_band"] = pd.cut(q.discount * 100, [-0.1, 3, 6, 9, 12, 100], labels=["0–3%", "3–6%", "6–9%", "9–12%", ">12%"])
                    dd = q[q.quotation_status.isin(["Won", "Lost"])].groupby("discount_band", observed=True).agg(
                        quotes=("quotation_id", "count"), win_rate=("quotation_status", lambda s: (s == "Won").mean() * 100)).reset_index()
                    ui.chart(ch.bar(dd, "discount_band", "win_rate", "Quotation win rate by discount band", "Discount", "Win rate (%)"), dd.round(1), "sf_disc")
                with c2:
                    rv = q[q.quotation_status.isin(["Won", "Lost"])].groupby("revision_number").agg(
                        quotes=("quotation_id", "count"), win_rate=("quotation_status", lambda s: (s == "Won").mean() * 100)).reset_index()
                    ui.chart(ch.bar(rv, "revision_number", "win_rate", "Win rate by revision count", "Revisions", "Win rate (%)"), rv.round(1), "sf_rev")
                c1, c2 = st.columns(2)
                with c1:
                    q["ttq_band"] = pd.cut(q.days_to_quote, [-1, 7, 14, 30, 60, 1000], labels=["≤7d", "8–14d", "15–30d", "31–60d", ">60d"])
                    tq = q[q.quotation_status.isin(["Won", "Lost"])].groupby(["ttq_band", "business_type"], observed=True).agg(
                        win_rate=("quotation_status", lambda s: (s == "Won").mean() * 100)).reset_index()
                    ui.chart(ch.bar(tq, "ttq_band", "win_rate", "Win rate by time-to-quotation (enquiry → quote)", "Days", "Win rate (%)",
                                    color="business_type", barmode="group", color_map={"Project/OEM": "#1E3A5F", "MRO": "#0F766E"}), tq.round(1), "sf_ttq")
                with c2:
                    rr = q[q.quotation_status == "Lost"].groupby("rejection_reason").size().reset_index(name="quotes")
                    ui.chart(ch.bar(rr, "rejection_reason", "quotes", "Rejection reasons (lost quotations)", None, "Quotations", horizontal=True), rr, "sf_rej")
                comp = q.dropna(subset=["competitor_selected"]).groupby("competitor_selected").size().reset_index(name="lost_quotes")
                if len(comp):
                    st.markdown("Competitor selected (where recorded – simulated competitor labels)")
                    st.dataframe(comp, hide_index=True, width="stretch")
                st.markdown("Pending quotations")
                st.dataframe(q[q.quotation_status == "Pending"][["quotation_id", "opportunity_id", "customer_name", "business_type", "quotation_date", "net_quoted_value",
                                                                  "revision_number", "technical_approval_status", "commercial_status", "salesperson_name"]],
                             hide_index=True, width="stretch")
    if 'Lost opportunity analysis' in slots:
        with slots['Lost opportunity analysis']:
            lost = opps[opps.outcome == "Lost"]
            if lost.empty:
                ui.empty_state("No lost opportunities in the selection.")
            else:
                basis = st.radio("Pareto basis", ["count", "value"], horizontal=True, key="sf_pb")
                g = lost.groupby("lost_reason").agg(count=("opportunity_id", "count"), value=("opportunity_value", "sum")).reset_index()
                ui.chart(ch.pareto(g, "lost_reason", basis, f"Lost-reason Pareto by {basis}"), g, "sf_pareto")
                c1, c2 = st.columns(2)
                with c1:
                    st_ = lost.groupby(["max_stage_reached", "lost_reason"]).size().reset_index(name="lost")
                    ui.chart(ch.bar(st_, "max_stage_reached", "lost", "Where opportunities are lost (last stage reached)", None, "Opportunities", color="lost_reason"), st_, "sf_lost_stage")
                with c2:
                    bt = lost.groupby(["business_type", "lost_reason"]).size().reset_index(name="lost")
                    ui.chart(ch.bar(bt, "business_type", "lost", "Lost reasons by revenue engine", None, "Opportunities", color="lost_reason"), bt, "sf_lost_bt")
                top = g.sort_values("count", ascending=False).iloc[0]
                resp = lost.groupby(lost.first_response_hours > 48).lost_reason.apply(lambda s: (s == "Delayed response").mean() * 100)
                ui.three_questions(f"<b>{top.lost_reason}</b> is the leading loss reason ({int(top['count'])} of {len(lost)} losses, {inr(top.value)}).",
                                   f"'Delayed response' accounts for {resp.get(True, 0):.0f}% of losses when the first response took >48h vs {resp.get(False, 0):.0f}% otherwise.",
                                   "Tackle the top two reasons (≈ most of the lost value) first: pricing guidance / value-selling for commercial losses, response SLAs for process losses.")
    if 'Sales performance' in slots:
        with slots['Sales performance']:
            sp = an.sales_performance({**fd, "opps": opps}, m)
            sp = sp[sp.leads_assigned > 0]
            st.caption("Context matters: territory, lead quality, product complexity and project mix differ by rep. 'Win rate vs expected' compares each rep's "
                       "win rate with the rate expected from their Project/OEM vs MRO mix – it is not a ranking of individual ability.")
            show = sp[["salesperson_id", "name", "region", "specialisation", "leads_assigned", "qualified_leads", "avg_lead_score", "median_response_hours",
                       "opportunities", "project_share_pct", "avg_opportunity_value", "quotations_issued", "win_rate_pct", "expected_win_rate_pct_given_mix",
                       "win_rate_vs_expected_pp", "avg_sales_cycle_days", "opp_revenue", "open_pipeline"]]
            st.dataframe(show.round(1), hide_index=True, width="stretch",
                         column_config={"opp_revenue": st.column_config.NumberColumn("Revenue (opportunity orders)", format="₹%.0f"),
                                        "open_pipeline": st.column_config.NumberColumn(format="₹%.0f"),
                                        "avg_opportunity_value": st.column_config.NumberColumn(format="₹%.0f")})
            fig = px.scatter(sp, x="median_response_hours", y="win_rate_pct", size=sp.opportunities.clip(lower=1), color="region", hover_name="name",
                             color_discrete_sequence=SERIES)
            ui.chart(ch.style(fig, "Response time vs win rate by rep (bubble = opportunities)", "Median first response (hours)", "Win rate (%)", 420), None, "sf_rep_sc")
