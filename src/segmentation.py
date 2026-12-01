"""Customer segmentation: RFM scoring, K-Means clustering and value segments."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler


def rfm(orders: pd.DataFrame, customers: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    o = orders[orders.booked == 1]
    g = o.groupby("customer_id").agg(last_order=("order_date", "max"), first_order=("order_date", "min"),
                                     frequency=("order_id", "count"), monetary=("revenue", "sum"),
                                     gross_profit=("gross_profit", "sum"), aov=("order_value", "mean"))
    g["recency_days"] = (as_of - g.last_order).dt.days
    g = g.join(customers.set_index("customer_id")[["customer_name", "industry_name", "region", "customer_type",
                                                    "is_existing_customer", "company_size_band"]])

    def score(s, asc):
        r = s.rank(method="first", ascending=asc)
        return pd.qcut(r, 5, labels=[1, 2, 3, 4, 5]).astype(int) if len(s) >= 5 else pd.Series(3, index=s.index)

    g["R"] = score(g.recency_days, asc=False)
    g["F"] = score(g.frequency, asc=True)
    g["M"] = score(g.monetary, asc=True)
    g["RFM"] = g.R.astype(str) + g.F.astype(str) + g.M.astype(str)
    g["rfm_segment"] = g.apply(_rfm_label, axis=1)
    g["status"] = np.where(g.recency_days <= 180, "Active", "Inactive (>180 days)")
    g["repeat_purchaser"] = g.frequency >= 2
    g["new_vs_existing"] = np.where(g.is_existing_customer == 1, "Existing account", "New in window")
    return g.reset_index()


def _rfm_label(r) -> str:
    if r.R >= 4 and r.F >= 4 and r.M >= 4:
        return "Champions"
    if r.R >= 3 and r.F >= 3:
        return "Loyal accounts"
    if r.R >= 4 and r.F <= 2:
        return "New / promising"
    if r.R <= 2 and r.F >= 3:
        return "At risk – high value" if r.M >= 3 else "At risk"
    if r.R <= 2 and r.F <= 2:
        return "Hibernating"
    return "Needs attention"


def kmeans_segments(rfm_df: pd.DataFrame, k: int = 4, seed: int = 7) -> tuple[pd.DataFrame, dict]:
    X = np.column_stack([np.log1p(rfm_df.recency_days), np.log1p(rfm_df.frequency), np.log1p(rfm_df.monetary.clip(lower=0)),
                         (rfm_df.gross_profit / rfm_df.monetary.replace(0, np.nan)).fillna(0)])
    Xs = StandardScaler().fit_transform(X)
    k = max(2, min(k, len(rfm_df) - 1))
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(Xs)
    df = rfm_df.copy()
    df["cluster"] = km.labels_
    prof = df.groupby("cluster").agg(customers=("customer_id", "count"), recency=("recency_days", "median"),
                                     frequency=("frequency", "median"), revenue=("monetary", "sum"),
                                     avg_revenue=("monetary", "mean"))
    # name clusters by their profile relative to the overall medians
    names = {}
    for c, r in prof.iterrows():
        hi_val = r.avg_revenue >= prof.avg_revenue.median()
        recent = r.recency <= df.recency_days.median()
        freq = r.frequency >= df.frequency.median()
        if hi_val and recent:
            names[c] = "Strategic – high value, recent"
        elif recent and freq:
            names[c] = "Regular MRO buyers"
        elif hi_val and not recent:
            names[c] = "High value – lapsing"
        else:
            names[c] = "Low value / occasional"
    # make names unique
    seen = {}
    for c in names:
        n = names[c]
        seen[n] = seen.get(n, 0) + 1
        if seen[n] > 1:
            names[c] = f"{n} ({seen[n]})"
    df["cluster_name"] = df.cluster.map(names)
    sil = silhouette_score(Xs, km.labels_) if len(set(km.labels_)) > 1 else np.nan
    return df, dict(silhouette=sil, k=k, features=["log recency", "log frequency", "log revenue", "gross margin"])


def value_segments(rfm_df: pd.DataFrame) -> pd.Series:
    cum = rfm_df.sort_values("monetary", ascending=False).monetary.cumsum() / rfm_df.monetary.sum()
    seg = pd.Series(np.select([cum <= 0.5, cum <= 0.8], ["Tier A (top 50% revenue)", "Tier B (next 30%)"], "Tier C (last 20%)"),
                    index=cum.index)
    return seg.reindex(rfm_df.index)
