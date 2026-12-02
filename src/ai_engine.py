"""AI Revenue Copilot.

Pipeline: question → intent detection → approved analytical function (read-only) → result
→ interpretation (LLM if OPENAI_API_KEY is set, deterministic templates otherwise) → recommendation.

The LLM never queries the database and never sees anything except the computed result
package; it is instructed not to introduce numbers that are not in that package.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

import config
from src import analytics as an
from src import scenario_engine as se


def inr(x) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    x = float(x)
    if abs(x) >= 1e7:
        return f"₹{x / 1e7:,.2f} Cr"
    if abs(x) >= 1e5:
        return f"₹{x / 1e5:,.1f} L"
    return f"₹{x:,.0f}"


@dataclass
class CopilotContext:
    model: dict
    fd: dict
    filters: an.Filters
    base: dict
    mro_pred: Callable[[], pd.DataFrame]
    xsell_count: int = 0
    extras: dict = field(default_factory=dict)


@dataclass
class Answer:
    intent: str
    direct_answer: str
    figures: pd.DataFrame
    comparison: str
    interpretation: str
    action: str
    source: str
    limitations: str
    chart: dict | None = None


def _source(ctx, tables):
    return f"Tables: {', '.join(tables)} · Period: {ctx.filters.describe()} · Data: SIMULATED demo dataset"


# --------------------------------------------------------------------------- intents
def q_top_category(ctx, q):
    ln = ctx.fd["lines"]
    g = ln.groupby(["category", "vertical"]).agg(revenue=("line_revenue", "sum"), gross_profit=("line_gp", "sum")).reset_index() \
        .sort_values("revenue", ascending=False)
    if g.empty:
        return None
    top = g.iloc[0]
    tot = g.revenue.sum()
    g["share_pct"] = g.revenue / tot * 100
    g["gm_pct"] = g.gross_profit / g.revenue.replace(0, np.nan) * 100
    best_gm = g[g.revenue > tot * 0.03].sort_values("gm_pct", ascending=False).iloc[0]
    return Answer("top_category", f"**{top.category}** ({top.vertical}) generates the highest revenue: {inr(top.revenue)} ({top.revenue / tot:.0%} of the selection).",
                  g.head(8).round(1), f"Second: {g.iloc[1].category} at {inr(g.iloc[1].revenue)}." if len(g) > 1 else "",
                  f"Highest-margin material category is {best_gm.category} ({best_gm.gm_pct:.1f}% gross margin) – revenue leadership and margin leadership differ.",
                  f"Protect {top.category} supply and pricing; test growth campaigns for {best_gm.category} where margin is higher.",
                  _source(ctx, ["purchase_history", "orders", "products"]),
                  "Revenue is allocated to order lines pro-rata to recognised revenue.", dict(x="category", y="revenue", df=g.head(8)))


def q_industry_conversion(ctx, q):
    l = ctx.fd["leads"]
    g = l.groupby("industry_name").agg(enquiries=("lead_id", "count"), qualified=("qualified", "sum"), won=("won", "sum")).reset_index()
    g = g[g.enquiries >= 10]
    if g.empty:
        return None
    g["qualified_rate_pct"] = g.qualified / g.enquiries * 100
    g["qualified_to_won_pct"] = g.won / g.qualified.replace(0, np.nan) * 100
    g = g.sort_values("qualified_to_won_pct", ascending=False)
    top, bot = g.iloc[0], g.iloc[-1]
    return Answer("industry_conversion", f"**{top.industry_name}** has the highest qualified-enquiry conversion: {top.qualified_to_won_pct:.1f}% of qualified enquiries became won orders.",
                  g.round(1), f"Lowest: {bot.industry_name} at {bot.qualified_to_won_pct:.1f}%. Overall: {g.won.sum() / max(g.qualified.sum(), 1) * 100:.1f}%.",
                  "Industries with strong conversion but modest enquiry volume are candidates for more demand generation; low-conversion industries may need better qualification or technical pre-sales.",
                  f"Increase targeted campaigns to {top.industry_name}; review qualification criteria for {bot.industry_name}.",
                  _source(ctx, ["leads", "opportunities", "customers"]), "Industries with <10 enquiries are excluded; won = opportunity outcome Won.",
                  dict(x="industry_name", y="qualified_to_won_pct", df=g))


def q_quote_trend(ctx, q):
    qq = ctx.model["quotations"]
    qq = an.apply(qq, ctx.filters, None)
    d = qq[qq.quotation_status.isin(["Won", "Lost"])].copy()
    if d.empty:
        return None
    d["quarter"] = d.quotation_date.dt.to_period("Q").astype(str)
    t = d.groupby("quarter").agg(decided=("quotation_id", "count"), won=("quotation_status", lambda s: (s == "Won").sum()),
                                  avg_discount_pct=("discount", lambda s: s.mean() * 100), avg_revisions=("revision_number", "mean")).reset_index()
    t["conversion_pct"] = t.won / t.decided * 100
    lost = d[d.quotation_status == "Lost"].rejection_reason.value_counts()
    trend = t.conversion_pct.iloc[-1] - t.conversion_pct.iloc[0] if len(t) > 1 else 0
    word = "declined" if trend < -2 else ("improved" if trend > 2 else "been broadly stable")
    return Answer("quotation_trend", f"Quotation conversion has **{word}**: {t.conversion_pct.iloc[0]:.0f}% in {t.quarter.iloc[0]} → {t.conversion_pct.iloc[-1]:.0f}% in {t.quarter.iloc[-1]}.",
                  t.round(1), f"Main rejection reasons: {', '.join(f'{k} ({v})' for k, v in lost.head(3).items())}.",
                  "If pricing / competitor reasons dominate, the issue is commercial (value proof, discount policy); technical rejections point to earlier qualification. Revision counts and discount levels indicate negotiation pressure.",
                  "Review the top rejection reason in a win-loss session; set a quotation-turnaround SLA and pricing guardrails.",
                  _source(ctx, ["quotations", "opportunities"]), "Recent quarters contain fewer decided quotations, so rates are noisier.",
                  dict(x="quarter", y="conversion_pct", df=t))


def q_campaign_budget(ctx, q):
    cp = an.campaign_performance(ctx.fd, ctx.model)
    cp = cp[cp.actual_spend > 0]
    if cp.empty:
        return None
    ch = an.channel_performance(ctx.fd, ctx.model)
    ch = ch[ch.spend > 0].assign(gp_per_rupee=lambda d: d.gross_profit / d.spend).sort_values("gp_per_rupee", ascending=False)
    fig = ch[["source_channel", "spend", "enquiries", "qualified", "orders", "gross_profit", "roi_pct", "gp_per_rupee"]].round(2)
    return Answer("campaign_budget", f"On a last-touch basis, **{ch.iloc[0].source_channel}** and **{ch.iloc[1].source_channel}** return the most gross profit per ₹ spent ({ch.iloc[0].gp_per_rupee:.2f} and {ch.iloc[1].gp_per_rupee:.2f}).",
                  fig, f"Weakest: {ch.iloc[-1].source_channel} ({ch.iloc[-1].gp_per_rupee:.2f}). Best single campaign: {cp.sort_values('roi_pct', ascending=False).iloc[0].campaign_name}.",
                  "Channels with high qualified-lead rates but long project cycles (exhibitions, seminars) may be under-credited in a short window.",
                  "Pilot a 10–20% budget shift toward the top channels with a holdout region to measure incrementality before scaling.",
                  _source(ctx, ["campaigns", "leads", "opportunities", "orders"]), "Attributed ≠ incremental revenue; last-touch credit only.",
                  dict(x="source_channel", y="gp_per_rupee", df=fig))


def q_repeat_ready(ctx, q, mode="ready"):
    p = ctx.mro_pred()
    if p is None or p.empty:
        return None
    if mode == "ready":
        d = p[p.status.isin(["Due within 30 days", "Overdue"])].copy()
        d = d.sort_values(["confidence_score", "avg_value"], ascending=False)
        title = f"**{d.customer_id.nunique()} customers** have product reorder windows that are due within 30 days or overdue."
    else:
        d = p[p.status.isin(["Overdue", "Lapsed / possible churn", "Due within 30 days"])].copy()
        d["priority_value"] = d.avg_value * d.confidence_score
        d = d.sort_values("priority_value", ascending=False)
        title = f"Prioritise **{d.customer_id.nunique()} MRO accounts** ranked by expected order value × confidence."
    cust = ctx.model["customers"].set_index("customer_id").customer_name
    prod = ctx.model["products"].set_index("product_id").product_name
    d["customer"] = d.customer_id.map(cust)
    d["product"] = d.product_id.map(prod)
    fig = d[["customer", "product", "last_purchase", "interval_days", "expected_next", "confidence", "status", "avg_value"]].head(15)
    fig = fig.assign(interval_days=fig.interval_days.round(0), last_purchase=fig.last_purchase.dt.date, expected_next=fig.expected_next.dt.date)
    return Answer("repeat_ready" if mode == "ready" else "mro_priority", title, fig,
                  f"Expected value of due/overdue cycles (value × confidence): {inr((d.avg_value * d.confidence_score).sum())}.",
                  "Reorder windows are estimated from each customer's own purchase intervals where ≥3 purchases exist, otherwise from category medians.",
                  "Send replenishment reminders with pre-filled quotes to 'Due' accounts; call 'Overdue' accounts this week.",
                  _source(ctx, ["purchase_history", "orders"]), "Predicted demand is not a confirmed order.")


def q_overdue_opps(ctx, q):
    o = ctx.fd["opps_all_dates"]
    as_of = ctx.model["orders"].order_date.max()
    d = o[(o.outcome == "Open") & (o.expected_close_date < as_of)].copy()
    d["days_overdue"] = (as_of - d.expected_close_date).dt.days
    d = d.sort_values("opportunity_value", ascending=False)
    fig = d[["opportunity_id", "customer_name", "business_type", "stage", "opportunity_value", "days_overdue", "salesperson_name"]].head(15)
    return Answer("overdue_opportunities", f"**{len(d)} open opportunities** worth {inr(d.opportunity_value.sum())} are past their expected close date.",
                  fig, f"{(d.stage == 'Technical Evaluation').sum()} are stuck in technical evaluation; {(d.business_type == 'Project/OEM').sum()} are Project/OEM.",
                  "Overdue projects usually reflect customer-side approvals or missing technical inputs rather than lost deals – but stale pipeline inflates forecasts.",
                  "Hold a pipeline review: re-date or close each overdue opportunity; escalate high-value ones stuck in evaluation.",
                  _source(ctx, ["opportunities"]), "Expected close dates are planning estimates.",
                  dict(x="stage", y="opportunity_value", df=d.groupby("stage", as_index=False).opportunity_value.sum()))


def q_region(ctx, q):
    l, o = ctx.fd["leads"], ctx.fd["orders"]
    g = o.groupby("region").agg(revenue=("revenue", "sum")).join(l.groupby("region").agg(enquiries=("lead_id", "count"), won=("won", "sum"))) \
        .join(ctx.fd["opps_all_dates"].query("outcome=='Open'").groupby("region").opportunity_value.sum().rename("open_pipeline")).fillna(0)
    g["conversion_pct"] = g.won / g.enquiries.replace(0, np.nan) * 100
    tot = g.revenue.sum()
    g["growth_score"] = (g.open_pipeline / max(g.open_pipeline.max(), 1)) * 50 + (g.conversion_pct.fillna(0) / max(g.conversion_pct.max(), 1)) * 50
    g = g.sort_values("growth_score", ascending=False).reset_index()
    top = g.iloc[0]
    return Answer("region_opportunity", f"**{top.region}** shows the strongest forward opportunity (open pipeline {inr(top.open_pipeline)}, lead→won conversion {top.conversion_pct:.1f}%).",
                  g.round(1), f"Revenue leader in the period: {g.sort_values('revenue', ascending=False).iloc[0].region} ({inr(g.revenue.max())}, {g.revenue.max() / max(tot, 1):.0%}).",
                  "The growth score is a simple 50/50 blend of open pipeline and conversion – a prioritisation aid, not a market-size estimate.",
                  f"Review coverage (reps & distributors) in {top.region} against its pipeline.",
                  _source(ctx, ["orders", "leads", "opportunities", "customers"]), "Composite score weights are illustrative.",
                  dict(x="region", y="growth_score", df=g))


def _number(q, default):
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(%|percent|pp|points)?", q)
    return float(m.group(1)) if m else default


def q_marketing_increase(ctx, q):
    pct = _number(q, 20)
    a0 = se.default_assumptions(ctx.base)
    a1 = se.default_assumptions(ctx.base)
    a1["total_budget"] *= 1 + pct / 100
    r0, r1 = se.simulate(ctx.base, a0, ctx.xsell_count), se.simulate(ctx.base, a1, ctx.xsell_count)
    rows = [(lbl, r0[k], r1[k]) for k, lbl, _ in se.SUMMARY_KEYS if k in ("marketing_spend", "enquiries", "qualified", "orders_new_business", "revenue", "gross_profit", "marketing_roi_pct")]
    rows.insert(4, ("New-business orders", r0["orders_new_business"], r1["orders_new_business"]))
    fig = pd.DataFrame(rows, columns=["metric", "baseline", "scenario"]).drop_duplicates("metric")
    fig["change"] = fig.scenario - fig.baseline
    return Answer("scenario_marketing", f"A {pct:+.0f}% marketing budget (same channel mix) is modelled to change enquiries by {(r1['enquiries'] / r0['enquiries'] - 1) * 100:+.1f}% and revenue by {inr(r1['revenue'] - r0['revenue'])} over 12 months.",
                  fig.round(1), f"Spend changes by {inr(r1['marketing_spend'] - r0['marketing_spend'])}; incremental new-business gross profit {inr((r1['gross_profit'] - r0['gross_profit']))}.",
                  "Lead response to spend has diminishing returns (elasticity 0.4–0.7 by channel), so enquiries grow less than proportionally.",
                  "Run the change in 5 · Plan › Strategy simulator with a channel-specific allocation rather than a flat increase.",
                  f"Scenario engine on the 12-month synthetic baseline ({ctx.base['window']})", "Modelled estimate, not a guaranteed outcome.")


def q_quote_improvement(ctx, q):
    pp = _number(q, 5)
    a0 = se.default_assumptions(ctx.base)
    a1 = se.default_assumptions(ctx.base)
    a1["quotation_uplift_pp"] = pp
    r0, r1 = se.simulate(ctx.base, a0, ctx.xsell_count), se.simulate(ctx.base, a1, ctx.xsell_count)
    fig = pd.DataFrame([("New-business orders", r0["orders_new_business"], r1["orders_new_business"]),
                        ("New-business revenue", r0["revenue_new_business"], r1["revenue_new_business"]),
                        ("Gross profit (all streams)", r0["gross_profit"], r1["gross_profit"])], columns=["metric", "baseline", "scenario"])
    fig["change"] = fig.scenario - fig.baseline
    return Answer("scenario_quotation", f"Improving quotation→negotiation conversion by {pp:.0f} percentage points is modelled to add {inr(r1['revenue'] - r0['revenue'])} revenue over 12 months.",
                  fig.round(0), f"Baseline quotation-stage conversion: Project/OEM {ctx.base['stage']['Project/OEM']['p_neg']:.0%}, MRO {ctx.base['stage']['MRO']['p_neg']:.0%}.",
                  "Because stages are chained, a quotation-stage uplift compounds with the downstream negotiation win rate.",
                  "Target the dominant rejection reason (see 3 · Pipeline › Lost deals) to realise the uplift.",
                  f"Scenario engine on the 12-month synthetic baseline ({ctx.base['window']})", "Modelled estimate, not a guaranteed outcome.")


def q_revenue_summary(ctx, q):
    k = an.kpis(ctx.fd, ctx.model, ctx.filters)
    o = ctx.fd["orders"]
    m = o.groupby("month").revenue.sum().reset_index()
    fig = pd.DataFrame([(n, k[n]) for n in ["Total revenue", "Gross profit", "Gross margin", "Orders won", "Average order value",
                                             "Open pipeline", "Weighted pipeline"]], columns=["metric", "value"])
    trend = (m.revenue.iloc[-3:].mean() / max(m.revenue.iloc[:3].mean(), 1) - 1) * 100 if len(m) >= 6 else np.nan
    return Answer("revenue_summary", f"Revenue in the selection is {inr(k['Total revenue'])} with {k['Gross margin']:.1f}% gross margin from {k['Orders won']:,} booked orders.",
                  fig.round(1), f"Last-3-month average vs first-3-month average: {trend:+.1f}%." if not np.isnan(trend) else "",
                  "MRO repeat orders provide a steadier base; Project/OEM orders are lumpier.",
                  "See 5 · Plan › Forecast for model-based projections with intervals.",
                  _source(ctx, ["orders"]), "", dict(x="month", y="revenue", df=m))


def q_lost_reasons(ctx, q):
    o = ctx.fd["opps"]
    d = o[o.outcome == "Lost"]
    if d.empty:
        return None
    g = d.groupby("lost_reason").agg(count=("opportunity_id", "count"), value=("opportunity_value", "sum")).sort_values("count", ascending=False).reset_index()
    g["cum_pct"] = g["count"].cumsum() / g["count"].sum() * 100
    return Answer("lost_reasons", f"The leading loss reason is **{g.iloc[0].lost_reason}** ({g.iloc[0]['count']} of {len(d)} lost opportunities).",
                  g.round(1), f"Top 3 reasons explain {g.cum_pct.iloc[min(2, len(g) - 1)]:.0f}% of losses.",
                  "Commercial reasons (pricing, competitor, procurement) and process reasons (delayed response) need different fixes.",
                  "Address the top two reasons first – they cover most of the lost value.", _source(ctx, ["opportunities"]), "",
                  dict(x="lost_reason", y="count", df=g))


INTENTS = [
    ("top_category", q_top_category, ["product category", "highest revenue", "top product", "best selling", "which product", "best product"]),
    ("industry_conversion", q_industry_conversion, ["industry", "industries", "sector"]),
    ("quotation_trend", q_quote_trend, ["quotation conversion", "quotations declin", "quote conversion", "why are quotation", "quotation win"]),
    ("campaign_budget", q_campaign_budget, ["campaign", "budget", "channel", "marketing roi"]),
    ("repeat_ready", lambda c, q: q_repeat_ready(c, q, "ready"), ["repeat purchase", "ready for repeat", "reorder", "repeat order"]),
    ("mro_priority", lambda c, q: q_repeat_ready(c, q, "priority"), ["mro customers", "mro", "prioritis", "prioritiz"]),
    ("overdue_opportunities", q_overdue_opps, ["overdue", "stuck", "delayed opportunit", "past due"]),
    ("region_opportunity", q_region, ["region", "geograph", "territor", "country"]),
    ("scenario_marketing", q_marketing_increase, ["marketing expenditure increase", "increase marketing", "marketing spend", "budget increase", "spend increases", "expenditure increases"]),
    ("scenario_quotation", q_quote_improvement, ["improving quotation", "improve quotation", "quotation conversion improve"]),
    ("lost_reasons", q_lost_reasons, ["lost", "losing", "lose"]),
    ("revenue_summary", q_revenue_summary, ["revenue", "sales", "summary", "performance", "how are we doing"]),
]
INTENT_DESCRIPTIONS = {
    "top_category": "Which product category/vertical generates the most revenue",
    "industry_conversion": "Conversion of qualified enquiries by industry",
    "quotation_trend": "Quotation conversion trend and rejection reasons",
    "campaign_budget": "Which campaigns/channels deserve more budget (ROI)",
    "repeat_ready": "Customers likely ready for repeat purchases",
    "mro_priority": "Which MRO customers to prioritise",
    "overdue_opportunities": "Open opportunities past expected close date",
    "region_opportunity": "Which region/geography offers the strongest opportunity",
    "scenario_marketing": "What-if: change marketing expenditure by X%",
    "scenario_quotation": "What-if: improve quotation conversion by X points",
    "lost_reasons": "Why opportunities are lost",
    "revenue_summary": "Overall revenue / performance summary",
}


def detect_intent(question: str) -> str | None:
    q = question.lower()
    # what-if questions take precedence
    if re.search(r"what (happens|if)|impact of|expected impact", q):
        if "quotation" in q or "quote" in q:
            return "scenario_quotation"
        if "marketing" in q or "budget" in q or "spend" in q or "expenditure" in q:
            return "scenario_marketing"
    best, score = None, 0
    for name, _, kws in INTENTS:
        s = sum(len(k) for k in kws if k in q)
        if s > score:
            best, score = name, s
    return best


def _llm_client():
    key = config.openai_api_key()
    if not key:
        return None
    try:
        from openai import OpenAI

        return OpenAI(api_key=key)
    except Exception:
        return None


def llm_intent(question: str) -> str | None:
    client = _llm_client()
    if client is None:
        return None
    try:
        r = client.chat.completions.create(
            model=config.openai_model(), temperature=0,
            messages=[{"role": "system", "content": "Classify the user's business question into exactly one intent id from this JSON map, "
                                                    "or 'none'. Reply with the id only.\n" + json.dumps(INTENT_DESCRIPTIONS)},
                      {"role": "user", "content": question}])
        out = r.choices[0].message.content.strip().strip('"')
        return out if out in INTENT_DESCRIPTIONS else None
    except Exception:
        return None


def llm_narrate(question: str, ans: Answer) -> str | None:
    client = _llm_client()
    if client is None:
        return None
    payload = dict(question=question, direct_answer=ans.direct_answer, comparison=ans.comparison,
                   interpretation=ans.interpretation, recommended_action=ans.action, limitations=ans.limitations,
                   source=ans.source, figures=ans.figures.head(15).to_dict(orient="records"))
    try:
        r = client.chat.completions.create(
            model=config.openai_model(), temperature=0.2,
            messages=[{"role": "system", "content": (
                "You are a B2B revenue-operations analyst. Write a concise answer (max 180 words) for management using ONLY the "
                "facts in the JSON. Do not introduce any number that is not present in the JSON. The data is a SIMULATED demo dataset, "
                "not actual Tempsens performance – say so if you refer to performance. Structure: answer, why it may be happening, "
                "what to consider doing, caveat.")},
                {"role": "user", "content": json.dumps(payload, default=str)}])
        return r.choices[0].message.content
    except Exception:
        return None


def ask(question: str, ctx: CopilotContext, use_llm: bool = True) -> tuple[Answer | None, str, str | None]:
    """Return (answer, intent, llm_text). Deterministic fallback always works."""
    intent = (llm_intent(question) if use_llm else None) or detect_intent(question)
    if intent is None:
        return None, "none", None
    fn = dict((n, f) for n, f, _ in INTENTS)[intent]
    try:
        ans = fn(ctx, question.lower())
    except (IndexError, KeyError, ValueError, ZeroDivisionError):
        ans = None  # typically: too little data in the current filter selection
    if ans is None:
        return None, intent, None
    narrative = llm_narrate(question, ans) if (use_llm and ans is not None) else None
    return ans, intent, narrative


def management_insights(fd: dict, model: dict, f: an.Filters) -> list[str]:
    """Deterministic, data-driven insight sentences for the Executive Command Centre."""
    out = []
    o, l = fd["orders"], fd["leads"]
    if o.empty:
        return ["No orders in the current selection."]
    pv = an.period_compare(o, "order_date", "revenue", f, "vertical")
    if len(pv):
        up = pv.sort_values("change_pct", ascending=False).iloc[0]
        dn = pv.sort_values("change_pct").iloc[0]
        out.append(f"Revenue from **{up.vertical}** moved {up.change_pct:+.0f}% between the first and second half of the selected period "
                   f"({inr(up.first_half)} → {inr(up.second_half)}), while **{dn.vertical}** moved {dn.change_pct:+.0f}%.")
    lc = an.period_compare(l.assign(n=1), "enquiry_date", "qualified", f, "vertical")
    ln = an.period_compare(l.assign(n=1), "enquiry_date", "n", f, "vertical")
    if len(lc) and len(ln):
        m = lc.merge(ln, on="vertical", suffixes=("_q", "_n"))
        m["rate1"] = m.first_half_q / m.first_half_n.replace(0, np.nan) * 100
        m["rate2"] = m.second_half_q / m.second_half_n.replace(0, np.nan) * 100
        m["d"] = m.rate2 - m.rate1
        w = m.sort_values("d").iloc[0]
        out.append(f"Qualified-enquiry rate for **{w.vertical}** changed {w.d:+.1f} pp ({w.rate1:.0f}% → {w.rate2:.0f}%) across the two halves.")
    bt = o.groupby("business_type").revenue.sum()
    if bt.sum() > 0:
        out.append(f"Project/OEM contributes {bt.get('Project/OEM', 0) / bt.sum():.0%} and MRO {bt.get('MRO', 0) / bt.sum():.0%} of revenue in the selection "
                   f"(public FY2026 disclosure for the real company: 67.55% / 32.45% – shown for context only).")
    dec = fd["opps"][fd["opps"].outcome.isin(["Won", "Lost"])]
    if len(dec):
        lr = dec[dec.outcome == "Lost"].lost_reason.value_counts()
        if len(lr):
            out.append(f"Opportunity win rate is {dec.won.mean():.0%}; the most common loss reason is **{lr.index[0]}** ({lr.iloc[0]} of {lr.sum()} losses).")
    gm = o.groupby("month").apply(lambda d: d.gross_profit.sum() / d.revenue.sum() * 100 if d.revenue.sum() else np.nan, include_groups=False).dropna()
    if len(gm) >= 6:
        out.append(f"Gross margin averaged {gm.iloc[-3:].mean():.1f}% in the last 3 months vs {gm.iloc[:3].mean():.1f}% in the first 3 months of the selection.")
    return out
