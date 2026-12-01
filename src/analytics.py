"""Analytical data model, global filters and KPI calculations.

All KPIs are computed from database records with consistent definitions
(see KPI_DEFINITIONS). Zero denominators return NaN and are shown as "—".
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.data_generator import STAGES

NO_CAMPAIGN = "Existing account (no campaign)"
STAGE_ORDER = STAGES + ["Lost / Cancelled"]


def safe_div(a, b):
    try:
        return float(a) / float(b) if b not in (0, None) and not pd.isna(b) and float(b) != 0 else np.nan
    except Exception:
        return np.nan


# --------------------------------------------------------------------------------------
# Analytical model
# --------------------------------------------------------------------------------------
def build_model(t: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    p = t["products"][["product_id", "product_name", "vertical", "category", "subcategory"]]
    ind = t["industries"][["industry_id", "industry_name"]]
    cust = t["customers"].merge(ind, on="industry_id", how="left")
    cdim = cust[["customer_id", "customer_name", "customer_type", "industry_id", "industry_name", "region", "state",
                 "country", "company_size_band", "is_existing_customer", "customer_status"]]
    reps = t["sales_team"][["salesperson_id", "salesperson_name", "region"]].rename(columns={"region": "rep_region"})
    camp = t["campaigns"]

    leads = (t["leads"].merge(cdim, on="customer_id", how="left").merge(p, on="product_id", how="left")
             .merge(camp[["campaign_id", "campaign_name"]], on="campaign_id", how="left")
             .merge(reps, left_on="assigned_salesperson_id", right_on="salesperson_id", how="left"))
    leads["qualified"] = (leads.qualification_status == "Qualified").astype(int)
    opps_raw = t["opportunities"]
    leads["has_opportunity"] = leads.lead_id.isin(set(opps_raw.lead_id)).astype(int)
    lw = opps_raw.set_index("lead_id")
    leads["opportunity_outcome"] = leads.lead_id.map(lw.outcome)
    leads["won"] = (leads.opportunity_outcome == "Won").astype(int)
    leads["month"] = leads.enquiry_date.dt.to_period("M").dt.to_timestamp()

    hist = t["opportunity_stage_history"]
    max_stage = hist[hist.stage != "Lost / Cancelled"].assign(si=lambda d: d.stage.map(STAGE_ORDER.index)) \
        .groupby("opportunity_id").si.max()
    opps = (opps_raw.merge(cdim, on="customer_id", how="left").merge(p, on="product_id", how="left")
            .merge(t["leads"][["lead_id", "source_channel", "campaign_id", "enquiry_date", "first_response_hours", "lead_score"]],
                   on="lead_id", how="left")
            .merge(reps, on="salesperson_id", how="left"))
    opps["max_stage_idx"] = opps.opportunity_id.map(max_stage).fillna(0).astype(int)
    opps["max_stage_reached"] = opps.max_stage_idx.map(lambda i: STAGE_ORDER[i])
    opps["won"] = (opps.outcome == "Won").astype(int)
    opps["cycle_days"] = (opps.actual_close_date - opps.creation_date).dt.days
    opps["weighted_value"] = opps.opportunity_value * opps.probability

    quotes = t["quotations"].merge(
        opps[["opportunity_id", "customer_id", "customer_name", "industry_name", "region", "customer_type", "vertical",
              "category", "business_type", "source_channel", "salesperson_id", "salesperson_name", "outcome",
              "opportunity_value", "lost_reason"]], on="opportunity_id", how="left")
    quotes["net_quoted_value"] = quotes.quoted_value * (1 - quotes.discount)

    dist = t["distributors"][["distributor_id", "distributor_name"]]
    orders = (t["orders"].merge(cdim, on="customer_id", how="left").merge(p, on="product_id", how="left")
              .merge(opps_raw[["opportunity_id", "lead_id", "salesperson_id"]], on="opportunity_id", how="left")
              .merge(t["leads"][["lead_id", "source_channel", "campaign_id"]], on="lead_id", how="left")
              .merge(dist, on="distributor_id", how="left"))
    orders["source_channel"] = orders.source_channel.fillna(NO_CAMPAIGN)
    orders["month"] = orders.order_date.dt.to_period("M").dt.to_timestamp()
    orders["booked"] = (orders.order_status != "Cancelled").astype(int)

    lines = (t["purchase_history"].merge(p, on="product_id", how="left").merge(cdim, on="customer_id", how="left")
             .merge(t["orders"][["order_id", "order_status", "business_type", "sales_channel", "revenue", "order_value", "cost"]],
                    on="order_id", how="left"))
    frac = (lines.revenue / lines.order_value).fillna(0)
    lines["line_revenue"] = lines.transaction_value * frac
    lines["line_cost"] = lines.cost * (lines.transaction_value / lines.order_value).fillna(0)
    lines["line_gp"] = lines.line_revenue - lines.line_cost
    lines["source_channel"] = lines.order_id.map(orders.set_index("order_id").source_channel)

    campaigns = camp.merge(ind, on="industry_id", how="left").merge(p[["product_id", "vertical", "category"]], on="product_id", how="left")
    campaigns = campaigns.rename(columns={"marketing_channel": "source_channel"})

    touches = t["marketing_touchpoints"]
    inter = t["customer_interactions"].merge(reps, on="salesperson_id", how="left")
    sessions = t["website_sessions"].merge(p[["product_id", "vertical", "category"]], left_on="product_interest",
                                           right_on="product_id", how="left")
    return dict(products=t["products"], industries=t["industries"], mapping=t["product_industry_mapping"],
                customers=cust, leads=leads, opportunities=opps, stage_history=hist, quotations=quotes, orders=orders,
                lines=lines, campaigns=campaigns, touchpoints=touches, interactions=inter, sessions=sessions,
                sales_team=t["sales_team"], distributors=t["distributors"], company_context=t["company_context"],
                source_register=t["source_register"], product_costs=t["product_costs"],
                lifecycle=t.get("lead_lifecycle", pd.DataFrame(columns=["lead_id", "assignment_hours", "sales_decision",
                                                                       "decision_hours", "rejection_reason"])))


# --------------------------------------------------------------------------------------
# Filters
# --------------------------------------------------------------------------------------
@dataclass
class Filters:
    date_from: pd.Timestamp | None = None
    date_to: pd.Timestamp | None = None
    verticals: list = field(default_factory=list)
    categories: list = field(default_factory=list)
    industries: list = field(default_factory=list)
    regions: list = field(default_factory=list)
    channels: list = field(default_factory=list)
    customer_types: list = field(default_factory=list)
    business_types: list = field(default_factory=list)
    sales_channels: list = field(default_factory=list)

    def describe(self) -> str:
        parts = [f"{self.date_from:%d %b %Y} – {self.date_to:%d %b %Y}"] if self.date_from is not None else []
        for name, v in [("Vertical", self.verticals), ("Category", self.categories), ("Industry", self.industries),
                        ("Region", self.regions), ("Channel", self.channels), ("Customer type", self.customer_types),
                        ("Business", self.business_types), ("Sales channel", self.sales_channels)]:
            if v:
                parts.append(f"{name}: {', '.join(map(str, v[:3]))}{'…' if len(v) > 3 else ''}")
        return " · ".join(parts)


_DIM_COLS = [("verticals", "vertical"), ("categories", "category"), ("industries", "industry_name"), ("regions", "region"),
             ("channels", "source_channel"), ("customer_types", "customer_type"), ("business_types", "business_type"),
             ("sales_channels", "sales_channel")]


def apply(df: pd.DataFrame, f: Filters, date_col: str | None = None, skip: tuple = ()) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    m = pd.Series(True, index=df.index)
    if date_col and f.date_from is not None and date_col in df.columns:
        m &= df[date_col].between(f.date_from, f.date_to + pd.Timedelta(hours=23, minutes=59))
    for attr, col in _DIM_COLS:
        vals = getattr(f, attr)
        if vals and col in df.columns and attr not in skip:
            m &= df[col].isin(vals)
    return df[m]


def filtered(model: dict, f: Filters) -> dict[str, pd.DataFrame]:
    """Return the filtered analytical frames used by most pages."""
    return dict(
        leads=apply(model["leads"], f, "enquiry_date"),
        opps=apply(model["opportunities"], f, "creation_date"),
        opps_all_dates=apply(model["opportunities"], f, None),
        quotes=apply(model["quotations"], f, "quotation_date"),
        orders=apply(model["orders"], f, "order_date"),
        lines=apply(model["lines"], f, "purchase_date"),
        campaigns=apply(model["campaigns"], f, "campaign_start_date",
                        skip=("regions", "customer_types", "business_types", "sales_channels")),
    )


# --------------------------------------------------------------------------------------
# KPIs
# --------------------------------------------------------------------------------------
KPI_DEFINITIONS = {
    "Total revenue": ("Sum of recognised revenue on orders dated in the period (fulfilled share; delayed & cancelled = 0).", "—", "Order level"),
    "Gross profit": ("Revenue − simulated cost of goods sold.", "—", "Order level"),
    "Gross margin": ("Gross profit / Revenue × 100.", "Revenue", "Order level"),
    "Marketing expenditure": ("Actual spend of campaigns starting in the period (channel / industry / vertical filters apply).", "—", "Campaign level"),
    "Total enquiries": ("Leads with enquiry date in the period.", "—", "Lead level"),
    "Qualified leads": ("Enquiries with qualification status = Qualified.", "—", "Lead level"),
    "Qualified lead rate": ("Qualified leads / Total leads × 100.", "Total leads in period", "Lead level"),
    "Open pipeline": ("Value of opportunities with outcome = Open (snapshot, dimension filters only).", "—", "Opportunity level"),
    "Weighted pipeline": ("Σ opportunity value × stage probability – a planning estimate, not guaranteed revenue.", "—", "Opportunity level"),
    "Quotation value": ("Net quoted value (after discount) of quotations dated in the period.", "—", "Quotation level"),
    "Orders won": ("Booked orders (not cancelled) dated in the period, incl. repeat orders.", "—", "Order level"),
    "Lead-to-order conversion": ("Leads in period whose opportunity was won / Leads in period × 100.", "Leads in period", "Lead level"),
    "Lead-to-opportunity conversion": ("Opportunities / Leads × 100.", "Leads in period", "Lead level"),
    "Opportunity win rate": ("Won / (Won + Lost) opportunities × 100.", "Decided opportunities", "Opportunity level"),
    "Quotation conversion": ("Won quotations / Decided (Won + Lost) quotations × 100.", "Decided quotations", "Quotation level"),
    "Average order value": ("Total booked order value / Number of booked orders.", "Booked orders", "Order level"),
    "CTR": ("Clicks / Impressions × 100.", "Impressions", "Campaign level"),
    "CPC": ("Marketing spend / Clicks.", "Clicks", "Campaign level"),
    "CPL": ("Marketing spend / Leads.", "Leads", "Campaign level"),
    "CAC": ("Marketing spend / New customers acquired in the period.", "New customers (first order in period)", "Customer level"),
    "Marketing ROI (attributed)": ("(Attributed gross profit − Spend) / Spend × 100. Attribution ≠ incrementality.", "Spend", "Campaign level"),
    "Pipeline velocity": ("Qualified opps × Avg deal value × Win rate / Avg sales cycle (₹ per day).", "Avg sales cycle (days)", "Opportunity level"),
    "Repeat purchase rate": ("Customers with ≥2 orders / Customers with ≥1 order × 100.", "Customers with ≥1 order in period", "Customer level"),
}


def kpis(fd: dict, model: dict, f: Filters) -> dict:
    o, l, q, c = fd["orders"], fd["leads"], fd["quotes"], fd["campaigns"]
    booked = o[o.booked == 1]
    rev, gp = o.revenue.sum(), o.gross_profit.sum()
    open_p = fd["opps_all_dates"].query("outcome == 'Open'")
    decided = fd["opps"][fd["opps"].outcome.isin(["Won", "Lost"])]
    new_cust = new_customers_in_period(model, f)
    return {
        "Total revenue": rev, "Gross profit": gp, "Gross margin": safe_div(gp, rev) * 100,
        "Marketing expenditure": c.actual_spend.sum(), "Total enquiries": len(l), "Qualified leads": int(l.qualified.sum()),
        "Qualified lead rate": safe_div(l.qualified.sum(), len(l)) * 100,
        "Open pipeline": open_p.opportunity_value.sum(), "Weighted pipeline": open_p.weighted_value.sum(),
        "Quotation value": q.net_quoted_value.sum(), "Orders won": len(booked),
        "Lead-to-order conversion": safe_div(l.won.sum(), len(l)) * 100,
        "Lead-to-opportunity conversion": safe_div(l.has_opportunity.sum(), len(l)) * 100,
        "Opportunity win rate": safe_div(decided.won.sum(), len(decided)) * 100,
        "Average order value": safe_div(booked.order_value.sum(), len(booked)),
        "New customers": new_cust, "CAC": safe_div(c.actual_spend.sum(), new_cust),
    }


def new_customers_in_period(model: dict, f: Filters) -> int:
    o = apply(model["orders"], f, None)
    first = o[o.booked == 1].groupby("customer_id").order_date.min()
    ex = model["customers"].set_index("customer_id").is_existing_customer
    first = first[ex.reindex(first.index).fillna(0) == 0]
    if f.date_from is not None:
        first = first[(first >= f.date_from) & (first <= f.date_to)]
    return int(len(first))


def period_compare(df: pd.DataFrame, date_col: str, value_col: str, f: Filters, by: str):
    """Split the selected period in two halves and compare totals per group."""
    if df.empty or f.date_from is None:
        return pd.DataFrame()
    mid = f.date_from + (f.date_to - f.date_from) / 2
    a = df[df[date_col] < mid].groupby(by)[value_col].sum()
    b = df[df[date_col] >= mid].groupby(by)[value_col].sum()
    out = pd.DataFrame({"first_half": a, "second_half": b}).fillna(0)
    out["change_pct"] = np.where(out.first_half > 0, (out.second_half / out.first_half.replace(0, np.nan) - 1) * 100, np.nan)
    return out.reset_index()


# --------------------------------------------------------------------------------------
# Funnel
# --------------------------------------------------------------------------------------
def lead_funnel(leads: pd.DataFrame, opps_all: pd.DataFrame) -> pd.DataFrame:
    o = opps_all[opps_all.lead_id.isin(leads.lead_id)]
    steps = [("Enquiries", len(leads)), ("Qualified", int(leads.qualified.sum())), ("Opportunities", len(o)),
             ("Technical discussion", int((o.max_stage_idx >= 2).sum())),
             ("Quotation submitted", int((o.max_stage_idx >= 4).sum())),
             ("Purchase order", int(o.won.sum()))]
    df = pd.DataFrame(steps, columns=["stage", "count"])
    df["conversion_from_previous_pct"] = (df["count"] / df["count"].shift(1) * 100).round(1)
    df["drop_off_pct"] = (100 - df.conversion_from_previous_pct).round(1)
    return df


def stage_funnel(opps: pd.DataFrame, hist: pd.DataFrame) -> pd.DataFrame:
    """Stage-wise reached counts/values, conversion, drop-off and average duration (opportunity level)."""
    h = hist[hist.opportunity_id.isin(opps.opportunity_id)].copy()
    h["days"] = (h.exited_date - h.entered_date).dt.days
    rows = []
    for i, st in enumerate(STAGES):
        reached = opps[opps.max_stage_idx >= i] if st != "Purchase Order Received" else opps[opps.won == 1]
        rows.append(dict(stage=st, opportunities=len(reached), value=reached.opportunity_value.sum(),
                         avg_days_in_stage=h[h.stage == st].days.mean(),
                         currently_open_here=int(((opps.stage == st) & (opps.outcome == "Open")).sum())))
    df = pd.DataFrame(rows)
    df["conversion_to_next_pct"] = (df.opportunities.shift(-1) / df.opportunities * 100).round(1)
    df["drop_off_pct"] = (100 - df.conversion_to_next_pct).round(1)
    lost = opps[opps.outcome == "Lost"]
    df = pd.concat([df, pd.DataFrame([dict(stage="Lost / Cancelled", opportunities=len(lost), value=lost.opportunity_value.sum())])],
                   ignore_index=True)
    return df


def pipeline_velocity(opps: pd.DataFrame) -> dict:
    decided = opps[opps.outcome.isin(["Won", "Lost"])]
    win = safe_div(decided.won.sum(), len(decided))
    won = opps[opps.won == 1]
    cycle = won.cycle_days.mean()
    n_open = int((opps.outcome == "Open").sum())
    avg_val = opps.opportunity_value.mean()
    vel = safe_div(n_open * avg_val * win, cycle)
    return dict(open_opportunities=n_open, avg_deal_value=avg_val, win_rate=win, avg_cycle_days=cycle, velocity_per_day=vel)


# --------------------------------------------------------------------------------------
# Marketing
# --------------------------------------------------------------------------------------
def channel_performance(fd: dict, model: dict) -> pd.DataFrame:
    """Last-touch / source-channel performance with consistent denominators."""
    c, l = fd["campaigns"], fd["leads"]
    opps = model["opportunities"]
    orders = model["orders"]
    lo = opps[opps.lead_id.isin(l.lead_id)]
    qd = model["quotations"][model["quotations"].opportunity_id.isin(lo.opportunity_id)]
    ord_ = orders[orders.opportunity_id.isin(lo.opportunity_id)]
    g = c.groupby("source_channel").agg(spend=("actual_spend", "sum"), budget=("budget", "sum"),
                                        impressions=("impressions", "sum"), clicks=("clicks", "sum"),
                                        campaigns=("campaign_id", "nunique"))
    g["enquiries"] = l.groupby("source_channel").size()
    g["qualified"] = l.groupby("source_channel").qualified.sum()
    g["opportunities"] = lo.groupby("source_channel").size()
    g["quotations"] = qd.groupby("source_channel").size()
    g["quotes_won"] = qd[qd.quotation_status == "Won"].groupby("source_channel").size()
    g["quotes_decided"] = qd[qd.quotation_status.isin(["Won", "Lost"])].groupby("source_channel").size()
    g["orders"] = ord_[ord_.booked == 1].groupby("source_channel").size()
    g["revenue"] = ord_.groupby("source_channel").revenue.sum()
    g["gross_profit"] = ord_.groupby("source_channel").gross_profit.sum()
    g = g.fillna(0)
    g["ctr_pct"] = np.where(g.impressions > 0, g.clicks / g.impressions * 100, np.nan)
    g["cpc"] = np.where(g.clicks > 0, g.spend / g.clicks, np.nan)
    g["cpl"] = np.where(g.enquiries > 0, g.spend / g.enquiries, np.nan)
    g["qualified_rate_pct"] = np.where(g.enquiries > 0, g.qualified / g.enquiries * 100, np.nan)
    g["quote_conversion_pct"] = np.where(g.quotes_decided > 0, g.quotes_won / g.quotes_decided * 100, np.nan)
    g["roi_pct"] = np.where(g.spend > 0, (g.gross_profit - g.spend) / g.spend * 100, np.nan)
    return g.reset_index().sort_values("spend", ascending=False)


def campaign_performance(fd: dict, model: dict) -> pd.DataFrame:
    c, l = fd["campaigns"], fd["leads"]
    opps = model["opportunities"]
    lo = opps[opps.lead_id.isin(l.lead_id)]
    orders = model["orders"][model["orders"].opportunity_id.isin(lo.opportunity_id)]
    cl = l.groupby("campaign_id").agg(enq=("lead_id", "count"), qual=("qualified", "sum"))
    co = lo.groupby("campaign_id").agg(opps=("opportunity_id", "count"), pipeline=("opportunity_value", "sum"))
    cr = orders.groupby("campaign_id").agg(orders=("order_id", "count"), revenue=("revenue", "sum"), gp=("gross_profit", "sum"))
    df = c.set_index("campaign_id").join(cl).join(co).join(cr).fillna({"enq": 0, "qual": 0, "opps": 0, "pipeline": 0,
                                                                     "orders": 0, "revenue": 0, "gp": 0})
    df["roi_pct"] = np.where(df.actual_spend > 0, (df.gp - df.actual_spend) / df.actual_spend * 100, np.nan)
    df["cpl"] = np.where(df.enq > 0, df.actual_spend / df.enq, np.nan)
    return df.reset_index()


# --------------------------------------------------------------------------------------
# Opportunity matrix
# --------------------------------------------------------------------------------------
def product_industry_matrix(fd: dict, model: dict, metric: str) -> pd.DataFrame:
    l, o, opps = fd["leads"], fd["orders"], fd["opps"]
    if metric == "Enquiry volume":
        m = l.pivot_table(index="category", columns="industry_name", values="lead_id", aggfunc="count")
    elif metric == "Revenue":
        m = fd["lines"].pivot_table(index="category", columns="industry_name", values="line_revenue", aggfunc="sum")
    elif metric == "Conversion (lead→won %)":
        m = l.pivot_table(index="category", columns="industry_name", values="won", aggfunc="mean") * 100
    elif metric == "Opportunity value":
        m = opps.pivot_table(index="category", columns="industry_name", values="opportunity_value", aggfunc="sum")
    else:  # Gross margin
        ln = fd["lines"]
        g = ln.groupby(["category", "industry_name"]).agg(r=("line_revenue", "sum"), gp=("line_gp", "sum"))
        g["gm"] = np.where(g.r > 0, g.gp / g.r * 100, np.nan)
        m = g.gm.unstack()
    return m


def market_opportunity_scores(fd: dict, model: dict, weights: dict | None = None) -> pd.DataFrame:
    """Composite product-category × industry attractiveness score (0–100). NOT a verified market size."""
    w = weights or dict(demand=0.25, conversion=0.2, revenue=0.2, penetration_gap=0.15, pipeline=0.1, relevance=0.1)
    l, opps, ln = fd["leads"], fd["opps_all_dates"], fd["lines"]
    prods = model["products"][["product_id", "category"]]
    rel = model["mapping"].merge(prods, on="product_id").merge(model["industries"][["industry_id", "industry_name"]], on="industry_id") \
        .groupby(["category", "industry_name"]).relevance_score.mean()
    base = pd.DataFrame(index=rel.index)
    base["relevance"] = rel
    base["enquiries"] = l.groupby(["category", "industry_name"]).size()
    base["conversion"] = l.groupby(["category", "industry_name"]).won.mean()
    base["revenue"] = ln.groupby(["category", "industry_name"]).line_revenue.sum()
    base["open_pipeline"] = opps[opps.outcome == "Open"].groupby(["category", "industry_name"]).opportunity_value.sum()
    cust = model["customers"]
    n_ind = cust.groupby("industry_name").customer_id.nunique()
    buyers = ln.groupby(["category", "industry_name"]).customer_id.nunique()
    base["customers_in_industry"] = base.index.get_level_values(1).map(n_ind).values
    base["buying_customers"] = buyers
    base = base.fillna(0)
    base["penetration_pct"] = np.where(base.customers_in_industry > 0, base.buying_customers / base.customers_in_industry * 100, 0)

    def norm(s):
        s = s.astype(float)
        return (s - s.min()) / (s.max() - s.min()) if s.max() > s.min() else s * 0

    comp = pd.DataFrame(index=base.index)
    comp["demand"] = norm(np.log1p(base.enquiries))
    comp["conversion"] = norm(base.conversion)
    comp["revenue"] = norm(np.log1p(base.revenue))
    comp["penetration_gap"] = norm(base.relevance * (100 - base.penetration_pct))
    comp["pipeline"] = norm(np.log1p(base.open_pipeline))
    comp["relevance"] = norm(base.relevance)
    score = sum(comp[k] * v for k, v in w.items()) / sum(w.values()) * 100
    out = base.join(comp.add_prefix("score_")).assign(opportunity_score=score.round(1))
    return out.reset_index().sort_values("opportunity_score", ascending=False)


# --------------------------------------------------------------------------------------
# Sales performance (context-adjusted)
# --------------------------------------------------------------------------------------
def sales_performance(fd: dict, model: dict) -> pd.DataFrame:
    l, opps, q, o = fd["leads"], fd["opps"], fd["quotes"], fd["orders"]
    reps = model["sales_team"].set_index("salesperson_id")
    g = pd.DataFrame(index=reps.index)
    g["name"] = reps.salesperson_name
    g["region"] = reps.region
    g["specialisation"] = reps.product_specialisation
    g["leads_assigned"] = l.groupby("assigned_salesperson_id").size()
    g["qualified_leads"] = l.groupby("assigned_salesperson_id").qualified.sum()
    g["avg_lead_score"] = l.groupby("assigned_salesperson_id").lead_score.mean()
    g["median_response_hours"] = l.groupby("assigned_salesperson_id").first_response_hours.median()
    g["opportunities"] = opps.groupby("salesperson_id").size()
    dec = opps[opps.outcome.isin(["Won", "Lost"])]
    g["win_rate_pct"] = dec.groupby("salesperson_id").won.mean() * 100
    g["project_share_pct"] = opps.groupby("salesperson_id").business_type.apply(lambda s: (s == "Project/OEM").mean() * 100)
    g["avg_opportunity_value"] = opps.groupby("salesperson_id").opportunity_value.mean()
    g["quotations_issued"] = q.groupby("salesperson_id").size()
    won = opps[opps.won == 1]
    g["avg_sales_cycle_days"] = won.groupby("salesperson_id").cycle_days.mean()
    g["opp_revenue"] = o.dropna(subset=["salesperson_id"]).groupby("salesperson_id").revenue.sum()
    g["open_pipeline"] = fd["opps_all_dates"].query("outcome=='Open'").groupby("salesperson_id").opportunity_value.sum()
    g = g.fillna({"leads_assigned": 0, "qualified_leads": 0, "opportunities": 0, "quotations_issued": 0, "opp_revenue": 0, "open_pipeline": 0})
    # expected win rate given lead quality & mix (simple context baseline)
    overall = safe_div(dec.won.sum(), len(dec))
    mix = dec.groupby(["salesperson_id", "business_type"]).size().unstack(fill_value=0)
    bt_rate = dec.groupby("business_type").won.mean()
    exp = (mix * bt_rate).sum(axis=1) / mix.sum(axis=1)
    g["expected_win_rate_pct_given_mix"] = exp * 100
    g["win_rate_vs_expected_pp"] = g.win_rate_pct - g.expected_win_rate_pct_given_mix
    g.attrs["overall_win_rate"] = overall
    return g.reset_index()
