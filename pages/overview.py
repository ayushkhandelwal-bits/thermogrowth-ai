"""Revenue Cockpit – the single page that carries the agenda:
where is revenue leaking → why → who owns the fix → did it work."""
import numpy as np
import pandas as pd
import streamlit as st

from components import actions_ui, state, ui
from components import charts as ch
from components.ui import inr, num, pct
from src import ai_engine, analytics as an
from src import revops
from views import ai_copilot

m = state.model()
f = state.filters()
fd = an.filtered(m, f)
ui.page(0, "Revenue Cockpit", "One view of the marketing → sales → repeat-order funnel, and the decisions it needs", f.describe())
actions_ui.show_toast()

if fd["orders"].empty and fd["leads"].empty:
    ui.empty_state()
    st.stop()

k = an.kpis(fd, m, f)
D = an.KPI_DEFINITIONS
lc_f = an.apply(state.lifecycle(), f, "enquiry_date")
gov = revops.funnel_counts(lc_f)
sla_sum, _ = state.sla()
risk = state.risk()
fa = state.forecast_accuracy()
acts = revops.read(state.engine(), "actions")
open_acts = acts[~acts.status.isin(["Done", "Cancelled"])] if len(acts) else acts
snap = state.snapshot()

# ------------------------------------------------------------------ the golden thread
leak = gov.iloc[1:].sort_values("leakage", ascending=False).iloc[0]
prev_stage = gov.iloc[gov.index.get_loc(leak.name) - 1].stage
lost = fd["opps"][fd["opps"].outcome == "Lost"].lost_reason.value_counts()
mql = lc_f[lc_f.is_mql == 1]
rej = mql[mql.sales_decision == "Rejected"].rejection_reason.value_counts()
weakest = sla_sum.sort_values("compliance_pct").iloc[0] if len(sla_sum) else None
done = acts[acts.status == "Done"] if len(acts) else acts
measured = acts.dropna(subset=["baseline_value", "metric_key"]) if len(acts) else acts
improved = 0
for r in measured.itertuples() if len(measured) else []:
    cur = r.latest_value if pd.notna(r.latest_value) else snap.get(r.metric_key)
    better = revops.METRICS.get(r.metric_key, ("", "higher"))[1]
    if cur is not None and cur == cur and ((cur - r.baseline_value) * (1 if better == "higher" else -1)) > 0:
        improved += 1

c1, c2, c3, c4 = st.columns(4)
c1.markdown(f"<div class='tg-thread'><h5>① Where is it leaking?</h5><div class='big'>{prev_stage} → {leak.stage}</div>"
            f"{int(leak.leakage)} records drop here ({leak.conversion_from_previous_pct:.0f}% convert). "
            f"Open pipeline at high risk: {inr(risk[risk.risk_level == 'High'].opportunity_value.sum()) if len(risk) else '—'}.</div>",
            unsafe_allow_html=True)
c2.markdown(f"<div class='tg-thread'><h5>② Why?</h5><div class='big'>{lost.index[0] if len(lost) else '—'}</div>"
            f"Top loss reason ({lost.iloc[0] if len(lost) else 0} deals). Sales rejects MQLs mainly for “{rej.index[0] if len(rej) else '—'}”. "
            f"Weakest SLA: {weakest.sla if weakest is not None else '—'} ({weakest.compliance_pct:.0f}% met).</div>" if weakest is not None else
            "<div class='tg-thread'><h5>② Why?</h5>—</div>", unsafe_allow_html=True)
c3.markdown(f"<div class='tg-thread'><h5>③ Who owns the fix?</h5><div class='big'>{len(open_acts)} open actions</div>"
            f"{int((pd.to_datetime(open_acts.deadline, errors='coerce') < pd.Timestamp.today()).sum()) if len(open_acts) else 0} overdue · "
            f"{int((acts.approval_status == 'Pending approval').sum()) if len(acts) else 0} awaiting approval. Every action has an owner, deadline and metric.</div>",
            unsafe_allow_html=True)
awaiting = len(measured) - improved if len(measured) else 0
c4.markdown(f"<div class='tg-thread'><h5>④ Did it work?</h5><div class='big'>{improved} improving · {len(done)} done</div>"
            f"{awaiting} tracked action(s) not yet better than baseline. Each action's metric is measured before → after on 6 · Act.</div>",
            unsafe_allow_html=True)
lc1, lc2, lc3, lc4 = st.columns(4)
lc1.page_link("pages/leads.py", label="Diagnose the funnel →", icon=":material/rule:")
lc2.page_link("pages/pipeline.py", label="See why deals are lost →", icon=":material/filter_alt:")
lc3.page_link("pages/actions.py", label="Open the Action Centre →", icon=":material/task_alt:")
lc4.page_link("pages/actions.py", label="Measure outcomes →", icon=":material/insights:")

