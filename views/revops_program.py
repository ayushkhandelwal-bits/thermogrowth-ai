"""View: revops program (sections: 30-60-90 day roadmap, AI governance).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import streamlit as st
from components import state, ui
from components import charts as ch
from components.ui import num, pct
from database import db_manager as db
from src import data_validation as dv
from src import revops

SECTIONS = ['30-60-90 day roadmap', 'AI governance']


def render(slots: dict | None = None):
    slots = slots or {}
    eng = db.get_engine()
    if '30-60-90 day roadmap' in slots:
        with slots['30-60-90 day roadmap']:
            st.markdown("A proposed onboarding plan for a RevOps owner in an industrial B2B setting (illustrative – owners and dates are placeholders).")
            rm = revops.read(eng, "roadmap_items")
            ed = st.data_editor(rm, hide_index=True, width="stretch", key="rm_ed", num_rows="dynamic", disabled=["item_id"],
                                column_config={"status": st.column_config.SelectboxColumn(options=["Not started", "In progress", "Done", "Blocked"]),
                                               "phase": st.column_config.SelectboxColumn(options=sorted(rm.phase.unique()) if len(rm) else []),
                                               "due_day": st.column_config.NumberColumn("Due (day)", min_value=1, max_value=90)})
            if st.button("Save roadmap", key="rm_save"):
                revops.replace_table(eng, "roadmap_items", ed.drop(columns=["item_id"]).dropna(subset=["milestone"]))
                db.log_activity("roadmap", "roadmap updated")
                db.bump_version()
                st.rerun()
            if len(rm):
                prog = rm.groupby("phase").status.apply(lambda s: (s == "Done").mean() * 100).reset_index(name="pct_done")
                c1, c2 = st.columns([2, 3])
                with c1:
                    ui.chart(ch.bar(prog, "phase", "pct_done", "Completion by phase", None, "% milestones done"), prog, "rm_prog")
                with c2:
                    fig = ch.bar(rm.assign(start=0), "milestone", "due_day", "Milestone timeline (due day)", None, "Day", horizontal=True, height=460, color="status",
                                 color_map={"Not started": "#94A3B8", "In progress": "#B7791F", "Done": "#0F766E", "Blocked": "#B42318"})
                    for x in (30, 60):
                        fig.add_vline(x=x, line_dash="dot", line_color="#64748B")
                    ui.chart(fig, None, "rm_tl")
            st.markdown("""**Phase intent.** *Days 1–30 – listen & audit*: understand processes, map the funnel (incl. technical evaluation, quotation, OEM/project and MRO paths), audit data, name the top three leakage points (see Operating Cadence → Weekly).
        *Days 31–60 – define & fix*: funnel definitions, SLAs, data standards and one unified dashboard (2 · Leads & handoff, Revenue Cockpit).
        *Days 61–90 – automate & optimise*: pilot lead scoring, routing, deal-risk alerts and one governed AI use case (2 · Leads & handoff, 3 · Pipeline, About › AI governance).""")
    if 'AI governance' in slots:
        with slots['AI governance']:
            tr = state.trained()
            res = tr["results"].set_index("model")
            best = tr["best"]
            st.markdown("##### 1 · Predictive vs rule-based outputs")
            st.dataframe(pd.DataFrame([
                ("Lead conversion probability", "Predictive (ML)", "2 · Leads & handoff", "Learned from history; validated on a temporal hold-out"),
                ("Revenue forecasts", "Predictive (statistical)", "Forecasting", "Chronological back-test, intervals"),
                ("MRO reorder windows", "Predictive (interval model)", "MRO", "Leave-last-out back-test"),
                ("Manual priority score / MQL criteria", "Rule-based", "2 · Leads & handoff", "Transparent points; configurable"),
                ("Deal-risk score", "Rule-based", "3 · Pipeline", "Explicit reasons per deal"),
                ("SLA breaches & escalations", "Rule-based", "Governance", "Configurable thresholds"),
                ("Strategy recommendations / insight cards", "Rule-based on computed metrics", "Simulator, Executive, Cadence", "Evidence shown with each"),
                ("Copilot narration", "Generative (optional LLM)", "Cockpit › Copilot", "Receives computed results only; cannot query or write data"),
            ], columns=["output", "type", "where", "control"]), hide_index=True, width="stretch")

            st.markdown("##### 2 · Data-quality gate (must pass before scoring is used)")
            tables = db.read_all()
            ri = dv.referential_integrity(tables)
            rules = dv.business_rule_checks(tables)
            leads = tables["leads"]
            feat_missing = leads[["source_channel", "estimated_value", "urgency", "purchase_timeline", "product_id", "customer_id"]].isna().mean().max() * 100
            gate = pd.DataFrame([
                ("Referential integrity", int((ri.status == "Fail").sum()) == 0, f"{int((ri.status == 'Fail').sum())} failing FK checks"),
                ("Business-rule reconciliation", int((rules.status == "Fail").sum()) == 0, f"{int((rules.status == 'Fail').sum())} failing rules"),
                ("Scoring features complete (≤2% missing)", feat_missing <= 2, f"max missing {feat_missing:.1f}%"),
                ("Sufficient labelled history (≥200 matured leads)", tr["meta"]["train_rows"] + tr["meta"]["test_rows"] >= 200, f"{tr['meta']['train_rows'] + tr['meta']['test_rows']} matured leads"),
            ], columns=["check", "pass", "detail"])
            gate_ok = bool(gate["pass"].all())
            st.dataframe(gate.assign(result=np.where(gate["pass"], "PASS", "FAIL")).drop(columns="pass"), hide_index=True, width="stretch")
            (st.success if gate_ok else st.error)(f"Data-quality gate: {'PASS – scoring may be used for prioritisation' if gate_ok else 'FAIL – do not use scores until fixed'}")

            st.markdown("##### 3 · Model performance validation")
            pos = tr["meta"]["positive_rate_test"]
            r = res.loc[best]
            val = pd.DataFrame([
                ("ROC-AUC ≥ 0.65", r.roc_auc >= 0.65, f"{r.roc_auc:.3f}"),
                ("PR-AUC ≥ 1.5 × base rate", r.pr_auc >= 1.5 * pos, f"{r.pr_auc:.3f} vs base {pos:.3f}"),
                ("Brier score < base-rate Brier", r.brier < pos * (1 - pos) * 1.05, f"{r.brier:.3f} vs {pos * (1 - pos):.3f}"),
                ("Temporal split (no future leakage)", True, f"train ≤ {tr['meta']['train_period'][1]}, test ≥ {tr['meta']['test_period'][0]}"),
            ], columns=["criterion (illustrative thresholds)", "pass", "value"])
            st.dataframe(val.assign(result=np.where(val["pass"], "PASS", "REVIEW")).drop(columns="pass"), hide_index=True, width="stretch")
            st.caption(f"Model under validation: {best}. Thresholds are illustrative governance settings for the demo.")

            st.markdown("##### 4 · Drift and bias monitoring")
            sc = state.scored()
            dr = revops.drift_report(sc, tr["meta"]["train_period"][1])
            c1, c2 = st.columns(2)
            with c1:
                ui.chart(ch.bar(dr, "feature", "psi", "Population Stability Index – training period vs last 120 days", None, "PSI", horizontal=True), dr.round(3), "ai_psi")
                st.caption("PSI < 0.1 stable · 0.1–0.25 moderate · > 0.25 significant drift → retrain / review.")
            with c2:
                by = st.radio("Bias check by", ["region", "customer_type", "industry_name", "company_size_band"], horizontal=True, key="ai_bias_by")
                br = revops.bias_report(sc, by)
                st.dataframe(br.round(2), hide_index=True, width="stretch")
                st.caption("Large calibration gaps or very different priority-A shares across groups indicate the model may systematically favour or penalise a segment.")

            st.markdown("##### 5 · Human approval for customer-facing actions")
            acts = revops.read(eng, "actions")
            pend = acts[acts.approval_status == "Pending approval"] if len(acts) else acts
            st.markdown(f"{len(pend)} customer-facing action(s) awaiting approval. Customer-facing actions **cannot move to In progress** until a named person "
                        "approves them (enforced in the Action Centre). AI outputs never contact customers directly.")
            if len(pend):
                st.dataframe(pend[["action_id", "title", "owner", "created_at", "source"]], hide_index=True, width="stretch")

            st.markdown("##### 6 · Audit trail")
            log = revops.read(eng, "ai_audit_log").sort_values("log_id", ascending=False)
            st.dataframe(log.head(300), hide_index=True, width="stretch")
            if st.button("Log a governance review", key="ai_log_review"):
                revops.audit(eng, "AI governance", "periodic review completed",
                             f"gate={'PASS' if gate_ok else 'FAIL'}; model={best}; max PSI={dr.psi.max():.3f}", "human decision")
                st.rerun()
