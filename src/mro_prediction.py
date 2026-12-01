"""MRO repeat-purchase prediction.

Approaches compared on a leave-last-purchase-out backtest:
  A. Universal rule – every product reorders every 180 days (naïve baseline)
  B. Category median interval – product-specific, not customer-specific
  C. Customer × product mean interval (falls back to B with <2 intervals)
Predicted demand is NOT a confirmed order.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

UNIVERSAL_DAYS = 180
HIT_TOLERANCE_DAYS = 30


def purchase_pairs(lines: pd.DataFrame) -> pd.DataFrame:
    l = lines[lines.order_status != "Cancelled"]
    g = l.groupby(["customer_id", "product_id", "purchase_date"]).agg(value=("transaction_value", "sum")).reset_index()
    return g.sort_values(["customer_id", "product_id", "purchase_date"])


def _intervals(g: pd.DataFrame) -> pd.DataFrame:
    g = g.copy()
    g["gap"] = g.groupby(["customer_id", "product_id"]).purchase_date.diff().dt.days
    return g


def category_medians(g: pd.DataFrame, prod_cat: dict) -> pd.Series:
    gi = _intervals(g).dropna(subset=["gap"])
    gi["category"] = gi.product_id.map(prod_cat)
    return gi.groupby("category").gap.median()


def predict(lines: pd.DataFrame, products: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    prod_cat = dict(zip(products.product_id, products.category))
    g = purchase_pairs(lines)
    cat_med = category_medians(g, prod_cat)
    gi = _intervals(g)
    s = gi.groupby(["customer_id", "product_id"]).agg(purchases=("purchase_date", "count"), first=("purchase_date", "min"),
                                                       last_purchase=("purchase_date", "max"), mean_gap=("gap", "mean"),
                                                       std_gap=("gap", "std"), avg_value=("value", "mean"),
                                                       total_value=("value", "sum")).reset_index()
    s["category"] = s.product_id.map(prod_cat)
    s["category_median_gap"] = s.category.map(cat_med)
    s["interval_days"] = np.where(s.purchases >= 3, s.mean_gap, np.where(s.purchases == 2, 0.5 * s.mean_gap + 0.5 * s.category_median_gap,
                                                                          s.category_median_gap))
    s["interval_days"] = s.interval_days.fillna(UNIVERSAL_DAYS)
    s["interval_basis"] = np.where(s.purchases >= 3, "Customer-product history",
                                   np.where(s.purchases == 2, "Blend: customer + category", "Category median"))
    cv = (s.std_gap / s.mean_gap).fillna(0.5)
    spread = (s.interval_days * cv.clip(0.1, 0.6)).clip(lower=10)
    s["expected_next"] = s.last_purchase + pd.to_timedelta(s.interval_days, unit="D")
    s["window_start"] = s.expected_next - pd.to_timedelta(spread, unit="D")
    s["window_end"] = s.expected_next + pd.to_timedelta(spread, unit="D")
    s["days_since_last"] = (as_of - s.last_purchase).dt.days
    s["days_to_expected"] = (s.expected_next - as_of).dt.days
    conf = np.where(s.purchases >= 4, 0.8, np.where(s.purchases == 3, 0.65, np.where(s.purchases == 2, 0.45, 0.25))) * \
        np.clip(1.2 - cv, 0.4, 1.0)
    s["confidence_score"] = conf.round(2)
    s["confidence"] = pd.cut(s.confidence_score, [-1, 0.3, 0.55, 2], labels=["Low", "Medium", "High"]).astype(str)
    overdue_ratio = s.days_since_last / s.interval_days
    s["status"] = np.select([overdue_ratio > 2.0, s.window_end < as_of, s.window_start <= as_of + pd.Timedelta(days=30)],
                            ["Lapsed / possible churn", "Overdue", "Due within 30 days"], default="Not yet due")
    s["recommended_follow_up"] = s.apply(_followup, axis=1)
    s["expected_value"] = s.avg_value * s.confidence_score
    return s.sort_values(["status", "days_to_expected"])


def _followup(r) -> str:
    if r.status == "Lapsed / possible churn":
        return "Reactivation call: check installed base, competitor switch or plant shutdown"
    if r.status == "Overdue":
        return "Call maintenance / purchase team; offer quote based on last order"
    if r.status == "Due within 30 days":
        return "Send replenishment reminder & pre-filled quote"
    return "Monitor; include in next account review"


def backtest(lines: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    """Hold out each pair's last purchase (pairs with ≥3 purchases) and predict its date from earlier history."""
    prod_cat = dict(zip(products.product_id, products.category))
    g = purchase_pairs(lines)
    g["n"] = g.groupby(["customer_id", "product_id"]).purchase_date.transform("count")
    g = g[g.n >= 3]
    if g.empty:
        return pd.DataFrame()
    g["rank_desc"] = g.groupby(["customer_id", "product_id"]).cumcount(ascending=False)
    hist, target = g[g.rank_desc > 0], g[g.rank_desc == 0]
    cat_med = category_medians(hist, prod_cat)
    hi = _intervals(hist)
    pair = hi.groupby(["customer_id", "product_id"]).agg(last=("purchase_date", "max"), mean_gap=("gap", "mean")).reset_index()
    pair = pair.merge(target[["customer_id", "product_id", "purchase_date"]], on=["customer_id", "product_id"])
    pair["category"] = pair.product_id.map(prod_cat)
    preds = {
        "A. Universal 180-day rule": pair["last"] + pd.Timedelta(days=UNIVERSAL_DAYS),
        "B. Category median interval": pair["last"] + pd.to_timedelta(pair.category.map(cat_med).fillna(UNIVERSAL_DAYS), unit="D"),
        "C. Customer × product interval": pair["last"] + pd.to_timedelta(pair.mean_gap.fillna(UNIVERSAL_DAYS), unit="D"),
    }
    rows = []
    for name, p in preds.items():
        err = (p - pair.purchase_date).dt.days.abs()
        rows.append(dict(approach=name, pairs_tested=len(pair), mean_abs_error_days=err.mean(), median_abs_error_days=err.median(),
                         hit_rate_within_30d_pct=(err <= HIT_TOLERANCE_DAYS).mean() * 100))
    return pd.DataFrame(rows)


