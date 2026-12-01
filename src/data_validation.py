"""Data validation: referential integrity, reconciliation and data-quality checks."""
from __future__ import annotations

import numpy as np
import pandas as pd

# (child_table, child_col, parent_table, parent_col, nullable)
FOREIGN_KEYS = [
    ("products", "source_document", "source_register", "source_id", True),
    ("product_industry_mapping", "product_id", "products", "product_id", False),
    ("product_industry_mapping", "industry_id", "industries", "industry_id", False),
    ("customers", "industry_id", "industries", "industry_id", False),
    ("campaigns", "product_id", "products", "product_id", True),
    ("campaigns", "industry_id", "industries", "industry_id", True),
    ("leads", "customer_id", "customers", "customer_id", False),
    ("leads", "product_id", "products", "product_id", False),
    ("leads", "campaign_id", "campaigns", "campaign_id", True),
    ("leads", "assigned_salesperson_id", "sales_team", "salesperson_id", True),
    ("marketing_touchpoints", "lead_id", "leads", "lead_id", False),
    ("marketing_touchpoints", "campaign_id", "campaigns", "campaign_id", True),
    ("website_sessions", "product_interest", "products", "product_id", True),
    ("opportunities", "lead_id", "leads", "lead_id", False),
    ("opportunities", "customer_id", "customers", "customer_id", False),
    ("opportunities", "product_id", "products", "product_id", False),
    ("opportunities", "salesperson_id", "sales_team", "salesperson_id", True),
    ("opportunity_stage_history", "opportunity_id", "opportunities", "opportunity_id", False),
    ("quotations", "opportunity_id", "opportunities", "opportunity_id", False),
    ("orders", "opportunity_id", "opportunities", "opportunity_id", True),
    ("orders", "customer_id", "customers", "customer_id", False),
    ("orders", "product_id", "products", "product_id", False),
    ("orders", "distributor_id", "distributors", "distributor_id", True),
    ("purchase_history", "order_id", "orders", "order_id", False),
    ("purchase_history", "customer_id", "customers", "customer_id", False),
    ("purchase_history", "product_id", "products", "product_id", False),
    ("customer_interactions", "customer_id", "customers", "customer_id", True),
    ("customer_interactions", "lead_id", "leads", "lead_id", True),
    ("customer_interactions", "opportunity_id", "opportunities", "opportunity_id", True),
    ("customer_interactions", "salesperson_id", "sales_team", "salesperson_id", True),
    ("product_costs", "product_id", "products", "product_id", False),
    ("lead_lifecycle", "lead_id", "leads", "lead_id", False),
]

PRIMARY_KEYS = {
    "source_register": "source_id", "products": "product_id", "industries": "industry_id",
    "product_industry_mapping": "mapping_id", "sales_team": "salesperson_id", "distributors": "distributor_id",
    "customers": "customer_id", "campaigns": "campaign_id", "leads": "lead_id",
    "marketing_touchpoints": "touchpoint_id", "website_sessions": "session_id", "opportunities": "opportunity_id",
    "quotations": "quotation_id", "orders": "order_id", "purchase_history": "transaction_id",
    "customer_interactions": "interaction_id", "product_costs": "product_id", "lead_lifecycle": "lead_id",
}


