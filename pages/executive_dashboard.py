import numpy as np
import pandas as pd
import streamlit as st

from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from components import actions_ui
from src import ai_engine, analytics as an
from src import revops

m = state.model()
f = state.filters()
fd = an.filtered(m, f)
ui.header("Executive Command Centre", "Marketing → enquiries → pipeline → orders → revenue, in one view", f.describe())

if fd["orders"].empty and fd["leads"].empty:
    ui.empty_state()
    st.stop()

actions_ui.show_toast()
k = an.kpis(fd, m, f)
D = an.KPI_DEFINITIONS

# ---------------- RevOps priority metrics
st.markdown("#### RevOps priority metrics")
lc_f = an.apply(state.lifecycle(), f, "enquiry_date")
gov = revops.funnel_counts(lc_f)
sla_sum, _ = state.sla()
risk = state.risk()
fa = state.forecast_accuracy()
acts = revops.read(state.engine(), "actions")
open_acts = acts[~acts.status.isin(["Done", "Cancelled"])] if len(acts) else acts
vel = an.pipeline_velocity(pd.concat([fd["opps"][fd["opps"].outcome != "Open"], fd["opps_all_dates"][fd["opps_all_dates"].outcome == "Open"]]).drop_duplicates("opportunity_id"))
mql_f = lc_f[lc_f.is_mql == 1]
op_all = m["opportunities"]
qual_pipe = op_all[(op_all.outcome == "Open") & op_all.stage.isin(["Technical Discussion", "Technical Evaluation", "Quotation Submitted", "Negotiation"])].opportunity_value.sum()
tg = revops.read(state.engine(), "revenue_targets")
cur_q = str(state.as_of().to_period("Q"))
q_target = tg.set_index("quarter").revenue_target.get(cur_q, np.nan) if len(tg) else np.nan
q_actual = m["orders"][m["orders"].order_date.dt.to_period("Q").astype(str) == cur_q].revenue.sum()
remaining = max(q_target - q_actual, 0) if q_target == q_target else np.nan
stage_str = "/".join(f"{r.conversion_from_previous_pct:.0f}" for r in gov.iloc[1:].itertuples()) + " %"
ui.kpi_row([
    ("1 · Stage conversion", stage_str, "Lead→MQL→SAL→SQL→Opportunity→Won conversion (governed definitions, current filters)"),
    ("2 · Speed to lead", f"{mql_f.first_response_hours.median():.1f} h" if len(mql_f) else "—", "Median first sales response to MQLs"),
    ("3 · Pipeline velocity", inr(vel["velocity_per_day"]) + "/day", D["Pipeline velocity"][0]),
    ("4 · CAC", inr(k["CAC"]), D["CAC"][0]),
    ("5 · Forecast accuracy", pct(fa.get("accuracy_pct"), 0), f"Hold-out {fa.get('months', '')}, model {fa.get('model', '')}"),
    ("SLA compliance", pct(revops.overall_sla_compliance(sla_sum), 0), "All active SLAs (illustrative thresholds)"),
    ("Pipeline coverage", f"{qual_pipe / remaining:.1f}×" if remaining and remaining == remaining and remaining > 0 else "—",
     f"Qualified open pipeline ÷ remaining {cur_q} target (illustrative target). 3–4× is only an illustrative benchmark."),
    ("Deals at risk (high)", num((risk.risk_level == "High").sum()) if len(risk) else "0", "Rule-based deal-risk score ≥ 50"),
    ("Unresolved actions", num(len(open_acts)), "Open items in the Action Centre", f"{int((pd.to_datetime(open_acts.deadline, errors='coerce') < pd.Timestamp.today()).sum()) if len(open_acts) else 0} overdue"),
    ("Open SLA breaches", num(sla_sum.open_overdue.sum() if len(sla_sum) else 0), "Items breaching an SLA right now"),
])
with st.expander("Decision insights – Observation → Diagnosis → Decision → Owner → Outcome → Measurement", expanded=True):
    for i, x in enumerate(revops.structured_insights(m, lc_f, sla_sum, risk, state.mro_pred(), fa, an.channel_performance(fd, m))[:4]):
        actions_ui.insight_card(x, "Executive Command Centre", f"exec_ins_{i}")
st.markdown("#### Commercial performance")
ui.kpi_row([
    ("Total revenue", inr(k["Total revenue"]), D["Total revenue"][0]),
    ("Gross profit", inr(k["Gross profit"]), D["Gross profit"][0], f"{pct(k['Gross margin'])} margin"),
    ("Marketing expenditure", inr(k["Marketing expenditure"]), D["Marketing expenditure"][0]),
    ("Total enquiries", num(k["Total enquiries"]), D["Total enquiries"][0]),
    ("Qualified leads", num(k["Qualified leads"]), D["Qualified leads"][0], f"{pct(k['Qualified lead rate'])} of enquiries"),
    ("Open pipeline", inr(k["Open pipeline"]), D["Open pipeline"][0], f"{inr(k['Weighted pipeline'])} weighted"),
    ("Quotation value", inr(k["Quotation value"]), D["Quotation value"][0]),
    ("Orders won", num(k["Orders won"]), D["Orders won"][0]),
    ("Lead-to-order conversion", pct(k["Lead-to-order conversion"]), D["Lead-to-order conversion"][0] + " Denominator: " + D["Lead-to-order conversion"][1]),
    ("Average order value", inr(k["Average order value"]), D["Average order value"][0]),
])

