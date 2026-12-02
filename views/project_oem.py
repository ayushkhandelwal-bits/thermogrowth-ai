"""View: project oem (sections: Project pipeline, Forecast scenarios, Project intelligence alerts).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import streamlit as st
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from src import analytics as an
from src import forecasting as fc

SECTIONS = ['Project pipeline', 'Forecast scenarios', 'Project intelligence alerts']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    ui.tags("Simulated", "Model predictions")
    as_of = m["orders"].order_date.max()
    allp = fd["opps_all_dates"]
    p = allp[allp.business_type == "Project/OEM"].copy()
    if p.empty:
        ui.empty_state()
        return
    openp = p[p.outcome == "Open"].copy()
    dec = p[p.outcome.isin(["Won", "Lost"])]
    openp["days_in_current_stage"] = openp.opportunity_id.map(
        m["stage_history"][m["stage_history"].exited_date.isna()].set_index("opportunity_id").entered_date).pipe(lambda s: (as_of - s).dt.days)
    openp["days_since_activity"] = (as_of - openp.last_activity_date).dt.days
    openp["overdue"] = openp.expected_close_date < as_of
    ui.kpi_row([
        ("Open project value", inr(openp.opportunity_value.sum())),
        ("Weighted pipeline", inr(openp.weighted_value.sum()), "Σ value × stage probability. Planning estimate – NOT guaranteed revenue."),
        ("Project win rate", pct(an.safe_div(dec.won.sum(), len(dec)) * 100), "Won / decided Project/OEM opportunities"),
        ("Overdue opportunities", f"{int(openp.overdue.sum())} · {inr(openp[openp.overdue].opportunity_value.sum())}"),
        ("High-value pending quotations", num(((openp.stage.isin(["Quotation Submitted", "Negotiation"])) & (openp.opportunity_value >= openp.opportunity_value.quantile(0.75))).sum())),
    ])
    if 'Project pipeline' in slots:
        with slots['Project pipeline']:
            c1, c2 = st.columns(2)
            with c1:
                sd = openp.groupby("stage").agg(projects=("opportunity_id", "count"), value=("opportunity_value", "sum")).reindex(an.STAGES[1:6]).dropna().reset_index()
                ui.chart(ch.bar(sd, "stage", "value", "Open project value by stage", None, "₹"), sd, "po_stage")
            with c2:
                openp["close_month"] = openp.expected_close_date.where(~openp.overdue, as_of + pd.Timedelta(days=15)).dt.to_period("M").dt.to_timestamp()
                em = openp.groupby("close_month").agg(projects=("opportunity_id", "count"), value=("opportunity_value", "sum"), weighted=("weighted_value", "sum")).reset_index()
                ui.chart(ch.grouped_bar(em, "close_month", ["value", "weighted"], "Expected monthly closures (overdue rolled into next month)", "Month", "₹",
                                        names=["Unweighted value", "Weighted value"]), em, "po_close")
            table = openp[["opportunity_id", "project_name", "customer_name", "industry_name", "product_name", "opportunity_value", "technical_spec_status",
                           "vendor_registration_status", "stage", "days_in_current_stage", "expected_close_date", "salesperson_name", "competitor",
                           "days_since_activity"]].sort_values("opportunity_value", ascending=False)
            qs = m["quotations"].set_index("opportunity_id").quotation_status
            table.insert(9, "quotation_status", table.opportunity_id.map(qs).fillna("Not quoted"))
            st.dataframe(table, hide_index=True, width="stretch",
                         column_config={"opportunity_value": st.column_config.NumberColumn("Estimated value", format="₹%.0f"),
                                        "expected_close_date": st.column_config.DateColumn()})
            closed = p[p.outcome != "Open"][["opportunity_id", "project_name", "customer_name", "opportunity_value", "outcome", "lost_reason", "competitor", "actual_close_date"]]
            with st.expander(f"Closed projects ({len(closed)})"):
                st.dataframe(closed, hide_index=True, width="stretch")
    if 'Forecast scenarios' in slots:
        with slots['Forecast scenarios']:
            st.markdown("Three views of what the open Project/OEM pipeline may yield. **These are planning estimates, not guaranteed revenue.**")
            hw = fc.historical_win_rate_by_stage(p)
            probs = None
            try:
                sc = state.scored()
                probs = sc.set_index("lead_id").conversion_probability
            except Exception:
                pass
            pf = fc.pipeline_forecast(p, hw, probs, as_of)
            if pf.empty:
                ui.empty_state("No open project opportunities.")
            else:
                names = {"stage_probability": "Stage probability (CRM default)", "historical_rate": "Historical win rate by stage", "model_based": "Lead-scoring model probability"}
                ui.kpi_row([(names[c], inr(pf[c].sum())) for c in pf.columns], cols=len(pf.columns))
                d = pf.reset_index().rename(columns=names)
                ui.chart(ch.grouped_bar(d, "close_month", list(names[c] for c in pf.columns), "Expected value by close month under three probability bases",
                                        "Month", "₹"), d, "po_fc")
                st.dataframe(hw.rename("P(win | reached stage)").to_frame().round(3), width="stretch")
                st.caption("Historical rates are estimated on decided Project/OEM opportunities. The model-based view uses the lead-scoring probability (won within 180 days), "
                           "which is conservative for long projects. Differences between the three bases indicate forecast uncertainty.")
    if 'Project intelligence alerts' in slots:
        with slots['Project intelligence alerts']:
            st_eval = openp[(openp.stage == "Technical Evaluation") & (openp.days_in_current_stage > max(60, m["stage_history"].query("stage=='Technical Evaluation'").pipe(lambda h: (h.exited_date - h.entered_date).dt.days.median() * 1.5)))]
            no_quote = openp[openp.stage.isin(["Technical Evaluation", "Technical Discussion"]) & (openp.days_in_current_stage > 45)]
            low_eng = openp[(openp.opportunity_value >= openp.opportunity_value.quantile(0.6)) & (openp.days_since_activity > 30)]
            near = openp[(openp.expected_close_date >= as_of) & (openp.expected_close_date <= as_of + pd.Timedelta(days=45))]
            missing = openp[(openp.technical_spec_status != "Complete") | (openp.vendor_registration_status != "Registered")]
            alerts = [("Stuck in technical evaluation", st_eval, "Escalate with customer engineering; agree an evaluation plan and dates"),
                      ("Delayed quotation (no quote after 45+ days in technical stages)", no_quote, "Confirm missing inputs; issue budgetary quote"),
                      ("High-value, low engagement (no activity >30 days)", low_eng, "Schedule senior visit / technical presentation"),
                      ("Approaching expected close (≤45 days)", near, "Confirm PO timeline, approvals and commercial terms"),
                      ("Missing technical information or vendor registration", missing, "Complete spec sheet / start vendor registration")]
            cols = st.columns(len(alerts))
            for col, (name, d, _) in zip(cols, alerts):
                col.metric(name, f"{len(d)}", inr(d.opportunity_value.sum()), delta_color="off", border=True)
            for name, d, act in alerts:
                with st.expander(f"{name} — {len(d)} projects · suggested action: {act}"):
                    st.dataframe(d[["opportunity_id", "project_name", "customer_name", "stage", "opportunity_value", "days_in_current_stage", "days_since_activity",
                                    "expected_close_date", "technical_spec_status", "vendor_registration_status", "salesperson_name"]],
                                 hide_index=True, width="stretch")
