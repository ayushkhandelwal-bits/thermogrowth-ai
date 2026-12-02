"""View: customer intelligence (sections: Customer segmentation, Industry intelligence, Cross-selling intelligence).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from config import SERIES
from src import analytics as an
from src import cross_selling as xs
from src import segmentation as sg

SECTIONS = ['Customer segmentation', 'Industry intelligence', 'Cross-selling intelligence']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    ui.tags("Simulated")
    o = fd["orders"]
    if o.empty:
        ui.empty_state()
        return
    as_of = f.date_to
    r = sg.rfm(o, m["customers"], as_of)
    if 'Customer segmentation' in slots:
        with slots['Customer segmentation']:
            new = r[r.new_vs_existing == "New in window"]
            ui.kpi_row([("Buying customers", num(len(r))), ("Existing accounts", num((r.is_existing_customer == 1).sum())),
                        ("New customers", num(len(new))), ("Active (≤180 days)", num((r.status == "Active").sum())),
                        ("Repeat purchasers", pct(r.repeat_purchaser.mean() * 100), an.KPI_DEFINITIONS["Repeat purchase rate"][0])])
            seg_type = st.radio("Segmentation", ["RFM segments", "K-Means clusters", "Value tiers", "New vs existing", "Active vs inactive"], horizontal=True, key="ci_seg")
            if seg_type == "K-Means clusters":
                k = st.slider("Number of clusters (k)", 2, 6, 4, key="ci_k")
                r, info = sg.kmeans_segments(r, k)
                col = "cluster_name"
                st.caption(f"K-Means on {', '.join(info['features'])} (standardised). Silhouette score {info['silhouette']:.2f} "
                           "(>0.25 indicates reasonable separation). Cluster names are generated from each cluster's profile.")
            elif seg_type == "Value tiers":
                r["value_tier"] = sg.value_segments(r)
                col = "value_tier"
            elif seg_type == "New vs existing":
                col = "new_vs_existing"
            elif seg_type == "Active vs inactive":
                col = "status"
            else:
                col = "rfm_segment"
                st.caption("RFM: recency, frequency and monetary value each scored 1–5 by quintile; segments assigned by transparent rules.")
            tot_rev = r.monetary.sum()
            g = r.groupby(col).agg(customers=("customer_id", "count"), revenue=("monetary", "sum"), gross_profit=("gross_profit", "sum"),
                                   avg_order_value=("aov", "mean"), purchase_frequency=("frequency", "mean"), median_recency_days=("recency_days", "median"),
                                   retention_active_pct=("status", lambda s: (s == "Active").mean() * 100)).reset_index()
            g["revenue_share_pct"] = g.revenue / tot_rev * 100
            c1, c2 = st.columns(2)
            with c1:
                ui.chart(ch.bar(g, col, "customers", "Segment size", None, "Customers"), g.round(1), "ci_size")
            with c2:
                ui.chart(ch.bar(g, col, "revenue_share_pct", "Revenue contribution", None, "% of revenue"), None, "ci_rev")
            st.dataframe(g.round(1), hide_index=True, width="stretch",
                         column_config={"revenue": st.column_config.NumberColumn(format="₹%.0f"), "gross_profit": st.column_config.NumberColumn(format="₹%.0f"),
                                        "avg_order_value": st.column_config.NumberColumn(format="₹%.0f")})
            fig = px.scatter(r, x="recency_days", y="frequency", size=r.monetary.clip(lower=1), color=col, hover_name="customer_name",
                             color_discrete_sequence=SERIES, log_y=True)
            ui.chart(ch.style(fig, "Customer map – recency vs frequency (bubble = revenue)", "Days since last order", "Orders (log scale)", 440), None, "ci_scatter")
            with st.expander("Customer-level table"):
                st.dataframe(r[["customer_id", "customer_name", "industry_name", "region", "customer_type", col, "R", "F", "M", "recency_days",
                                "frequency", "monetary", "gross_profit"]].sort_values("monetary", ascending=False), hide_index=True, width="stretch")
            top = g.sort_values("revenue", ascending=False).iloc[0]
            ui.three_questions(f"<b>{top[col]}</b> customers ({int(top.customers)}) generate {top.revenue_share_pct:.0f}% of revenue.",
                               "Revenue is concentrated in frequent, recent buyers – typical of MRO replenishment plus a few large project accounts.",
                               "Protect top segments with account plans; use 4 · Customers & MRO to reactivate 'At risk' / 'Hibernating' customers.")
    if 'Industry intelligence' in slots:
        with slots['Industry intelligence']:
            l, opps = fd["leads"], fd["opps"]
            cust = m["customers"]
            ind = pd.DataFrame(index=sorted(m["industries"].industry_name))
            ind["revenue"] = o.groupby("industry_name").revenue.sum()
            ind["gross_profit"] = o.groupby("industry_name").gross_profit.sum()
            ind["lead_volume"] = l.groupby("industry_name").size()
            ind["conversion_pct"] = l.groupby("industry_name").won.mean() * 100
            ind["avg_order_value"] = o[o.booked == 1].groupby("industry_name").order_value.mean()
            ind["opportunity_value"] = opps.groupby("industry_name").opportunity_value.sum()
            ind["customer_count"] = o.groupby("industry_name").customer_id.nunique()
            pc = an.period_compare(o, "order_date", "revenue", f, "industry_name").set_index("industry_name")
            ind["growth_rate_pct"] = pc.change_pct
            ind = ind.fillna(0).reset_index().rename(columns={"index": "industry"})
            metric = st.selectbox("Compare industries by", ["revenue", "lead_volume", "conversion_pct", "avg_order_value", "opportunity_value",
                                                             "gross_profit", "customer_count", "growth_rate_pct"], key="ci_ind_metric")
            ui.chart(ch.bar(ind, "industry", metric, f"Industries by {metric.replace('_', ' ')}", None, metric.replace("_", " "), horizontal=True, height=480),
                     ind.round(1), "ci_ind")
            fig = px.scatter(ind, x="lead_volume", y="conversion_pct", size=ind.revenue.clip(lower=1), hover_name="industry", text="industry",
                             color_discrete_sequence=SERIES)
            fig.update_traces(textposition="top center", textfont_size=10)
            ui.chart(ch.style(fig, "Demand vs conversion (bubble = revenue)", "Enquiries", "Lead→won conversion (%)", 460, legend=False), None, "ci_ind_sc")
            st.caption("Growth rate = second half vs first half of the selected period.")
    if 'Cross-selling intelligence' in slots:
        with slots['Cross-selling intelligence']:
            st.markdown("Customers buying one category but not other **relevant** categories. Suggestions require (a) co-purchase lift ≥ threshold "
                        "among similar buyers and (b) simulated industry relevance ≥ threshold – not every customer is assumed to need every product.")
            c1, c2 = st.columns(2)
            min_rel = c1.slider("Minimum industry relevance", 0.3, 1.0, 0.6, 0.05, key="xs_rel")
            min_lift = c2.slider("Minimum lift", 0.5, 3.0, 1.0, 0.1, key="xs_lift")
            lines = fd["lines"]
            rec = xs.recommendations(lines, m["customers"], m["mapping"], m["products"], min_rel, min_lift)
            aff = xs.category_affinity(lines)
            if rec.empty:
                ui.empty_state("No cross-sell suggestions at these thresholds.")
            else:
                ui.kpi_row([("Suggestions", num(len(rec))), ("Customers", num(rec.customer_id.nunique())),
                            ("Top suggested category", rec.suggested_category.value_counts().index[0])], cols=3)
                d = rec.groupby("suggested_category").size().reset_index(name="customers")
                ui.chart(ch.bar(d, "suggested_category", "customers", "Cross-sell potential by target category", None, "Customers", horizontal=True), d, "xs_cat")
                st.dataframe(rec.head(200), hide_index=True, width="stretch")
            with st.expander("Category affinity (lift) table"):
                st.dataframe(aff.round(3).head(100), hide_index=True, width="stretch")
