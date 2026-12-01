import numpy as np
import pandas as pd
import pytest

from src import revops


@pytest.fixture(scope="module")
def lc(model, temp_db):
    return revops.classify(model, revops.mql_criteria(temp_db.get_engine()))


def test_lifecycle_rows_match_leads(model):
    assert len(model["lifecycle"]) == len(model["leads"])
    assert set(model["lifecycle"].sales_decision) <= {"Accepted", "Rejected", "Pending"}


def test_governed_funnel_is_nested(lc):
    fc = revops.funnel_counts(lc)
    assert (fc["count"].diff().dropna() <= 0).all()
    assert (lc.is_sal <= lc.is_mql).all() and (lc.is_sql <= lc.is_sal).all()


def test_stricter_mql_criteria_reduce_mqls(model):
    loose = revops.classify(model, {**revops.MQL_DEFAULT, "min_score": 30})
    strict = revops.classify(model, {**revops.MQL_DEFAULT, "min_score": 80})
    assert strict.is_mql.sum() < loose.is_mql.sum()


def test_routing_first_match(lc, model):
    rules = pd.DataFrame(revops.HANDOFF_DEFAULTS, columns=["rule_id", "priority", "rule_name", "condition_type", "parameter", "route_to", "sla_key", "active"])
    r = revops.route(lc, rules, set(model["distributors"].region))
    assert (r[lc.is_mql == 0] == "Marketing nurture (not MQL)").all()
    fast = (lc.is_mql == 1) & (lc.is_existing_customer == 1) & (lc.business_type == "MRO")
    assert (r[fast] == "Account manager (region)").all()


def test_sla_breach_logic(model, lc):
    sla = pd.DataFrame(revops.SLA_DEFAULTS, columns=["sla_key", "sla_name", "threshold", "unit", "applies_to", "escalation_multiple", "escalate_to"]).assign(active=1)
    summ, items = revops.sla_status(model, lc, sla, model["orders"].order_date.max())
    fr = summ.set_index("sla_key").loc["first_response"]
    mql = lc[lc.is_mql == 1]
    assert fr.breached == int((mql.first_response_hours > 24).sum())
    assert 0 <= revops.overall_sla_compliance(summ) <= 100
    tighter = sla.assign(threshold=sla.threshold / 4)
    s2, _ = revops.sla_status(model, lc, tighter, model["orders"].order_date.max())
    assert s2.breached.sum() >= summ.breached.sum()


def test_deal_risk_explained(model):
    sla = pd.DataFrame(revops.SLA_DEFAULTS, columns=["sla_key", "sla_name", "threshold", "unit", "applies_to", "escalation_multiple", "escalate_to"]).assign(active=1)
    r = revops.deal_risk(model, model["orders"].order_date.max(), sla)
    assert len(r) == (model["opportunities"].outcome == "Open").sum()
    assert r[r.risk_level == "High"].why_flagged.str.len().gt(0).all()
    assert r.risk_score.between(0, 100).all()


def test_backward_plan_math():
    p = revops.backward_plan(target=10e7, achieved=2e7, mro_expected=3e7, aov=1e6, win_rate=0.5, sql_to_opp=0.5, sal_to_sql=0.8,
                             mql_to_sal=0.75, lead_to_mql=0.6, cost_per_lead=10000, opp_value=2e6, qualified_pipeline=8e7)
    assert p["remaining_target"] == 8e7 and p["new_business_gap"] == 5e7
    assert p["won_orders"] == pytest.approx(50)
    assert p["opportunities"] == pytest.approx(100)
    assert p["enquiries"] == pytest.approx(100 / 0.5 / 0.8 / 0.75 / 0.6)
    assert p["coverage"] == pytest.approx(1.0)


def test_velocity_formula(model):
    v = revops.velocity_by(model["opportunities"], "business_type").set_index("business_type")
    o = model["opportunities"]
    d = o[o.business_type == "MRO"]
    dec = d[d.outcome.isin(["Won", "Lost"])]
    won = d[d.won == 1]
    exp = (d.outcome == "Open").sum() * dec.won.mean() * won.opportunity_value.mean() / won.cycle_days.mean()
    assert v.loc["MRO", "velocity_per_day"] == pytest.approx(exp)


def test_psi_zero_for_identical():
    s = pd.Series(np.random.default_rng(1).normal(size=500))
    assert revops.psi(s, s) < 1e-6


def test_action_approval_gate(temp_db):
    eng = temp_db.get_engine()
    aid = revops.create_action(eng, source="test", title="Customer emails", customer_facing=1)
    with pytest.raises(PermissionError):
        revops.update_action(eng, aid, {"status": "In progress"})
    revops.update_action(eng, aid, {"approval_status": "Approved", "approved_by": "QA"})
    revops.update_action(eng, aid, {"status": "In progress", "progress_pct": 20})
    log = revops.read(eng, "action_updates")
    assert (log.action_id == aid).sum() >= 3
    with pytest.raises(ValueError):
        revops.update_action(eng, aid, {"title": "hack"})
