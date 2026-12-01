import pandas as pd

from src import data_validation as dv
from src import reference_data as ref
from src.data_generator import GenConfig, generate_all


def test_generator_reproducible():
    a = generate_all(GenConfig(seed=11, n_customers=120, n_leads=250, n_campaigns=22, n_sessions=50, n_interactions=200))
    b = generate_all(GenConfig(seed=11, n_customers=120, n_leads=250, n_campaigns=22, n_sessions=50, n_interactions=200))
    for k in a:
        pd.testing.assert_frame_equal(a[k], b[k])


def test_volumes_close_to_spec():
    d = generate_all(GenConfig(seed=42))
    assert len(d["customers"]) == 500
    assert len(d["leads"]) == 1000
    assert len(d["campaigns"]) == 40
    assert len(d["sales_team"]) == 15
    assert len(d["distributors"]) == 25
    assert 200 <= len(d["opportunities"]) <= 450
    assert 150 <= len(d["quotations"]) <= 350
    assert 1500 <= len(d["purchase_history"]) <= 3000
    assert (d["opportunities"].outcome == "Open").sum() > 0  # some opportunities remain open


def test_referential_integrity_and_rules():
    d = generate_all(GenConfig(seed=5))
    t = {"products": ref.products_df(), "industries": ref.industries_df(), "product_industry_mapping": ref.mapping_df(),
         "source_register": ref.sources_df(), **d}
    ri = dv.referential_integrity(t)
    assert (ri.status == "Pass").all(), ri[ri.status != "Pass"]
    rules = dv.business_rule_checks(t)
    assert (rules.status == "Pass").all(), rules[rules.status != "Pass"]


def test_business_engines_differ():
    d = generate_all(GenConfig(seed=3))
    o = d["opportunities"]
    proj = o[o.business_type == "Project/OEM"]
    mro = o[o.business_type == "MRO"]
    assert proj.opportunity_value.median() > 3 * mro.opportunity_value.median()
    cyc = lambda x: (x.actual_close_date - x.creation_date).dt.days.median()
    assert cyc(proj.dropna(subset=["actual_close_date"])) > cyc(mro.dropna(subset=["actual_close_date"]))


def test_public_layer_has_no_invented_specs():
    p = ref.products_df()
    assert (p.technical_specifications.str.startswith("Unavailable")).all()
    assert set(p.vertical) == set(ref.VERTICALS)
    assert p.source_document.isin(ref.sources_df().source_id).all()


def test_customer_names_fictional_and_labelled():
    d = generate_all(GenConfig(seed=1, n_customers=50, n_leads=100, n_campaigns=22, n_sessions=10, n_interactions=50))
    assert not d["customers"].customer_name.str.contains("Tempsens", case=False).any()
    assert d["product_costs"].assumption_label.str.contains("SIMULATED").all()
