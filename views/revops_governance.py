"""View: revops governance (sections: Funnel definitions & MQL criteria, Handoff rules, Sales acceptance, SLA management, Escalations & overdue).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import json
import pandas as pd
import streamlit as st
from components import actions_ui, state, ui
from components import charts as ch
from components.ui import num, pct
from database import db_manager as db
from src import analytics as an
from src import revops

SECTIONS = ['Funnel definitions & MQL criteria', 'Handoff rules', 'Sales acceptance', 'SLA management', 'Escalations & overdue']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    ui.tags("Scenario assumptions", "Simulated")
    st.markdown(f"<div class='tg-insight tg-warn'>Definitions, routing rules and SLA thresholds below are <b>illustrative defaults</b> for discussion, "
                f"not Tempsens policies. Sales acceptance decisions are simulated. Everything is editable and saved to the database.</div>",
                unsafe_allow_html=True)
    actions_ui.show_toast()
    eng = db.get_engine()
    cfg = state.revops_config()
    lc_all = state.lifecycle()
    lc = an.apply(lc_all, f, "enquiry_date")
    as_of = state.as_of()
    if 'Funnel definitions & MQL criteria' in slots:
        with slots['Funnel definitions & MQL criteria']:
            fc = revops.funnel_counts(lc)
            c1, c2 = st.columns([3, 2])
            with c1:
                ui.chart(ch.funnel(fc.stage, fc["count"], "Governed funnel (current filters): Lead → MQL → SAL → SQL → Opportunity → Won"), fc, "gov_funnel")
                out = fc.attrs.get("outside_path_opps", 0)
                if out:
                    ui.insight(f"<b>{out} opportunities</b> were created from leads that never became SQLs under the current definitions "
                               "(e.g. below MQL threshold or not accepted). This is a governance gap: either the definitions are too strict or "
                               "opportunities bypass the agreed process.", "warn")
            with c2:
                st.markdown("**MQL criteria** (fit + intent)")
                crit = cfg["mql"]
                with st.form("mql_form"):
                    ms = st.slider("Minimum priority score", 0, 100, int(crit["min_score"]), key="gov_ms")
                    mv = st.number_input("Minimum estimated value (₹)", 0, 10_000_000, int(crit["min_value"]), 10_000, key="gov_mv")
                    ex = st.multiselect("Enquiry types never MQL (route to nurture)", sorted(m["leads"].enquiry_type.unique()),
                                        default=[e for e in crit.get("excluded_enquiry_types", []) if e in set(m["leads"].enquiry_type)], key="gov_ex")
                    ft = st.checkbox("MRO fast-track: replacement enquiries from existing accounts go straight to Sales", bool(crit.get("mro_fast_track", True)), key="gov_ft")
                    if st.form_submit_button("Save MQL criteria", type="primary"):
                        db.set_meta("mql_criteria", json.dumps(dict(min_score=ms, min_value=mv, excluded_enquiry_types=ex, mro_fast_track=ft)))
                        db.log_activity("governance", f"MQL criteria updated: score≥{ms}, value≥{mv}, excluded={ex}, fast_track={ft}")
                        db.bump_version()
                        st.rerun()
                st.caption("Changing criteria immediately re-classifies every lead and updates SLAs, the funnel and the Revenue Target Planner.")
            st.markdown("**Stage definitions, entry criteria and transition rules** – edit cells and save")
            defs = cfg["definitions"].sort_values("stage_order")
            ed = st.data_editor(defs, hide_index=True, width="stretch", key="gov_defs", disabled=["stage", "stage_order"],
                                column_config={"owner_function": st.column_config.SelectboxColumn(options=revops.FUNCTIONS)})
            if st.button("Save definitions", key="gov_defs_save"):
                revops.replace_table(eng, "funnel_definitions", ed)
                db.log_activity("governance", "funnel definitions updated")
                db.bump_version()
                st.success("Definitions saved.")
                st.rerun()
    if 'Handoff rules' in slots:
        with slots['Handoff rules']:
            st.markdown("Rules are evaluated **in priority order; the first match routes the MQL**. Condition types: `existing_mro`, `min_value` (₹), "
                        "`region`, `distributor_mro` (max ₹ value in regions with distributors), `enquiry_type`, `default`.")
            rules = cfg["rules"].sort_values("priority")
            ed = st.data_editor(rules, hide_index=True, width="stretch", key="gov_rules", num_rows="dynamic",
                                column_config={"condition_type": st.column_config.SelectboxColumn(options=["existing_mro", "min_value", "region", "distributor_mro", "enquiry_type", "default"]),
                                               "sla_key": st.column_config.SelectboxColumn(options=[""] + cfg["sla"].sla_key.tolist()),
                                               "active": st.column_config.CheckboxColumn()})
            if st.button("Save handoff rules", key="gov_rules_save"):
                ed = ed.dropna(subset=["rule_id"]).assign(active=lambda d: d.active.fillna(1).astype(int))
                revops.replace_table(eng, "handoff_rules", ed)
                db.log_activity("governance", "handoff rules updated")
                db.bump_version()
                st.rerun()
            dist_regions = set(m["distributors"][m["distributors"].status == "Active"].region)
            lc2 = lc.assign(route=revops.route(lc, rules, dist_regions))
            rt = lc2.groupby("route").agg(leads=("lead_id", "count"), accepted=("is_sal", "sum"), won=("won", "sum"),
                                          median_response_h=("first_response_hours", "median")).reset_index()
            rt["acceptance_pct"] = rt.accepted / rt.leads * 100
            c1, c2 = st.columns([2, 3])
            with c1:
                ui.chart(ch.bar(rt, "route", "leads", "Routing preview (current rules, current filters)", None, "Leads", horizontal=True), rt.round(1), "gov_route")
            with c2:
                st.dataframe(rt.round(1), hide_index=True, width="stretch")
                st.caption("Industrial adaptation: MRO replacements skip nurture; large projects go to a project/key-account team for technical "
                           "evaluation and vendor registration; small MRO in distributor territories goes to partners.")
    if 'Sales acceptance' in slots:
        with slots['Sales acceptance']:
            mql = lc[lc.is_mql == 1]
            ui.kpi_row([("MQLs", num(len(mql))), ("Accepted (SAL)", num(mql.is_sal.sum()), None, pct(an.safe_div(mql.is_sal.sum(), len(mql)) * 100)),
                        ("Rejected by Sales", num((mql.sales_decision == "Rejected").sum())), ("Pending decision", num((mql.sales_decision == "Pending").sum())),
                        ("Median decision time", f"{mql.decision_hours.median():.0f} h")])
            c1, c2 = st.columns(2)
            with c1:
                rr = mql[mql.sales_decision == "Rejected"].rejection_reason.value_counts().reset_index()
                rr.columns = ["rejection_reason", "mqls"]
                ui.chart(ch.pareto(rr, "rejection_reason", "mqls", "Why Sales rejects MQLs (simulated reasons)"), rr, "gov_rej")
            with c2:
                bych = mql.groupby("source_channel").agg(mqls=("lead_id", "count"), rejected=("sales_decision", lambda s: (s == "Rejected").sum())).reset_index()
                bych["rejection_rate_pct"] = bych.rejected / bych.mqls * 100
                ui.chart(ch.bar(bych, "source_channel", "rejection_rate_pct", "MQL rejection rate by source channel", None, "%", horizontal=True), bych.round(1), "gov_rej_ch")
            st.markdown("##### Review queue – accept or reject MQLs (written to `lead_lifecycle`)")
            queue = mql[mql.sales_decision.isin(["Pending"]) | (mql.enquiry_date >= as_of - pd.Timedelta(days=30))].sort_values("enquiry_date", ascending=False)
            if queue.empty:
                st.info("No MQLs awaiting review in the selection.")
            else:
                lid = st.selectbox("MQL", queue.lead_id, key="gov_q_lid",
                                   format_func=lambda x: f"{x} · {queue.set_index('lead_id').customer_name[x]} · {queue.set_index('lead_id').sales_decision[x]}")
                r = queue.set_index("lead_id").loc[lid]
                st.caption(f"{r.product_name} · {r.enquiry_type} · ₹{r.estimated_value:,.0f} · {r.urgency} urgency · {r.purchase_timeline} · route: {r.mql_route}")
                with st.form("gov_decide"):
                    c1, c2, c3 = st.columns(3)
                    dec = c1.radio("Decision", ["Accepted", "Rejected"], horizontal=True, key="gov_dec")
                    reason = c2.selectbox("Rejection reason (if rejected)", revops.REJECTION_REASONS, key="gov_reason")
                    who = c3.text_input("Decided by", "Sales reviewer", key="gov_who")
                    if st.form_submit_button("Record decision", type="primary"):
                        hrs = round((pd.Timestamp.now() - r.enquiry_date).total_seconds() / 3600, 1) if r.sales_decision == "Pending" else r.decision_hours
                        db.update_record("lead_lifecycle", "lead_id", lid, dict(sales_decision=dec, rejection_reason=reason if dec == "Rejected" else None,
                                                                               decision_hours=float(min(hrs, 9999)), decided_by=who, decision_source="User (UI)"))
                        st.success("Decision saved; funnel and SLAs refresh.")
                        st.rerun()
    if 'SLA management' in slots:
        with slots['SLA management']:
            st.markdown("Edit thresholds (illustrative). Breach = actual > threshold; escalation = actual > threshold × escalation multiple.")
            ed = st.data_editor(cfg["sla"], hide_index=True, width="stretch", key="gov_sla", disabled=["sla_key"],
                                column_config={"active": st.column_config.CheckboxColumn(), "threshold": st.column_config.NumberColumn(min_value=0.1)})
            if st.button("Save SLAs", key="gov_sla_save"):
                revops.replace_table(eng, "sla_config", ed.assign(active=ed.active.astype(int)))
                db.log_activity("governance", "SLA thresholds updated")
                db.bump_version()
                st.rerun()
            summ, items = state.sla()
            if len(summ):
                ui.kpi_row([("Overall SLA compliance", pct(revops.overall_sla_compliance(summ))), ("Breaches", num(summ.breached.sum())),
                            ("Escalations", num(summ.escalated.sum())), ("Open & overdue now", num(summ.open_overdue.sum()))], cols=4)
                ui.chart(ch.bar(summ, "sla", "compliance_pct", "SLA compliance by SLA (all simulated history)", None, "% compliant", horizontal=True),
                         summ, "gov_sla_c")
                st.caption("Response/assignment SLAs are measured on MQLs; follow-up on opportunities; quotation follow-up on quotations; inactivity on open opportunities.")
                worst = summ.sort_values("compliance_pct").iloc[0]
                actions_ui.insight_card(dict(
                    title=f"Improve SLA: {worst.sla}", observation=f"{worst.compliance_pct:.0f}% compliance; {worst.breached} breaches, {worst.escalated} escalations.",
                    diagnosis="Unclear ownership or capacity in specific regions/reps.", decision="Name an SLA owner, enable breach alerts, review weekly.",
                    owner=worst.escalate_to, function="Sales", outcome="+15 pp compliance next quarter (illustrative)", metric_key="sla_compliance_pct",
                    measurement="Weekly SLA compliance"), "Leads & handoff › SLA", "gov_sla_act")
    if 'Escalations & overdue' in slots:
        with slots['Escalations & overdue']:
            summ, items = state.sla()
            if items.empty:
                st.success("No SLA breaches.")
            else:
                openi = items[items.is_open]
                st.markdown(f"**{len(openi)} open items breaching SLA right now** (as of {as_of:%d %b %Y}) – these need action today")
                st.dataframe(openi, hide_index=True, width="stretch")
                esc = items[items.escalation.str.startswith("Escalate")]
                st.markdown(f"**Escalation alerts** – {len(esc)} items beyond the escalation multiple")
                st.dataframe(esc.groupby(["sla", "escalation"]).size().reset_index(name="items"), hide_index=True, width="stretch")
                rep = lc[(lc.is_mql == 1) & (lc.first_response_hours > cfg["sla"].set_index("sla_key").threshold.get("first_response", 24))] \
                    .groupby("salesperson_name").size().sort_values(ascending=False).reset_index(name="first_response_breaches")
                ui.chart(ch.bar(rep, "salesperson_name", "first_response_breaches", "First-response SLA breaches by rep (context: territory & load differ)",
                                None, "Breaches", horizontal=True), rep, "gov_rep_breach")
                overdue = lc[(lc.is_mql == 1) & (lc.has_opportunity == 0) & (lc.sales_decision != "Rejected") &
                             (lc.qualification_status != "Disqualified") & (lc.enquiry_date >= as_of - pd.Timedelta(days=60))]
                st.markdown(f"**Overdue / unconverted MQLs (last 60 days)** – {len(overdue)}")
                st.dataframe(overdue[["lead_id", "enquiry_date", "customer_name", "product_name", "business_type", "sales_decision", "salesperson_name",
                                      "first_response_hours", "estimated_value"]].sort_values("enquiry_date"), hide_index=True, width="stretch")
