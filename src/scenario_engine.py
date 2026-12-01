"""Strategy simulation engine.

1. `estimate_baseline` derives a 12-month SYNTHETIC BASELINE from the database
   (channel spend & leads, stage conversions, order values, margins, MRO run-rate).
2. `simulate` applies SCENARIO ASSUMPTIONS to that baseline and returns SCENARIO OUTPUTS.

Key modelling choices (all documented on the Strategy Simulator page):
- Leads respond to spend with diminishing returns: L = L0 × (S / S0)^b, 0 < b < 1.
- Funnel stages are chained multiplicatively, so stage conversions stay mathematically consistent:
  won = opps × P(tech | opp) × P(quote | tech) × P(neg | quote) × P(won | neg).
- Response-time effect uses an elasticity estimated from the data (clipped).
- MRO, reactivation, cross-sell and distributor revenue are separate additive streams that do not
  overlap with new-business revenue (reactivated customers are, by definition, currently inactive).
Outputs are modelled estimates, not forecasts of actual results.
"""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd

from src.data_generator import CHANNELS

DEFAULT_ELASTICITY = {"Google Search": 0.70, "SEO": 0.50, "LinkedIn": 0.65, "Industrial Exhibitions": 0.55,
                      "Technical Seminars": 0.60, "Webinars": 0.50, "Email Campaigns": 0.40, "Distributor Referrals": 0.45,
                      "OEM Referrals": 0.45, "Direct Sales Prospecting": 0.60, "Industry Partnerships": 0.50}


def _clip01(x):
    return float(np.clip(x, 0.0, 1.0))


