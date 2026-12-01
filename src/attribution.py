"""Marketing attribution (first-touch, last-touch, linear) and an incrementality test calculator.

Attributed revenue is a credit-allocation convention, NOT proof of incremental revenue.
Only revenue from orders that trace back to a lead (marketing-sourced) is attributed;
direct repeat orders are excluded.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

MODELS = ["First-touch", "Last-touch", "Linear multi-touch"]

LIMITATIONS = {
    "First-touch": "Gives all credit to the channel that first created awareness; ignores nurturing and closing touches.",
    "Last-touch": "Gives all credit to the touch immediately before the enquiry; over-credits bottom-funnel channels (search, email).",
    "Linear multi-touch": "Splits credit equally across recorded touches; ignores that touches differ in influence and misses unrecorded offline influence.",
}


def attribute(touchpoints: pd.DataFrame, leads: pd.DataFrame, opps: pd.DataFrame, orders: pd.DataFrame,
              model: str) -> pd.DataFrame:
    """Return attributed enquiries, opportunities, revenue and gross profit per channel."""
    tp = touchpoints[touchpoints.lead_id.isin(leads.lead_id)].copy()
    if tp.empty:
        return pd.DataFrame(columns=["channel", "enquiries", "opportunities", "won_orders", "revenue", "gross_profit"])
    tp = tp.sort_values(["lead_id", "touchpoint_sequence"])
    n = tp.groupby("lead_id").touchpoint_id.transform("count")
    if model == "First-touch":
        tp["w"] = (tp.groupby("lead_id").cumcount() == 0).astype(float)
    elif model == "Last-touch":
        tp["w"] = (tp.groupby("lead_id").cumcount() == n - 1).astype(float)
    else:
        tp["w"] = 1.0 / n
    o = opps[["opportunity_id", "lead_id"]]
    rev = orders.dropna(subset=["opportunity_id"])[["order_id", "opportunity_id", "revenue", "gross_profit"]].merge(o, on="opportunity_id")
    rev_by_lead = rev.groupby("lead_id").agg(revenue=("revenue", "sum"), gp=("gross_profit", "sum"), won_orders=("order_id", "count"))
    opp_by_lead = o.groupby("lead_id").size().rename("opps")
    tp = tp.join(rev_by_lead, on="lead_id").join(opp_by_lead, on="lead_id").fillna({"revenue": 0, "gp": 0, "won_orders": 0, "opps": 0})
    out = tp.assign(enq=tp.w, op=tp.w * tp.opps, wo=tp.w * tp.won_orders, r=tp.w * tp.revenue, g=tp.w * tp.gp) \
        .groupby("channel")[["enq", "op", "wo", "r", "g"]].sum()
    out.columns = ["enquiries", "opportunities", "won_orders", "revenue", "gross_profit"]
    return out.reset_index().sort_values("revenue", ascending=False)


def compare_models(touchpoints, leads, opps, orders, spend_by_channel: pd.Series) -> pd.DataFrame:
    frames = []
    for m in MODELS:
        a = attribute(touchpoints, leads, opps, orders, m)
        a["model"] = m
        frames.append(a)
    df = pd.concat(frames, ignore_index=True)
    df["spend"] = df.channel.map(spend_by_channel).fillna(0)
    df["attributed_roi_pct"] = np.where(df.spend > 0, (df.gross_profit - df.spend) / df.spend * 100, np.nan)
    return df


def incrementality_test(test_n: int, test_conv: int, ctrl_n: int, ctrl_conv: int, alpha: float = 0.05) -> dict:
    """Two-proportion z-test for a holdout / geo experiment (test exposed vs. control held out)."""
    if min(test_n, ctrl_n) <= 0:
        return {}
    p1, p0 = test_conv / test_n, ctrl_conv / ctrl_n
    pooled = (test_conv + ctrl_conv) / (test_n + ctrl_n)
    se = np.sqrt(pooled * (1 - pooled) * (1 / test_n + 1 / ctrl_n)) if 0 < pooled < 1 else np.nan
    z = (p1 - p0) / se if se and se > 0 else np.nan
    p = 2 * (1 - stats.norm.cdf(abs(z))) if not np.isnan(z) else np.nan
    se_diff = np.sqrt(p1 * (1 - p1) / test_n + p0 * (1 - p0) / ctrl_n)
    zc = stats.norm.ppf(1 - alpha / 2)
    return dict(test_rate=p1, control_rate=p0, absolute_lift=p1 - p0,
                relative_lift_pct=(p1 / p0 - 1) * 100 if p0 > 0 else np.nan,
                ci_low=p1 - p0 - zc * se_diff, ci_high=p1 - p0 + zc * se_diff, z=z, p_value=p,
                incremental_conversions=(p1 - p0) * test_n, significant=bool(p < alpha) if not np.isnan(p) else False)


def required_sample_size(baseline_rate: float, min_detectable_lift_pct: float, alpha=0.05, power=0.8) -> int:
    p0 = baseline_rate
    p1 = p0 * (1 + min_detectable_lift_pct / 100)
    if not (0 < p0 < 1 and 0 < p1 < 1):
        return 0
    za, zb = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    pbar = (p0 + p1) / 2
    n = ((za * np.sqrt(2 * pbar * (1 - pbar)) + zb * np.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2) / (p1 - p0) ** 2
    return int(np.ceil(n))