def repeat_metrics(orders: pd.DataFrame, customers: pd.DataFrame, as_of: pd.Timestamp) -> dict:
    o = orders[orders.booked == 1]
    per = o.groupby("customer_id").order_id.count()
    existing_ids = set(customers[customers.is_existing_customer == 1].customer_id)
    last = o.groupby("customer_id").order_date.max()
    return dict(
        repeat_purchase_rate=(per >= 2).mean() * 100 if len(per) else np.nan,
        buying_customers=int(len(per)),
        revenue_existing_customers=o[o.customer_id.isin(existing_ids)].revenue.sum(),
        revenue_existing_share=o[o.customer_id.isin(existing_ids)].revenue.sum() / max(o.revenue.sum(), 1) * 100,
        inactive_180d=int(((as_of - last).dt.days > 180).sum()),
        mro_revenue=o[o.business_type == "MRO"].revenue.sum(),
    )


def retention_cohorts(orders: pd.DataFrame) -> pd.DataFrame:
    """Quarterly cohort retention: share of customers (by first-order quarter) ordering in later quarters."""
    o = orders[orders.booked == 1].copy()
    o["q"] = o.order_date.dt.to_period("Q")
    first = o.groupby("customer_id").q.min().rename("cohort")
    o = o.join(first, on="customer_id")
    o["age"] = (o.q - o.cohort).apply(lambda x: x.n)
    m = o.groupby(["cohort", "age"]).customer_id.nunique().unstack(fill_value=0)
    ret = m.div(m[0], axis=0) * 100
    ret.index = ret.index.astype(str)
    return ret.round(1)