def estimate_baseline(model: dict) -> dict:
    orders, leads, opps, camp = model["orders"], model["leads"], model["opportunities"], model["campaigns"]
    as_of = orders.order_date.max()
    start = as_of - pd.DateOffset(months=12)
    c12 = camp[camp.campaign_start_date > start]
    # align leads with the campaigns whose spend is in the window, so spend and response are consistent
    l12 = leads[leads.campaign_id.isin(c12.campaign_id)]
    o12 = orders[orders.order_date > start]
    ch = pd.DataFrame(index=list(CHANNELS))
    ch["spend"] = c12.groupby("source_channel").actual_spend.sum()
    ch["leads"] = l12.groupby("source_channel").size()
    ch["qualified_rate"] = l12.groupby("source_channel").qualified.mean()
    # lead→opportunity among qualified (mature leads only, to avoid counting not-yet-converted)
    mature = leads[(leads.enquiry_date <= as_of - pd.Timedelta(days=30))]
    qm = mature[mature.qualified == 1]
    ch["opp_rate_of_qualified"] = qm.groupby("source_channel").has_opportunity.mean()
    ch["project_share"] = l12.groupby("source_channel").business_type.apply(lambda s: (s == "Project/OEM").mean())
    ch = ch.fillna({"spend": 0, "leads": 0})
    ch["qualified_rate"] = ch.qualified_rate.fillna(l12.qualified.mean())
    ch["opp_rate_of_qualified"] = ch.opp_rate_of_qualified.fillna(qm.has_opportunity.mean())
    ch["project_share"] = ch.project_share.fillna(0.5)

    dec = opps[opps.outcome.isin(["Won", "Lost"])]
    stage = {}
    for bt, d in dec.groupby("business_type"):
        n = len(d)
        tech = (d.max_stage_idx >= 2).sum()
        quote = (d.max_stage_idx >= 4).sum()
        neg = (d.max_stage_idx >= 5).sum()
        won = d.won.sum()
        stage[bt] = dict(p_tech=tech / n if n else 0.8, p_quote=quote / tech if tech else 0.6,
                         p_neg=neg / quote if quote else 0.7, p_win=won / neg if neg else 0.6)
    won_orders = orders[orders.opportunity_id.notna()]
    bt_val = {}
    for bt in ["Project/OEM", "MRO"]:
        w = won_orders[won_orders.business_type == bt]
        bt_val[bt] = dict(aov=w.order_value.mean() if len(w) else 1e6,
                          fulfil=(w.revenue.sum() / w.order_value.sum()) if w.order_value.sum() else 0.9,
                          margin=(w.gross_profit.sum() / w.revenue.sum()) if w.revenue.sum() else 0.3,
                          opp_value=opps[opps.business_type == bt].opportunity_value.mean())
    won_new_share = (~dec[dec.won == 1].is_existing_customer.astype(bool)).mean() if dec.won.sum() else 0.5

    rep = o12[o12.order_type == "Repeat / replenishment"]
    last = orders[orders.booked == 1].groupby("customer_id").order_date.max()
    inactive = int(((as_of - last).dt.days > 180).sum())
    active_rep_cust = rep.customer_id.nunique()

    # response-time elasticity of lead→opportunity conversion (log-log slope across quartiles)
    try:
        qm2 = qm.assign(rq=pd.qcut(qm.first_response_hours, 4, duplicates="drop"))
        grp = qm2.groupby("rq", observed=True).agg(h=("first_response_hours", "median"), c=("has_opportunity", "mean"))
        slope = np.polyfit(np.log(grp.h), np.log(grp.c.clip(lower=1e-3)), 1)[0]
        resp_el = float(np.clip(-slope, 0.03, 0.4))
    except Exception:
        resp_el = 0.12

    # lead-score cutoff curve (strategy B): share kept vs qualified & won per lead
    ls = mature.sort_values("lead_score")
    curve = []
    for pct in range(0, 91, 10):
        kept = ls.iloc[int(len(ls) * pct / 100):]
        curve.append(dict(cutoff_pct=pct, kept_share=len(kept) / max(len(ls), 1), qualified_rate=kept.qualified.mean(),
                          won_per_lead=kept.won.mean(), value_won=kept.won.mul(kept.estimated_value).sum() / max(ls.won.mul(ls.estimated_value).sum(), 1)))
    curve = pd.DataFrame(curve)

    ind = mature.groupby("industry_name").agg(leads=("lead_id", "count"), won_rate=("won", "mean"),
                                               value=("estimated_value", "mean"))
    return dict(
        as_of=str(as_of.date()), window=f"{start.date()} → {as_of.date()}",
        channels=ch, stage=stage, bt_val=bt_val, won_new_share=float(won_new_share),
        mro_revenue=float(rep.revenue.sum()), mro_gp=float(rep.gross_profit.sum()), mro_orders=int(len(rep)),
        mro_aov=float(rep.order_value.mean()) if len(rep) else 1e5,
        mro_rev_per_active=float(rep.revenue.sum() / max(active_rep_cust, 1)), inactive_customers=inactive,
        active_repeat_customers=int(active_rep_cust), response_elasticity=resp_el,
        median_response_hours=float(leads.first_response_hours.median()),
        score_curve=curve, industry=ind, reps=int((model["sales_team"].active_status == "Active").sum()),
        distributor_rev_per_active=float(o12[o12.sales_channel == "Distributor"].revenue.sum() /
                                         max((model["distributors"].status == "Active").sum(), 1)),
        distributor_aov=float(o12[o12.sales_channel == "Distributor"].order_value.mean() or 1e5),
    )


def default_assumptions(base: dict) -> dict:
    ch = base["channels"]
    total = float(ch.spend.sum())
    return dict(
        horizon_months=12,
        total_budget=total,
        allocation={c: (float(ch.spend[c]) / total if total else 1 / len(ch)) for c in ch.index},
        elasticity=dict(DEFAULT_ELASTICITY),
        qualification_uplift_pp=0.0,
        lead_score_cutoff_pct=0,
        industry_focus=[], industry_focus_shift_pct=0.0,
        response_time_reduction_pct=0.0,
        followup_uplift_pct=0.0,
        tech_discussion_uplift_pp=0.0, quotation_uplift_pp=0.0, negotiation_uplift_pp=0.0,
        new_distributors=0, distributor_activation_pct=60.0, distributor_orders_per_year=8.0,
        distributor_aov=round(base["distributor_aov"], -3), distributor_cost_each=600_000.0, distributor_margin_pct=22.0,
        distributor_geography="International",
        reactivation_pct=0.0, repeat_uplift_pct=0.0, cross_sell_pct=0.0, cross_sell_eligible=0,
        mro_aov_change_pct=0.0, engagement_uplift_pct=0.0,
        priority_combos=[], priority_budget_share_pct=0.0, priority_conversion_uplift_pct=0.0,
    )


