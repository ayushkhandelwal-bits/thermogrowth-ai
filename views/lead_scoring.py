"""View: lead scoring (sections: Lead workbench, Model performance & explainability, Assignment).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
from datetime import date
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from database import db_manager as db
from src import analytics as an
from src import lead_scoring as ls

SECTIONS = ['Lead workbench', 'Model performance & explainability', 'Assignment']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    tr = state.trained()
    if tr["best"] is None:
        st.error("Not enough labelled history to train the model.")
        return
    if 'Lead workbench' in slots:
        with slots['Lead workbench']:
            ui.tags("Simulated", "Model predictions")
            model_name = st.selectbox("Scoring model", list(tr["fitted"]), index=list(tr["fitted"]).index(tr["best"]), key="ls_model",
                                      help="Defaults to the model with the best hold-out ROC-AUC.")
            sc = state.scored(model_name)
            sc = sc[sc.lead_id.isin(fd["leads"].lead_id)]
            c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
            q = c1.text_input("Search customer / lead id", key="ls_q")
            stat = c2.multiselect("Qualification status", ["Qualified", "Pending", "Disqualified"], key="ls_stat")
            pri = c3.multiselect("ML priority", ["A – Act now", "B – Nurture actively", "C – Low touch"], key="ls_pri")
            open_only = c4.toggle("Open leads only", value=False, key="ls_open", help="Exclude leads already won/lost or disqualified")
            v = sc.copy()
            if q:
                v = v[v.customer_name.str.contains(q, case=False, na=False) | v.lead_id.str.contains(q, case=False)]
            if stat:
                v = v[v.qualification_status.isin(stat)]
            if pri:
                v = v[v.ml_priority.isin(pri)]
            if open_only:
                v = v[~v.opportunity_outcome.isin(["Won", "Lost"]) & (v.qualification_status != "Disqualified")]
            ui.kpi_row([("Leads shown", num(len(v))), ("A – Act now", num((v.ml_priority == "A – Act now").sum())),
                        ("Avg model probability", pct(v.conversion_probability.mean() * 100)), ("Avg manual priority score", num(v.lead_score.mean(), 0)),
                        ("Pipeline value (est.)", inr(v.estimated_value.sum()))])
            st.caption("**Model probability** = ML-estimated P(won opportunity within 180 days), learned from history. **Manual priority score** (0–100) = "
                       "transparent rule-based points for urgency, timeline, value and channel. They are deliberately kept separate.")
            cols = ["lead_id", "enquiry_date", "customer_name", "industry_name", "region", "product_name", "source_channel", "business_type",
                    "estimated_value", "urgency", "qualification_status", "conversion_status", "assigned_salesperson_id", "lead_score",
                    "conversion_probability", "ml_priority", "positive_factors", "negative_factors", "recommended_action"]
            st.dataframe(v[cols].sort_values("conversion_probability", ascending=False).head(500), hide_index=True, width="stretch",
                         column_config={"conversion_probability": st.column_config.ProgressColumn("Model probability", min_value=0, max_value=1, format="%.2f"),
                                        "lead_score": st.column_config.NumberColumn("Manual score"),
                                        "estimated_value": st.column_config.NumberColumn(format="₹%.0f"),
                                        "enquiry_date": st.column_config.DateColumn()})
            st.download_button("Download scored leads (CSV)", v[cols].to_csv(index=False).encode(), "scored_leads.csv", "text/csv")

            st.markdown("##### Update a lead")
            lid = st.selectbox("Lead", v.sort_values("conversion_probability", ascending=False).lead_id.head(300), key="ls_edit_id") if len(v) else None
            if lid:
                row = sc.set_index("lead_id").loc[lid]
                st.markdown(f"**{row.customer_name}** · {row.product_name} · {row.enquiry_type} · {inr(row.estimated_value)} · "
                            f"model probability **{row.conversion_probability:.0%}** · next action: _{row.recommended_action}_")
                reps = m["sales_team"]
                with st.form("ls_form"):
                    c1, c2 = st.columns(2)
                    new_status = c1.selectbox("Qualification status", ["Qualified", "Pending", "Disqualified"],
                                              index=["Qualified", "Pending", "Disqualified"].index(row.qualification_status), key="ls_f_status")
                    rep_ids = reps.salesperson_id.tolist()
                    new_rep = c2.selectbox("Assigned sales rep", rep_ids, index=rep_ids.index(row.assigned_salesperson_id) if row.assigned_salesperson_id in rep_ids else 0,
                                           format_func=lambda x: f"{x} – {reps.set_index('salesperson_id').salesperson_name[x]}", key="ls_f_rep")
                    st.markdown("Record a follow-up activity (optional)")
                    c1, c2, c3 = st.columns(3)
                    itype = c1.selectbox("Activity", ["—", "Phone call", "Email", "Site visit", "Technical meeting", "Video call"], key="ls_f_it")
                    outcome = c2.selectbox("Outcome", ["Positive", "Neutral", "Negative", "No response"], key="ls_f_out")
                    fdate = c3.date_input("Follow-up date", value=date.today(), key="ls_f_fd")
                    note = st.text_input("Next action / note", key="ls_f_note")
                    if st.form_submit_button("Save changes", type="primary"):
                        changes = {}
                        if new_status != row.qualification_status:
                            changes["qualification_status"] = new_status
                        if new_rep != row.assigned_salesperson_id:
                            changes["assigned_salesperson_id"] = new_rep
                        if changes:
                            db.update_record("leads", "lead_id", lid, changes)
                        if itype != "—":
                            db.insert_interaction(dict(customer_id=row.customer_id, lead_id=lid, opportunity_id=None, salesperson_id=new_rep,
                                                       interaction_date=str(date.today()), interaction_type=itype, discussion_topic="Lead follow-up",
                                                       outcome=outcome, next_action=note or "Follow up", followup_date=str(fdate)))
                        if changes or itype != "—":
                            st.success("Saved to database. Dashboards refresh automatically (data version bumped).")
                            st.rerun()
                        else:
                            st.info("No changes to save.")
                hist = m["interactions"][m["interactions"].lead_id == lid].sort_values("interaction_date", ascending=False)
                st.markdown("Lead history")
                st.dataframe(hist[["interaction_id", "interaction_date", "interaction_type", "discussion_topic", "outcome", "next_action", "followup_date",
                                   "salesperson_name"]], hide_index=True, width="stretch")
    if 'Model performance & explainability' in slots:
        with slots['Model performance & explainability']:
            ui.tags("Model predictions")
            meta = tr["meta"]
            st.markdown(f"**Target:** {meta['target']}. **Split:** temporal – train {meta['train_period'][0]} → {meta['train_period'][1]} "
                        f"({meta['train_rows']} leads), test {meta['test_period'][0]} → {meta['test_period'][1]} ({meta['test_rows']} leads). "
                        f"{meta['excluded_unmatured']} recent leads whose 180-day outcome is not yet known are excluded from training/evaluation (but scored). "
                        "Features are known at enquiry time only – no quotation, order or stage information (prevents leakage).")
            res = tr["results"].copy()
            st.dataframe(res.round(3), hide_index=True, width="stretch")
            st.caption(f"Positive rate: train {meta['positive_rate_train']:.1%}, test {meta['positive_rate_test']:.1%}. "
                       "Classification metrics use a 0.5 threshold on class-balanced models; PR-AUC is more informative than accuracy for imbalanced targets. "
                       "Brier score measures calibration (lower is better).")
            c1, c2 = st.columns(2)
            with c1:
                fig = go.Figure()
                fig.add_scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(dash="dot", color="#94A3B8"), name="Perfect calibration")
                for name, cv in tr["curves"].items():
                    if cv["calib"][0]:
                        fig.add_scatter(x=cv["calib"][0], y=cv["calib"][1], mode="lines+markers", name=name)
                ui.chart(ch.style(fig, "Calibration (test set)", "Mean predicted probability", "Observed conversion rate"), None, "ls_cal")
            with c2:
                mname = st.selectbox("Confusion matrix for", list(tr["curves"]), key="ls_cm")
                cm = np.array(tr["curves"][mname]["cm"])
                fig = go.Figure(go.Heatmap(z=cm, x=["Pred: not won", "Pred: won"], y=["Actual: not won", "Actual: won"], colorscale="Teal",
                                           texttemplate="%{z}", showscale=False))
                ui.chart(ch.style(fig, f"Confusion matrix – {mname}", None, None, legend=False), None, "ls_cmx")
            st.markdown("##### What drives the score?")
            expl_model = st.session_state.get("ls_model", tr["best"])
            _ = state.scored(expl_model)
            gi = tr.get("global_importance", {}).get(expl_model)
            if gi is not None:
                d = gi.head(15).reset_index()
                d.columns = ["feature", "mean_abs_contribution"]
                ui.chart(ch.bar(d, "feature", "mean_abs_contribution", f"Global feature importance – {expl_model} ({tr.get('explain_method', {}).get(expl_model, '')})",
                                None, "Mean |contribution|", horizontal=True, height=480), d, "ls_imp")
            st.caption("Per-lead positive/negative factors in the workbench come from the same explanation method. Associations are not causal.")
    if 'Assignment' in slots:
        with slots['Assignment']:
            ui.tags("Model predictions")
            st.markdown("Configurable assignment logic. Suggestions are **never applied automatically** – select rows and click *Apply*.")
            c1, c2, c3, c4 = st.columns(4)
            w = dict(region=c1.slider("Region match", 0.0, 3.0, 2.0, 0.5, key="as_r"), specialisation=c2.slider("Product specialisation", 0.0, 3.0, 1.5, 0.5, key="as_s"),
                     workload=c3.slider("Workload penalty", 0.0, 3.0, 1.0, 0.5, key="as_w"), priority=c4.slider("Priority × specialist", 0.0, 3.0, 1.0, 0.5, key="as_p"))
            sc = state.scored(st.session_state.get("ls_model"))
            pend = sc[(sc.lead_id.isin(fd["leads"].lead_id)) & (sc.qualification_status.isin(["Pending", "Qualified"])) & (sc.has_opportunity == 0)]
            pend = pend.sort_values("conversion_probability", ascending=False).head(60)
            if pend.empty:
                ui.empty_state("No open unconverted leads in the selection.")
            else:
                sug = ls.assignment_suggestions(pend, m["sales_team"], w)
                sug = sug.merge(pend[["lead_id", "customer_name", "region", "vertical", "conversion_probability"]], on="lead_id")
                sug.insert(0, "apply", False)
                ed = st.data_editor(sug, hide_index=True, width="stretch", key="as_editor",
                                    disabled=[c for c in sug.columns if c != "apply"],
                                    column_config={"apply": st.column_config.CheckboxColumn("Apply?")})
                chosen = ed[ed["apply"].astype(bool) & ed["change"].astype(bool)]
                if st.button(f"Apply {len(chosen)} selected reassignment(s)", type="primary", disabled=chosen.empty, key="as_apply"):
                    for _, r in chosen.iterrows():
                        db.update_record("leads", "lead_id", r.lead_id, {"assigned_salesperson_id": r.suggested_rep})
                    st.success(f"Reassigned {len(chosen)} lead(s).")
                    st.rerun()
                load = sc[sc.lead_id.isin(fd["leads"].lead_id)].groupby("assigned_salesperson_id").size().reset_index(name="leads")
                ui.chart(ch.bar(load, "assigned_salesperson_id", "leads", "Current lead workload by rep", "Sales rep", "Leads"), load, "as_load")