# ------------------------------------------------------------------ RevOps priority metrics
st.markdown("#### The five RevOps metrics")
vel = an.pipeline_velocity(pd.concat([fd["opps"][fd["opps"].outcome != "Open"], fd["opps_all_dates"][fd["opps_all_dates"].outcome == "Open"]]).drop_duplicates("opportunity_id"))
op_all = m["opportunities"]
qual_pipe = op_all[(op_all.outcome == "Open") & op_all.stage.isin(["Technical Discussion", "Technical Evaluation", "Quotation Submitted", "Negotiation"])].opportunity_value.sum()
tg = revops.read(state.engine(), "revenue_targets")
cur_q = str(state.as_of().to_period("Q"))
q_target = tg.set_index("quarter").revenue_target.get(cur_q, np.nan) if len(tg) else np.nan
q_actual = m["orders"][m["orders"].order_date.dt.to_period("Q").astype(str) == cur_q].revenue.sum()
remaining = max(q_target - q_actual, 0) if q_target == q_target else np.nan
lead_to_won = gov["count"].iloc[-1] / max(gov["count"].iloc[0], 1) * 100
stage_detail = " · ".join(f"{a}→{b} {r:.0f}%" for a, b, r in zip(gov.stage[:-1], gov.stage[1:], gov.conversion_from_previous_pct[1:]))
ui.kpi_row([
    ("1 · Stage conversion", f"{lead_to_won:.1f}% lead→won", "Stage by stage: " + stage_detail,
     f"weakest {prev_stage}→{leak.stage} {leak.conversion_from_previous_pct:.0f}%"),
    ("2 · Speed to lead", f"{mql.first_response_hours.median():.1f} h" if len(mql) else "—", "Median first sales response to MQLs"),
    ("3 · Pipeline velocity", inr(vel["velocity_per_day"]) + "/day", D["Pipeline velocity"][0]),
    ("4 · CAC", inr(k["CAC"]), D["CAC"][0]),
    ("5 · Forecast accuracy", pct(fa.get("accuracy_pct"), 0), f"Hold-out {fa.get('months', '')}, model {fa.get('model', '')}"),
    ("Revenue", inr(k["Total revenue"]), D["Total revenue"][0], f"{pct(k['Gross margin'])} margin"),
    ("Pipeline coverage", f"{qual_pipe / remaining:.1f}×" if remaining and remaining == remaining and remaining > 0 else "—",
     f"Qualified open pipeline ÷ remaining {cur_q} target (illustrative target). 3–4× is only an illustrative benchmark."),
    ("SLA compliance", pct(revops.overall_sla_compliance(sla_sum), 0), "All active SLAs (illustrative thresholds)"),
    ("Deals at high risk", num((risk.risk_level == "High").sum()) if len(risk) else "0", "Rule-based deal-risk score ≥ 50"),
    ("Open SLA breaches", num(sla_sum.open_overdue.sum() if len(sla_sum) else 0), "Items breaching an SLA right now"),
])

# ------------------------------------------------------------------ the leak map
c1, c2 = st.columns([3, 2])
with c1:
    fig = ch.funnel(gov.stage, gov["count"], "The governed funnel – Lead → MQL → SAL → SQL → Opportunity → Won")
    ui.chart(fig, gov, "ov_funnel", caption="Each stage is a subset of the previous one. Definitions are configurable on 2 · Leads & handoff.")
with c2:
    lk = gov.iloc[1:].assign(step=lambda d: [f"{a} → {b}" for a, b in zip(gov.stage[:-1], gov.stage[1:])])
    ui.chart(ch.bar(lk, "step", "leakage", "Leakage between stages (records lost)", None, "Records", horizontal=True), lk, "ov_leak")
    out = gov.attrs.get("outside_path_opps", 0)
    if out:
        st.caption(f"⚠ {out} opportunities were created outside the governed path (from leads that never became SQLs).")

st.markdown("#### Decisions needed now")
st.caption("Each card follows Observation → Diagnosis → Recommended decision → Owner → Expected outcome → Measurement. "
           "‘Create action’ assigns it in the Action Centre.")
ins = revops.structured_insights(m, lc_f, sla_sum, risk, state.mro_pred(), fa, an.channel_performance(fd, m))
for i, x in enumerate(ins[:3]):
    actions_ui.insight_card(x, "Revenue Cockpit", f"ov_ins_{i}")
with st.expander(f"{max(len(ins) - 3, 0)} more decision insights"):
    for i, x in enumerate(ins[3:]):
        actions_ui.insight_card(x, "Revenue Cockpit", f"ov_ins_more_{i}")