st.markdown("#### Management insights")
ins = ai_engine.management_insights(fd, m, f)
for s in ins:
    ui.insight(s)
with st.expander("Methodology & supporting figures"):
    st.markdown("""Insights are generated deterministically from the filtered records: the selected period is split into two equal
halves and totals / rates are compared per vertical; win rate and loss reasons are computed on decided opportunities
(Won + Lost) created in the period; gross margin trend compares the first and last three months. No text is hard-coded
to specific numbers – changing filters or regenerating data changes the insights.""")
    pv = an.period_compare(fd["orders"], "order_date", "revenue", f, "vertical")
    st.dataframe(pv.round(1), hide_index=True, width="stretch")

o, l = fd["orders"], fd["leads"]
c1, c2 = st.columns(2)
with c1:
    mr = o.groupby(["month", "business_type"]).revenue.sum().reset_index()
    fig = ch.bar(mr, "month", "revenue", "Monthly revenue by revenue engine", "Month", "Revenue (₹)", color="business_type",
                 color_map={"Project/OEM": "#1E3A5F", "MRO": "#0F766E"})
    tot = o.groupby("month").revenue.sum().reset_index()
    fig.add_scatter(x=tot.month, y=tot.revenue, mode="lines+markers", name="Total", line=dict(color="#B7791F"))
    ui.chart(fig, tot, "exec_rev_trend")
with c2:
    vr = o.groupby("vertical").agg(revenue=("revenue", "sum"), gross_profit=("gross_profit", "sum")).reset_index()
    ui.chart(ch.bar(vr, "vertical", "revenue", "Revenue by product vertical", None, "Revenue (₹)", color="vertical"), vr, "exec_vert")

c1, c2 = st.columns(2)
with c1:
    ir = o.groupby("industry_name").revenue.sum().reset_index()
    ui.chart(ch.bar(ir, "industry_name", "revenue", "Revenue by industry", "Industry", "Revenue (₹)", horizontal=True, height=460), ir, "exec_ind")
with c2:
    sp = fd["campaigns"].assign(month=lambda d: d.campaign_start_date.dt.to_period("M").dt.to_timestamp()).groupby("month").actual_spend.sum()
    mk_rev = o[o.source_channel != an.NO_CAMPAIGN].groupby("month").revenue.sum()
    mv = pd.DataFrame({"marketing_spend": sp, "marketing_sourced_revenue": mk_rev}).fillna(0).reset_index().rename(columns={"index": "month"})
    fig = ch.grouped_bar(mv, "month", ["marketing_spend", "marketing_sourced_revenue"], "Marketing expenditure vs marketing-sourced revenue",
                         "Month", "₹", names=["Marketing spend", "Marketing-sourced revenue"], height=460)
    ui.chart(fig, mv, "exec_mkt", caption="Marketing-sourced = orders whose opportunity originated from a campaign lead (not incremental revenue).")

c1, c2 = st.columns(2)
with c1:
    fn = an.lead_funnel(l, m["opportunities"])
    ui.chart(ch.funnel(fn.stage, fn["count"], "Lead funnel (enquiries in period)"), fn, "exec_funnel")
with c2:
    bt = o.groupby("business_type").revenue.sum().reset_index()
    ui.chart(ch.donut(bt.business_type, bt.revenue, "Project/OEM vs MRO revenue contribution"), bt, "exec_bt")

c1, c2 = st.columns(2)
with c1:
    gr = o.groupby("region").revenue.sum().reset_index()
    ui.chart(ch.bar(gr, "region", "revenue", "Revenue by geography", "Region", "Revenue (₹)"), gr, "exec_geo")
with c2:
    gm = o.groupby("month").agg(revenue=("revenue", "sum"), gp=("gross_profit", "sum")).reset_index()
    gm["gross_margin_pct"] = np.where(gm.revenue > 0, gm.gp / gm.revenue * 100, np.nan)
    ui.chart(ch.line(gm, "month", "gross_margin_pct", "Gross margin trend", "Month", "Gross margin (%)"), gm, "exec_gm")

st.markdown("#### Executive summary")
fnl = an.lead_funnel(l, m["opportunities"])
worst = fnl.iloc[1:].sort_values("drop_off_pct", ascending=False).iloc[0]
bt_rev = o.groupby("business_type").revenue.sum()
ui.three_questions(
    f"{inr(k['Total revenue'])} revenue at {pct(k['Gross margin'])} margin; {num(k['Total enquiries'])} enquiries converted to "
    f"{pct(k['Lead-to-order conversion'])} won orders. Open pipeline {inr(k['Open pipeline'])}.",
    f"The largest funnel drop is at <b>{worst.stage}</b> ({pct(worst.drop_off_pct)} drop-off). MRO repeat business supplies "
    f"{bt_rev.get('MRO', 0) / max(bt_rev.sum(), 1):.0%} of revenue, smoothing lumpier project orders.",
    "Use <b>Sales Funnel</b> to diagnose the drop-off stage, <b>MRO</b> to act on due reorders and the <b>Strategy Simulator</b> "
    "to test budget and conversion levers before committing resources.")
