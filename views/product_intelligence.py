"""View: product intelligence (sections: Public business context, Product catalogue, Product performance, Opportunity matrix & finder).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import streamlit as st
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from src import analytics as an

SECTIONS = ['Public business context', 'Product catalogue', 'Product performance', 'Opportunity matrix & finder']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    if 'Public business context' in slots:
        with slots['Public business context']:
            ui.tags("Public data")
            st.markdown("Figures below are **public disclosures** about Tempsens Instruments (India) Ltd, each labelled with its reporting "
                        "period and source. They are shown for context only and are **not** combined with the simulated metrics elsewhere.")
            cc = m["company_context"]
            rev = cc[cc.metric.str.startswith("Revenue from operations")]
            c1, c2, c3 = st.columns(3)
            for col, (_, r) in zip([c1, c2, c3], rev.iterrows()):
                col.metric(f"Revenue from operations · {r.reporting_period}", f"₹{r.reported_value:,.2f} Cr", help=f"Source {r.source_id}: {r.source_url}", border=True)
            c1, c2 = st.columns(2)
            with c1:
                v = cc[cc.metric == "Share of revenue from operations"]
                ui.chart(ch.donut(v.business_vertical, v.reported_value, "Vertical mix · FY2026 (public, S03)"), v[["business_vertical", "reported_value", "reporting_period", "source_url"]], "pub_vert")
            with c2:
                ind = cc[cc.metric.str.startswith("Industry mix")].assign(industry=lambda d: d.metric.str.replace("Industry mix – ", ""))
                ui.chart(ch.bar(ind, "industry", "reported_value", "Industry revenue mix · FY2026 (public, S03)", None, "% of revenue", horizontal=True),
                         ind[["industry", "reported_value", "reporting_period", "source_url"]], "pub_ind")
            st.markdown("##### Two revenue engines – public context vs simulated demo")
            sim = fd["orders"].groupby("business_type").revenue.sum()
            comp = pd.DataFrame({
                "Engine": ["Projects / OEM", "MRO"],
                "Public share FY2026 (S03)": [f"{cc[cc.metric.str.startswith('Projects')].reported_value.iloc[0]:.2f}%",
                                             f"{cc[cc.metric.str.startswith('MRO')].reported_value.iloc[0]:.2f}%"],
                "Simulated share (current filters)": [pct(sim.get("Project/OEM", 0) / max(sim.sum(), 1) * 100), pct(sim.get("MRO", 0) / max(sim.sum(), 1) * 100)],
                "Characteristics modelled": ["New projects, expansions, EPC & OEM; technical evaluation; long cycles; large quotes",
                                             "Replacement & maintenance; repeat orders; short cycles; cross-sell & retention"],
            })
            st.dataframe(comp, hide_index=True, width="stretch")
            st.caption("The simulated mix is a property of the synthetic generator and is not calibrated to – or evidence of – the company's actual mix.")
            with st.expander("All public company-context records"):
                st.dataframe(cc[["business_vertical", "metric", "reporting_period", "reported_value", "unit", "source_id", "source_url"]], hide_index=True, width="stretch")
                st.markdown(f"**Disclosed business model:** {cc.disclosed_business_model.iloc[0]}  \n"
                            f"**Distribution model:** {cc.disclosed_distribution_model.iloc[0]}  \n"
                            f"**Marketing activity:** {cc.disclosed_marketing_activity.iloc[0]}")
    if 'Product catalogue' in slots:
        with slots['Product catalogue']:
            ui.tags("Public data")
            p = m["products"]
            c1, c2, c3 = st.columns(3)
            for col, v in zip([c1, c2, c3], ["Temperature Sensing Solutions", "Electrical Heating Solutions", "Specialised Cable Solutions"]):
                sub = p[p.vertical == v]
                col.markdown(f"<div class='tg-card'><h4>{v}</h4><div class='tg-small'>{sub.category.nunique()} categories · {len(sub)} products / ranges<br>"
                             f"{', '.join(sorted(sub.category.unique()))}</div></div>", unsafe_allow_html=True)
            vsel = st.multiselect("Vertical", sorted(p.vertical.unique()), key="pc_v")
            q = st.text_input("Search products", key="pc_q", placeholder="e.g. thermocouple, heater, cable")
            pv = p[p.vertical.isin(vsel)] if vsel else p
            if q:
                pv = pv[pv.apply(lambda r: q.lower() in " ".join(map(str, r.values)).lower(), axis=1)]
            st.dataframe(pv[["product_id", "product_name", "vertical", "category", "subcategory", "application", "relevant_industries",
                             "technical_specifications", "verification_status", "official_product_url", "source_document"]],
                         hide_index=True, width="stretch",
                         column_config={"official_product_url": st.column_config.LinkColumn("Official page")})
            st.caption("Technical specifications are intentionally marked unavailable: they were not verified from official datasheets in this build. "
                       "Relevant industries derive from the simulated relevance mapping (score ≥ 0.7). Update via About › Data management → Public product master import.")
            with st.expander("Source register"):
                st.dataframe(m["source_register"], hide_index=True, width="stretch", column_config={"url": st.column_config.LinkColumn()})
    if 'Product performance' in slots:
        with slots['Product performance']:
            ui.tags("Simulated")
            p = m["products"]
            sel = st.selectbox("Select a product", p.product_id + " · " + p.product_name, key="pp_sel")
            pid = sel.split(" · ")[0]
            prow = p.set_index("product_id").loc[pid]
            l = fd["leads"][fd["leads"].product_id == pid]
            opps = fd["opps"][fd["opps"].product_id == pid]
            qts = fd["quotes"][fd["quotes"].product_id == pid]
            ln = fd["lines"][fd["lines"].product_id == pid]
            st.markdown(f"**{prow.product_name}** · {prow.vertical} › {prow.category} · {prow.verification_status}"
                        + (f" · [official page]({prow.official_product_url})" if isinstance(prow.official_product_url, str) and prow.official_product_url else ""))
            ui.kpi_row([("Enquiries", num(len(l))), ("Qualified leads", num(l.qualified.sum())), ("Quotations", num(len(qts))),
                        ("Orders (lines)", num(ln.order_id.nunique())), ("Revenue", inr(ln.line_revenue.sum())),
                        ("Gross profit", inr(ln.line_gp.sum())), ("Lead→won conversion", pct(an.safe_div(l.won.sum(), len(l)) * 100)),
                        ("Avg line value", inr(ln.transaction_value.mean() if len(ln) else np.nan)),
                        ("Open opportunities", num((fd["opps_all_dates"].query("product_id == @pid").outcome == "Open").sum())),
                        ("Gross margin", pct(an.safe_div(ln.line_gp.sum(), ln.line_revenue.sum()) * 100))])
            if len(ln) or len(l):
                c1, c2, c3 = st.columns(3)
                with c1:
                    d = ln.groupby("industry_name").line_revenue.sum().reset_index()
                    ui.chart(ch.bar(d, "industry_name", "line_revenue", "Industry contribution", None, "Revenue (₹)", horizontal=True), d, "pp_ind")
                with c2:
                    d = l.groupby("region").size().reset_index(name="enquiries")
                    ui.chart(ch.bar(d, "region", "enquiries", "Geographic demand (enquiries)", None, "Enquiries"), d, "pp_geo")
                with c3:
                    d = l.groupby("source_channel").agg(enquiries=("lead_id", "count"), won=("won", "sum")).reset_index()
                    ui.chart(ch.bar(d, "source_channel", "enquiries", "Marketing channel contribution", None, "Enquiries", horizontal=True), d, "pp_ch")
            else:
                ui.empty_state("No simulated activity for this product under the current filters.")
    if 'Opportunity matrix & finder' in slots:
        with slots['Opportunity matrix & finder']:
            ui.tags("Simulated", "Model predictions")
            metric = st.radio("Matrix metric", ["Enquiry volume", "Revenue", "Conversion (lead→won %)", "Opportunity value", "Gross margin"],
                              horizontal=True, key="pm_metric")
            mat = an.product_industry_matrix(fd, m, metric)
            if mat is None or mat.empty:
                ui.empty_state()
            else:
                fmt = ",.0f" if metric in ("Revenue", "Opportunity value") else ".1f" if "%" in metric or metric == "Gross margin" else ".0f"
                ui.chart(ch.heatmap(mat.fillna(0), f"Product category × industry – {metric}", metric, height=600, fmt=fmt),
                         mat.round(1).reset_index(), "pm_heat")
            st.markdown("##### Market Opportunity Finder")
            st.caption("Composite 0–100 score from enquiry demand, historical conversion, revenue, penetration gap, open pipeline and "
                       "simulated industry relevance. **Not a verified market size.** Adjust weights to test sensitivity.")
            cols = st.columns(6)
            keys = ["demand", "conversion", "revenue", "penetration_gap", "pipeline", "relevance"]
            defaults = [25, 20, 20, 15, 10, 10]
            w = {k: cols[i].slider(k.replace("_", " ").title(), 0, 50, defaults[i], key=f"mof_{k}") for i, k in enumerate(keys)}
            if sum(w.values()) == 0:
                st.warning("Set at least one weight above zero.")
            else:
                sc = an.market_opportunity_scores(fd, m, w)
                show = sc[["category", "industry_name", "opportunity_score", "enquiries", "conversion", "revenue", "open_pipeline",
                           "penetration_pct", "relevance"] + [f"score_{k}" for k in keys]].head(25)
                st.dataframe(show.round(2), hide_index=True, width="stretch",
                             column_config={"opportunity_score": st.column_config.ProgressColumn("Opportunity score", min_value=0, max_value=100, format="%.0f"),
                                            "revenue": st.column_config.NumberColumn(format="₹%.0f"), "open_pipeline": st.column_config.NumberColumn(format="₹%.0f"),
                                            "conversion": st.column_config.NumberColumn(format="%.2f")})
                top = sc.iloc[0]
                ui.three_questions(f"<b>{top.category} × {top.industry_name}</b> ranks highest ({top.opportunity_score:.0f}/100).",
                                   f"It combines {int(top.enquiries)} enquiries, {top.conversion:.0%} lead→won conversion and penetration of "
                                   f"{top.penetration_pct:.0f}% of simulated customers in the industry.",
                                   "Validate with product managers and field sales; use Strategy F in the simulator to test allocating budget to the top combinations.")
