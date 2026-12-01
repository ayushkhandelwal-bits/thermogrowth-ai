"""Data-driven strategy recommendation engine.

Each recommendation is generated from the CURRENT dataset (so it changes when data changes),
carries its evidence, an assumption set that can be transferred to the Strategy Simulator,
and an expected outcome computed by the scenario engine (a modelled estimate).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import scenario_engine as se
from src.analytics import safe_div


def _conf(n: int) -> str:
    return "High" if n >= 150 else ("Medium" if n >= 50 else "Low")


def recommendations(model: dict, base: dict, channel_perf: pd.DataFrame, opp_scores: pd.DataFrame,
                    mro_pred: pd.DataFrame, xsell: pd.DataFrame) -> list[dict]:
    recs = []
    default = se.default_assumptions(base)
    ref = se.simulate(base, default, len(xsell))

    def outcome(a):
        r = se.simulate(base, a, len(xsell))
        return dict(incremental_revenue=r["revenue"] - ref["revenue"], incremental_gp=r["gross_profit"] - ref["gross_profit"],
                    incremental_spend=r["marketing_spend"] - ref["marketing_spend"])

    leads, opps = model["leads"], model["opportunities"]

    # 1 Acquisition – reallocate budget toward higher-yield channels
    cp = channel_perf[channel_perf.spend > 0].copy()
    if len(cp) >= 4:
        cp["gp_per_rupee"] = cp.gross_profit / cp.spend
        top = cp.nlargest(2, "gp_per_rupee").source_channel.tolist()
        bottom = cp.nsmallest(2, "gp_per_rupee").source_channel.tolist()
        a = se.default_assumptions(base)
        moved = 0.0
        for c in bottom:
            m = a["allocation"][c] * 0.3
            a["allocation"][c] -= m
            moved += m
        for c in top:
            a["allocation"][c] += moved / 2
        recs.append(dict(
            area="Acquisition", title=f"Shift ~30% of {', '.join(bottom)} budget to {', '.join(top)}",
            evidence=(f"Last-touch gross profit per ₹ of spend: {', '.join(f'{r.source_channel} {r.gp_per_rupee:.2f}' for r in cp.nlargest(2, 'gp_per_rupee').itertuples())} "
                      f"vs {', '.join(f'{r.source_channel} {r.gp_per_rupee:.2f}' for r in cp.nsmallest(2, 'gp_per_rupee').itertuples())}."),
            investment="Budget-neutral reallocation", implementation_time="1–2 months",
            dependencies="Consistent lead-source capture; campaign tagging in CRM",
            risks="Last-touch attribution over-credits closing channels; validate with a holdout test before scaling.",
            confidence=_conf(int(cp.enquiries.sum())), assumptions=a, **outcome(a)))

    # 2 Acquisition – focus on top product-industry combinations
    if len(opp_scores):
        top3 = opp_scores.head(3)
        a = se.default_assumptions(base)
        a["priority_combos"] = [f"{r.category} × {r.industry_name}" for r in top3.itertuples()]
        a["priority_budget_share_pct"] = 15
        a["priority_conversion_uplift_pct"] = 10
        a["industry_focus"] = list(dict.fromkeys(top3.industry_name))
        a["industry_focus_shift_pct"] = 15
        recs.append(dict(
            area="Acquisition", title="Product-specific campaigns / ABM for the top 3 product-industry combinations",
            evidence="Top opportunity scores: " + "; ".join(f"{r.category} × {r.industry_name} ({r.opportunity_score:.0f})" for r in top3.itertuples()),
            investment="≈15% of marketing budget re-targeted", implementation_time="2–3 months",
            dependencies="Application content per industry; sales specialist capacity",
            risks="Opportunity score uses simulated relevance; not a verified market size.",
            confidence="Medium", assumptions=a, **outcome(a)))

    # 3 Conversion – response time
    q = leads[(leads.qualified == 1)]
    if len(q) > 40:
        fast = q[q.first_response_hours <= q.first_response_hours.quantile(0.25)]
        slow = q[q.first_response_hours >= q.first_response_hours.quantile(0.75)]
        a = se.default_assumptions(base)
        a["response_time_reduction_pct"] = 35
        recs.append(dict(
            area="Conversion", title="Cut first-response time by ~35% (SLA: same business day)",
            evidence=(f"Qualified leads answered fastest (≤{fast.first_response_hours.max():.0f} h) won {fast.won.mean():.0%} vs "
                      f"{slow.won.mean():.0%} for the slowest quartile (≥{slow.first_response_hours.min():.0f} h). "
                      f"Estimated response elasticity {base['response_elasticity']:.2f}."),
            investment="Inside-sales triage capacity; CRM alerts", implementation_time="1 month",
            dependencies="Lead routing rules; rep capacity",
            risks="Correlation, not proven causation: faster responders may also get better leads.",
            confidence=_conf(len(q)), assumptions=a, **outcome(a)))

    # 4 Conversion – quotation / negotiation
    dec = opps[opps.outcome.isin(["Won", "Lost"])]
    if len(dec):
        lr = dec[dec.outcome == "Lost"].lost_reason.value_counts(normalize=True)
        a = se.default_assumptions(base)
        a["quotation_uplift_pp"] = 4
        a["negotiation_uplift_pp"] = 3
        recs.append(dict(
            area="Conversion", title="Quotation turnaround & value-selling programme",
            evidence=f"Top lost reasons: {', '.join(f'{k} {v:.0%}' for k, v in lr.head(3).items())}. "
                     f"Quotation-stage win rate {safe_div(dec[dec.max_stage_idx >= 4].won.sum(), (dec.max_stage_idx >= 4).sum()):.0%}.",
            investment="Quote templates, pricing guidance, competitor battle cards", implementation_time="2–4 months",
            dependencies="Costing inputs from engineering; approval workflow",
            risks="Discounting to win can erode margin – track gross margin alongside win rate.",
            confidence=_conf(len(dec)), assumptions=a, **outcome(a)))

    # 5 Retention – reactivation
    if mro_pred is not None and len(mro_pred):
        lapsed = mro_pred[mro_pred.status.isin(["Lapsed / possible churn", "Overdue"])]
        a = se.default_assumptions(base)
        a["reactivation_pct"] = 15
        a["engagement_uplift_pct"] = 10
        recs.append(dict(
            area="Retention", title="Reactivation programme for overdue / lapsed MRO accounts",
            evidence=f"{lapsed.customer_id.nunique()} customers have overdue or lapsed reorder windows "
                     f"(historic avg value ₹{lapsed.avg_value.sum() / 1e5:,.1f} L per cycle); {base['inactive_customers']} customers inactive >180 days.",
            investment="Account-manager time; service visits", implementation_time="1–3 months",
            dependencies="Installed-base data; MRO contact list", risks="Some lapsed accounts may have closed plants or switched permanently.",
            confidence=_conf(len(lapsed)), assumptions=a, **outcome(a)))

    # 6 Retention – cross-sell
    if xsell is not None and len(xsell):
        a = se.default_assumptions(base)
        a["cross_sell_pct"] = 8
        recs.append(dict(
            area="Retention", title="Targeted cross-sell to existing buyers",
            evidence=f"{len(xsell)} customer-category suggestions with lift ≥1 and industry relevance ≥0.6; most common: "
                     f"{xsell.suggested_category.value_counts().index[0]}.",
            investment="Bundled offers; application engineering support", implementation_time="2–3 months",
            dependencies="Product-industry mapping validated by product managers",
            risks="Relevance scores are simulated assumptions.", confidence="Medium", assumptions=a, **outcome(a)))

    # 7 Expansion – distributors
    cust = model["customers"]
    dist = model["distributors"]
    cov = cust.groupby("region").size().to_frame("customers").join(dist[dist.status == "Active"].groupby("region").size().rename("distributors")).fillna(0)
    cov["customers_per_distributor"] = cov.customers / cov.distributors.replace(0, np.nan)
    gap = cov.customers_per_distributor.fillna(cov.customers).idxmax()
    a = se.default_assumptions(base)
    a.update(new_distributors=3, distributor_geography=gap)
    recs.append(dict(
        area="Expansion", title=f"Appoint 3 distributors in {gap}",
        evidence=f"{gap}: {int(cov.loc[gap, 'customers'])} simulated customers vs {int(cov.loc[gap, 'distributors'])} active distributors.",
        investment=f"≈₹{a['distributor_cost_each'] * 3 / 1e5:,.0f} L onboarding & support", implementation_time="6–12 months",
        dependencies="Channel policy; distributor training; stock",
        risks="Ramp-up slower than assumed; channel conflict with direct sales.", confidence="Low", assumptions=a, **outcome(a)))

    # 8 Profitability – lead-score cutoff to free capacity
    curve = base["score_curve"]
    if len(curve) > 3:
        r30 = curve[curve.cutoff_pct == 30].iloc[0]
        a = se.default_assumptions(base)
        a["lead_score_cutoff_pct"] = 30
        recs.append(dict(
            area="Profitability", title="Route the lowest-scoring 30% of enquiries to low-touch nurture",
            evidence=f"Top 70% of leads by priority score retain {r30.value_won:.0%} of historically won value.",
            investment="None (process change)", implementation_time="<1 month",
            dependencies="Agreed scoring rules; nurture content",
            risks="Some good leads are mis-scored; monitor won value from nurtured leads.",
            confidence=_conf(len(leads)), assumptions=a, **outcome(a)))
    return recs
