"""RevOps ownership & execution layer.

Funnel governance (Lead → MQL → SAL → SQL → Opportunity → Won/Lost), handoff routing, SLA
compliance, deal risk, pipeline velocity by dimension, revenue-target backward planning,
Marketing↔Sales feedback, forecast accuracy, AI drift/bias monitoring and an Action Centre store.

All SLA thresholds, stage definitions, routing rules and targets are ILLUSTRATIVE defaults for a
demo – they are not Tempsens policies. Sales-acceptance decisions are SIMULATED.
"""
from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pandas as pd
from sqlalchemy import text

from src.analytics import safe_div

ILLUSTRATIVE = "Illustrative default – not a Tempsens policy"

# --------------------------------------------------------------------------------------
# Defaults (seeded once; editable and persisted)
# --------------------------------------------------------------------------------------
FUNNEL_DEFAULTS = [
    ("Lead", 1, "Any recorded enquiry or identifiable contact (website form, exhibition contact, referral, email reply).",
     "Enquiry captured with company, contact and product interest", "Auto-scored on capture", "Marketing",
     "Includes exhibition badge scans, catalogue downloads with company details and distributor referrals."),
    ("MQL", 2, "Marketing Qualified Lead – meets the configurable fit + intent criteria and is handed to Sales.",
     "Priority score ≥ threshold, enquiry type not information-only, value ≥ minimum (see MQL criteria)", "Handed to Sales via routing rules", "Marketing",
     "Replacement enquiries from existing accounts can fast-track to Sales (MRO rule), bypassing nurture."),
    ("SAL", 3, "Sales Accepted Lead – Sales has reviewed the MQL and agreed to work it.",
     "Sales decision = Accepted within the acceptance SLA", "Rejected MQLs return to Marketing with a reason", "Sales",
     "Acceptance requires the application/process to be within the product scope (sensing, heating, cables)."),
    ("SQL", 4, "Sales Qualified Lead – discovery confirmed need, application fit, budget/timeline and buying role.",
     "SAL + qualification status = Qualified", "Converted to opportunity or disqualified with reason", "Sales",
     "For Project/OEM: process datasheet received and technical owner identified; for MRO: installed part / spec confirmed."),
    ("Opportunity", 5, "A qualified, valued deal tracked through technical discussion, evaluation, quotation and negotiation.",
     "Opportunity record created with value, expected close and owner", "Won (PO received) or Lost with reason", "Sales",
     "Project/OEM opportunities pass technical evaluation and vendor registration; MRO opportunities go straight to quotation."),
    ("Won", 6, "Purchase order received.", "PO received and order booked", "Handed to delivery / account management", "Sales",
     "MRO accounts enter the repeat-purchase (replenishment) watch list."),
    ("Lost", 7, "Opportunity closed without a PO.", "Loss reason recorded (pricing, technical, competitor, …)", "Reason fed back to Marketing & Product", "Sales",
     "Technical-incompatibility losses are reviewed with application engineering."),
]

HANDOFF_DEFAULTS = [
    ("R1", 1, "MRO fast-track for existing accounts", "existing_mro", "", "Account manager (region)", "first_response", 1),
    ("R2", 2, "Large project → project / key-account team", "min_value", "5000000", "Project / key-account team", "first_response", 1),
    ("R3", 3, "International enquiries → export desk", "region", "International", "Export desk", "first_response", 1),
    ("R4", 4, "Small MRO enquiries in distributor regions → distributor partner", "distributor_mro", "200000", "Distributor partner", "lead_assignment", 1),
    ("R5", 5, "Information-only requests → marketing nurture", "enquiry_type", "Catalogue / price request", "Marketing nurture", "", 1),
    ("R6", 6, "All other MQLs → regional sales (round robin by specialisation)", "default", "", "Regional sales", "lead_assignment", 1),
]

SLA_DEFAULTS = [
    ("lead_assignment", "Lead assignment", 4, "hours", "All MQLs", 2, "Sales operations lead"),
    ("first_response", "First sales response", 24, "hours", "All MQLs", 2, "Regional sales manager"),
    ("mql_decision", "MQL acceptance / rejection", 48, "hours", "MQLs handed to Sales", 2, "Head of sales"),
    ("followup_frequency", "Follow-up frequency (max gap)", 21, "days", "Open opportunities", 2, "Regional sales manager"),
    ("quotation_followup", "Quotation follow-up", 7, "days", "Submitted quotations", 2, "Regional sales manager"),
    ("inactivity_project", "Opportunity inactivity – Project/OEM", 30, "days", "Open Project/OEM opportunities", 2, "Head of sales"),
    ("inactivity_mro", "Opportunity inactivity – MRO", 14, "days", "Open MRO opportunities", 2, "Regional sales manager"),
]

MQL_DEFAULT = dict(min_score=58, min_value=50_000, excluded_enquiry_types=["Catalogue / price request"], mro_fast_track=True)

