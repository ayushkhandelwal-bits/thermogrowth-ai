"""View: action centre (sections: Action register, Update & measure, Create action, Suggested from insights).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
from datetime import date, datetime, timedelta
import numpy as np
import pandas as pd
import streamlit as st
from components import actions_ui, state, ui
from components import charts as ch
from components.ui import num
from database import db_manager as db
from src import revops

SECTIONS = ['Action register', 'Update & measure', 'Create action', 'Suggested from insights']


def render(slots: dict | None = None):
    slots = slots or {}
    actions_ui.show_toast()
    eng = db.get_engine()
    acts = revops.read(eng, "actions")
    snap = state.snapshot()
    today = pd.Timestamp(date.today())
    if len(acts):
        acts["deadline_dt"] = pd.to_datetime(acts.deadline, errors="coerce")
        open_ = acts[~acts.status.isin(["Done", "Cancelled"])]
        ui.kpi_row([("Open actions", num(len(open_))), ("Overdue", num((open_.deadline_dt < today).sum())),
                    ("Awaiting approval", num((acts.approval_status == "Pending approval").sum())),
                    ("Completed", num((acts.status == "Done").sum())),
                    ("High priority open", num((open_.priority == "High").sum()))])
    if 'Action register' in slots:
        with slots['Action register']:
            if acts.empty:
                st.info("No actions yet. Create one from the 'Suggested from insights' tab or from any insight card (Executive, Cadence, Governance).")
            else:
                c1, c2, c3 = st.columns(3)
                fs = c1.multiselect("Status", revops.ACTION_STATUSES, default=["Proposed", "Approved", "In progress"], key="ac_fs")
                ff = c2.multiselect("Function", revops.FUNCTIONS, key="ac_ff")
                fp = c3.multiselect("Priority", ["High", "Medium", "Low"], key="ac_fp")
                v = acts[acts.status.isin(fs or revops.ACTION_STATUSES)]
                if ff:
                    v = v[v.responsible_function.isin(ff)]
                if fp:
                    v = v[v.priority.isin(fp)]
                v = v.assign(current_value=v.metric_key.map(lambda k: snap.get(k) if isinstance(k, str) else np.nan),
                             overdue=(v.deadline_dt < today) & ~v.status.isin(["Done", "Cancelled"]))
                st.dataframe(v[["action_id", "title", "responsible_function", "owner", "priority", "deadline", "overdue", "status", "progress_pct",
                                "approval_status", "metric_key", "baseline_value", "current_value", "latest_value", "expected_impact", "source"]],
                             hide_index=True, width="stretch",
                             column_config={"progress_pct": st.column_config.ProgressColumn("Progress", min_value=0, max_value=100, format="%d%%")})
                st.download_button("Export actions (CSV)", acts.to_csv(index=False).encode(), "actions.csv", "text/csv", key="ac_exp")
                g = acts.groupby(["responsible_function", "status"]).size().reset_index(name="actions")
                ui.chart(ch.bar(g, "responsible_function", "actions", "Actions by function and status", None, "Actions", color="status"), g, "ac_g")
    if 'Update & measure' in slots:
        with slots['Update & measure']:
            if acts.empty:
                st.info("No actions to update.")
            else:
                aid = st.selectbox("Action", acts.action_id, format_func=lambda x: f"#{x} · {acts.set_index('action_id').title[x]}", key="ac_sel")
                a = acts.set_index("action_id").loc[aid]
                c1, c2 = st.columns([3, 2])
                with c1:
                    st.markdown(f"**Problem & evidence:** {a.problem}  \n**Root cause:** {a.root_cause}  \n**Intervention:** {a.intervention}  \n"
                                f"**Expected impact:** {a.expected_impact}  \n**Source:** {a.source}")
                    if int(a.customer_facing or 0):
                        st.warning("Customer-facing action – a human approval is required before it can move to *In progress* (AI governance).")
                with c2:
                    mk = a.metric_key if isinstance(a.metric_key, str) else None
                    if mk:
                        label, direction = revops.METRICS.get(mk, (mk, "higher"))
                        cur = snap.get(mk)
                        st.markdown(f"**Before → after: {label}**")
                        cc = st.columns(3)
                        cc[0].metric("Baseline (at creation)", f"{a.baseline_value:,.1f}" if pd.notna(a.baseline_value) else "—", border=True)
                        cc[1].metric("Current (live data)", f"{cur:,.1f}" if cur == cur and cur is not None else "—", border=True)
                        manual = a.latest_value
                        cc[2].metric("Recorded measurement", f"{manual:,.1f}" if pd.notna(manual) else "—",
                                     help=f"Measured at {a.latest_measured_at}" if pd.notna(manual) else None, border=True)
                        if pd.notna(a.baseline_value) and cur == cur and cur is not None:
                            better = (cur - a.baseline_value) * (1 if direction == "higher" else -1)
                            st.caption(f"Change vs baseline: {cur - a.baseline_value:+,.1f} ({'improved' if better > 0 else 'no improvement yet' if better == 0 else 'worse'}). "
                                       "In the demo the simulated data is static unless you edit records, so live values change only after data updates.")
                with st.form("ac_update"):
                    c1, c2, c3, c4 = st.columns(4)
                    status = c1.selectbox("Status", revops.ACTION_STATUSES, index=revops.ACTION_STATUSES.index(a.status), key="ac_u_status")
                    prog = c2.slider("Progress %", 0, 100, int(a.progress_pct or 0), 5, key="ac_u_prog")
                    owner = c3.text_input("Owner", a.owner or "", key="ac_u_owner")
                    dl = c4.date_input("Deadline", pd.to_datetime(a.deadline).date() if pd.notna(a.deadline_dt) else date.today(), key="ac_u_dl")
                    c1, c2, c3 = st.columns(3)
                    meas = c1.number_input("Record measurement (metric value)", value=float(a.latest_value) if pd.notna(a.latest_value) else 0.0, key="ac_u_meas")
                    rec = c2.checkbox("Save this measurement", key="ac_u_rec")
                    appr = c3.selectbox("Approval", ["Not required", "Pending approval", "Approved", "Rejected"],
                                        index=["Not required", "Pending approval", "Approved", "Rejected"].index(a.approval_status or "Not required"), key="ac_u_appr")
                    notes = st.text_area("Outcome / progress notes", a.outcome_notes or "", key="ac_u_notes")
                    approver = st.text_input("Approver name (required to approve)", a.approved_by or "", key="ac_u_approver")
                    if st.form_submit_button("Save update", type="primary"):
                        ch_ = dict(status=status, progress_pct=float(prog), owner=owner, deadline=str(dl), outcome_notes=notes, approval_status=appr)
                        if appr == "Approved" and a.approval_status != "Approved":
                            if not approver.strip():
                                st.error("Enter the approver's name.")
                                return
                            ch_.update(approved_by=approver, approved_at=datetime.now().isoformat(timespec="seconds"))
                        if rec:
                            ch_.update(latest_value=float(meas), latest_measured_at=datetime.now().isoformat(timespec="seconds"))
                        if status == "Done":
                            ch_["progress_pct"] = 100.0
                        try:
                            revops.update_action(eng, int(aid), ch_, note="UI update")
                            db.bump_version()
                            st.success("Saved.")
                            st.rerun()
                        except PermissionError as e:
                            st.error(str(e))
                log = revops.read(eng, "action_updates")
                st.markdown("Audit trail")
                st.dataframe(log[log.action_id == aid].sort_values("update_id", ascending=False), hide_index=True, width="stretch")
    if 'Create action' in slots:
        with slots['Create action']:
            with st.form("ac_new"):
                title = st.text_input("Title *", key="ac_n_title")
                c1, c2 = st.columns(2)
                problem = c1.text_area("Identified problem & evidence", key="ac_n_prob")
                root = c2.text_area("Root cause", key="ac_n_root")
                interv = st.text_area("Recommended intervention", key="ac_n_int")
                c1, c2, c3, c4 = st.columns(4)
                func = c1.selectbox("Responsible function", revops.FUNCTIONS, key="ac_n_func")
                owner = c2.text_input("Owner", key="ac_n_owner")
                prio = c3.selectbox("Priority", ["High", "Medium", "Low"], key="ac_n_prio")
                dl = c4.date_input("Deadline", date.today() + timedelta(days=30), key="ac_n_dl")
                c1, c2, c3 = st.columns(3)
                mk = c1.selectbox("Success metric", list(revops.METRICS), format_func=lambda k: revops.METRICS[k][0], key="ac_n_mk")
                tgt = c2.number_input("Target value", value=0.0, key="ac_n_tgt")
                cf = c3.checkbox("Customer-facing (requires human approval)", key="ac_n_cf")
                impact = st.text_input("Expected business impact", key="ac_n_imp")
                if st.form_submit_button("Create action", type="primary"):
                    if not title.strip():
                        st.error("Title is required.")
                    else:
                        base = snap.get(mk)
                        aid = revops.create_action(eng, source="Manual", title=title, problem=problem, evidence=problem, root_cause=root,
                                                   intervention=interv, responsible_function=func, owner=owner, priority=prio, deadline=str(dl),
                                                   expected_impact=impact, metric_key=mk, target_value=tgt or None,
                                                   baseline_value=None if base is None or base != base else float(base), customer_facing=int(cf))
                        db.bump_version()
                        st.success(f"Action #{aid} created.")
                        st.rerun()
    if 'Suggested from insights' in slots:
        with slots['Suggested from insights']:
            m = state.model()
            from src import analytics as an

            f_all = an.Filters(date_from=m["orders"].order_date.min(), date_to=m["orders"].order_date.max())
            ins = revops.structured_insights(m, state.lifecycle(), state.sla()[0], state.risk(), state.mro_pred(), state.forecast_accuracy(),
                                             an.channel_performance(an.filtered(m, f_all), m))
            for i, x in enumerate(ins):
                actions_ui.insight_card(x, "Action Centre › suggestions", f"ac_sugg_{i}")
