"""Cross-selling recommendations from co-purchase affinity + product-industry relevance.

score = lift(A→B) × relevance(B, customer industry) × (1 + log(customer spend on A)).
A suggestion is only made when the target category is relevant to the customer's industry
(relevance ≥ threshold) – we do NOT assume every customer needs every product.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def category_affinity(lines: pd.DataFrame) -> pd.DataFrame:
    l = lines[lines.order_status != "Cancelled"]
    basket = l.groupby(["customer_id", "category"]).size().clip(upper=1).unstack(fill_value=0)
    n = len(basket)
    if n == 0:
        return pd.DataFrame()
    support = basket.mean()
    co = (basket.T @ basket) / n
    rows = []
    for a in basket.columns:
        for b in basket.columns:
            if a == b or support[a] == 0:
                continue
            conf = co.loc[a, b] / support[a]
            lift = conf / support[b] if support[b] > 0 else np.nan
            rows.append(dict(antecedent=a, consequent=b, support=co.loc[a, b], confidence=conf, lift=lift,
                             customers_with_both=int(co.loc[a, b] * n)))
    return pd.DataFrame(rows).sort_values("lift", ascending=False)


def recommendations(lines: pd.DataFrame, customers: pd.DataFrame, mapping: pd.DataFrame, products: pd.DataFrame,
                    min_relevance: float = 0.6, min_lift: float = 1.0, top_n: int = 3) -> pd.DataFrame:
    aff = category_affinity(lines)
    if aff.empty:
        return pd.DataFrame()
    rel = mapping.merge(products[["product_id", "category"]], on="product_id").groupby(["industry_id", "category"]).relevance_score.max()
    l = lines[lines.order_status != "Cancelled"]
    spend = l.groupby(["customer_id", "category"]).transaction_value.sum()
    owned = spend.reset_index()
    cust = customers.set_index("customer_id")
    aff = aff[aff.lift >= min_lift]
    out = []
    for cid, grp in owned.groupby("customer_id"):
        have = set(grp.category)
        ind = cust.industry_id.get(cid)
        cand = aff[aff.antecedent.isin(have) & ~aff.consequent.isin(have)]
        if cand.empty:
            continue
        cand = cand.assign(relevance=[rel.get((ind, c), 0.0) for c in cand.consequent])
        cand = cand[cand.relevance >= min_relevance]
        if cand.empty:
            continue
        cand = cand.assign(base_spend=[spend.get((cid, a), 0) for a in cand.antecedent])
        cand["score"] = cand.lift * cand.relevance * (1 + np.log10(1 + cand.base_spend / 1e5))
        best = cand.sort_values("score", ascending=False).drop_duplicates("consequent").head(top_n)
        for _, r in best.iterrows():
            out.append(dict(customer_id=cid, customer_name=cust.customer_name.get(cid), industry_name=cust.industry_name.get(cid),
                            current_category=r.antecedent, suggested_category=r.consequent, lift=round(r.lift, 2),
                            confidence=round(r.confidence, 2), industry_relevance=r.relevance, score=round(r.score, 2),
                            reason=(f"Buys {r.antecedent}; {r.confidence:.0%} of {r.antecedent} buyers also buy {r.consequent} "
                                    f"(lift {r.lift:.1f}×); relevance to {cust.industry_name.get(cid)} = {r.relevance:.1f} (simulated mapping)")))
    return pd.DataFrame(out).sort_values("score", ascending=False)