def referential_integrity(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for child, ccol, parent, pcol, nullable in FOREIGN_KEYS:
        if child not in t or parent not in t or ccol not in t[child].columns:
            continue
        vals = t[child][ccol]
        nulls = int(vals.isna().sum())
        bad = vals.dropna()[~vals.dropna().isin(set(t[parent][pcol]))]
        ok = len(bad) == 0 and (nullable or nulls == 0)
        rows.append(dict(check=f"{child}.{ccol} → {parent}.{pcol}", rows=len(vals), null_values=nulls,
                         orphan_values=len(bad), status="Pass" if ok else "Fail"))
    return pd.DataFrame(rows)


def business_rule_checks(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    res = []

    def add(name, ok, detail):
        res.append(dict(check=name, status="Pass" if ok else "Fail", detail=detail))

    o, ph, opps, q = t["orders"], t["purchase_history"], t["opportunities"], t["quotations"]
    line_sum = ph.groupby("order_id").transaction_value.sum()
    diff = (o.set_index("order_id").order_value - line_sum.reindex(o.order_id).values).abs()
    add("Order value = sum of order lines", bool((diff < 1).all()), f"max abs diff ₹{diff.max():,.2f}")
    add("Revenue ≤ order value", bool((o.revenue <= o.order_value + 0.01).all()), f"{int((o.revenue > o.order_value + .01).sum())} violations")
    gp = (o.revenue - o.cost - o.gross_profit).abs()
    add("Gross profit = revenue − cost", bool((gp < 1).all()), f"max abs diff ₹{gp.max():,.2f}")
    linked = o.dropna(subset=["opportunity_id"])
    won = set(opps[opps.outcome == "Won"].opportunity_id)
    add("Opportunity-linked orders reference WON opportunities", bool(linked.opportunity_id.isin(won).all()),
        f"{int((~linked.opportunity_id.isin(won)).sum())} orders linked to non-won opportunities")
    unlinked = o[o.opportunity_id.isna()]
    add("Unlinked orders are repeat / replenishment orders only", bool((unlinked.order_type == "Repeat / replenishment").all()),
        f"{len(unlinked)} direct repeat orders (by design – no CRM opportunity)")
    lost = opps[opps.outcome == "Lost"]
    add("Lost opportunities have a lost reason", bool(lost.lost_reason.notna().all()), f"{int(lost.lost_reason.isna().sum())} missing")
    add("Quotations dated on/after opportunity creation",
        bool((q.merge(opps[["opportunity_id", "creation_date"]], on="opportunity_id").eval("quotation_date >= creation_date")).all()), "")
    if "leads" in t:
        l = t["leads"]
        m = opps.merge(l[["lead_id", "enquiry_date"]], on="lead_id")
        add("Opportunity created after enquiry", bool((m.creation_date >= m.enquiry_date).all()), "")
    c = t["campaigns"]
    add("Campaign spend ≤ 102% of budget", bool((c.actual_spend <= c.budget * 1.02 + 1).all()), "")
    lc = t["leads"].groupby("campaign_id").size()
    add("Campaign enquiry counters match leads", bool((c.set_index("campaign_id").enquiries == lc.reindex(c.campaign_id).fillna(0).values).all()), "")
    return pd.DataFrame(res)


def data_quality(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, df in t.items():
        pk = PRIMARY_KEYS.get(name)
        dup = int(df[pk].duplicated().sum()) if pk and pk in df.columns else int(df.duplicated().sum())
        miss = df.isna().sum()
        rows.append(dict(table=name, records=len(df), columns=df.shape[1],
                         missing_cells=int(miss.sum()),
                         pct_missing=round(100 * miss.sum() / max(df.size, 1), 2),
                         duplicate_keys=dup))
    return pd.DataFrame(rows)


def date_coverage(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    from database.db_manager import DATE_COLUMNS

    rows = []
    for name, cols in DATE_COLUMNS.items():
        if name in t and cols:
            c = cols[0]
            s = pd.to_datetime(t[name][c], errors="coerce")
            rows.append(dict(table=name, date_column=c, min_date=s.min(), max_date=s.max()))
    return pd.DataFrame(rows)


def validate_all(t: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    return dict(referential=referential_integrity(t), rules=business_rule_checks(t), quality=data_quality(t))


def validate_upload(table: str, df: pd.DataFrame, existing: dict[str, pd.DataFrame], schema_cols: list[str],
                    mode: str = "append") -> list[str]:
    """Return a list of validation errors for an uploaded CSV (empty list = valid)."""
    errs = []
    missing = [c for c in schema_cols if c not in df.columns]
    pk = PRIMARY_KEYS.get(table)
    required = [pk] if pk else []
    for child, ccol, parent, pcol, nullable in FOREIGN_KEYS:
        if child == table and not nullable:
            required.append(ccol)
    req_missing = [c for c in required if c in missing]
    if req_missing:
        errs.append(f"Missing required columns: {req_missing}")
    unknown = [c for c in df.columns if c not in schema_cols]
    if unknown:
        errs.append(f"Unknown columns will be rejected: {unknown}")
    if pk and pk in df.columns:
        if df[pk].isna().any():
            errs.append(f"Primary key {pk} has empty values")
        if df[pk].duplicated().any():
            errs.append(f"Primary key {pk} has duplicates within the file")
        if mode == "append" and table in existing and df[pk].isin(set(existing[table][pk])).any():
            errs.append(f"{int(df[pk].isin(set(existing[table][pk])).sum())} {pk} values already exist (use replace mode)")
    for child, ccol, parent, pcol, nullable in FOREIGN_KEYS:
        if child != table or ccol not in df.columns or parent not in existing:
            continue
        parent_keys = set(existing[parent][pcol])
        if parent == table and mode == "append":
            parent_keys |= set(df[pk])
        vals = df[ccol].dropna()
        bad = vals[~vals.isin(parent_keys)]
        if len(bad):
            errs.append(f"{len(bad)} values in {ccol} not found in {parent}.{pcol} (e.g. {bad.iloc[0]})")
        if not nullable and df[ccol].isna().any():
            errs.append(f"{ccol} must not be empty")
    for c in df.columns:
        if any(k in c for k in ("value", "revenue", "cost", "spend", "budget")) and c in schema_cols:
            num = pd.to_numeric(df[c], errors="coerce")
            if num.isna().sum() > df[c].isna().sum():
                errs.append(f"Column {c} contains non-numeric values")
            elif (num.dropna() < 0).any() and c != "gross_profit":
                errs.append(f"Column {c} contains negative values")
    return errs
