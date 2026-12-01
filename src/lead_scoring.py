"""AI lead scoring.

Target: lead converts into a WON opportunity within HORIZON_DAYS of enquiry.
Features use only information available at enquiry time (no quotation / order leakage):
industry, product vertical/category, customer type, region, source channel, enquiry type,
log estimated value, urgency, purchase timeline, prior purchases before the enquiry date,
marketing touches before the enquiry and existing-customer flag.

Split: temporal – leads are ordered by enquiry date; the most recent 30% of matured leads
form the test set. Leads whose horizon has not elapsed are excluded from training/evaluation
(right-censoring) but are still scored.
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score, precision_score, recall_score,
                             roc_auc_score, brier_score_loss)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

import config

warnings.filterwarnings("ignore")

try:
    from xgboost import XGBClassifier

    HAS_XGB = True
except Exception:  # pragma: no cover
    HAS_XGB = False

try:
    import shap  # noqa: F401

    HAS_SHAP = True
except Exception:  # pragma: no cover
    HAS_SHAP = False

HORIZON_DAYS = 180
CAT_FEATURES = ["industry_name", "vertical", "category", "customer_type", "region", "source_channel", "enquiry_type",
                "urgency", "purchase_timeline", "company_size_band"]
NUM_FEATURES = ["log_value", "prior_orders", "prior_touches", "is_existing_customer"]


def build_features(model: dict) -> pd.DataFrame:
    l = model["leads"].copy()
    end = model["orders"].order_date.max()
    opps = model["opportunities"][["lead_id", "outcome", "actual_close_date"]]
    l = l.merge(opps, on="lead_id", how="left")
    l["target"] = ((l.outcome == "Won") & ((l.actual_close_date - l.enquiry_date).dt.days <= HORIZON_DAYS)).astype(int)
    l["matured"] = (l.enquiry_date + pd.Timedelta(days=HORIZON_DAYS) <= end) | (l.outcome.isin(["Won", "Lost"])) | \
                   (l.qualification_status == "Disqualified")
    l["log_value"] = np.log10(l.estimated_value.clip(lower=1e4))
    # prior purchases strictly before enquiry
    o = model["orders"][model["orders"].booked == 1][["customer_id", "order_date"]]
    m = l[["lead_id", "customer_id", "enquiry_date"]].merge(o, on="customer_id", how="left")
    m = m[m.order_date < m.enquiry_date]
    l["prior_orders"] = l.lead_id.map(m.groupby("lead_id").size()).fillna(0)
    tp = model["touchpoints"]
    l["prior_touches"] = l.lead_id.map(tp.groupby("lead_id").size() - 1).fillna(0)
    return l


def _models():
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=5), CAT_FEATURES),
                             ("num", StandardScaler(), NUM_FEATURES)])
    ms = {
        "Logistic Regression": Pipeline([("pre", pre), ("clf", LogisticRegression(max_iter=2000, C=0.5, class_weight="balanced"))]),
        "Random Forest": Pipeline([("pre", pre), ("clf", RandomForestClassifier(n_estimators=300, max_depth=7, min_samples_leaf=5,
                                                                              class_weight="balanced_subsample", random_state=7, n_jobs=-1))]),
    }
    if HAS_XGB:
        ms["XGBoost"] = Pipeline([("pre", pre), ("clf", XGBClassifier(n_estimators=250, max_depth=3, learning_rate=0.05,
                                                                       subsample=0.9, colsample_bytree=0.8, eval_metric="logloss",
                                                                       random_state=7, n_jobs=2))])
    return ms


def train_and_evaluate(model: dict) -> dict:
    df = build_features(model)
    mat = df[df.matured].sort_values("enquiry_date")
    cut = int(len(mat) * 0.7)
    train, test = mat.iloc[:cut], mat.iloc[cut:]
    X_cols = CAT_FEATURES + NUM_FEATURES
    results, fitted = [], {}
    curves = {}
    for name, pipe in _models().items():
        if train.target.nunique() < 2:
            continue
        if name == "XGBoost":
            pos = max(train.target.sum(), 1)
            pipe.set_params(clf__scale_pos_weight=(len(train) - pos) / pos)
        pipe.fit(train[X_cols], train.target)
        p = pipe.predict_proba(test[X_cols])[:, 1]
        thr = 0.5
        yhat = (p >= thr).astype(int)
        ok = test.target.nunique() > 1
        results.append(dict(model=name,
                            roc_auc=roc_auc_score(test.target, p) if ok else np.nan,
                            pr_auc=average_precision_score(test.target, p) if ok else np.nan,
                            precision=precision_score(test.target, yhat, zero_division=0),
                            recall=recall_score(test.target, yhat, zero_division=0),
                            f1=f1_score(test.target, yhat, zero_division=0),
                            brier=brier_score_loss(test.target, p)))
        frac_pos, mean_pred = calibration_curve(test.target, p, n_bins=8, strategy="quantile") if ok else ([], [])
        curves[name] = dict(cm=confusion_matrix(test.target, yhat, labels=[0, 1]).tolist(),
                            calib=(list(map(float, mean_pred)), list(map(float, frac_pos))))
        fitted[name] = pipe
    res = pd.DataFrame(results).sort_values("roc_auc", ascending=False)
    best = res.iloc[0].model if len(res) else None
    meta = dict(target=f"Won opportunity within {HORIZON_DAYS} days of enquiry", train_rows=len(train), test_rows=len(test),
                train_period=[str(train.enquiry_date.min().date()), str(train.enquiry_date.max().date())],
                test_period=[str(test.enquiry_date.min().date()), str(test.enquiry_date.max().date())],
                positive_rate_train=float(train.target.mean()), positive_rate_test=float(test.target.mean()),
                excluded_unmatured=int((~df.matured).sum()), best_model=best,
                metrics=res.round(4).to_dict(orient="records"), features=X_cols)
    try:
        (config.MODELS_DIR / "model_metadata.json").write_text(json.dumps(meta, indent=2, default=str))
    except Exception:
        pass
    return dict(results=res, fitted=fitted, curves=curves, best=best, features=df, meta=meta, test=test, train=train)


def score_leads(trained: dict, model_name: str | None = None) -> pd.DataFrame:
    name = model_name or trained["best"]
    pipe = trained["fitted"][name]
    df = trained["features"].copy()
    X = df[CAT_FEATURES + NUM_FEATURES]
    df["conversion_probability"] = pipe.predict_proba(X)[:, 1]
    q = df.conversion_probability.quantile([0.5, 0.8]).values
    df["ml_priority"] = np.select([df.conversion_probability >= q[1], df.conversion_probability >= q[0]],
                                  ["A – Act now", "B – Nurture actively"], default="C – Low touch")
    contrib = explain(trained, df, name)
    df = df.join(contrib)
    df["recommended_action"] = df.apply(_next_action, axis=1)
    return df


def _readable(feat: str) -> str:
    f = feat.replace("cat__", "").replace("num__", "")
    for c in CAT_FEATURES:
        if f.startswith(c + "_"):
            return f"{c.replace('_', ' ')} = {f[len(c) + 1:]}"
    return {"log_value": "enquiry value", "prior_orders": "prior purchases", "prior_touches": "prior marketing touches",
            "is_existing_customer": "existing customer"}.get(f, f)


def explain(trained: dict, df: pd.DataFrame, name: str, top: int = 3) -> pd.DataFrame:
    """Per-lead top positive / negative drivers. Uses SHAP for tree models when available,
    otherwise linear contributions (coef × standardised value) from logistic regression."""
    pipe = trained["fitted"][name]
    pre = pipe.named_steps["pre"]
    X = pre.transform(df[CAT_FEATURES + NUM_FEATURES])
    X = X.toarray() if hasattr(X, "toarray") else np.asarray(X)
    names = pre.get_feature_names_out()
    vals = None
    method = "linear contribution"
    if name in ("XGBoost", "Random Forest") and HAS_SHAP:
        try:
            import shap

            expl = shap.TreeExplainer(pipe.named_steps["clf"])
            # Random-forest exact SHAP is slow on large lead volumes -> use the fast Saabas approximation
            sv = expl.shap_values(X, approximate=(name == "Random Forest"), check_additivity=False)
            if isinstance(sv, list):
                sv = sv[1]
            sv = np.asarray(sv)
            if sv.ndim == 3:
                sv = sv[:, :, 1]
            vals = sv
            method = "SHAP (TreeExplainer" + (", approximate)" if name == "Random Forest" else ")")
        except Exception:
            vals = None
    if vals is None:
        lr = trained["fitted"].get("Logistic Regression")
        if lr is None:
            return pd.DataFrame(index=df.index)
        pre2 = lr.named_steps["pre"]
        X2 = pre2.transform(df[CAT_FEATURES + NUM_FEATURES])
        X2 = X2.toarray() if hasattr(X2, "toarray") else np.asarray(X2)
        names = pre2.get_feature_names_out()
        vals = X2 * lr.named_steps["clf"].coef_[0]
    trained.setdefault("explain_method", {})[name] = method
    trained.setdefault("global_importance", {})[name] = pd.Series(np.abs(vals).mean(0), index=[_readable(n) for n in names]) \
        .groupby(level=0).sum().sort_values(ascending=False)
    pos, neg = [], []
    for row in vals:
        idx = np.argsort(row)
        pos.append("; ".join(_readable(names[i]) for i in idx[::-1][:top] if row[i] > 0) or "—")
        neg.append("; ".join(_readable(names[i]) for i in idx[:top] if row[i] < 0) or "—")
    return pd.DataFrame({"positive_factors": pos, "negative_factors": neg}, index=df.index)


def _next_action(r) -> str:
    if r.get("qualification_status") == "Disqualified":
        return "Archive; add to nurture list"
    if r.get("opportunity_outcome") in ("Won", "Lost"):
        return "Closed – review outcome"
    p = r.conversion_probability
    if p >= 0.5 and r.urgency == "High":
        return "Call within 4 hours; book technical discussion"
    if p >= 0.4:
        return "Assign specialist; send application datasheet within 24h"
    if r.business_type == "MRO" and r.prior_orders > 0:
        return "Confirm replacement spec & quote from last order"
    if p >= 0.2:
        return "Qualify budget & timeline in next call"
    return "Low-touch nurture (email / webinar invite)"


def assignment_suggestions(leads: pd.DataFrame, reps: pd.DataFrame, weights: dict) -> pd.DataFrame:
    """Score each active rep for each lead on region, specialisation and workload. Suggestions only –
    nothing is reassigned without an explicit user action."""
    reps = reps[reps.active_status == "Active"].copy()
    load = leads.groupby("assigned_salesperson_id").size()
    reps["open_load"] = reps.salesperson_id.map(load).fillna(0)
    reps["load_ratio"] = reps.open_load / reps.capacity_leads_per_month.clip(lower=1)
    out = []
    for _, l in leads.iterrows():
        s = (weights["region"] * (reps.region == l.region).astype(float)
             + weights["specialisation"] * reps.product_specialisation.isin([l.vertical, "All verticals"]).astype(float)
             - weights["workload"] * (reps.load_ratio / max(reps.load_ratio.max(), 1e-9))
             + weights["priority"] * (reps.product_specialisation == l.vertical).astype(float) * float(l.get("conversion_probability", 0.3)))
        best = reps.loc[s.idxmax()]
        out.append(dict(lead_id=l.lead_id, current_rep=l.assigned_salesperson_id, suggested_rep=best.salesperson_id,
                        suggested_rep_name=best.salesperson_name, match_score=round(float(s.max()), 2),
                        change=best.salesperson_id != l.assigned_salesperson_id))
    return pd.DataFrame(out)