def preset(base: dict, name: str) -> dict:
    a = default_assumptions(base)
    if name == "Conservative":
        a.update(total_budget=a["total_budget"] * 0.9, qualification_uplift_pp=-2, quotation_uplift_pp=-3,
                 reactivation_pct=5, repeat_uplift_pct=-5)
    elif name == "Growth / Aggressive":
        al = dict(a["allocation"])
        for c, k in [("LinkedIn", 1.3), ("Industrial Exhibitions", 1.2), ("Technical Seminars", 1.3), ("Email Campaigns", 0.8)]:
            al[c] = al.get(c, 0) * k
        s = sum(al.values())
        a.update(total_budget=a["total_budget"] * 1.25, allocation={k: v / s for k, v in al.items()},
                 response_time_reduction_pct=40, followup_uplift_pct=10, quotation_uplift_pp=5, negotiation_uplift_pp=3,
                 new_distributors=5, reactivation_pct=20, repeat_uplift_pct=8, cross_sell_pct=10)
    return a


def simulate(base: dict, a: dict, cross_sell_eligible: int | None = None) -> dict:
    a = copy.deepcopy(a)
    h = a.get("horizon_months", 12) / 12.0
    ch = base["channels"].copy()
    # ---- Strategy A: spend → leads with diminishing returns
    rows = []
    for c in ch.index:
        s0, l0 = float(ch.spend[c]), float(ch.leads[c])
        s1 = a["total_budget"] * a["allocation"].get(c, 0.0)
        b = a["elasticity"].get(c, 0.6)
        if s0 > 0 and l0 > 0:
            leads = l0 * (s1 / s0) ** b if s1 > 0 else 0.0
        else:
            cpl = (ch.spend.sum() / max(ch.leads.sum(), 1)) * 1.5
            leads = (s1 / cpl) ** b if s1 > 0 else 0.0
        rows.append(dict(channel=c, spend=s1 * h, leads=leads * h, q_rate=ch.qualified_rate[c],
                         opp_rate=ch.opp_rate_of_qualified[c], project_share=ch.project_share[c]))
    df = pd.DataFrame(rows)

    # ---- Strategy F: prioritised product-industry combos get a budget share and conversion uplift
    prio_share = a.get("priority_budget_share_pct", 0) / 100.0
    prio_uplift = a.get("priority_conversion_uplift_pct", 0) / 100.0 if a.get("priority_combos") else 0.0

    # ---- Strategy B: lead-score cutoff and industry focus
    curve = base["score_curve"]
    cut = int(round(a.get("lead_score_cutoff_pct", 0) / 10.0) * 10)
    row0, rowc = curve.iloc[0], curve[curve.cutoff_pct == cut].iloc[0] if (curve.cutoff_pct == cut).any() else curve.iloc[0]
    kept = rowc.kept_share
    q_mult = rowc.qualified_rate / row0.qualified_rate if row0.qualified_rate else 1
    win_retained = rowc.value_won  # share of won value retained when bottom leads are not worked
    ind = base["industry"]
    focus = a.get("industry_focus", [])
    shift = a.get("industry_focus_shift_pct", 0) / 100.0
    mix_mult = 1.0
    if focus and shift and ind.leads.sum():
        w0 = ind.leads / ind.leads.sum()
        fin = w0.index.isin(focus)
        f_share = w0[fin].sum()
        if 0 < f_share < 1:
            w1 = w0.copy()
            w1[fin] = w0[fin] * (1 + shift)
            w1[~fin] = w0[~fin] * (1 - shift * f_share / (1 - f_share))
            w1 = w1.clip(lower=0) / w1.clip(lower=0).sum()
            v0 = (w0 * ind.won_rate * ind.value).sum()
            v1 = (w1 * ind.won_rate * ind.value).sum()
            mix_mult = v1 / v0 if v0 else 1.0

    # ---- Strategy C: conversion levers
    red = np.clip(a.get("response_time_reduction_pct", 0) / 100.0, 0, 0.9)
    resp_mult = (1 - red) ** (-base["response_elasticity"]) if red > 0 else 1.0
    follow = 1 + a.get("followup_uplift_pct", 0) / 100.0

    enquiries = df.leads.sum() * kept
    df["qualified"] = df.leads * kept * np.clip(df.q_rate * q_mult + a.get("qualification_uplift_pp", 0) / 100.0, 0, 1)
    df["opps"] = df.qualified * np.clip(df.opp_rate * resp_mult * follow * (1 + prio_uplift * prio_share), 0, 1)
    out_bt = {}
    total_won = total_quotes = total_rev = total_gp = pipeline = 0.0
    for bt, share_col in [("Project/OEM", "project_share"), ("MRO", None)]:
        share = df.project_share if bt == "Project/OEM" else (1 - df.project_share)
        o = float((df.opps * share).sum())
        st = base["stage"].get(bt, dict(p_tech=.8, p_quote=.6, p_neg=.7, p_win=.6))
        p_t = _clip01(st["p_tech"] + a.get("tech_discussion_uplift_pp", 0) / 100)
        p_q = _clip01(st["p_quote"])
        p_n = _clip01(st["p_neg"] + a.get("quotation_uplift_pp", 0) / 100)
        p_w = _clip01(st["p_win"] + a.get("negotiation_uplift_pp", 0) / 100)
        quotes = o * p_t * p_q
        won = quotes * p_n * p_w
        # value effects: lead-quality selection keeps a share of won value, industry mix shifts value
        # the chain already scales won by kept × q_mult; calibrate to the empirically retained won value
        cutoff_value_adj = (win_retained / max(kept * q_mult, 1e-9)) if cut else 1.0
        bv = base["bt_val"][bt]
        rev = won * bv["aov"] * bv["fulfil"] * mix_mult * cutoff_value_adj
        gp = rev * bv["margin"]
        out_bt[bt] = dict(opportunities=o, quotations=quotes, orders=won, revenue=rev, gross_profit=gp,
                          stage_conversions=dict(tech=p_t, quote=p_q, negotiation=p_n, win=p_w))
        total_won += won
        total_quotes += quotes
        total_rev += rev
        total_gp += gp
        pipeline += o * bv["opp_value"]

    # ---- Strategy E: MRO / existing-customer streams (separate from new business)
    mro_rev = base["mro_revenue"] * h * (1 + a.get("repeat_uplift_pct", 0) / 100) * (1 + a.get("mro_aov_change_pct", 0) / 100) \
        * (1 + 0.5 * a.get("engagement_uplift_pct", 0) / 100)
    mro_margin = base["mro_gp"] / base["mro_revenue"] if base["mro_revenue"] else 0.3
    mro_orders = base["mro_orders"] * h * (1 + a.get("repeat_uplift_pct", 0) / 100) * (1 + 0.5 * a.get("engagement_uplift_pct", 0) / 100)
    react_cust = base["inactive_customers"] * a.get("reactivation_pct", 0) / 100
    react_rev = react_cust * base["mro_rev_per_active"] * 0.6 * h  # first-year ramp
    elig = cross_sell_eligible if cross_sell_eligible is not None else a.get("cross_sell_eligible", 0)
    xs_orders = elig * a.get("cross_sell_pct", 0) / 100 * h
    xs_rev = xs_orders * base["mro_aov"] * (1 + a.get("mro_aov_change_pct", 0) / 100)

    # ---- Strategy D: distributor expansion
    nd = a.get("new_distributors", 0)
    act = nd * a.get("distributor_activation_pct", 0) / 100
    d_orders = act * a.get("distributor_orders_per_year", 0) * h
    d_rev = d_orders * a.get("distributor_aov", 0)
    d_gp = d_rev * a.get("distributor_margin_pct", 0) / 100
    d_cost = nd * a.get("distributor_cost_each", 0) * h
    d_contrib = d_gp - d_cost

    spend = float(df.spend.sum())
    revenue = total_rev + mro_rev + react_rev + xs_rev + d_rev
    gross_profit = total_gp + (mro_rev + react_rev + xs_rev) * mro_margin + d_gp - d_cost
    new_customers = total_won * base["won_new_share"]
    return dict(
        marketing_spend=spend, enquiries=float(enquiries), qualified=float(df.qualified.sum()),
        opportunities=float(df.opps.sum()), quotations=total_quotes, orders_new_business=total_won,
        orders_mro=mro_orders, orders_total=total_won + mro_orders + react_cust * 2 * h + xs_orders + d_orders,
        revenue_new_business=total_rev, revenue_mro=mro_rev, revenue_reactivation=react_rev, revenue_cross_sell=xs_rev,
        revenue_distributor=d_rev, revenue=revenue, gross_profit=gross_profit,
        gross_margin_pct=gross_profit / revenue * 100 if revenue else np.nan,
        cac=spend / new_customers if new_customers else np.nan,
        marketing_roi_pct=(total_gp - spend) / spend * 100 if spend else np.nan,
        expected_pipeline=pipeline, distributor_contribution=d_contrib,
        lead_to_order_pct=total_won / enquiries * 100 if enquiries else np.nan,
        workload_qualified_per_rep_month=float(df.qualified.sum()) / max(base["reps"], 1) / (12 * h),
        by_channel=df, by_business_type=out_bt,
    )


