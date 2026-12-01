import copy

import pytest

from src import scenario_engine as se


@pytest.fixture(scope="module")
def base(model):
    return se.estimate_baseline(model)


def test_neutral_scenario_matches_baseline(base):
    a = se.default_assumptions(base)
    r = se.simulate(base, a)
    assert abs(r["marketing_spend"] - base["channels"].spend.sum()) < 1
    assert abs(r["enquiries"] - base["channels"].leads.sum()) < 1e-6
    assert abs(r["revenue_mro"] - base["mro_revenue"]) < 1


def test_diminishing_returns(base):
    a = se.default_assumptions(base)
    b = copy.deepcopy(a)
    b["total_budget"] *= 2
    r0, r1 = se.simulate(base, a), se.simulate(base, b)
    assert r1["enquiries"] > r0["enquiries"]
    assert r1["enquiries"] < 2 * r0["enquiries"]


def test_stage_conversions_consistent(base):
    a = se.default_assumptions(base)
    a["quotation_uplift_pp"] = 200  # extreme values are clipped to [0, 1]
    r = se.simulate(base, a)
    for bt, v in r["by_business_type"].items():
        sc = v["stage_conversions"]
        assert all(0 <= x <= 1 for x in sc.values())
        assert v["orders"] <= v["quotations"] <= v["opportunities"] + 1e-9


def test_levers_move_outputs_in_expected_direction(base):
    a = se.default_assumptions(base)
    r0 = se.simulate(base, a)
    for key, val in [("quotation_uplift_pp", 5), ("response_time_reduction_pct", 40), ("reactivation_pct", 20),
                     ("new_distributors", 3), ("repeat_uplift_pct", 10)]:
        b = copy.deepcopy(a)
        b[key] = val
        assert se.simulate(base, b)["revenue"] > r0["revenue"], key


def test_presets_order(base):
    rc = se.simulate(base, se.preset(base, "Conservative"))["revenue"]
    rb = se.simulate(base, se.preset(base, "Base Case"))["revenue"]
    rg = se.simulate(base, se.preset(base, "Growth / Aggressive"))["revenue"]
    assert rc < rb < rg


def test_sensitivity_shape(base):
    s = se.sensitivity(base, se.default_assumptions(base))
    assert len(s) == len(se.SENSITIVITY_LEVERS)
    assert (s.swing >= 0).all()