o, l = fd["orders"], fd["leads"]
c1, c2 = st.columns(2)
with c1:
    mr = o.groupby(["month", "business_type"]).revenue.sum().reset_index()
    fig = ch.bar(mr, "month", "revenue", "Monthly revenue by revenue engine", "Month", "Revenue (₹)", color="business_type",
                 color_map={"Project/OEM": "#1E3A5F", "MRO": "#0F766E"})
    tot = o.groupby("month").revenue.sum().reset_index()
    fig.add_scatter(x=tot.month, y=tot.revenue, mode="lines+markers", name="Total", line=dict(color="#B7791F"))
    ui.chart(fig, tot, "ov_rev_trend", caption="Project/OEM revenue is lumpy; MRO repeat revenue is the steady base.")
with c2:
    sp = fd["campaigns"].assign(month=lambda d: d.campaign_start_date.dt.to_period("M").dt.to_timestamp()).groupby("month").actual_spend.sum()
    mk_rev = o[o.source_channel != an.NO_CAMPAIGN].groupby("month").revenue.sum()
    mv = pd.DataFrame({"marketing_spend": sp, "marketing_sourced_revenue": mk_rev}).fillna(0).reset_index().rename(columns={"index": "month"})
    ui.chart(ch.grouped_bar(mv, "month", ["marketing_spend", "marketing_sourced_revenue"], "Marketing spend vs marketing-sourced revenue",
                            "Month", "₹", names=["Marketing spend", "Marketing-sourced revenue"]), mv, "ov_mkt",
             caption="Sourced = order traced back to a campaign lead (association, not proof of incremental revenue).")

# ------------------------------------------------------------------ detail, folded away
with st.expander("Business performance detail – commercial KPIs, insights and breakdowns"):
    ui.kpi_row([
        ("Total revenue", inr(k["Total revenue"]), D["Total revenue"][0]),
        ("Gross profit", inr(k["Gross profit"]), D["Gross profit"][0], f"{pct(k['Gross margin'])} margin"),
        ("Marketing expenditure", inr(k["Marketing expenditure"]), D["Marketing expenditure"][0]),
        ("Total enquiries", num(k["Total enquiries"]), D["Total enquiries"][0]),
        ("Qualified leads", num(k["Qualified leads"]), D["Qualified leads"][0], f"{pct(k['Qualified lead rate'])} of enquiries"),
        ("Open pipeline", inr(k["Open pipeline"]), D["Open pipeline"][0], f"{inr(k['Weighted pipeline'])} weighted"),
        ("Quotation value", inr(k["Quotation value"]), D["Quotation value"][0]),
        ("Orders won", num(k["Orders won"]), D["Orders won"][0]),
        ("Lead-to-order conversion", pct(k["Lead-to-order conversion"]), D["Lead-to-order conversion"][0]),
        ("Average order value", inr(k["Average order value"]), D["Average order value"][0]),
    ])
    for s in ai_engine.management_insights(fd, m, f):
        ui.insight(s)
    c1, c2 = st.columns(2)
    with c1:
        vr = o.groupby("vertical").agg(revenue=("revenue", "sum"), gross_profit=("gross_profit", "sum")).reset_index()
        ui.chart(ch.bar(vr, "vertical", "revenue", "Revenue by product vertical", None, "Revenue (₹)", color="vertical"), vr, "ov_vert")
    with c2:
        ir = o.groupby("industry_name").revenue.sum().reset_index()
        ui.chart(ch.bar(ir, "industry_name", "revenue", "Revenue by industry", "Industry", "Revenue (₹)", horizontal=True, height=420), ir, "ov_ind")
    c1, c2, c3 = st.columns(3)
    with c1:
        bt = o.groupby("business_type").revenue.sum().reset_index()
        ui.chart(ch.donut(bt.business_type, bt.revenue, "Project/OEM vs MRO revenue"), bt, "ov_bt")
    with c2:
        gr = o.groupby("region").revenue.sum().reset_index()
        ui.chart(ch.bar(gr, "region", "revenue", "Revenue by geography", "Region", "Revenue (₹)"), gr, "ov_geo")
    with c3:
        gm = o.groupby("month").agg(revenue=("revenue", "sum"), gp=("gross_profit", "sum")).reset_index()
        gm["gross_margin_pct"] = np.where(gm.revenue > 0, gm.gp / gm.revenue * 100, np.nan)
        ui.chart(ch.line(gm, "month", "gross_margin_pct", "Gross margin trend", "Month", "Gross margin (%)"), gm, "ov_gm")

with st.expander("Ask the Revenue Copilot – plain-language questions answered from the data"):
    ai_copilot.render()