SUMMARY_KEYS = [("marketing_spend", "Marketing expenditure", "inr"), ("enquiries", "Enquiries", "n"),
                ("qualified", "Qualified enquiries", "n"), ("opportunities", "Opportunities", "n"),
                ("quotations", "Quotations", "n"), ("orders_total", "Orders (all streams)", "n"),
                ("revenue", "Revenue", "inr"), ("gross_profit", "Gross profit", "inr"), ("cac", "CAC", "inr"),
                ("marketing_roi_pct", "Marketing ROI % (new business GP)", "pct"),
                ("expected_pipeline", "Opportunity pipeline created", "inr"),
                ("lead_to_order_pct", "Lead-to-order conversion %", "pct")]


def summary_row(res: dict) -> dict:
    return {label: res[k] for k, label, _ in SUMMARY_KEYS}


SENSITIVITY_LEVERS = [
    ("total_budget", "Marketing budget ±20%", "mult", 0.2),
    ("qualification_uplift_pp", "Qualification rate ±5pp", "add", 5),
    ("response_time_reduction_pct", "Response time −0/−40%", "set", (0, 40)),
    ("followup_uplift_pct", "Follow-up effectiveness ±10%", "add", 10),
    ("tech_discussion_uplift_pp", "Technical discussion conv. ±5pp", "add", 5),
    ("quotation_uplift_pp", "Quotation conversion ±5pp", "add", 5),
    ("negotiation_uplift_pp", "Negotiation win rate ±5pp", "add", 5),
    ("repeat_uplift_pct", "Repeat purchase rate ±10%", "add", 10),
    ("reactivation_pct", "Reactivation rate 0/+20%", "set", (0, 20)),
    ("mro_aov_change_pct", "MRO order value ±10%", "add", 10),
]


def sensitivity(base: dict, a: dict, metric: str = "revenue", cross_sell_eligible: int = 0) -> pd.DataFrame:
    ref_val = simulate(base, a, cross_sell_eligible)[metric]
    rows = []
    for key, label, mode, delta in SENSITIVITY_LEVERS:
        lo, hi = copy.deepcopy(a), copy.deepcopy(a)
        if mode == "mult":
            lo[key] = a[key] * (1 - delta)
            hi[key] = a[key] * (1 + delta)
        elif mode == "add":
            lo[key] = a[key] - delta
            hi[key] = a[key] + delta
        else:
            lo[key], hi[key] = delta
        vlo = simulate(base, lo, cross_sell_eligible)[metric]
        vhi = simulate(base, hi, cross_sell_eligible)[metric]
        rows.append(dict(lever=label, low=vlo - ref_val, high=vhi - ref_val, swing=abs(vhi - vlo)))
    return pd.DataFrame(rows).sort_values("swing")
