"""Revenue forecasting with chronological hold-out validation.

Models: moving average, Holt exponential smoothing, ARIMA, and a gradient-boosting
regressor on lag features. Errors: MAE, RMSE, MAPE (zero actuals excluded) and sMAPE.
Three forecasts are kept SEPARATE and must not be added together:
  1. Total revenue (time series),
  2. Open-pipeline expected value (opportunity level),
  3. MRO repeat-purchase expected value (customer-product level).
Pipeline and MRO forecasts are *components/drivers* already contained in total revenue.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")


def monthly_series(orders: pd.DataFrame, value_col: str = "revenue", end: pd.Timestamp | None = None) -> pd.Series:
    if orders.empty:
        return pd.Series(dtype=float)
    s = orders.set_index("order_date")[value_col].resample("MS").sum()
    if end is not None:
        idx = pd.date_range(s.index.min(), end.to_period("M").to_timestamp(), freq="MS")
        s = s.reindex(idx, fill_value=0.0)
    return s.astype(float)


def errors(actual, pred) -> dict:
    a, p = np.asarray(actual, float), np.asarray(pred, float)
    mae = np.mean(np.abs(a - p))
    rmse = np.sqrt(np.mean((a - p) ** 2))
    nz = a != 0
    mape = np.mean(np.abs((a[nz] - p[nz]) / a[nz])) * 100 if nz.any() else np.nan
    smape = np.mean(2 * np.abs(a - p) / np.where((np.abs(a) + np.abs(p)) == 0, 1, np.abs(a) + np.abs(p))) * 100
    return dict(MAE=mae, RMSE=rmse, MAPE=mape, sMAPE=smape)


def _fc_moving_average(train: pd.Series, h: int, window: int = 3):
    level = train.iloc[-window:].mean()
    resid = (train - train.rolling(window).mean().shift(1)).dropna()
    sd = resid.std() if len(resid) > 1 else train.std()
    mean = np.repeat(level, h)
    width = 1.96 * sd * np.sqrt(np.arange(1, h + 1))
    return mean, mean - width, mean + width


def _fc_holt(train: pd.Series, h: int):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    m = ExponentialSmoothing(train, trend="add", damped_trend=True, initialization_method="estimated").fit()
    mean = np.asarray(m.forecast(h))
    sd = np.std(m.resid, ddof=1)
    width = 1.96 * sd * np.sqrt(np.arange(1, h + 1))
    return mean, mean - width, mean + width


def _fc_arima(train: pd.Series, h: int):
    from statsmodels.tsa.arima.model import ARIMA

    m = ARIMA(train, order=(1, 1, 1)).fit()
    f = m.get_forecast(h)
    ci = np.asarray(f.conf_int(alpha=0.05))
    return np.asarray(f.predicted_mean), ci[:, 0], ci[:, 1]


def _fc_ml(train: pd.Series, h: int, lags: int = 3):
    from sklearn.ensemble import GradientBoostingRegressor

    vals = list(train.values)
    X, y = [], []
    for i in range(lags, len(vals)):
        X.append(vals[i - lags:i] + [i])
        y.append(vals[i])
    if len(X) < 4:
        return _fc_moving_average(train, h)
    m = GradientBoostingRegressor(n_estimators=150, max_depth=2, learning_rate=0.05, random_state=7).fit(X, y)
    resid = np.array(y) - m.predict(X)
    sd = resid.std() * 1.5  # in-sample residuals understate error
    hist = vals[:]
    out = []
    for k in range(h):
        x = hist[-lags:] + [len(hist)]
        v = float(m.predict([x])[0])
        out.append(v)
        hist.append(v)
    mean = np.array(out)
    width = 1.96 * sd * np.sqrt(np.arange(1, h + 1))
    return mean, mean - width, mean + width


MODELS = {"Moving average (3m)": _fc_moving_average, "Holt exponential smoothing": _fc_holt,
          "ARIMA(1,1,1)": _fc_arima, "Gradient boosting (lags)": _fc_ml}


def backtest(series: pd.Series, holdout: int = 4) -> tuple[pd.DataFrame, dict]:
    train, test = series.iloc[:-holdout], series.iloc[-holdout:]
    rows, preds = [], {}
    for name, fn in MODELS.items():
        try:
            mean, lo, hi = fn(train, holdout)
            mean = np.clip(mean, 0, None)
            preds[name] = pd.DataFrame({"forecast": mean, "lo": np.clip(lo, 0, None), "hi": hi}, index=test.index)
            e = errors(test.values, mean)
            e["model"] = name
            e["coverage_95pct_interval"] = float(np.mean((test.values >= lo) & (test.values <= hi)))
            rows.append(e)
        except Exception as ex:  # keep app usable if a model fails on short data
            rows.append(dict(model=name, MAE=np.nan, RMSE=np.nan, MAPE=np.nan, sMAPE=np.nan, error=str(ex)))
    return pd.DataFrame(rows).sort_values("RMSE"), preds


def forecast(series: pd.Series, model_name: str, horizon: int) -> pd.DataFrame:
    mean, lo, hi = MODELS[model_name](series, horizon)
    idx = pd.date_range(series.index[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS")
    return pd.DataFrame({"forecast": np.clip(mean, 0, None), "lo": np.clip(lo, 0, None), "hi": hi}, index=idx)


def pipeline_forecast(opps: pd.DataFrame, hist_win_by_stage: pd.Series, model_probs: pd.Series | None, as_of: pd.Timestamp) -> pd.DataFrame:
    """Expected value of OPEN opportunities by expected close month under three probability bases."""
    o = opps[opps.outcome == "Open"].copy()
    if o.empty:
        return pd.DataFrame()
    o["close_month"] = o.expected_close_date.where(o.expected_close_date >= as_of, as_of + pd.Timedelta(days=30)) \
        .dt.to_period("M").dt.to_timestamp()
    o["stage_probability"] = o.opportunity_value * o.probability
    o["historical_rate"] = o.opportunity_value * o.stage.map(hist_win_by_stage).fillna(o.probability)
    if model_probs is not None:
        o["model_based"] = o.opportunity_value * o.lead_id.map(model_probs).fillna(o.probability)
    cols = [c for c in ["stage_probability", "historical_rate", "model_based"] if c in o.columns]
    return o.groupby("close_month")[cols].sum()


def historical_win_rate_by_stage(opps: pd.DataFrame) -> pd.Series:
    """P(win | opportunity reached stage s) estimated on decided opportunities."""
    from src.data_generator import STAGES

    d = opps[opps.outcome.isin(["Won", "Lost"])]
    out = {}
    for i, s in enumerate(STAGES[:-1]):
        r = d[d.max_stage_idx >= i]
        out[s] = r.won.mean() if len(r) else np.nan
    return pd.Series(out)
