"""View: strategy simulator (sections: A · Marketing investment, B · Lead quality, C · Sales conversion, D · Distributor network, E · MRO revenue, F · Product-industry priorities, G · Combined & comparison, Sensitivity, Strategy recommendations).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import copy
import json
import numpy as np
import pandas as pd
import streamlit as st
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from database import db_manager as db
from src import analytics as an
from src import scenario_engine as se
from src import strategy_engine as sten
from src.data_generator import CHANNELS

SECTIONS = ['A · Marketing investment', 'B · Lead quality', 'C · Sales conversion', 'D · Distributor network', 'E · MRO revenue', 'F · Product-industry priorities', 'G · Combined & comparison', 'Sensitivity', 'Strategy recommendations']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    base = state.baseline()
    xs_n = len(state.xsell())
    ui.tags("Synthetic baseline", "Scenario assumptions", "Scenario outputs")
    st.caption(f"Synthetic baseline = last 12 months of the simulated dataset ({base['window']}), annualised per channel and stage. "
               "Outputs are modelled estimates under stated assumptions – not forecasts, targets or guaranteed improvements.")
    CH = list(CHANNELS)
    SCALARS = ["horizon_months", "total_budget", "qualification_uplift_pp", "lead_score_cutoff_pct", "industry_focus", "industry_focus_shift_pct",
               "response_time_reduction_pct", "followup_uplift_pct", "tech_discussion_uplift_pp", "quotation_uplift_pp", "negotiation_uplift_pp",
               "new_distributors", "distributor_activation_pct", "distributor_orders_per_year", "distributor_aov", "distributor_cost_each",
               "distributor_margin_pct", "distributor_geography", "reactivation_pct", "repeat_uplift_pct", "cross_sell_pct", "mro_aov_change_pct",
               "engagement_uplift_pct", "priority_combos", "priority_budget_share_pct", "priority_conversion_uplift_pct"]
    def to_widgets(a: dict):
        for k in SCALARS:
            v = a.get(k)
            if k == "total_budget":
                v = round(float(v) / 1e5, 1)  # lakh
            if k in ("distributor_aov", "distributor_cost_each"):
                v = float(v)
            if isinstance(v, (int, np.integer)) and k not in ("new_distributors", "horizon_months", "lead_score_cutoff_pct"):
                v = float(v)
            st.session_state[f"sim_{k}"] = v
        for c in CH:
            st.session_state[f"sim_alloc_{c}"] = round(float(a["allocation"].get(c, 0)) * 100, 1)
            st.session_state[f"sim_el_{c}"] = float(a["elasticity"].get(c, 0.6))
    def from_widgets() -> dict:
        a = se.default_assumptions(base)
        for k in SCALARS:
            if f"sim_{k}" in st.session_state:
                a[k] = st.session_state[f"sim_{k}"]
        a["total_budget"] = float(a["total_budget"]) * 1e5
        raw = {c: float(st.session_state.get(f"sim_alloc_{c}", 0)) for c in CH}
        s = sum(raw.values())
        a["allocation"] = {c: (v / s if s else 1 / len(CH)) for c, v in raw.items()}
        a["elasticity"] = {c: float(st.session_state.get(f"sim_el_{c}", 0.6)) for c in CH}
        return a
    def rounded(a: dict) -> dict:
        """Apply the same rounding the widgets apply, so an untouched scenario equals the baseline exactly."""
        a = copy.deepcopy(a)
        a["total_budget"] = round(float(a["total_budget"]) / 1e5, 1) * 1e5
        raw = {c: round(float(a["allocation"].get(c, 0)) * 100, 1) for c in CH}
        s_ = sum(raw.values())
        a["allocation"] = {c: (v / s_ if s_ else 1 / len(CH)) for c, v in raw.items()}
        return a
    def load_cb(a: dict):
        to_widgets(a)
    if "sim_total_budget" not in st.session_state:
        to_widgets(se.preset(base, "Base Case"))
    saved = db.list_scenarios()
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([2.2, 1.2, 1.2, 2.4])
        options = ["Preset · Conservative", "Preset · Base Case", "Preset · Growth / Aggressive"] + [f"Saved · {n}" for n in saved.scenario_name]
        pick = c1.selectbox("Load scenario", options, index=1, key="sim_pick")

        def _load_pick():
            p = st.session_state["sim_pick"]
            kind, name = p.split(" · ", 1)
            a = se.preset(base, name) if kind == "Preset" else db.load_scenario(name)
            if a:
                to_widgets(a)

        c2.button("Load", on_click=_load_pick, width="stretch", key="sim_load_btn")
        c3.button("Reset to baseline", on_click=load_cb, args=(se.preset(base, "Base Case"),), width="stretch", key="sim_reset")
        with c4:
            name = st.text_input("Scenario name", value=st.session_state.get("sim_name", "My scenario"), key="sim_name")
        b1, b2, b3, b4, b5 = st.columns(5)
        if b1.button("💾 Save / update", width="stretch", key="sim_save"):
            db.save_scenario(name.strip() or "Unnamed", from_widgets())
            st.success(f"Saved '{name}'.")
            st.rerun()
        sel_saved = [o.split(" · ", 1)[1] for o in [pick] if o.startswith("Saved")]
        if b2.button("Duplicate", width="stretch", key="sim_dup", disabled=not sel_saved):
            a = db.load_scenario(sel_saved[0])
            db.save_scenario(f"{sel_saved[0]} (copy)", a)
            st.rerun()
        new_name = b3.text_input("Rename to", key="sim_rename_to", label_visibility="collapsed", placeholder="Rename to…")
        if b4.button("Rename", width="stretch", key="sim_rename", disabled=not (sel_saved and new_name)):
            db.rename_scenario(sel_saved[0], new_name)
            st.rerun()
        if b5.button("Delete", width="stretch", key="sim_del", disabled=not sel_saved):
            db.delete_scenario(sel_saved[0])
            st.rerun()
    results_box = st.container()
    if 'A · Marketing investment' in slots:
        with slots['A · Marketing investment']:
            c1, c2 = st.columns([1, 2])
            c1.number_input("Total marketing budget (₹ lakh / 12 months)", 0.0, 100000.0, step=5.0, key="sim_total_budget",
                            help=f"Baseline: {inr(base['channels'].spend.sum())}")
            c1.select_slider("Planning horizon (months)", [6, 12, 18, 24], key="sim_horizon_months")
            c1.caption("Leads respond with diminishing returns: L = L₀ × (S/S₀)^b. Doubling spend does not double leads.")
            with c2:
                st.markdown("Channel allocation (%) – normalised to 100%")
                cols = st.columns(3)
                for i, c in enumerate(CH):
                    cols[i % 3].number_input(c, 0.0, 100.0, step=1.0, key=f"sim_alloc_{c}")
            with st.expander("Channel response elasticities (b)"):
                cols = st.columns(4)
                for i, c in enumerate(CH):
                    cols[i % 4].slider(c, 0.1, 1.0, step=0.05, key=f"sim_el_{c}")
    if 'B · Lead quality' in slots:
        with slots['B · Lead quality']:
            c1, c2 = st.columns(2)
            c1.slider("Lead-scoring cutoff: share of lowest-priority leads not worked (%)", 0, 90, step=10, key="sim_lead_score_cutoff_pct",
                      help="Uses the empirical curve of qualified rate and won value by manual priority score")
            c1.slider("Qualification rate change (pp)", -15.0, 15.0, step=0.5, key="sim_qualification_uplift_pp")
            c2.multiselect("Target industry mix – focus industries", sorted(m["industries"].industry_name), key="sim_industry_focus")
            c2.slider("Increase focus industries' share of leads (%)", 0.0, 100.0, step=5.0, key="sim_industry_focus_shift_pct")
            cur = base["score_curve"]
            st.dataframe(cur.rename(columns={"cutoff_pct": "cutoff %", "kept_share": "leads worked", "qualified_rate": "qualified rate",
                                             "won_per_lead": "won per lead", "value_won": "share of won value retained"}).round(3),
                         hide_index=True, width="stretch")
    if 'C · Sales conversion' in slots:
        with slots['C · Sales conversion']:
            c1, c2 = st.columns(2)
            c1.slider("Reduce average lead response time by (%)", 0.0, 90.0, step=5.0, key="sim_response_time_reduction_pct",
                      help=f"Median first response today: {base['median_response_hours']:.0f} h. Elasticity estimated from data: {base['response_elasticity']:.2f}")
            c1.slider("Follow-up effectiveness – lead→opportunity uplift (%)", -20.0, 50.0, step=1.0, key="sim_followup_uplift_pct")
            c2.slider("Technical discussion conversion change (pp)", -15.0, 15.0, step=0.5, key="sim_tech_discussion_uplift_pp")
            c2.slider("Quotation conversion change (pp)", -15.0, 15.0, step=0.5, key="sim_quotation_uplift_pp")
            c2.slider("Negotiation win-rate change (pp)", -15.0, 15.0, step=0.5, key="sim_negotiation_uplift_pp")
            stg = pd.DataFrame(base["stage"]).T.rename(columns={"p_tech": "P(tech | opp)", "p_quote": "P(quote | tech)", "p_neg": "P(negotiation | quote)", "p_win": "P(won | negotiation)"})
            st.markdown("Baseline stage conversions (decided opportunities) – the simulator chains these so they stay mathematically consistent")
            st.dataframe(stg.round(3), width="stretch")
    if 'D · Distributor network' in slots:
        with slots['D · Distributor network']:
            c1, c2, c3 = st.columns(3)
            c1.number_input("Additional distributors", 0, 50, step=1, key="sim_new_distributors")
            c1.selectbox("Target geography", sorted(m["customers"].region.unique()), key="sim_distributor_geography")
            c2.slider("Activation rate (%)", 0.0, 100.0, step=5.0, key="sim_distributor_activation_pct")
            c2.number_input("Orders per active distributor per year", 0.0, 100.0, step=1.0, key="sim_distributor_orders_per_year")
            c3.number_input("Average distributor order value (₹)", 0.0, 1e8, step=10000.0, key="sim_distributor_aov")
            c3.number_input("Incremental operating cost per distributor per year (₹)", 0.0, 1e8, step=50000.0, key="sim_distributor_cost_each")
            c3.slider("Distributor channel gross margin (%)", 0.0, 60.0, step=1.0, key="sim_distributor_margin_pct")
            cust = m["customers"]
            geo = st.session_state.get("sim_distributor_geography")
            st.caption(f"Modelled assumption. {geo}: {(cust.region == geo).sum()} simulated customers, "
                       f"{((m['distributors'].region == geo) & (m['distributors'].status == 'Active')).sum()} active distributors. "
                       f"Baseline revenue per active distributor (12 m): {inr(base['distributor_rev_per_active'])}.")
    if 'E · MRO revenue' in slots:
        with slots['E · MRO revenue']:
            c1, c2 = st.columns(2)
            c1.slider("Customer reactivation rate (% of inactive >180 d)", 0.0, 60.0, step=1.0, key="sim_reactivation_pct",
                      help=f"{base['inactive_customers']} inactive customers in baseline")
            c1.slider("Repeat purchase rate change (%)", -30.0, 50.0, step=1.0, key="sim_repeat_uplift_pct")
            c1.slider("Cross-selling conversion (% of eligible suggestions)", 0.0, 40.0, step=1.0, key="sim_cross_sell_pct",
                      help=f"{xs_n} eligible cross-sell suggestions")
            c2.slider("Existing-customer engagement change (%)", -30.0, 50.0, step=1.0, key="sim_engagement_uplift_pct")
            c2.slider("MRO average order value change (%)", -30.0, 30.0, step=1.0, key="sim_mro_aov_change_pct")
            st.caption(f"Baseline MRO repeat revenue (12 m): {inr(base['mro_revenue'])} from {base['mro_orders']} orders; "
                       f"avg MRO order {inr(base['mro_aov'])}. Reactivated customers ramp at 60% of an active account's annual MRO value in year one.")
    if 'F · Product-industry priorities' in slots:
        with slots['F · Product-industry priorities']:
            opp_scores = an.market_opportunity_scores(an.filtered(m, an.Filters(date_from=m["orders"].order_date.min(), date_to=m["orders"].order_date.max())), m)
            combos = [f"{r.category} × {r.industry_name}" for r in opp_scores.head(40).itertuples()]
            cur_c = [c for c in st.session_state.get("sim_priority_combos", []) if c in combos]
            st.session_state["sim_priority_combos"] = cur_c
            st.multiselect("Prioritised product-industry combinations", combos, key="sim_priority_combos")
            c1, c2 = st.columns(2)
            c1.slider("Share of marketing budget focused on these combinations (%)", 0.0, 60.0, step=5.0, key="sim_priority_budget_share_pct")
            c2.slider("Conversion uplift from specialist focus (%)", 0.0, 50.0, step=1.0, key="sim_priority_conversion_uplift_pct")
            sel = st.session_state.get("sim_priority_combos", [])
            view = opp_scores.assign(combo=opp_scores.category + " × " + opp_scores.industry_name)
            view = view[view.combo.isin(sel)] if sel else view.head(10)
            st.dataframe(view[["combo", "opportunity_score", "enquiries", "conversion", "revenue", "open_pipeline", "penetration_pct", "relevance"]].round(2),
                         hide_index=True, width="stretch")
            st.caption("Evaluation basis: existing demand, conversion, pipeline, gross margin (see 1 · Demand › Product × industry targeting), penetration and simulated relevance.")
    A = from_widgets()
    R0 = se.simulate(base, rounded(se.preset(base, "Base Case")), xs_n)
    R = se.simulate(base, A, xs_n)
    with results_box:
        st.markdown("##### Scenario outputs vs synthetic baseline (12-month equivalent unless horizon changed)")
        d = lambda k: R[k] - R0[k]
        ui.kpi_row([
            ("Marketing expenditure", inr(R["marketing_spend"]), None, inr(d("marketing_spend"))),
            ("Enquiries", num(R["enquiries"]), None, f"{d('enquiries'):+,.0f}"),
            ("Qualified enquiries", num(R["qualified"]), None, f"{d('qualified'):+,.0f}"),
            ("Opportunities", num(R["opportunities"]), None, f"{d('opportunities'):+,.0f}"),
            ("Quotations", num(R["quotations"]), None, f"{d('quotations'):+,.0f}"),
            ("Orders (all streams)", num(R["orders_total"]), None, f"{d('orders_total'):+,.0f}"),
            ("Revenue", inr(R["revenue"]), None, inr(d("revenue"))),
            ("Gross profit", inr(R["gross_profit"]), None, inr(d("gross_profit"))),
            ("Marketing ROI (new-business GP)", pct(R["marketing_roi_pct"], 0), "(New-business GP − spend) / spend", f"{d('marketing_roi_pct'):+.0f} pp"),
            ("Sales workload", f"{R['workload_qualified_per_rep_month']:.1f}", "Qualified leads per active rep per month", f"{d('workload_qualified_per_rep_month'):+.1f}"),
        ])
        streams = pd.DataFrame({"stream": ["New business", "MRO repeat", "Reactivation", "Cross-sell", "New distributors"],
                                "baseline": [R0["revenue_new_business"], R0["revenue_mro"], R0["revenue_reactivation"], R0["revenue_cross_sell"], R0["revenue_distributor"]],
                                "scenario": [R["revenue_new_business"], R["revenue_mro"], R["revenue_reactivation"], R["revenue_cross_sell"], R["revenue_distributor"]]})
        streams["change"] = streams.scenario - streams.baseline
        wf_labels = ["Baseline revenue"] + streams.stream.tolist() + ["Scenario revenue"]
        wf_vals = [R0["revenue"]] + streams.change.tolist() + [R["revenue"]]
        c1, c2 = st.columns([3, 2])
        with c1:
            wf = ch.waterfall(wf_labels, wf_vals, "Revenue bridge: baseline → scenario (by stream)")
            cum = np.cumsum([R0["revenue"]] + streams.change.tolist())
            lo_, hi_ = min(cum.min(), R["revenue"]), max(cum.max(), R["revenue"])
            wf.update_yaxes(range=[lo_ * 0.85, hi_ * 1.05])
            ui.chart(wf, streams.round(0), "sim_bridge", caption="Y-axis zoomed to show stream-level changes.")
        with c2:
            bc = R["by_channel"][["channel", "spend", "leads", "qualified", "opps"]].round(1)
            ui.chart(ch.bar(bc, "channel", "leads", "Modelled enquiries by channel", None, "Enquiries", horizontal=True, height=400), bc, "sim_ch")
        if A["new_distributors"]:
            st.caption(f"Distributor expansion incremental contribution (GP − operating cost): {inr(R['distributor_contribution'])} – modelled assumption.")
    if 'G · Combined & comparison' in slots:
        with slots['G · Combined & comparison']:
            st.markdown("**Combined strategy** = every lever set across tabs A–F applied together (the outputs above). Compare it with presets and saved scenarios.")
            scen = {"Conservative": se.preset(base, "Conservative"), "Base Case": se.preset(base, "Base Case"),
                    "Growth / Aggressive": se.preset(base, "Growth / Aggressive"), "Current (unsaved)": A}
            for n in saved.scenario_name:
                a_ = db.load_scenario(n)
                if a_:
                    scen[f"Saved: {n}"] = {**se.default_assumptions(base), **a_}
            pick = st.multiselect("Scenarios to compare", list(scen), default=["Conservative", "Base Case", "Growth / Aggressive", "Current (unsaved)"], key="sim_cmp")
            rows = []
            for n in pick:
                r = se.simulate(base, scen[n], xs_n)
                row = {"scenario": n, **se.summary_row(r)}
                row["Incremental revenue vs Base"] = r["revenue"] - R0["revenue"]
                row["Incremental gross profit vs Base"] = r["gross_profit"] - R0["gross_profit"]
                rows.append(row)
            if rows:
                cmp = pd.DataFrame(rows)
                st.dataframe(cmp.round(1), hide_index=True, width="stretch")
                st.download_button("Export comparison (CSV)", cmp.to_csv(index=False).encode(), "scenario_comparison.csv", "text/csv", key="sim_exp")
                st.download_button("Export current assumptions (JSON)", json.dumps(A, indent=2, default=str).encode(), "scenario_assumptions.json", key="sim_exp_a")
                c1, c2, c3 = st.columns(3)
                with c1:
                    ui.chart(ch.bar(cmp, "scenario", "Revenue", "Revenue by scenario", None, "₹"), None, "sim_c_rev")
                with c2:
                    ui.chart(ch.bar(cmp, "scenario", "Gross profit", "Gross profit by scenario", None, "₹"), None, "sim_c_gp")
                with c3:
                    ui.chart(ch.bar(cmp, "scenario", "Marketing expenditure", "Marketing expenditure by scenario", None, "₹"), None, "sim_c_sp")
                c1, c2 = st.columns(2)
                with c1:
                    ui.chart(ch.bar(cmp, "scenario", "Lead-to-order conversion %", "Lead-to-order conversion by scenario", None, "%"), None, "sim_c_conv")
                with c2:
                    ui.chart(ch.grouped_bar(cmp, "scenario", ["Incremental revenue vs Base", "Incremental gross profit vs Base"], "Incremental revenue & gross profit vs Base Case",
                                            None, "₹", names=["Incremental revenue", "Incremental GP"]), None, "sim_c_inc")
    if 'Sensitivity' in slots:
        with slots['Sensitivity']:
            metric = st.radio("Output metric", ["revenue", "gross_profit"], horizontal=True, key="sim_sens_metric")
            sens = se.sensitivity(base, A, metric, xs_n)
            ui.chart(ch.tornado(sens, f"Sensitivity of {metric.replace('_', ' ')} to each assumption (others held at current scenario)"), sens.round(0), "sim_tornado")
            top = sens.sort_values("swing", ascending=False).iloc[0]
            st.caption(f"The largest swing comes from **{top.lever}** ({inr(top.swing)}). Focus validation effort on the assumptions at the top of the chart.")
    if 'Strategy recommendations' in slots:
        with slots['Strategy recommendations']:
            st.markdown("Recommendations are generated from the current dataset. Each shows evidence, the assumptions used and the modelled outcome. "
                        "Click **Send to simulator** to load its assumptions into tabs A–F.")
            fd_all = an.filtered(m, an.Filters(date_from=m["orders"].order_date.min(), date_to=m["orders"].order_date.max()))
            recs = sten.recommendations(m, base, an.channel_performance(fd_all, m), an.market_opportunity_scores(fd_all, m), state.mro_pred(), state.xsell())
            area = st.multiselect("Strategy area", ["Acquisition", "Conversion", "Retention", "Expansion", "Profitability"], key="sim_rec_area")
            for i, r in enumerate([r for r in recs if not area or r["area"] in area]):
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])
                    c1.markdown(f"**{r['area']} · {r['title']}**")
                    c2.button("Send to simulator", key=f"rec_send_{i}", on_click=load_cb, args=(r["assumptions"],), width="stretch")
                    st.markdown(f"<div class='tg-small'><b>Evidence:</b> {r['evidence']}<br><b>Required investment:</b> {r['investment']} · "
                                f"<b>Implementation time:</b> {r['implementation_time']} · <b>Confidence:</b> {r['confidence']}<br>"
                                f"<b>Expected outcome (modelled, 12 m):</b> revenue {inr(r['incremental_revenue'])}, gross profit {inr(r['incremental_gp'])}, "
                                f"spend {inr(r['incremental_spend'])}<br><b>Dependencies:</b> {r['dependencies']}<br><b>Risks:</b> {r['risks']}</div>",
                                unsafe_allow_html=True)
