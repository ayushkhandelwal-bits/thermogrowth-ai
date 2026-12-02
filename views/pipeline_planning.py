"""View: pipeline planning (sections: Revenue target planner, Pipeline velocity, Deal risk).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import streamlit as st
from components import actions_ui, state, ui
from components import charts as ch
from components.ui import inr, num, pct
from src import analytics as an
from src import revops

SECTIONS = ['Revenue target planner', 'Pipeline velocity', 'Deal risk']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    actions_ui.show_toast()
    as_of = state.as_of()
    lc = an.apply(state.lifecycle(), f, "enquiry_date")
    if 'Revenue target planner' in slots:
        with slots['Revenue target planner']:
            ui.tags("Scenario assumptions", "Synthetic baseline")
            h = revops.historical_rates(lc, fd["opps"], fd["campaigns"].actual_spend.sum())
            opp_all = m["opportunities"]
            open_pipe = opp_all[opp_all.outcome == "Open"]
            qualified_pipe = open_pipe[open_pipe.stage.isin(["Technical Discussion", "Technical Evaluation", "Quotation Submitted", "Negotiation"])].opportunity_value.sum()
            rep = m["orders"][m["orders"].order_type == "Repeat / replenishment"]
            mro_12m = rep[rep.order_date > as_of - pd.DateOffset(months=12)].revenue.sum()
            st.markdown("Defaults are **historical simulated rates** for the current filter selection; change any input to see the required funnel volume.")
            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown("**Target**")
                target = st.number_input("Revenue target for the period (₹ Cr)", 0.1, 10_000.0, 30.0, 0.5, key="tp_target") * 1e7
                months = st.select_slider("Planning period (months)", [3, 6, 12], 12, key="tp_months")
                achieved = st.number_input("Already achieved in the period (₹ Cr)", 0.0, 10_000.0, 0.0, 0.5, key="tp_ach") * 1e7
                mro_exp = st.number_input("Expected MRO repeat revenue in the period (₹ Cr)", 0.0, 10_000.0,
                                          round(mro_12m * months / 12 / 1e7, 2), 0.1, key="tp_mro",
                                          help="Default: last-12-month simulated repeat/replenishment run-rate, pro-rated. Reduces the new-business gap.") * 1e7
            with c2:
                st.markdown("**Deal economics**")
                aov = st.number_input("Average won order value (₹ L)", 0.1, 100_000.0, round((h["aov"] or 1e6) / 1e5, 1), 0.5, key="tp_aov") * 1e5
                win = st.slider("Win rate (opportunity → won) %", 1.0, 95.0, round(h["win_rate"] * 100, 1), 0.5, key="tp_win") / 100
                oppv = st.number_input("Average opportunity value (₹ L)", 0.1, 100_000.0, round(h["opp_value"] / 1e5, 1), 0.5, key="tp_oppv") * 1e5
                cpl = st.number_input("Marketing cost per enquiry (₹)", 0.0, 1e7, round(h["cost_per_lead"] or 0, -2), 500.0, key="tp_cpl")
            with c3:
                st.markdown("**Historical stage conversions**")
                s2o = st.slider("SQL → Opportunity %", 1.0, 100.0, round(h["sql_to_opp"] * 100, 1), 0.5, key="tp_s2o") / 100
                sal2sql = st.slider("SAL → SQL %", 1.0, 100.0, round(h["sal_to_sql"] * 100, 1), 0.5, key="tp_s2s") / 100
                m2s = st.slider("MQL → SAL %", 1.0, 100.0, round(h["mql_to_sal"] * 100, 1), 0.5, key="tp_m2s") / 100
                l2m = st.slider("Enquiry → MQL %", 1.0, 100.0, round(h["lead_to_mql"] * 100, 1), 0.5, key="tp_l2m") / 100
            p = revops.backward_plan(target, achieved, mro_exp, aov, win, s2o, sal2sql, m2s, l2m, cpl, oppv, qualified_pipe)
            ui.kpi_row([("Remaining target", inr(p["remaining_target"])), ("New-business gap (after MRO)", inr(p["new_business_gap"])),
                        ("Won orders needed", num(p["won_orders"])), ("Qualified opportunities", num(p["opportunities"])), ("SQLs", num(p["sqls"])),
                        ("SALs", num(p["sals"])), ("MQLs", num(p["mqls"])), ("Total enquiries", num(p["enquiries"])),
                        ("Indicative marketing investment", inr(p["marketing_investment"]), "Enquiries × cost per enquiry. Indicative only – channel mix and diminishing returns matter (see 5 · Plan › Strategy simulator)."),
                        ("Pipeline coverage", f"{p['coverage']:.2f}×" if p["coverage"] == p["coverage"] else "—",
                         "Qualified open pipeline (technical discussion → negotiation) ÷ remaining target")])
            req = pd.DataFrame(dict(stage=["Enquiries", "MQL", "SAL", "SQL", "Opportunities", "Won orders"],
                                    required=[p["enquiries"], p["mqls"], p["sals"], p["sqls"], p["opportunities"], p["won_orders"]]))
            hist = revops.funnel_counts(lc).set_index("stage")["count"]
            req["historical_in_selection"] = [hist.get("Lead"), hist.get("MQL"), hist.get("SAL"), hist.get("SQL"), hist.get("Opportunity"), hist.get("Won")]
            req["monthly_required"] = req.required / months
            c1, c2 = st.columns([3, 2])
            with c1:
                ui.chart(ch.grouped_bar(req, "stage", ["required", "historical_in_selection"], "Required funnel volume vs historical volume in selection",
                                        None, "Count", names=["Required for target", "Historical (filtered period)"]), req.round(1), "tp_req")
            with c2:
                cov = p["coverage"]
                st.markdown(f"**Pipeline coverage {cov:.2f}×** = qualified pipeline {inr(qualified_pipe)} ÷ remaining target {inr(p['remaining_target'])}.")
                st.caption("A 3–4× coverage ratio is often quoted as an **illustrative benchmark** only. The right ratio depends on win rate and cycle length: "
                           f"at a {win:.0%} win rate, coverage of about {1 / max(win, 0.01):.1f}× would be needed for the open pipeline alone to close the gap "
                           "(ignoring timing and new pipeline creation).")
                if cov == cov and cov < 1 / max(win, 0.01):
                    ui.insight(f"Coverage is below the win-rate-implied requirement ({1 / max(win, 0.01):.1f}×): new pipeline of about "
                               f"{inr(max(p['pipeline_needed'] - qualified_pipe, 0))} must be created in the period.", "warn")
            st.markdown("**Sensitivity: enquiries required as one assumption changes (others fixed)**")
            rows = []
            for lbl, key, base_v in [("Win rate", "win", win), ("Enquiry → MQL", "l2m", l2m), ("MQL → SAL", "m2s", m2s), ("Average order value", "aov", aov)]:
                for mult in [0.8, 0.9, 1.0, 1.1, 1.2]:
                    kw = dict(win_rate=win, lead_to_mql=l2m, mql_to_sal=m2s, aov=aov)
                    kw[{"win": "win_rate", "l2m": "lead_to_mql", "m2s": "mql_to_sal", "aov": "aov"}[key]] = base_v * mult
                    pp = revops.backward_plan(target, achieved, mro_exp, kw["aov"], min(kw["win_rate"], .99), s2o, sal2sql, min(kw["mql_to_sal"], 1), min(kw["lead_to_mql"], 1), cpl, oppv, qualified_pipe)
                    rows.append(dict(assumption=lbl, change=f"{(mult - 1) * 100:+.0f}%", enquiries_required=pp["enquiries"]))
            sens = pd.DataFrame(rows)
            ui.chart(ch.line(sens, "change", "enquiries_required", "Enquiries required vs assumption change", "Change in assumption", "Enquiries", color="assumption"),
                     sens.round(0), "tp_sens")
    if 'Pipeline velocity' in slots:
        with slots['Pipeline velocity']:
            ui.tags("Simulated")
            st.markdown("**Pipeline velocity = (Qualified open opportunities × Win rate × Average deal value) ÷ Average sales cycle (days)** – "
                        "₹ of revenue the pipeline is expected to generate per day. Win rate, deal value and cycle use decided/won opportunities "
                        "created in the period; open opportunities are counted regardless of creation date.")
            opps = fd["opps"].copy()
            openo = fd["opps_all_dates"][fd["opps_all_dates"].outcome == "Open"]
            base_opps = pd.concat([opps[opps.outcome != "Open"], openo]).drop_duplicates("opportunity_id")
            overall = an.pipeline_velocity(base_opps)
            ui.kpi_row([("Pipeline velocity", inr(overall["velocity_per_day"]) + "/day"), ("Qualified open opps", num(overall["open_opportunities"])),
                        ("Win rate", pct(overall["win_rate"] * 100)), ("Avg deal value (all opps)", inr(overall["avg_deal_value"])),
                        ("Avg sales cycle (won)", f"{overall['avg_cycle_days']:.0f} days")])
            dim = st.radio("Analyse by", ["industry_name", "category", "region", "business_type"], horizontal=True, key="pv_dim",
                           format_func=lambda d: {"industry_name": "Industry", "category": "Product category", "region": "Geography", "business_type": "Business type"}[d])
            vb = revops.velocity_by(base_opps, dim)
            c1, c2 = st.columns([3, 2])
            with c1:
                ui.chart(ch.bar(vb.dropna(subset=["velocity_per_day"]), dim, "velocity_per_day", "Pipeline velocity by segment", None, "₹ per day", horizontal=True, height=480),
                         vb.round(1), "pv_dim_c")
            with c2:
                st.dataframe(vb.round(1), hide_index=True, width="stretch",
                             column_config={"avg_deal_value": st.column_config.NumberColumn(format="₹%.0f"),
                                            "velocity_per_day": st.column_config.NumberColumn("₹/day", format="₹%.0f")})
                st.caption("Segments with few decided deals give unstable win rates – check the 'decided' column. Levers: more qualified opps, higher win rate, larger deals, shorter cycles.")
    if 'Deal risk' in slots:
        with slots['Deal risk']:
            ui.tags("Simulated")
            st.markdown("**Rule-based deal-risk score** (transparent, not ML): opportunity ageing vs typical won cycle, inactivity vs SLA, stuck technical "
                        "evaluation, pending technical approval, missing spec / vendor registration, quotation revisions, expected-close slippage and competitor presence.")
            r = state.risk()
            if r.empty:
                st.info("No open opportunities.")
            else:
                r = an.apply(r.merge(m["opportunities"][["opportunity_id", "region", "vertical", "category", "customer_type", "source_channel"]], on="opportunity_id"), f, None)
                ui.kpi_row([("Open deals", num(len(r))), ("High risk", num((r.risk_level == "High").sum())), ("Medium risk", num((r.risk_level == "Medium").sum())),
                            ("Value at high risk", inr(r[r.risk_level == "High"].opportunity_value.sum())), ("Avg close slippage", f"{r.close_slip_days.mean():.0f} d")])
                lv = st.multiselect("Risk level", ["High", "Medium", "Low"], default=["High", "Medium"], key="dr_lv")
                v = r[r.risk_level.isin(lv or ["High", "Medium", "Low"])]
                st.dataframe(v[["opportunity_id", "customer_name", "business_type", "stage", "opportunity_value", "risk_level", "risk_score", "why_flagged",
                                "next_action", "salesperson_name", "age_days", "days_inactive", "days_in_stage", "close_slip_days"]],
                             hide_index=True, width="stretch",
                             column_config={"risk_score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
                                            "opportunity_value": st.column_config.NumberColumn(format="₹%.0f")})
                g = r.groupby(["business_type", "risk_level"]).opportunity_value.sum().reset_index()
                ui.chart(ch.bar(g, "business_type", "opportunity_value", "Open pipeline value by risk level", None, "₹", color="risk_level",
                                color_map={"High": "#B42318", "Medium": "#B7791F", "Low": "#0F766E"}), g, "dr_g")
                hr = r[r.risk_level == "High"]
                if len(hr):
                    actions_ui.insight_card(dict(
                        title=f"Recover {len(hr)} high-risk deals ({inr(hr.opportunity_value.sum())})",
                        observation=f"{len(hr)} open deals score ≥50; most common next action: {hr.next_action.value_counts().index[0]}.",
                        diagnosis="Customer-side approvals and inactivity; slipped close dates inflate the forecast.",
                        decision="Deal-by-deal review in the weekly pipeline meeting; re-date, escalate or close.", owner="Head of sales",
                        function="Sales", outcome="Halve high-risk count in 6 weeks", metric_key="deals_high_risk",
                        measurement="High-risk deal count, weekly"), "Pipeline › Deals at risk", "dr_act")
