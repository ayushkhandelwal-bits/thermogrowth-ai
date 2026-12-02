"""View: revops cadence (sections: Daily, Weekly, Monthly, Quarterly).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import streamlit as st
from components import actions_ui, state, ui
from components import charts as ch
from components.ui import inr, num, pct
from database import db_manager as db
from src import analytics as an
from src import revops

SECTIONS = ['Daily', 'Weekly', 'Monthly', 'Quarterly']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    ui.tags("Simulated")
    actions_ui.show_toast()
    as_of = state.as_of()
    lc = state.lifecycle()
    summ, items = state.sla()
    risk = state.risk()
    acts = revops.read(db.get_engine(), "actions")
    st.caption(f"Review date = last date in the simulated data ({as_of:%a %d %b %Y}). Global sidebar filters do not apply here – reviews cover the whole business.")
    def summary(lines):
        st.markdown("##### Review summary – decisions needed")
        for s in lines:
            st.markdown(f"- {s}")
    if 'Daily' in slots:
        with slots['Daily']:
            win = st.select_slider("Look-back for 'new' (days)", [1, 3, 7], 3, key="cd_d_win")
            new = lc[lc.enquiry_date > as_of - pd.Timedelta(days=win)]
            thr = state.revops_config()["sla"].set_index("sla_key").threshold
            unassigned = new[(new.is_mql == 1) & (new.assignment_hours > thr.get("lead_assignment", 4)) & (new.sales_decision == "Pending")]
            breaches = items[items.is_open] if len(items) else pd.DataFrame()
            inter = m["interactions"]
            last_touch = inter.sort_values("interaction_date").groupby(inter.opportunity_id.fillna(inter.lead_id)).tail(1)
            open_opp_ids = set(m["opportunities"][m["opportunities"].outcome == "Open"].opportunity_id)
            overdue_fu = last_touch[(last_touch.followup_date < as_of) & (last_touch.opportunity_id.isin(open_opp_ids))]
            o = m["opportunities"]
            dq = pd.DataFrame([
                ("Open opportunities past expected close (not re-dated)", int(((o.outcome == "Open") & (o.expected_close_date < as_of)).sum())),
                ("Open Project/OEM opps with missing technical spec", int(((o.outcome == "Open") & (o.technical_spec_status == "Missing")).sum())),
                ("Lost opportunities without a loss reason", int(((o.outcome == "Lost") & o.lost_reason.isna()).sum())),
                ("Leads without campaign / source", int(m["leads"].campaign_id.isna().sum())),
                ("Rejected MQLs without a rejection reason", int(((lc.sales_decision == "Rejected") & lc.rejection_reason.isna()).sum())),
                ("Duplicate customer names", int(m["customers"].customer_name.duplicated().sum())),
            ], columns=["data-quality check", "records"])
            ui.kpi_row([(f"New leads ({win}d)", num(len(new))), ("New MQLs", num(new.is_mql.sum())), ("Unassigned / late-assigned MQLs", num(len(unassigned))),
                        ("Open SLA breaches", num(len(breaches))), ("Overdue follow-ups", num(len(overdue_fu)))])
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("New leads")
                st.dataframe(new[["lead_id", "enquiry_date", "customer_name", "product_name", "lifecycle_stage", "mql_route", "salesperson_name", "estimated_value"]]
                             .sort_values("enquiry_date", ascending=False), hide_index=True, width="stretch")
            with c2:
                st.markdown("Overdue follow-ups on open opportunities")
                st.dataframe(overdue_fu[["opportunity_id", "customer_id", "salesperson_name", "interaction_date", "next_action", "followup_date"]]
                             .sort_values("followup_date"), hide_index=True, width="stretch")
            st.markdown("Data-quality alerts")
            st.dataframe(dq.assign(status=np.where(dq.records > 0, "⚠ Review", "OK")), hide_index=True, width="stretch")
            summary([f"Assign and contact **{int(new.is_mql.sum())} new MQLs** within the first-response SLA ({thr.get('first_response', 24):g} h).",
                     f"Clear **{len(breaches)} open SLA breaches** – escalations go to the named escalation owner.",
                     f"Complete **{len(overdue_fu)} overdue follow-ups** on open opportunities.",
                     f"Fix data-quality items: {', '.join(dq[dq.records > 0]['data-quality check'].head(2)) or 'none'}."])
    if 'Weekly' in slots:
        with slots['Weekly']:
            cur0, prev0 = as_of - pd.Timedelta(days=30), as_of - pd.Timedelta(days=60)
            fc_cur = revops.funnel_counts(lc[lc.enquiry_date > cur0]).set_index("stage")
            fc_prev = revops.funnel_counts(lc[(lc.enquiry_date > prev0) & (lc.enquiry_date <= cur0)]).set_index("stage")
            comp = pd.DataFrame({"last_30d": fc_cur["count"], "prior_30d": fc_prev["count"],
                                 "conv_last_30d_pct": fc_cur.conversion_from_previous_pct, "conv_prior_30d_pct": fc_prev.conversion_from_previous_pct}).reset_index()
            comp["conv_change_pp"] = comp.conv_last_30d_pct - comp.conv_prior_30d_pct
            h = m["stage_history"]
            wk = h[h.entered_date > as_of - pd.Timedelta(days=7)].merge(m["opportunities"][["opportunity_id", "opportunity_value"]], on="opportunity_id")
            mov = wk.groupby("stage").agg(opportunities=("opportunity_id", "nunique"), value=("opportunity_value", "sum")).reset_index()
            pend = acts[~acts.status.isin(["Done", "Cancelled"])] if len(acts) else acts
            hr = risk[risk.risk_level == "High"] if len(risk) else risk
            ui.kpi_row([("Stage entries this week", num(len(wk))), ("Won this week", inr(wk[wk.stage == "Purchase Order Received"].opportunity_value.sum())),
                        ("Lost this week", inr(wk[wk.stage == "Lost / Cancelled"].opportunity_value.sum())), ("Deals at high risk", num(len(hr))),
                        ("Pending actions", num(len(pend)))])
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("Funnel conversion: last 30 days vs prior 30 days (enquiry cohorts; recent cohorts still maturing)")
                st.dataframe(comp.round(1), hide_index=True, width="stretch")
                leak = comp.iloc[1:].sort_values("conv_change_pp").iloc[0]
            with c2:
                ui.chart(ch.bar(mov, "stage", "value", "Pipeline movement – stage entries in the last 7 days", None, "₹"), mov, "cd_w_mov")
            st.markdown("Deals at risk (high)")
            st.dataframe(hr[["opportunity_id", "customer_name", "stage", "opportunity_value", "why_flagged", "next_action", "salesperson_name"]] if len(hr) else hr,
                         hide_index=True, width="stretch")
            if len(pend):
                st.markdown("Pending actions")
                st.dataframe(pend[["action_id", "title", "owner", "deadline", "status", "progress_pct"]], hide_index=True, width="stretch")
            summary([f"Biggest conversion change: **{leak.stage}** ({leak.conv_change_pp:+.1f} pp vs prior 30 days) – confirm cause with stage owners.",
                     f"Walk through **{len(hr)} high-risk deals** ({inr(hr.opportunity_value.sum() if len(hr) else 0)}): re-date, escalate or close.",
                     f"Chase **{len(pend)} open actions**; anything past deadline is escalated to the action owner's manager."])
            ins = revops.structured_insights(m, lc, summ, risk, state.mro_pred(), {}, None)
            for i, x in enumerate([x for x in ins if x["key"] in ("leakage", "risk")]):
                actions_ui.insight_card(x, "Cadence › Weekly", f"cd_w_act_{i}")
    if 'Monthly' in slots:
        with slots['Monthly']:
            last_m = (as_of.to_period("M") - 1)
            f_m = an.Filters(date_from=last_m.start_time, date_to=last_m.end_time.normalize())
            fdm = an.filtered(m, f_m)
            cp = an.channel_performance(fdm, m)
            k = an.kpis(fdm, m, f_m)
            lcm = an.apply(lc, f_m, "enquiry_date")
            src = lcm.groupby("source_channel").agg(enquiries=("lead_id", "count"), mql=("is_mql", "sum"), sal=("is_sal", "sum"), sql=("is_sql", "sum")).reset_index()
            src["mql_to_sql_pct"] = src.sql / src.mql.replace(0, np.nan) * 100
            ui.kpi_row([("Month reviewed", f"{last_m.strftime('%b %Y')}"), ("Marketing spend", inr(k["Marketing expenditure"])), ("Enquiries", num(k["Total enquiries"])),
                        ("CAC", inr(k["CAC"]), an.KPI_DEFINITIONS["CAC"][0]), ("Revenue", inr(k["Total revenue"]))])
            c1, c2 = st.columns(2)
            with c1:
                ui.chart(ch.bar(src.sort_values("mql_to_sql_pct"), "source_channel", "mql_to_sql_pct", "Conversion by source – MQL → SQL", None, "%", horizontal=True), src.round(1), "cd_m_src")
            with c2:
                cpp = cp[cp.spend > 0][["source_channel", "spend", "enquiries", "qualified", "orders", "gross_profit", "roi_pct"]]
                st.markdown("Channel performance & campaign ROI (month; marketing-sourced, last touch)")
                st.dataframe(cpp.round(1), hide_index=True, width="stretch")
            cmp = an.campaign_performance(fdm, m)
            st.dataframe(cmp[cmp.actual_spend > 0][["campaign_name", "source_channel", "actual_spend", "enq", "qual", "opps", "pipeline", "roi_pct"]].round(1),
                         hide_index=True, width="stretch")
            tr = state.trained()
            sc = state.scored()
            mat = sc[sc.matured]
            recent = mat[mat.enquiry_date > mat.enquiry_date.max() - pd.Timedelta(days=90)]
            a_prec = recent[recent.ml_priority == "A – Act now"].target.mean() * 100 if len(recent) else np.nan
            st.markdown(f"**Lead-scoring performance:** best model {tr['best']} (hold-out ROC-AUC "
                        f"{tr['results'].set_index('model').roc_auc.get(tr['best']):.2f}); conversion of priority-A leads in the latest matured 90 days "
                        f"{pct(a_prec)} vs overall {pct(recent.target.mean() * 100 if len(recent) else np.nan)}. "
                        "Scores mature after the 180-day horizon, so the newest months cannot be evaluated yet.")
            top = cpp.sort_values("roi_pct", ascending=False)
            summary([f"Scale-test the best-ROI channel this month (**{top.iloc[0].source_channel}**) and review the weakest (**{top.iloc[-1].source_channel}**)." if len(top) > 1 else "Too few campaigns this month for channel decisions.",
                     f"Lowest MQL→SQL source: **{src.sort_values('mql_to_sql_pct').iloc[0].source_channel}** – feed rejection reasons back to Marketing (see 1 · Demand › Sales feedback)." if len(src) else "",
                     f"CAC this month {inr(k['CAC'])} – compare against MRO lifetime value before changing budgets.",
                     "Keep lead scoring as decision support; retrain only after drift checks (AI Governance)."])
    if 'Quarterly' in slots:
        with slots['Quarterly']:
            eng = db.get_engine()
            tg = revops.read(eng, "revenue_targets")
            act_q = m["orders"].groupby(m["orders"].order_date.dt.to_period("Q")).revenue.sum()
            act_q.index = act_q.index.astype(str)
            st.markdown("**Revenue targets (illustrative, editable)** vs simulated actuals")
            ed = st.data_editor(tg, hide_index=True, width="stretch", key="cd_q_tg", num_rows="dynamic",
                                column_config={"revenue_target": st.column_config.NumberColumn("Target (₹)", format="₹%.0f")})
            if st.button("Save targets", key="cd_q_save"):
                revops.replace_table(eng, "revenue_targets", ed.dropna(subset=["quarter"]))
                db.bump_version()
                st.rerun()
            tq = tg.assign(actual=tg.quarter.map(act_q)).dropna(subset=["actual"])
            tq["attainment_pct"] = tq.actual / tq.revenue_target * 100
            c1, c2 = st.columns(2)
            with c1:
                ui.chart(ch.grouped_bar(tq, "quarter", ["revenue_target", "actual"], "Revenue target vs actual by quarter", None, "₹", names=["Target", "Actual"]), tq.round(1), "cd_q_tv")
            fa = state.forecast_accuracy()
            with c2:
                st.metric("Forecast accuracy (latest 3 months hold-out)", pct(fa.get("accuracy_pct"), 0),
                          help=f"Model {fa.get('model')}; 1 − |actual − forecast| / actual over {fa.get('months')}", border=True)
                reps = m["sales_team"][m["sales_team"].active_status == "Active"]
                last90 = lc[lc.enquiry_date > as_of - pd.Timedelta(days=90)]
                load = last90[last90.is_sql == 1].groupby("assigned_salesperson_id").size() / 3
                cap = reps.set_index("salesperson_id").capacity_leads_per_month
                util = (load.reindex(cap.index).fillna(0) / cap * 100)
                st.metric("Sales capacity utilisation (SQLs / rep capacity, last 90 d)", pct(util.mean(), 0),
                          help="Capacity per rep is a simulated assumption", border=True)
                st.caption(f"{(util > 100).sum()} reps above capacity, {(util < 50).sum()} below 50%.")
            # ICP review
            o = m["opportunities"]
            dec = o[o.outcome.isin(["Won", "Lost"])]
            icp = dec.groupby(["industry_name", "company_size_band", "customer_type"]).agg(decided=("opportunity_id", "count"), win_rate=("won", "mean"),
                                                                                          avg_value=("opportunity_value", "mean")).reset_index()
            icp = icp[icp.decided >= 5]
            icp["expected_value_per_opp"] = icp.win_rate * icp.avg_value
            icp["icp_fit"] = np.select([icp.expected_value_per_opp >= icp.expected_value_per_opp.quantile(0.75),
                                        icp.expected_value_per_opp >= icp.expected_value_per_opp.median()], ["Core ICP", "Secondary"], "Deprioritise")
            st.markdown("**ICP review** – segments ranked by expected value per opportunity (win rate × average value; ≥5 decided deals)")
            st.dataframe(icp.sort_values("expected_value_per_opp", ascending=False).round(2), hide_index=True, width="stretch",
                         column_config={"avg_value": st.column_config.NumberColumn(format="₹%.0f"), "expected_value_per_opp": st.column_config.NumberColumn(format="₹%.0f")})
            core = icp[icp.icp_fit == "Core ICP"].sort_values("expected_value_per_opp", ascending=False)
            summary([f"Target attainment last full quarter: {tq.iloc[-2].attainment_pct:.0f}% ({tq.iloc[-2].quarter})." if len(tq) > 1 else "Set quarterly targets above.",
                     f"Forecast accuracy {pct(fa.get('accuracy_pct'), 0)} – forecast Project/OEM from risk-adjusted pipeline, MRO from reorder predictions.",
                     f"Core ICP segments: {', '.join((core.industry_name + ' / ' + core.company_size_band).head(3)) or '—'} – align ABM lists and exhibition choices.",
                     f"Capacity: {(util > 100).sum()} reps overloaded – rebalance territories or route small MRO to distributors.",
                     "Strategic priorities: confirm the top three leakage points and fund one corrective programme each (see 5 · Plan › Strategy simulator)."])
            for i, x in enumerate(revops.structured_insights(m, lc, summ, risk, state.mro_pred(), fa, None)):
                if x["key"] in ("forecast", "mro"):
                    actions_ui.insight_card(x, "Cadence › Quarterly", f"cd_q_act_{i}")
