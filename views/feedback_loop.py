"""View: feedback loop (sections: Sales → Marketing, Marketing → Sales).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import streamlit as st
from components import actions_ui, state, ui
from components import charts as ch
from components.ui import inr, num, pct
from src import analytics as an
from src import revops

SECTIONS = ['Sales → Marketing', 'Marketing → Sales']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    ui.tags("Simulated")
    actions_ui.show_toast()
    lc = an.apply(state.lifecycle(), f, "enquiry_date")
    as_of = state.as_of()
    if 'Sales → Marketing' in slots:
        with slots['Sales → Marketing']:
            s2m = revops.sales_to_marketing(lc)
            c1, c2 = st.columns(2)
            with c1:
                ui.chart(ch.bar(s2m, "source_channel", "rejection_rate_pct", "MQL rejection rate by channel (Sales feedback)", None, "%", horizontal=True), s2m.round(1), "fb_rej")
            with c2:
                ui.chart(ch.bar(s2m, "source_channel", "win_per_100_mql", "Won deals per 100 MQLs by channel (closed-won feedback)", None, "Won / 100 MQL", horizontal=True), None, "fb_win")
            ind = lc[lc.is_mql == 1].groupby("industry_name").agg(mqls=("lead_id", "count"), sql_rate=("is_sql", "mean"), won=("won", "sum")).reset_index()
            ind["won_per_100_mql"] = ind.won / ind.mqls * 100
            prod = lc[lc.is_mql == 1].groupby("category").agg(mqls=("lead_id", "count"), sql_rate=("is_sql", "mean"), won=("won", "sum")).reset_index()
            prod["won_per_100_mql"] = prod.won / prod.mqls * 100
            c1, c2 = st.columns(2)
            with c1:
                ui.chart(ch.bar(ind.sort_values("won_per_100_mql"), "industry_name", "won_per_100_mql", "Industry conversion (won per 100 MQLs)", None, "", horizontal=True, height=460),
                         ind.round(2), "fb_ind")
            with c2:
                ui.chart(ch.bar(prod.sort_values("won_per_100_mql"), "category", "won_per_100_mql", "Product performance (won per 100 MQLs)", None, "", horizontal=True, height=460),
                         prod.round(2), "fb_prod")
            # customer objections: lost reasons + quotation rejection reasons + negative interaction topics
            lost = fd["opps"][fd["opps"].outcome == "Lost"].lost_reason.value_counts().rename("lost_opportunities")
            qrej = fd["quotes"][fd["quotes"].quotation_status == "Lost"].rejection_reason.value_counts().rename("lost_quotations")
            neg = m["interactions"][m["interactions"].outcome == "Negative"].discussion_topic.value_counts().rename("negative_conversations")
            obj = pd.concat([lost, qrej], axis=1).fillna(0).astype(int).reset_index().rename(columns={"index": "objection"})
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Customer objections** – loss and quotation-rejection reasons")
                st.dataframe(obj, hide_index=True, width="stretch")
            with c2:
                st.markdown("**Topics of negative sales conversations**")
                st.dataframe(neg.reset_index(), hide_index=True, width="stretch")
            st.markdown("##### Recommendations to Marketing (generated from current data)")
            recs = []
            for r in s2m[s2m.mqls >= 10].head(3).itertuples():
                recs.append(dict(title=f"{r.source_channel}: {r.rejection_rate_pct:.0f}% of MQLs rejected",
                                 observation=f"Top rejection reason '{r.top_rejection_reason}'; {r.win_per_100_mql:.1f} wins per 100 MQLs.",
                                 diagnosis="Targeting / qualification questions admit enquiries Sales cannot work.",
                                 decision=revops.REASON_FIX.get(r.top_rejection_reason, "Refine targeting with Sales"), owner="Marketing manager",
                                 function="Marketing", outcome="−10 pp rejection rate", metric_key="mql_rejection_pct", measurement="Rejection rate by channel, monthly"))
            if len(ind):
                best = ind[ind.mqls >= 10].sort_values("won_per_100_mql", ascending=False).head(1)
                for r in best.itertuples():
                    recs.append(dict(title=f"Shift targeting toward {r.industry_name}", observation=f"{r.won_per_100_mql:.1f} wins per 100 MQLs (best industry with ≥10 MQLs).",
                                     diagnosis="High application fit and short qualification path.", decision="Increase ABM and exhibition focus on this industry; build application case studies.",
                                     owner="Marketing manager", function="Marketing", outcome="More SQLs at equal spend", metric_key="sal_to_sql_pct", measurement="SQLs from industry, monthly"))
            if len(lost):
                recs.append(dict(title=f"Address objection: {lost.index[0]}", observation=f"{lost.iloc[0]} lost opportunities cite '{lost.index[0]}'.",
                                 diagnosis="Value of engineered / customised solutions not communicated early enough.",
                                 decision="Create value-proof content (lifecycle cost, calibration traceability, delivery reliability) for sales and campaigns.",
                                 owner="Product marketing", function="Product management", outcome="+3 pp quotation conversion", metric_key="quote_conversion_pct",
                                 measurement="Quotation conversion, quarterly"))
            for i, x in enumerate(recs):
                actions_ui.insight_card(x, "Feedback › Sales→Marketing", f"fb_s2m_{i}")
    if 'Marketing → Sales' in slots:
        with slots['Marketing → Sales']:
            st.markdown("<div class='tg-insight tg-warn'><b>Observed engagement</b> = recorded touchpoints (seminar attendance, booth visits, webinar "
                        "registrations, email clicks, referrals). <b>Inferred purchase intent</b> = model probability and the composite engagement index – "
                        "estimates, not facts. Anonymous website sessions are shown only as aggregate product-demand signals because they are not "
                        "linked to accounts in this dataset.</div>", unsafe_allow_html=True)
            eng = revops.engagement_signals(m, lc, as_of)
            try:
                sc = state.scored().set_index("lead_id").conversion_probability
                eng["model_probability"] = eng.lead_id.map(sc)
            except Exception:
                eng["model_probability"] = np.nan
            eng["inferred_priority"] = np.select([(eng.engagement_index >= 50) & (eng.model_probability >= eng.model_probability.median()),
                                                  (eng.engagement_index >= 50) | (eng.model_probability >= eng.model_probability.quantile(0.75))],
                                                 ["Call first", "Call this week"], "Nurture")
            ui.kpi_row([("Open MQLs without opportunity", num(len(eng))), ("With high-intent touches", num((eng.high_intent_touches > 0).sum())),
                        ("Touched in last 30 days", num((eng.days_since_last_touch <= 30).sum())), ("'Call first'", num((eng.inferred_priority == "Call first").sum()))], cols=4)
            view = eng.sort_values(["inferred_priority", "engagement_index"], ascending=[True, False])
            view = view.rename(columns={"observed_touches": "[Observed] touches", "high_intent_touches": "[Observed] high-intent touches",
                                        "channels_engaged": "[Observed] channels", "days_since_last_touch": "[Observed] days since last touch",
                                        "engagement_index": "[Inferred] engagement index", "model_probability": "[Inferred] model probability",
                                        "inferred_priority": "[Inferred] priority"})
            st.dataframe(view[["lead_id", "customer_name", "product_name", "source_channel", "salesperson_name", "[Observed] touches", "[Observed] high-intent touches",
                               "[Observed] channels", "[Observed] days since last touch", "[Inferred] engagement index", "[Inferred] model probability", "[Inferred] priority"]].head(200),
                         hide_index=True, width="stretch",
                         column_config={"[Inferred] model probability": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f")})
            st.caption("Engagement index (rule-based, 0–100) = 10 per touch (max 5) + 15 per high-intent touch + 20 if touched in the last 30 days.")
            ws = m["sessions"]
            ws = ws[ws.session_date > as_of - pd.Timedelta(days=90)]
            pd_ = ws.groupby("category").agg(sessions=("session_id", "count"), catalogue_downloads=("catalogue_download", "sum"),
                                              enquiries=("enquiry_submitted", "sum")).reset_index()
            ui.chart(ch.grouped_bar(pd_.sort_values("sessions"), "category", ["sessions", "catalogue_downloads", "enquiries"],
                                    "[Observed] anonymous web demand by product category – last 90 days (simulated sessions)", None, "Count",
                                    names=["Product-page sessions", "Catalogue downloads", "Enquiries"], height=440), pd_, "fb_web")
            st.caption("Use: brief sales on categories with rising product-page interest; it is market-level demand, not an account-level buying signal.")