ROADMAP_DEFAULTS = [
    ("Days 1–30 · Listen & audit", "Interview marketing, sales, application engineering, service & distributors", "RevOps lead", 10, "Not started", "Stakeholder map & process pain points", "Problem & Solution"),
    ("Days 1–30 · Listen & audit", "Map the current funnel end-to-end (enquiry → PO → repeat order)", "RevOps lead", 15, "Not started", "As-is funnel map incl. technical evaluation & quotation steps", "Funnel Governance"),
    ("Days 1–30 · Listen & audit", "Audit CRM / ERP / campaign data (completeness, duplicates, IDs)", "RevOps + IT", 20, "Not started", "Data-quality scorecard", "Data Management"),
    ("Days 1–30 · Listen & audit", "Identify the top three funnel leakage points", "RevOps lead", 30, "Not started", "Leakage memo with evidence & value at stake", "Operating Cadence"),
    ("Days 31–60 · Define & fix", "Agree Lead/MQL/SAL/SQL/Opportunity definitions with Marketing & Sales", "Marketing + Sales heads", 40, "Not started", "Signed funnel definitions", "Funnel Governance"),
    ("Days 31–60 · Define & fix", "Agree SLAs and escalation paths", "Sales head", 45, "Not started", "SLA charter", "Funnel Governance"),
    ("Days 31–60 · Define & fix", "Set data standards (mandatory fields, source tagging, loss reasons)", "RevOps + IT", 50, "Not started", "Data dictionary & validation rules", "Data Management"),
    ("Days 31–60 · Define & fix", "Launch the unified funnel dashboard and weekly review", "RevOps lead", 60, "Not started", "Live dashboard + cadence calendar", "Executive Command Centre"),
    ("Days 61–90 · Automate & optimise", "Pilot lead scoring on one region / vertical", "RevOps + Marketing", 70, "Not started", "Pilot scorecard vs control", "Lead Scoring"),
    ("Days 61–90 · Automate & optimise", "Automate routing rules and SLA alerts", "RevOps + IT", 75, "Not started", "Routing live; SLA breach alerts", "Funnel Governance"),
    ("Days 61–90 · Automate & optimise", "Deploy deal-risk alerts in the weekly pipeline review", "Sales head", 80, "Not started", "Risk list in weekly review", "Pipeline Planning & Risk"),
    ("Days 61–90 · Automate & optimise", "Launch one governed AI use case (e.g. MRO reorder prompts) with human approval", "RevOps + Service", 90, "Not started", "AI use case live with audit trail", "AI Governance"),
]

ACTION_STATUSES = ["Proposed", "Approved", "In progress", "Done", "Cancelled"]
FUNCTIONS = ["Marketing", "Sales", "RevOps", "Application engineering", "Product management", "Service / MRO", "Management"]

REJECTION_REASONS = ["Information only / no live project", "Outside product scope", "Below commercial threshold",
                     "No defined timeline", "Not the decision maker / no access", "Duplicate or existing opportunity",
                     "Student / vendor / job seeker"]


# --------------------------------------------------------------------------------------
# Lifecycle derivation (SIMULATED sales decisions; seeded)
# --------------------------------------------------------------------------------------
def derive_lifecycle(leads: pd.DataFrame, opps: pd.DataFrame, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 101)
    l = leads.copy()
    has_opp = l.lead_id.isin(set(opps.lead_id))
    n = len(l)
    assign = np.round(rng.lognormal(np.log(3.0), 1.0, n), 1)
    decision = np.where(l.qualification_status == "Pending", "Pending",
                        np.where((l.qualification_status == "Qualified") | has_opp, "Accepted",
                                 np.where(rng.random(n) < 0.4, "Accepted", "Rejected")))  # some accepted, later disqualified
    dec_h = np.round(rng.lognormal(np.log(30), 0.8, n), 1)
    dec_h = np.where(decision == "Pending", np.nan, dec_h)
    reasons = []
    for i, r in enumerate(l.itertuples()):
        if decision[i] != "Rejected":
            reasons.append(None)
            continue
        if r.enquiry_type == "Catalogue / price request":
            reasons.append("Information only / no live project")
        elif r.estimated_value < 60_000:
            reasons.append("Below commercial threshold")
        elif r.purchase_timeline in ("6–12 months", "Not defined"):
            reasons.append(rng.choice(["No defined timeline", "Not the decision maker / no access"]))
        else:
            reasons.append(rng.choice(REJECTION_REASONS, p=[.12, .3, .1, .12, .18, .1, .08]))
    return pd.DataFrame(dict(lead_id=l.lead_id.values, assignment_hours=assign, sales_decision=decision, decision_hours=dec_h,
                             rejection_reason=reasons, decided_by="Simulated", decision_source="Synthetic generator"))


# --------------------------------------------------------------------------------------
# Config persistence
# --------------------------------------------------------------------------------------
def seed_config(engine, revenue_by_quarter: pd.Series | None = None) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    with engine.begin() as c:
        if not c.execute(text("SELECT COUNT(*) FROM funnel_definitions")).scalar():
            for r in FUNNEL_DEFAULTS:
                c.execute(text("INSERT INTO funnel_definitions VALUES (:a,:b,:c,:d,:e,:f,:g)"), dict(zip("abcdefg", r)))
        if not c.execute(text("SELECT COUNT(*) FROM handoff_rules")).scalar():
            for r in HANDOFF_DEFAULTS:
                c.execute(text("INSERT INTO handoff_rules VALUES (:a,:b,:c,:d,:e,:f,:g,:h)"), dict(zip("abcdefgh", r)))
        if not c.execute(text("SELECT COUNT(*) FROM sla_config")).scalar():
            for r in SLA_DEFAULTS:
                c.execute(text("INSERT INTO sla_config VALUES (:a,:b,:c,:d,:e,:f,:g,1)"), dict(zip("abcdefg", r)))
        if not c.execute(text("SELECT COUNT(*) FROM roadmap_items")).scalar():
            for r in ROADMAP_DEFAULTS:
                c.execute(text("INSERT INTO roadmap_items(phase, milestone, owner, due_day, status, deliverable, linked_module, notes) "
                               "VALUES (:a,:b,:c,:d,:e,:f,:g,'')"), dict(zip("abcdefg", r)))
        if revenue_by_quarter is not None and len(revenue_by_quarter) and not c.execute(text("SELECT COUNT(*) FROM revenue_targets")).scalar():
            full = revenue_by_quarter.iloc[1:-1] if len(revenue_by_quarter) > 2 else revenue_by_quarter  # drop partial edge quarters
            base = float(full.mean())
            nxt = revenue_by_quarter.index.max() + 1
            for q in list(revenue_by_quarter.index) + [nxt]:
                c.execute(text("INSERT INTO revenue_targets VALUES (:q, :v, :n)"),
                          dict(q=str(q), v=float(round(base * 1.10, -5)), n="Illustrative: average simulated full-quarter revenue + 10%"))
        if c.execute(text("SELECT value FROM app_meta WHERE key='mql_criteria'")).fetchone() is None:
            c.execute(text("INSERT INTO app_meta VALUES ('mql_criteria', :v)"), dict(v=json.dumps(MQL_DEFAULT)))
        if c.execute(text("SELECT value FROM app_meta WHERE key='revops_seeded_at'")).fetchone() is None:
            c.execute(text("INSERT INTO app_meta VALUES ('revops_seeded_at', :v)"), dict(v=now))


