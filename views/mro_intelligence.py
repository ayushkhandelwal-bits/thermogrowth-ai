"""View: mro intelligence (sections: Repeat purchase prediction, Repeat demand analytics, Retention & inactivity, Cross-selling).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from config import SERIES
from src import analytics as an
from src import cross_selling as xs
from src import mro_prediction as mp

SECTIONS = ['Repeat purchase prediction', 'Repeat demand analytics', 'Retention & inactivity', 'Cross-selling']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    as_of = m["orders"].order_date.max()
    o = fd["orders"]
    if o.empty:
        ui.empty_state()
        return
    rm = mp.repeat_metrics(o, m["customers"], as_of)
    pred_all = state.mro_pred()
    keep_c = set(an.apply(m["customers"].assign(source_channel=None), f, None, skip=("channels",)).customer_id)
    keep_p = set(an.apply(m["products"], f, None).product_id)
    pred = pred_all[pred_all.customer_id.isin(keep_c) & pred_all.product_id.isin(keep_p)]
    cust_names = m["customers"].set_index("customer_id").customer_name
    prod_names = m["products"].set_index("product_id").product_name
    pred = pred.assign(customer=pred.customer_id.map(cust_names), product=pred.product_id.map(prod_names))
    pipeline = pred[pred.status.isin(["Due within 30 days", "Overdue"])]
    ui.kpi_row([
        ("Repeat purchase rate", pct(rm["repeat_purchase_rate"]), an.KPI_DEFINITIONS["Repeat purchase rate"][0]),
        ("Avg reorder interval", f"{pred[pred.purchases >= 2].mean_gap.median():.0f} days", "Median of customer-product mean intervals (≥2 purchases)"),
        ("Revenue from existing accounts", inr(rm["revenue_existing_customers"]), f"{rm['revenue_existing_share']:.0f}% of revenue"),
        ("Inactive >180 days", num(rm["inactive_180d"])),
        ("Potential MRO pipeline", inr(pipeline.expected_value.sum()), "Σ avg cycle value × confidence for due / overdue customer-product pairs. Predicted, not confirmed."),
    ])
    if 'Repeat purchase prediction' in slots:
        with slots['Repeat purchase prediction']:
            ui.tags("Model predictions")
            st.markdown("Each customer × product pair gets its **own** reorder interval when it has ≥3 purchases; pairs with fewer purchases blend in the "
                        "product-category median. No universal replacement cycle is imposed. **Predicted demand is not a confirmed order.**")
            c1, c2, c3 = st.columns(3)
            stat = c1.multiselect("Status", ["Overdue", "Due within 30 days", "Not yet due", "Lapsed / possible churn"], default=["Overdue", "Due within 30 days"], key="mro_stat")
            conf = c2.multiselect("Confidence", ["High", "Medium", "Low"], default=["High", "Medium"], key="mro_conf")
            minv = c3.number_input("Minimum avg cycle value (₹)", 0, 10_000_000, 0, 10000, key="mro_minv")
            v = pred[pred.status.isin(stat or pred.status.unique()) & pred.confidence.isin(conf or ["High", "Medium", "Low"]) & (pred.avg_value >= minv)]
            v = v.sort_values(["status", "expected_value"], ascending=[True, False])
            st.dataframe(v[["customer", "product", "category", "last_purchase", "purchases", "interval_days", "interval_basis", "window_start", "expected_next",
                            "window_end", "confidence", "status", "avg_value", "recommended_follow_up"]].round(0), hide_index=True, width="stretch",
                         column_config={"last_purchase": st.column_config.DateColumn(), "window_start": st.column_config.DateColumn("Window from"),
                                        "expected_next": st.column_config.DateColumn("Expected reorder"), "window_end": st.column_config.DateColumn("Window to"),
                                        "avg_value": st.column_config.NumberColumn("Avg cycle value", format="₹%.0f"),
                                        "interval_days": st.column_config.NumberColumn("Interval (days)")})
            st.download_button("Download follow-up list", v.to_csv(index=False).encode(), "mro_followups.csv", "text/csv")
            st.markdown("##### Approach comparison (back-test)")
            bt = mp.backtest(m["lines"], m["products"])
            if len(bt):
                c1, c2 = st.columns([3, 2])
                with c1:
                    ui.chart(ch.bar(bt, "approach", "hit_rate_within_30d_pct", "Hit rate: actual reorder within ±30 days of prediction", None, "%"), bt.round(1), "mro_bt")
                with c2:
                    st.dataframe(bt.round(1), hide_index=True, width="stretch")
                    st.caption("Each customer-product pair with ≥3 purchases has its last purchase held out and predicted from earlier history only.")
            st.markdown("##### Customer reorder timeline")
            cs = st.selectbox("Customer", sorted(pred.customer.dropna().unique()), key="mro_cust")
            hist = m["lines"][m["lines"].customer_name == cs]
            pc = pred[pred.customer == cs]
            if len(hist):
                fig = go.Figure()
                fig.add_scatter(x=hist.purchase_date, y=hist.product_name, mode="markers", name="Purchases", marker=dict(size=10, color="#1E3A5F"))
                for _, r in pc.iterrows():
                    fig.add_scatter(x=[r.window_start, r.window_end], y=[r["product"], r["product"]], mode="lines", line=dict(width=8, color="rgba(15,118,110,0.35)"),
                                    name="Predicted window", showlegend=False)
                fig.add_vline(x=as_of, line_dash="dot", line_color="#B7791F")
                ui.chart(ch.style(fig, f"{cs}: purchase history and predicted reorder windows", "Date", None, 360, legend=False), None, "mro_tl")
    if 'Repeat demand analytics' in slots:
        with slots['Repeat demand analytics']:
            ui.tags("Simulated")
            ln = fd["lines"]
            pr = ln.groupby(["category"]).agg(customers=("customer_id", "nunique"), orders=("order_id", "nunique"), revenue=("line_revenue", "sum")).reset_index()
            rep_c = ln.groupby(["category", "customer_id"]).order_id.nunique().reset_index()
            pr["repeat_customers_pct"] = pr.category.map(rep_c.assign(r=rep_c.order_id >= 2).groupby("category").r.mean() * 100)
            pr["median_interval_days"] = pr.category.map(pred.groupby("category").interval_days.median())
            c1, c2 = st.columns(2)
            with c1:
                ui.chart(ch.bar(pr, "category", "repeat_customers_pct", "Product-wise repeat demand (% buyers reordering)", None, "%", horizontal=True, height=520), pr.round(1), "mro_prod")
            with c2:
                ui.chart(ch.bar(pr.dropna(subset=["median_interval_days"]), "category", "median_interval_days", "Median reorder interval by category", None, "Days",
                                horizontal=True, height=520), None, "mro_int")
            mm = o.groupby(["month", "order_type"]).revenue.sum().reset_index()
            ui.chart(ch.bar(mm, "month", "revenue", "Monthly revenue by order type", "Month", "₹", color="order_type"), mm, "mro_mm")
    if 'Retention & inactivity' in slots:
        with slots['Retention & inactivity']:
            coh = mp.retention_cohorts(o)
            if not coh.empty:
                fig = go.Figure(go.Heatmap(z=coh.values, x=[f"Q+{c}" for c in coh.columns], y=coh.index, colorscale=[[0, "#F1F7F6"], [1, "#0F766E"]],
                                           texttemplate="%{z:.0f}%", hovertemplate="Cohort %{y}, %{x}: %{z:.1f}%<extra></extra>"))
                ui.chart(ch.style(fig, "Customer retention by first-order cohort (quarterly)", "Quarters since first order in window", "Cohort", 420, legend=False),
                         coh.reset_index(), "mro_coh")
                st.caption("Cohort = quarter of first order within the data window (existing accounts appear in the first cohorts).")
            last = o[o.booked == 1].groupby("customer_id").agg(last_order=("order_date", "max"), revenue=("revenue", "sum"), orders=("order_id", "count"))
            last["days_inactive"] = (as_of - last.last_order).dt.days
            last["band"] = pd.cut(last.days_inactive, [-1, 90, 180, 270, 365, 10_000], labels=["≤90d", "91–180d", "181–270d", "271–365d", ">365d"])
            b = last.groupby("band", observed=True).agg(customers=("revenue", "count"), revenue=("revenue", "sum")).reset_index()
            ui.chart(ch.bar(b, "band", "customers", "Customer inactivity (days since last order)", "Days inactive", "Customers"), b, "mro_inact")
            lapsed = pred[pred.status == "Lapsed / possible churn"].groupby(["customer_id", "customer"]).agg(products=("product_id", "count"),
                                                                                                              historic_cycle_value=("avg_value", "sum"),
                                                                                                              last_purchase=("last_purchase", "max")).reset_index()
            st.markdown(f"**Reactivation targets** – {len(lapsed)} customers with at least one product >2× past its usual interval")
            st.dataframe(lapsed.sort_values("historic_cycle_value", ascending=False), hide_index=True, width="stretch",
                         column_config={"historic_cycle_value": st.column_config.NumberColumn(format="₹%.0f")})
    if 'Cross-selling' in slots:
        with slots['Cross-selling']:
            ui.tags("Model predictions")
            rec = state.xsell()
            rec = rec[rec.customer_id.isin(keep_c)]
            if rec.empty:
                ui.empty_state("No cross-sell suggestions for the selection.")
            else:
                st.caption("Suggestions combine historical co-purchase lift with product-industry relevance (simulated mapping). Each has a reason.")
                st.dataframe(rec.head(300), hide_index=True, width="stretch")
    due = pred[pred.status == "Due within 30 days"]
    ovd = pred[pred.status == "Overdue"]
    ui.three_questions(f"{due.customer_id.nunique()} customers have reorders due within 30 days and {ovd.customer_id.nunique()} are overdue; "
                       f"{rm['inactive_180d']} customers have not ordered for 180+ days.",
                       "Overdue windows can mean stock-outs at the customer, a switch to a competitor, lower plant utilisation or simply a longer cycle than history suggests.",
                       "Call overdue high-confidence accounts this week, send pre-filled quotes to 'due' accounts and test a reactivation programme in 5 · Plan › Strategy simulator (5 · Plan › Strategy simulator, tab E).")
