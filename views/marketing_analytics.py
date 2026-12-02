"""View: marketing analytics (sections: Channel performance, Campaigns, Attribution, Exhibition ROI, Incrementality test).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import streamlit as st
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from src import analytics as an
from src import attribution as at

SECTIONS = ['Channel performance', 'Campaigns', 'Attribution', 'Exhibition ROI', 'Incrementality test']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    ui.tags("Simulated")
    cp = an.channel_performance(fd, m)
    if cp.empty or cp.spend.sum() == 0:
        ui.empty_state("No campaigns in the current selection.")
        return
    tot = cp[["spend", "impressions", "clicks", "enquiries", "qualified", "quotations", "orders", "revenue", "gross_profit"]].sum()
    ui.kpi_row([
        ("Campaign expenditure", inr(tot.spend)), ("Impressions / reach", num(tot.impressions)),
        ("CTR", pct(an.safe_div(tot.clicks, tot.impressions) * 100, 2), an.KPI_DEFINITIONS["CTR"][0]),
        ("CPC", inr(an.safe_div(tot.spend, tot.clicks)), an.KPI_DEFINITIONS["CPC"][0]),
        ("CPL", inr(an.safe_div(tot.spend, tot.enquiries)), an.KPI_DEFINITIONS["CPL"][0]),
        ("Enquiries", num(tot.enquiries)), ("Qualified enquiries", num(tot.qualified)), ("Quotations", num(tot.quotations)),
        ("Orders (campaign-sourced)", num(tot.orders)),
        ("Attributed ROI", pct(an.safe_div(tot.gross_profit - tot.spend, tot.spend) * 100, 0), an.KPI_DEFINITIONS["Marketing ROI (attributed)"][0]),
    ])
    st.caption("Reach for exhibitions, seminars and referrals = footfall / audience; 'clicks' = contacts / booth visits. "
               "Revenue here is marketing-SOURCED (last touch, lead-originated opportunities) – not incremental.")
    if 'Channel performance' in slots:
        with slots['Channel performance']:
            c1, c2 = st.columns(2)
            with c1:
                ui.chart(ch.bar(cp, "source_channel", "spend", "Channel-wise marketing expenditure", None, "Spend (₹)", horizontal=True), cp[["source_channel", "spend", "budget"]], "mk_spend")
            with c2:
                d = cp[["source_channel", "enquiries", "qualified"]]
                ui.chart(ch.grouped_bar(d.sort_values("enquiries"), "source_channel", ["enquiries", "qualified"], "Channel-wise enquiries vs qualified leads",
                                        None, "Leads", names=["Enquiries", "Qualified"]), d, "mk_leads")
            c1, c2 = st.columns(2)
            with c1:
                d = cp[["source_channel", "quotations", "quotes_won", "quotes_decided", "quote_conversion_pct"]]
                ui.chart(ch.bar(d, "source_channel", "quote_conversion_pct", "Channel-wise quotation conversion (won / decided)", None, "%", horizontal=True), d, "mk_qconv")
            with c2:
                d = cp[["source_channel", "revenue", "gross_profit"]]
                ui.chart(ch.bar(d, "source_channel", "revenue", "Channel-wise marketing-sourced revenue", None, "Revenue (₹)", horizontal=True), d, "mk_rev")
            show = cp[["source_channel", "campaigns", "spend", "impressions", "clicks", "ctr_pct", "cpc", "enquiries", "qualified", "qualified_rate_pct",
                       "cpl", "quotations", "quote_conversion_pct", "orders", "revenue", "gross_profit", "roi_pct"]]
            st.dataframe(show.round(1), hide_index=True, width="stretch")
            best = cp[cp.spend > 0].assign(gpr=lambda d: d.gross_profit / d.spend).sort_values("gpr", ascending=False)
            hq = cp[cp.enquiries >= 10].sort_values("qualified_rate_pct", ascending=False)
            ui.three_questions(
                f"{best.iloc[0].source_channel} returns {best.iloc[0].gpr:.1f}₹ gross profit per ₹ (last-touch); {best.iloc[-1].source_channel} returns {best.iloc[-1].gpr:.1f}₹.",
                f"Channel quality differs: {hq.iloc[0].source_channel} qualifies {hq.iloc[0].qualified_rate_pct:.0f}% of enquiries vs {hq.iloc[-1].source_channel} at "
                f"{hq.iloc[-1].qualified_rate_pct:.0f}%. Exhibitions and seminars feed long project cycles, so short windows under-credit them.",
                "Use the attribution tab to check whether rankings hold across models, then run a holdout test before shifting budget.")
    if 'Campaigns' in slots:
        with slots['Campaigns']:
            cmp = an.campaign_performance(fd, m)
            c1, c2 = st.columns(2)
            with c1:
                d = cmp[cmp.actual_spend > 0].nlargest(15, "actual_spend")
                ui.chart(ch.bar(d, "campaign_id", "roi_pct", "Campaign ROI comparison (15 largest campaigns)", "Campaign", "Attributed ROI (%)"),
                         d[["campaign_id", "campaign_name", "source_channel", "actual_spend", "gp", "roi_pct"]], "mk_croi")
            with c2:
                mo = fd["leads"].groupby(["month", "source_channel"]).size().reset_index(name="enquiries")
                ui.chart(ch.bar(mo, "month", "enquiries", "Monthly campaign performance – enquiries by channel", "Month", "Enquiries", color="source_channel"), mo, "mk_month")
            pe = fd["leads"].groupby("category").agg(enquiries=("lead_id", "count"), qualified=("qualified", "sum"), won=("won", "sum")).reset_index()
            pe["spend"] = pe.category.map(fd["campaigns"].groupby("category").actual_spend.sum()).fillna(0)
            pe["cpl"] = np.where(pe.enquiries > 0, pe.spend / pe.enquiries, np.nan)
            pe["won_rate_pct"] = pe.won / pe.enquiries * 100
            ui.chart(ch.bar(pe.sort_values("won_rate_pct"), "category", "won_rate_pct", "Product-wise campaign effectiveness (lead→won %)", None, "%", horizontal=True, height=520),
                     pe.round(1), "mk_prod")
            st.dataframe(cmp[["campaign_id", "campaign_name", "source_channel", "campaign_status", "campaign_start_date", "budget", "actual_spend", "impressions",
                              "clicks", "enq", "qual", "opps", "pipeline", "orders", "revenue", "gp", "roi_pct", "cpl"]].round(1),
                         hide_index=True, width="stretch")
    if 'Attribution' in slots:
        with slots['Attribution']:
            model_sel = st.radio("Attribution model", at.MODELS, horizontal=True, key="mk_attr")
            st.info(f"**Limitation – {model_sel}:** {at.LIMITATIONS[model_sel]}  \nAttributed revenue is a credit-allocation convention and is **not** proof of incremental revenue.")
            spend = cp.set_index("source_channel").spend
            comp = at.compare_models(m["touchpoints"], fd["leads"], m["opportunities"], m["orders"], spend)
            if comp.empty:
                ui.empty_state()
            else:
                sel = comp[comp.model == model_sel]
                c1, c2 = st.columns(2)
                with c1:
                    ui.chart(ch.bar(sel, "channel", "revenue", f"Attributed revenue – {model_sel}", None, "₹", horizontal=True), sel.round(1), "mk_attr_sel")
                with c2:
                    ui.chart(ch.bar(comp, "channel", "revenue", "Attributed revenue by model", None, "₹", color="model", barmode="group", height=420),
                             comp.round(1), "mk_attr_cmp")
                piv = comp.pivot_table(index="channel", columns="model", values="attributed_roi_pct").round(0)
                st.markdown("Attributed ROI % by model (gross profit basis)")
                st.dataframe(piv, width="stretch")
                st.caption("Total attributed revenue is identical across models (credit is reallocated, not created). Channels whose rank changes a lot "
                           "between first- and last-touch play mainly awareness or mainly closing roles.")
    if 'Exhibition ROI' in slots:
        with slots['Exhibition ROI']:
            ex = an.campaign_performance(fd, m)
            ex = ex[ex.source_channel == "Industrial Exhibitions"]
            if ex.empty:
                ui.empty_state("No exhibitions in the selection.")
            else:
                horizon = st.radio("Follow-up view", ["3 months", "6 months", "12 months"], horizontal=True, index=1, key="mk_exh_h")
                hm = int(horizon.split()[0])
                rows = []
                for _, e in ex.iterrows():
                    l = m["leads"][m["leads"].campaign_id == e.campaign_id]
                    cutoff = e.campaign_end_date + pd.DateOffset(months=hm)
                    l = l[l.enquiry_date <= cutoff]
                    o = m["opportunities"][m["opportunities"].lead_id.isin(l.lead_id) & (m["opportunities"].creation_date <= cutoff)]
                    q = m["quotations"][m["quotations"].opportunity_id.isin(o.opportunity_id) & (m["quotations"].quotation_date <= cutoff)]
                    od = m["orders"][m["orders"].opportunity_id.isin(o.opportunity_id) & (m["orders"].order_date <= cutoff)]
                    tech = m["interactions"][m["interactions"].opportunity_id.isin(o.opportunity_id) & (m["interactions"].interaction_type == "Technical meeting")]
                    matured = cutoff <= m["orders"].order_date.max()
                    rows.append(dict(exhibition=e.campaign_name, date=e.campaign_start_date.date(), expenditure=e.actual_spend, contacts_collected=e.clicks,
                                     enquiries=len(l), qualified_contacts=int(l.qualified.sum()), technical_discussions=len(tech), quotations=len(q),
                                     orders=len(od), pipeline_value=o[o.outcome == "Open"].opportunity_value.sum(), revenue=od.revenue.sum(),
                                     gross_profit=od.gross_profit.sum(), window_complete=matured))
                er = pd.DataFrame(rows)
                er["revenue_per_rupee"] = er.revenue / er.expenditure
                st.dataframe(er.round(2), hide_index=True, width="stretch")
                st.caption("Contacts collected = simulated booth contacts. 'window_complete' = False means the follow-up window extends past the data end date, "
                           "so results are still accruing. Exhibition leads often convert through Project/OEM cycles longer than 6 months.")
                ui.chart(ch.grouped_bar(er, "exhibition", ["expenditure", "revenue", "pipeline_value"], f"Exhibition spend vs revenue and open pipeline ({horizon})",
                                        None, "₹", names=["Expenditure", "Revenue", "Open pipeline"]), None, "mk_exh")
    if 'Incrementality test' in slots:
        with slots['Incrementality test']:
            st.markdown("Attribution cannot prove that a channel *caused* revenue. A **holdout / geo experiment** can: expose one group of comparable "
                        "accounts or regions to the campaign and hold out a control group. Enter planned or observed results below.")
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Design – required sample size**")
                base_rate = st.number_input("Baseline enquiry rate in control group (%)", 0.1, 50.0, 2.0, 0.1, key="inc_base")
                mde = st.number_input("Minimum detectable relative lift (%)", 5.0, 300.0, 30.0, 5.0, key="inc_mde")
                n = at.required_sample_size(base_rate / 100, mde)
                st.metric("Accounts / visitors needed per group", f"{n:,}", help="Two-sided α = 0.05, power = 80%")
            with c2:
                st.markdown("**Readout – observed results**")
                tn = st.number_input("Test group size", 1, 1_000_000, 4000, key="inc_tn")
                tc = st.number_input("Test group conversions", 0, 1_000_000, 110, key="inc_tc")
                cn = st.number_input("Control group size", 1, 1_000_000, 4000, key="inc_cn")
                cc = st.number_input("Control group conversions", 0, 1_000_000, 80, key="inc_cc")
            r = at.incrementality_test(int(tn), int(tc), int(cn), int(cc))
            if r:
                ui.kpi_row([("Test rate", pct(r["test_rate"] * 100, 2)), ("Control rate", pct(r["control_rate"] * 100, 2)),
                            ("Relative lift", pct(r["relative_lift_pct"], 1)), ("95% CI (abs. lift)", f"{r['ci_low'] * 100:.2f} to {r['ci_high'] * 100:.2f} pp"),
                            ("p-value", f"{r['p_value']:.3f}", None, "significant" if r["significant"] else "not significant")])
                st.caption(f"Estimated incremental conversions in the test group: {r['incremental_conversions']:,.0f}. "
                           "Multiply by downstream conversion and order value to estimate incremental gross profit for the Marketing ROI formula.")