def read(engine, table: str) -> pd.DataFrame:
    with engine.connect() as c:
        return pd.read_sql(text(f"SELECT * FROM {table}"), c)


def replace_table(engine, table: str, df: pd.DataFrame) -> None:
    with engine.begin() as c:
        c.execute(text(f"DELETE FROM {table}"))
        if len(df):
            df.to_sql(table, c, if_exists="append", index=False)


def mql_criteria(engine) -> dict:
    with engine.connect() as c:
        r = c.execute(text("SELECT value FROM app_meta WHERE key='mql_criteria'")).fetchone()
    return {**MQL_DEFAULT, **(json.loads(r[0]) if r else {})}


def audit(engine, component: str, event: str, detail: str = "", output_type: str = "") -> None:
    with engine.begin() as c:
        c.execute(text("INSERT INTO ai_audit_log(ts, component, event, detail, output_type) VALUES (:t,:c,:e,:d,:o)"),
                  dict(t=datetime.now().isoformat(timespec="seconds"), c=component, e=event, d=str(detail)[:2000], o=output_type))


# --------------------------------------------------------------------------------------
# Lifecycle classification (runtime, driven by configurable MQL criteria)
# --------------------------------------------------------------------------------------
def classify(model: dict, crit: dict) -> pd.DataFrame:
    l = model["leads"].merge(model["lifecycle"], on="lead_id", how="left")
    fast = crit.get("mro_fast_track", True) & (l.is_existing_customer == 1) & (l.business_type == "MRO")
    fit = (l.lead_score >= crit["min_score"]) & (l.estimated_value >= crit["min_value"]) & \
          (~l.enquiry_type.isin(crit.get("excluded_enquiry_types", [])))
    l["is_mql"] = (fit | fast).astype(int)
    l["mql_route"] = np.where(fast, "MRO fast-track", np.where(fit, "Fit + intent", "Nurture"))
    l["is_sal"] = ((l.is_mql == 1) & (l.sales_decision == "Accepted")).astype(int)
    l["is_sql"] = ((l.is_sal == 1) & (l.qualification_status == "Qualified")).astype(int)
    l["is_opp"] = l.has_opportunity.astype(int)
    l["lifecycle_stage"] = np.select(
        [l.opportunity_outcome == "Won", l.opportunity_outcome == "Lost", l.is_opp == 1, l.is_sql == 1, l.is_sal == 1,
         (l.is_mql == 1) & (l.sales_decision == "Rejected"), l.is_mql == 1],
        ["Won", "Lost", "Opportunity", "SQL", "SAL", "MQL – rejected by Sales", "MQL"], default="Lead (nurture)")
    return l


def funnel_counts(lc: pd.DataFrame) -> pd.DataFrame:
    """Nested governed funnel (each stage is a subset of the previous one)."""
    opp_in = (lc.is_sql == 1) & (lc.is_opp == 1)
    won_in = opp_in & (lc.opportunity_outcome == "Won")
    rows = [("Lead", len(lc)), ("MQL", int(lc.is_mql.sum())), ("SAL", int(lc.is_sal.sum())), ("SQL", int(lc.is_sql.sum())),
            ("Opportunity", int(opp_in.sum())), ("Won", int(won_in.sum()))]
    df = pd.DataFrame(rows, columns=["stage", "count"])
    df["conversion_from_previous_pct"] = (df["count"] / df["count"].shift(1) * 100).round(1)
    df["leakage"] = (df["count"].shift(1) - df["count"]).fillna(0).astype(int)
    df.attrs["outside_path_opps"] = int(((lc.is_opp == 1) & (lc.is_sql == 0)).sum())
    return df


def route(lc: pd.DataFrame, rules: pd.DataFrame, dist_regions: set) -> pd.Series:
    """First-match routing of MQLs using active handoff rules."""
    out = pd.Series("Unrouted", index=lc.index)
    pending = lc.is_mql == 1
    for _, r in rules[rules.active == 1].sort_values("priority").iterrows():
        ct, p = r.condition_type, str(r.parameter or "")
        if ct == "existing_mro":
            m = (lc.is_existing_customer == 1) & (lc.business_type == "MRO")
        elif ct == "min_value":
            m = lc.estimated_value >= float(p or 0)
        elif ct == "region":
            m = lc.region == p
        elif ct == "distributor_mro":
            m = (lc.business_type == "MRO") & (lc.estimated_value <= float(p or 0)) & lc.region.isin(dist_regions)
        elif ct == "enquiry_type":
            m = lc.enquiry_type == p
        else:
            m = pd.Series(True, index=lc.index)
        hit = pending & m
        out[hit] = r.route_to
        pending &= ~m
    out[lc.is_mql == 0] = "Marketing nurture (not MQL)"
    return out


