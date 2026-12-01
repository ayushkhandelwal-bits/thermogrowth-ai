import numpy as np
import pandas as pd

from src import analytics as an
from src import attribution as at
from src import forecasting as fc
from src import mro_prediction as mp


def _f(model):
    o = model["orders"]
    return an.Filters(date_from=o.order_date.min(), date_to=o.order_date.max())


def test_safe_div():
    assert np.isnan(an.safe_div(1, 0))
    assert an.safe_div(1, 4) == 0.25


def test_revenue_reconciles(model):
    f = _f(model)
    fd = an.filtered(model, f)
    k = an.kpis(fd, model, f)
    assert abs(k["Total revenue"] - model["orders"].revenue.sum()) < 1
    # lines allocate exactly the recognised revenue
    assert abs(model["lines"].line_revenue.sum() - model["orders"].revenue.sum()) < 10


def test_filters_partition_revenue(model):
    f = _f(model)
    total = an.kpis(an.filtered(model, f), model, f)["Total revenue"]
    parts = 0
    for v in model["products"].vertical.unique():
        g = an.Filters(date_from=f.date_from, date_to=f.date_to, verticals=[v])
        parts += an.kpis(an.filtered(model, g), model, g)["Total revenue"]
    assert abs(parts - total) < 1


def test_funnel_monotonic(model):
    f = _f(model)
    fn = an.lead_funnel(an.filtered(model, f)["leads"], model["opportunities"])
    assert (fn["count"].diff().dropna() <= 0).all()


def test_spend_not_double_counted(model):
    f = _f(model)
    fd = an.filtered(model, f)
    cp = an.channel_performance(fd, model)
    assert abs(cp.spend.sum() - model["campaigns"].actual_spend.sum()) < 1


def test_attribution_conserves_revenue(model):
    f = _f(model)
    fd = an.filtered(model, f)
    comp = at.compare_models(model["touchpoints"], fd["leads"], model["opportunities"], model["orders"], pd.Series(dtype=float))
    totals = comp.groupby("model").revenue.sum()
    assert totals.max() - totals.min() < 1
    sourced = model["orders"][model["orders"].opportunity_id.notna()].revenue.sum()
    assert abs(totals.iloc[0] - sourced) < 1


def test_win_rate_denominator(model):
    o = model["opportunities"]
    dec = o[o.outcome.isin(["Won", "Lost"])]
    f = _f(model)
    k = an.kpis(an.filtered(model, f), model, f)
    assert abs(k["Opportunity win rate"] - dec[dec.creation_date.between(f.date_from, f.date_to)].won.mean() * 100) < 1e-6


def test_forecast_errors_handle_zero():
    e = fc.errors([0, 10, 20], [1, 9, 22])
    assert np.isfinite(e["MAPE"]) and np.isfinite(e["sMAPE"])


def test_forecast_backtest_chronological(model):
    s = fc.monthly_series(model["orders"], end=model["orders"].order_date.max())
    res, preds = fc.backtest(s.iloc[:-1], 4)
    assert len(res) == 4
    for p in preds.values():
        assert p.index.min() > s.iloc[:-5].index.max()


def test_mro_backtest_customer_specific_beats_universal(model):
    bt = mp.backtest(model["lines"], model["products"]).set_index("approach")
    assert bt.loc["C. Customer × product interval", "hit_rate_within_30d_pct"] > bt.loc["A. Universal 180-day rule", "hit_rate_within_30d_pct"]