# --------------------------------------------------------------------------------------
# SLA compliance
# --------------------------------------------------------------------------------------
def sla_status(model: dict, lc: pd.DataFrame, sla: pd.DataFrame, as_of: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (summary per SLA, item-level breaches). Hours/days are measured against illustrative thresholds."""
    sla = sla[sla.active == 1].set_index("sla_key")
    items = []
    summ = []
    mql = lc[lc.is_mql == 1]

    def add(key, df, value_col, ref_col, open_mask=None):
        if key not in sla.index or df.empty:
            return
        s = sla.loc[key]
        thr, mult = float(s.threshold), float(s.escalation_multiple)
        v = df[value_col]
        breach = v > thr
        esc = v > thr * mult
        summ.append(dict(sla_key=key, sla=s.sla_name, threshold=f"{thr:g} {s.unit}", measured=int(v.notna().sum()),
                         compliant=int((~breach & v.notna()).sum()), breached=int(breach.sum()), escalated=int(esc.sum()),
                         compliance_pct=round(safe_div((~breach & v.notna()).sum(), v.notna().sum()) * 100, 1),
                         open_overdue=int((breach & open_mask).sum()) if open_mask is not None else 0, escalate_to=s.escalate_to))
        b = df[breach].copy()
        b["sla_key"], b["sla"], b["threshold"], b["unit"] = key, s.sla_name, thr, s.unit
        b["actual"] = b[value_col].round(1)
        b["escalation"] = np.where(b[value_col] > thr * mult, f"Escalate to {s.escalate_to}", "Owner follow-up")
        b["is_open"] = open_mask[breach].values if open_mask is not None else False
        b["reference"] = b[ref_col]
        items.append(b[["sla_key", "sla", "reference", "threshold", "unit", "actual", "escalation", "is_open"] +
                       [c for c in ["customer_name", "salesperson_name", "owner_name", "business_type"] if c in b.columns]])

    add("lead_assignment", mql, "assignment_hours", "lead_id", pd.Series(False, index=mql.index))
    add("first_response", mql, "first_response_hours", "lead_id", pd.Series(False, index=mql.index))
    d = mql.copy()
    d["decision_age_h"] = np.where(d.sales_decision == "Pending", (as_of - d.enquiry_date).dt.total_seconds() / 3600, d.decision_hours)
    add("mql_decision", d, "decision_age_h", "lead_id", d.sales_decision == "Pending")

    opps = model["opportunities"]
    inter = model["interactions"].dropna(subset=["opportunity_id"])
    open_o = opps[opps.outcome == "Open"].copy()
    # follow-up frequency: max gap between consecutive touches (creation → interactions → close/as_of)
    gaps = []
    ig = inter.groupby("opportunity_id").interaction_date.apply(sorted).to_dict()
    for r in opps.itertuples():
        pts = [r.creation_date] + [x for x in ig.get(r.opportunity_id, []) if x >= r.creation_date] + \
              [r.actual_close_date if pd.notna(r.actual_close_date) else as_of]
        pts = sorted(pts)
        gaps.append(max((b - a).days for a, b in zip(pts[:-1], pts[1:])) if len(pts) > 1 else 0)
    o2 = opps.assign(max_gap_days=gaps)
    add("followup_frequency", o2, "max_gap_days", "opportunity_id", o2.outcome == "Open")

    q = model["quotations"].copy()
    first_after = []
    for r in q.itertuples():
        xs = [x for x in ig.get(r.opportunity_id, []) if x > r.quotation_date]
        if xs:
            first_after.append((min(xs) - r.quotation_date).days)
        elif r.quotation_status == "Pending":
            first_after.append((as_of - r.quotation_date).days)
        else:
            first_after.append(np.nan)
    q["followup_days"] = first_after
    q = q.rename(columns={"quotation_id": "qid"}).assign(quotation_id=lambda d: d.qid)
    add("quotation_followup", q, "followup_days", "quotation_id", q.quotation_status == "Pending")

    open_o["inactive_days"] = (as_of - open_o.last_activity_date).dt.days
    add("inactivity_project", open_o[open_o.business_type == "Project/OEM"], "inactive_days", "opportunity_id",
        pd.Series(True, index=open_o[open_o.business_type == "Project/OEM"].index))
    add("inactivity_mro", open_o[open_o.business_type == "MRO"], "inactive_days", "opportunity_id",
        pd.Series(True, index=open_o[open_o.business_type == "MRO"].index))
    return pd.DataFrame(summ), (pd.concat(items, ignore_index=True) if items else pd.DataFrame())


def overall_sla_compliance(summary: pd.DataFrame) -> float:
    return safe_div(summary.compliant.sum(), summary.measured.sum()) * 100 if len(summary) else np.nan


# --------------------------------------------------------------------------------------
# Deal risk (rule-based, explainable)
# --------------------------------------------------------------------------------------
def deal_risk(model: dict, as_of: pd.Timestamp, sla: pd.DataFrame) -> pd.DataFrame:
    o = model["opportunities"]
    h = model["stage_history"]
    q = model["quotations"].set_index("opportunity_id")
    dec = o[o.outcome == "Won"]
    med_cycle = dec.groupby("business_type").cycle_days.median()
    hh = h.assign(d=(h.exited_date - h.entered_date).dt.days)
    med_stage = hh.dropna(subset=["d"]).merge(o[["opportunity_id", "business_type"]], on="opportunity_id") \
        .groupby(["business_type", "stage"]).d.median()
    cur_entry = h[h.exited_date.isna()].set_index("opportunity_id").entered_date
    thr = sla.set_index("sla_key").threshold
    rows = []
    for r in o[o.outcome == "Open"].itertuples():
        score, reasons, actions = 0, [], []
        age = (as_of - r.creation_date).days
        mc = med_cycle.get(r.business_type, np.nan)
        if mc == mc and age > 1.5 * mc:
            score += 20
            reasons.append(f"Age {age}d vs typical {mc:.0f}d won cycle")
            actions.append("Re-qualify timeline and decision process")
        inactive = (as_of - r.last_activity_date).days
        it = thr.get("inactivity_project" if r.business_type == "Project/OEM" else "inactivity_mro", 30)
        if inactive > it:
            score += 20
            reasons.append(f"No activity for {inactive}d (SLA {it:g}d)")
            actions.append("Schedule a customer touchpoint this week")
        in_stage = (as_of - cur_entry.get(r.opportunity_id, r.creation_date)).days
        ms = med_stage.get((r.business_type, r.stage), np.nan)
        if r.stage == "Technical Evaluation" and ms == ms and in_stage > 1.5 * max(ms, 1):
            score += 20
            reasons.append(f"Technical evaluation for {in_stage}d (median {ms:.0f}d)")
            actions.append("Escalate with application engineering; agree evaluation plan")
        if r.technical_spec_status != "Complete" or r.vendor_registration_status != "Registered":
            score += 10
            reasons.append(f"Spec {r.technical_spec_status.lower()} / vendor registration {r.vendor_registration_status.lower()}")
            actions.append("Close technical-information and vendor-registration gaps")
        if r.opportunity_id in q.index:
            qr = q.loc[r.opportunity_id]
            if qr.revision_number >= 3:
                score += 10
                reasons.append(f"{int(qr.revision_number)} quotation revisions")
                actions.append("Hold a value / scope review before the next revision")
            if qr.technical_approval_status == "Pending":
                score += 10
                reasons.append("Technical approval pending")
                actions.append("Chase technical approval with the customer's engineering team")
        slip = (as_of - r.expected_close_date).days
        if slip > 0:
            score += min(25, 10 + slip // 15)
            reasons.append(f"Expected close slipped by {slip}d")
            actions.append("Re-date or close; confirm PO timeline")
        if isinstance(r.competitor, str):
            score += 5
            reasons.append(f"Competitor in play ({r.competitor})")
        level = "High" if score >= 50 else ("Medium" if score >= 25 else "Low")
        rows.append(dict(opportunity_id=r.opportunity_id, customer_name=r.customer_name, business_type=r.business_type, stage=r.stage,
                         opportunity_value=r.opportunity_value, salesperson_name=r.salesperson_name, industry_name=r.industry_name,
                         age_days=age, days_inactive=inactive, days_in_stage=in_stage, close_slip_days=max(slip, 0),
                         risk_score=min(score, 100), risk_level=level, why_flagged="; ".join(reasons) or "No risk signals",
                         next_action=actions[0] if actions else "Continue plan", value_at_risk=r.opportunity_value if level == "High" else 0.0))
    return pd.DataFrame(rows).sort_values(["risk_score", "opportunity_value"], ascending=False) if rows else pd.DataFrame()


# --------------------------------------------------------------------------------------
# Pipeline velocity by dimension
# --------------------------------------------------------------------------------------
def velocity_by(opps: pd.DataFrame, dim: str) -> pd.DataFrame:
    rows = []
    for g, d in opps.groupby(dim):
        dec = d[d.outcome.isin(["Won", "Lost"])]
        won = d[d.won == 1]
        n_q = int((d.outcome == "Open").sum())
        win = safe_div(dec.won.sum(), len(dec))
        val = won.opportunity_value.mean() if len(won) else np.nan
        cyc = won.cycle_days.mean() if len(won) else np.nan
        rows.append({dim: g, "qualified_open_opps": n_q, "win_rate_pct": win * 100 if win == win else np.nan,
                     "avg_deal_value": val, "avg_cycle_days": cyc, "velocity_per_day": safe_div(n_q * win * val, cyc),
                     "decided": len(dec)})
    return pd.DataFrame(rows).sort_values("velocity_per_day", ascending=False)


# --------------------------------------------------------------------------------------
# Revenue target backward planning
# --------------------------------------------------------------------------------------
def backward_plan(target: float, achieved: float, mro_expected: float, aov: float, win_rate: float, sql_to_opp: float,
                  sal_to_sql: float, mql_to_sal: float, lead_to_mql: float, cost_per_lead: float, opp_value: float,
                  qualified_pipeline: float) -> dict:
    remaining = max(target - achieved, 0.0)
    new_biz = max(remaining - mro_expected, 0.0)
    won = safe_div(new_biz, aov)
    opps = safe_div(won, win_rate)
    sqls = safe_div(opps, sql_to_opp)
    sals = safe_div(sqls, sal_to_sql)
    mqls = safe_div(sals, mql_to_sal)
    leads = safe_div(mqls, lead_to_mql)
    return dict(remaining_target=remaining, new_business_gap=new_biz, won_orders=won, opportunities=opps, sqls=sqls, sals=sals,
                mqls=mqls, enquiries=leads, marketing_investment=leads * cost_per_lead if leads == leads else np.nan,
                pipeline_needed=opps * opp_value if opps == opps else np.nan,
                coverage=safe_div(qualified_pipeline, remaining))


def historical_rates(lc: pd.DataFrame, opps: pd.DataFrame, spend: float) -> dict:
    dec = opps[opps.outcome.isin(["Won", "Lost"])]
    won = opps[opps.won == 1]
    return dict(lead_to_mql=safe_div(lc.is_mql.sum(), len(lc)), mql_to_sal=safe_div(lc.is_sal.sum(), lc.is_mql.sum()),
                sal_to_sql=safe_div(lc.is_sql.sum(), lc.is_sal.sum()),
                sql_to_opp=safe_div(((lc.is_sql == 1) & (lc.is_opp == 1)).sum(), lc.is_sql.sum()),
                win_rate=safe_div(dec.won.sum(), len(dec)), aov=won.opportunity_value.mean(), opp_value=opps.opportunity_value.mean(),
                cost_per_lead=safe_div(spend, len(lc)))


# --------------------------------------------------------------------------------------
# Forecast accuracy
# --------------------------------------------------------------------------------------
def forecast_accuracy(orders: pd.DataFrame, as_of: pd.Timestamp, holdout: int = 3) -> dict:
    from src import forecasting as fc

    s = fc.monthly_series(orders, end=as_of)
    if as_of != as_of + pd.offsets.MonthEnd(0):
        s = s.iloc[:-1]
    if len(s) < holdout + 6:
        return dict(accuracy_pct=np.nan)
    res, preds = fc.backtest(s, holdout)
    best = res.dropna(subset=["RMSE"]).iloc[0].model
    act, pr = s.iloc[-holdout:].sum(), preds[best].forecast.sum()
    return dict(accuracy_pct=max(0.0, 1 - abs(act - pr) / act) * 100 if act else np.nan, model=best, actual=act, forecast=pr,
                months=f"{s.index[-holdout]:%b %Y} – {s.index[-1]:%b %Y}", mape=res.set_index("model").MAPE.get(best))


# --------------------------------------------------------------------------------------
# Feedback loop
# --------------------------------------------------------------------------------------
def sales_to_marketing(lc: pd.DataFrame) -> pd.DataFrame:
    m = lc[lc.is_mql == 1]
    g = m.groupby("source_channel").agg(mqls=("lead_id", "count"), accepted=("is_sal", "sum"), sqls=("is_sql", "sum"),
                                        won=("won", "sum"), rejected=("sales_decision", lambda s: (s == "Rejected").sum()))
    g["rejection_rate_pct"] = g.rejected / g.mqls * 100
    g["sql_rate_pct"] = g.sqls / g.mqls * 100
    g["win_per_100_mql"] = g.won / g.mqls * 100
    top = m[m.sales_decision == "Rejected"].groupby("source_channel").rejection_reason.agg(lambda s: s.value_counts().index[0] if len(s) else None)
    g["top_rejection_reason"] = top
    return g.reset_index().sort_values("rejection_rate_pct", ascending=False)


REASON_FIX = {
    "Outside product scope": "Tighten keywords / audience to applications served (sensing, heating, cables); add negative keywords",
    "Information only / no live project": "Route to nurture content; gate catalogues behind application questions",
    "Below commercial threshold": "Redirect small MRO demand to distributors / e-catalogue",
    "No defined timeline": "Add timeline question to forms; nurture until project is live",
    "Not the decision maker / no access": "Target plant engineering / maintenance / procurement roles in ABM lists",
    "Duplicate or existing opportunity": "De-duplicate against CRM before handoff",
    "Student / vendor / job seeker": "Add form validation and company-domain checks",
}


def engagement_signals(model: dict, lc: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Observed engagement per open lead (recorded touchpoints) kept separate from inferred intent."""
    tp = model["touchpoints"]
    hi = tp.interaction_type.str.contains("Seminar|Webinar|booth|OEM referral|Distributor referral", case=False)
    g = tp.groupby("lead_id").agg(observed_touches=("touchpoint_id", "count"), last_touch=("interaction_date", "max"),
                                  channels_engaged=("channel", "nunique"))
    g["high_intent_touches"] = tp[hi].groupby("lead_id").size()
    o = lc[(lc.is_mql == 1) & (lc.has_opportunity == 0) & (lc.qualification_status != "Disqualified")].join(g, on="lead_id")
    o = o.fillna({"high_intent_touches": 0, "observed_touches": 0})
    o["days_since_last_touch"] = (as_of - pd.to_datetime(o.last_touch)).dt.days
    o["engagement_index"] = (np.minimum(o.observed_touches, 5) * 10 + o.high_intent_touches * 15 +
                             np.where(o.days_since_last_touch <= 30, 20, 0)).clip(upper=100)
    return o


# --------------------------------------------------------------------------------------
# AI monitoring: drift & bias
# --------------------------------------------------------------------------------------
def psi(expected: pd.Series, actual: pd.Series, bins: int = 10, categorical: bool = False) -> float:
    if categorical:
        e = expected.value_counts(normalize=True)
        a = actual.value_counts(normalize=True)
        idx = e.index.union(a.index)
        e, a = e.reindex(idx, fill_value=0) + 1e-4, a.reindex(idx, fill_value=0) + 1e-4
    else:
        qs = np.unique(np.quantile(expected.dropna(), np.linspace(0, 1, bins + 1)))
        if len(qs) < 3:
            return 0.0
        e = pd.cut(expected, qs, include_lowest=True).value_counts(normalize=True).sort_index() + 1e-4
        a = pd.cut(actual.clip(qs[0], qs[-1]), qs, include_lowest=True).value_counts(normalize=True).sort_index() + 1e-4
    return float(((a - e) * np.log(a / e)).sum())


def drift_report(scored: pd.DataFrame, train_end: str, recent_days: int = 120) -> pd.DataFrame:
    tr = scored[scored.enquiry_date <= pd.Timestamp(train_end)]
    rc = scored[scored.enquiry_date > scored.enquiry_date.max() - pd.Timedelta(days=recent_days)]
    rows = [("Model score (conversion probability)", psi(tr.conversion_probability, rc.conversion_probability), "numeric"),
            ("Enquiry value (log)", psi(tr.log_value, rc.log_value), "numeric"),
            ("Source channel mix", psi(tr.source_channel, rc.source_channel, categorical=True), "categorical"),
            ("Industry mix", psi(tr.industry_name, rc.industry_name, categorical=True), "categorical"),
            ("Region mix", psi(tr.region, rc.region, categorical=True), "categorical"),
            ("Enquiry type mix", psi(tr.enquiry_type, rc.enquiry_type, categorical=True), "categorical")]
    df = pd.DataFrame(rows, columns=["feature", "psi", "type"])
    df["status"] = np.select([df.psi >= 0.25, df.psi >= 0.1], ["Significant drift", "Moderate drift"], "Stable")
    return df


def bias_report(scored: pd.DataFrame, by: str) -> pd.DataFrame:
    from sklearn.metrics import roc_auc_score

    m = scored[scored.matured]
    rows = []
    for g, d in m.groupby(by):
        auc = roc_auc_score(d.target, d.conversion_probability) if d.target.nunique() > 1 and len(d) >= 30 else np.nan
        rows.append({by: g, "leads": len(d), "actual_rate_pct": d.target.mean() * 100, "mean_predicted_pct": d.conversion_probability.mean() * 100,
                     "calibration_gap_pp": (d.conversion_probability.mean() - d.target.mean()) * 100,
                     "share_priority_A_pct": (d.ml_priority == "A – Act now").mean() * 100, "auc": auc})
    return pd.DataFrame(rows).sort_values("leads", ascending=False)


# --------------------------------------------------------------------------------------
# Action Centre store
# --------------------------------------------------------------------------------------
def create_action(engine, **kw) -> int:
    now = datetime.now().isoformat(timespec="seconds")
    cf = int(bool(kw.get("customer_facing", 0)))
    row = dict(created_at=now, updated_at=now, status="Proposed", progress_pct=0,
               approval_status="Pending approval" if cf else "Not required", **kw)
    row["customer_facing"] = cf
    cols = ", ".join(row)
    with engine.begin() as c:
        c.execute(text(f"INSERT INTO actions ({cols}) VALUES ({', '.join(':' + k for k in row)})"), row)
        aid = int(c.execute(text("SELECT MAX(action_id) FROM actions")).scalar())
        c.execute(text("INSERT INTO action_updates(action_id, ts, field, old_value, new_value, note) VALUES (:a,:t,'created','',:s,:n)"),
                  dict(a=aid, t=now, s=row["status"], n=row.get("source", "")))
    if cf:
        audit(engine, "Action Centre", "customer-facing action queued for human approval", f"action {aid}: {kw.get('title')}", "rule-based")
    return aid


UPDATABLE_ACTION_FIELDS = {"status", "progress_pct", "owner", "responsible_function", "priority", "deadline", "latest_value",
                           "latest_measured_at", "outcome_notes", "target_value", "approval_status", "approved_by", "approved_at"}


def update_action(engine, action_id: int, changes: dict, note: str = "") -> None:
    bad = set(changes) - UPDATABLE_ACTION_FIELDS
    if bad:
        raise ValueError(f"Not updatable: {bad}")
    with engine.connect() as c:
        cur = pd.read_sql(text("SELECT * FROM actions WHERE action_id=:a"), c, params=dict(a=action_id)).iloc[0]
    # governance: customer-facing actions cannot start before human approval
    if changes.get("status") in ("In progress", "Done") and int(cur.customer_facing) == 1 and \
            changes.get("approval_status", cur.approval_status) != "Approved":
        raise PermissionError("Customer-facing action requires human approval before execution.")
    now = datetime.now().isoformat(timespec="seconds")
    with engine.begin() as c:
        sets = ", ".join(f"{k}=:{k}" for k in changes)
        c.execute(text(f"UPDATE actions SET {sets}, updated_at=:_now WHERE action_id=:_id"), {**changes, "_now": now, "_id": action_id})
        for k, v in changes.items():
            if str(cur.get(k)) != str(v):
                c.execute(text("INSERT INTO action_updates(action_id, ts, field, old_value, new_value, note) VALUES (:a,:t,:f,:o,:n,:note)"),
                          dict(a=action_id, t=now, f=k, o=str(cur.get(k)), n=str(v), note=note))
    if "approval_status" in changes:
        audit(engine, "Action Centre", f"approval → {changes['approval_status']}", f"action {action_id} by {changes.get('approved_by', '')}", "human decision")


# --------------------------------------------------------------------------------------
# Metric registry (used for before/after measurement of actions and the executive strip)
# --------------------------------------------------------------------------------------
METRICS = {
    "speed_to_lead_h": ("Speed to lead – median first response (h)", "lower"),
    "sla_compliance_pct": ("Overall SLA compliance (%)", "higher"),
    "mql_to_sal_pct": ("MQL → SAL acceptance (%)", "higher"),
    "sal_to_sql_pct": ("SAL → SQL (%)", "higher"),
    "lead_to_mql_pct": ("Lead → MQL (%)", "higher"),
    "mql_rejection_pct": ("MQL rejection rate by Sales (%)", "lower"),
    "win_rate_pct": ("Opportunity win rate (%)", "higher"),
    "quote_conversion_pct": ("Quotation conversion (%)", "higher"),
    "pipeline_velocity": ("Pipeline velocity (₹/day)", "higher"),
    "cac": ("CAC (₹)", "lower"),
    "deals_high_risk": ("High-risk open deals (#)", "lower"),
    "sla_open_breaches": ("Open SLA breaches (#)", "lower"),
    "overdue_mro_pairs": ("Overdue MRO reorder windows (#)", "lower"),
    "forecast_accuracy_pct": ("Forecast accuracy (%)", "higher"),
}


def snapshot(model: dict, lc: pd.DataFrame, sla_summary: pd.DataFrame, risk: pd.DataFrame, mro_pred: pd.DataFrame,
             fa: dict, cac: float) -> dict:
    from src import analytics as an

    opps = model["opportunities"]
    dec = opps[opps.outcome.isin(["Won", "Lost"])]
    q = model["quotations"]
    qd = q[q.quotation_status.isin(["Won", "Lost"])]
    mql = lc[lc.is_mql == 1]
    vel = an.pipeline_velocity(opps)
    return dict(
        speed_to_lead_h=float(mql.first_response_hours.median()) if len(mql) else np.nan,
        sla_compliance_pct=overall_sla_compliance(sla_summary),
        mql_to_sal_pct=safe_div(lc.is_sal.sum(), lc.is_mql.sum()) * 100,
        sal_to_sql_pct=safe_div(lc.is_sql.sum(), lc.is_sal.sum()) * 100,
        lead_to_mql_pct=safe_div(lc.is_mql.sum(), len(lc)) * 100,
        mql_rejection_pct=safe_div((mql.sales_decision == "Rejected").sum(), len(mql)) * 100,
        win_rate_pct=safe_div(dec.won.sum(), len(dec)) * 100,
        quote_conversion_pct=safe_div((qd.quotation_status == "Won").sum(), len(qd)) * 100,
        pipeline_velocity=vel["velocity_per_day"], cac=cac,
        deals_high_risk=int((risk.risk_level == "High").sum()) if len(risk) else 0,
        sla_open_breaches=int(sla_summary.open_overdue.sum()) if len(sla_summary) else 0,
        overdue_mro_pairs=int(mro_pred.status.isin(["Overdue"]).sum()) if mro_pred is not None else 0,
        forecast_accuracy_pct=fa.get("accuracy_pct", np.nan),
    )


# --------------------------------------------------------------------------------------
# Structured insights: Observation → Diagnosis → Decision → Owner → Expected outcome → Measurement
# --------------------------------------------------------------------------------------
def _inr(x):
    if x is None or x != x:
        return "—"
    return f"₹{x / 1e7:,.2f} Cr" if abs(x) >= 1e7 else (f"₹{x / 1e5:,.1f} L" if abs(x) >= 1e5 else f"₹{x:,.0f}")


def structured_insights(model: dict, lc: pd.DataFrame, sla_summary: pd.DataFrame, risk: pd.DataFrame, mro_pred: pd.DataFrame,
                        fa: dict, channel_perf: pd.DataFrame | None = None) -> list[dict]:
    out = []
    fc_ = funnel_counts(lc)
    leak = fc_.iloc[1:].sort_values("leakage", ascending=False).iloc[0]
    prev = fc_.iloc[fc_.index.get_loc(leak.name) - 1].stage
    out.append(dict(
        key="leakage", title=f"Largest funnel leakage: {prev} → {leak.stage}",
        observation=f"{int(leak.leakage)} records drop between {prev} and {leak.stage} ({leak.conversion_from_previous_pct:.0f}% convert).",
        diagnosis={"MQL": "MQL criteria filter out many enquiries – check whether fit/intent thresholds suit industrial buyers.",
                   "SAL": "Sales is rejecting MQLs – see rejection reasons by channel in 1 · Demand › Sales feedback.",
                   "SQL": "Accepted leads fail discovery (budget, timeline, application fit).",
                   "Opportunity": "Qualified leads are not being converted into valued opportunities quickly.",
                   "Won": "Opportunities are lost at quotation / negotiation – see lost-reason Pareto."}.get(leak.stage, ""),
        decision=f"Run a leakage review on the {prev}→{leak.stage} step and agree one corrective change.",
        owner="RevOps (with Marketing & Sales heads)", function="RevOps",
        outcome=f"Recover 10% of the {int(leak.leakage)} leaked records.", metric_key={"SAL": "mql_to_sal_pct", "SQL": "sal_to_sql_pct",
                                                                                     "MQL": "lead_to_mql_pct", "Won": "win_rate_pct"}.get(leak.stage, "win_rate_pct"),
        measurement=f"{prev}→{leak.stage} conversion, reviewed weekly"))
    if len(sla_summary):
        w = sla_summary.sort_values("compliance_pct").iloc[0]
        out.append(dict(
            key="sla", title=f"Weakest SLA: {w.sla} ({w.compliance_pct:.0f}% compliant)",
            observation=f"{w.breached} of {w.measured} items breached the {w.threshold} threshold; {w.escalated} exceeded the escalation level.",
            diagnosis="Breaches cluster where ownership is unclear or capacity is stretched (check by rep and region on the SLA page).",
            decision=f"Assign a named owner for '{w.sla}', add an automated breach alert and review weekly.",
            owner=str(w.escalate_to), function="Sales", outcome="Lift compliance by ≥15 pp within one quarter (illustrative target).",
            metric_key="sla_compliance_pct", measurement="SLA compliance %, weekly"))
    if len(risk):
        hr = risk[risk.risk_level == "High"]
        out.append(dict(
            key="risk", title=f"{len(hr)} high-risk open deals worth {_inr(hr.opportunity_value.sum())}",
            observation=f"Top risk signals: {', '.join(pd.Series('; '.join(hr.why_flagged).split('; ')).str.split(' ').str[0:2].str.join(' ').value_counts().head(3).index)}.",
            diagnosis="Long technical evaluations, inactivity and slipped close dates – typical of Project/OEM deals awaiting customer approvals.",
            decision="Review every high-risk deal in the weekly pipeline meeting: re-date, escalate or close.",
            owner="Head of sales", function="Sales", outcome="Halve the number of high-risk deals; improve forecast reliability.",
            metric_key="deals_high_risk", measurement="High-risk deal count and slipped value, weekly"))
    if mro_pred is not None and len(mro_pred):
        ov = mro_pred[mro_pred.status == "Overdue"]
        out.append(dict(
            key="mro", title=f"{ov.customer_id.nunique()} MRO accounts have overdue reorder windows",
            observation=f"{len(ov)} customer-product reorder windows have passed without an order (avg cycle value {_inr(ov.avg_value.mean())}).",
            diagnosis="No proactive replenishment trigger; possible competitor switch or plant downtime.",
            decision="Launch a replenishment call programme (customer-facing → requires approval).", owner="Service / MRO account managers",
            function="Service / MRO", outcome="Convert 25% of overdue windows into orders (illustrative).", metric_key="overdue_mro_pairs",
            measurement="Overdue windows and MRO revenue, monthly", customer_facing=1))
    if fa.get("accuracy_pct") is not None and fa["accuracy_pct"] == fa["accuracy_pct"]:
        out.append(dict(
            key="forecast", title=f"Forecast accuracy {fa['accuracy_pct']:.0f}% over {fa.get('months', '')}",
            observation=f"Best statistical model ({fa.get('model')}) forecast {_inr(fa.get('forecast'))} vs actual {_inr(fa.get('actual'))}.",
            diagnosis="Lumpy Project/OEM orders drive error; MRO run-rate is more predictable.",
            decision="Forecast Project/OEM from risk-adjusted pipeline and MRO from reorder predictions; review the gap monthly.",
            owner="RevOps", function="RevOps", outcome="Reduce absolute forecast error by a third.", metric_key="forecast_accuracy_pct",
            measurement="Monthly forecast accuracy %"))
    if channel_perf is not None and len(channel_perf):
        s2m = sales_to_marketing(lc)
        s2m = s2m[s2m.mqls >= 15]
        if len(s2m):
            w = s2m.iloc[0]
            out.append(dict(
                key="channel_quality", title=f"{w.source_channel}: {w.rejection_rate_pct:.0f}% of MQLs rejected by Sales",
                observation=f"Top rejection reason: {w.top_rejection_reason}. SQL rate {w.sql_rate_pct:.0f}%.",
                diagnosis="Targeting or form questions let through enquiries outside the served applications or without a live project.",
                decision=REASON_FIX.get(w.top_rejection_reason, "Refine targeting with Sales feedback"), owner="Marketing manager",
                function="Marketing", outcome="Cut the channel's MQL rejection rate by 10 pp.", metric_key="mql_rejection_pct",
                measurement="MQL rejection rate by channel, monthly"))
    return out
