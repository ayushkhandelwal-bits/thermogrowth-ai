"""Cached data access. Every cache is keyed by the database `data_version`, which is bumped on
every mutation (lead updates, uploads, regeneration) so dependent results refresh automatically."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from database import db_manager as db
from database.seed_data import ensure_database
from src import analytics as an
from src import cross_selling, lead_scoring, mro_prediction, scenario_engine


@st.cache_resource(show_spinner="Preparing database (first run generates the demo dataset)…")
def _bootstrap() -> bool:
    ensure_database()
    return True


def version() -> str:
    _bootstrap()
    return db.get_version()


@st.cache_data(show_spinner="Loading analytical model…", max_entries=3)
def _model(v: str) -> dict:
    return an.build_model(db.read_all())


def model() -> dict:
    return _model(version())


@st.cache_resource(show_spinner="Training lead-scoring models…", max_entries=2)
def _trained(v: str) -> dict:
    tr = lead_scoring.train_and_evaluate(_model(v))
    try:
        from src import revops as _rv

        _rv.audit(db.get_engine(), "Lead scoring", "models trained & validated",
                  f"best={tr['best']}; metrics={tr['meta']['metrics'][:1]}", "predictive")
    except Exception:
        pass
    return tr


def trained() -> dict:
    return _trained(version())


@st.cache_data(show_spinner="Scoring leads…", max_entries=4)
def _scored(v: str, model_name: str | None) -> pd.DataFrame:
    return lead_scoring.score_leads(_trained(v), model_name)


def scored(model_name: str | None = None) -> pd.DataFrame:
    return _scored(version(), model_name)


@st.cache_data(show_spinner=False, max_entries=3)
def _mro(v: str) -> pd.DataFrame:
    m = _model(v)
    return mro_prediction.predict(m["lines"], m["products"], m["orders"].order_date.max())


def mro_pred() -> pd.DataFrame:
    return _mro(version())


@st.cache_data(show_spinner=False, max_entries=3)
def _xsell(v: str) -> pd.DataFrame:
    m = _model(v)
    return cross_selling.recommendations(m["lines"], m["customers"], m["mapping"], m["products"])


def xsell() -> pd.DataFrame:
    return _xsell(version())


@st.cache_data(show_spinner=False, max_entries=3)
def _baseline(v: str) -> dict:
    return scenario_engine.estimate_baseline(_model(v))


def baseline() -> dict:
    return _baseline(version())


def invalidate():
    """Explicit cache clear used after bulk operations (regeneration, uploads)."""
    st.cache_data.clear()
    _trained.clear()


def filters() -> an.Filters:
    f = st.session_state.get("filters")
    if f is None:
        m = model()
        end = m["orders"].order_date.max()
        f = an.Filters(date_from=m["orders"].order_date.min(), date_to=end)
    return f


# ------------------------------------------------------------------ RevOps layer
from src import revops  # noqa: E402


def as_of() -> pd.Timestamp:
    return model()["orders"].order_date.max()


@st.cache_data(show_spinner=False, max_entries=4)
def _config(v: str) -> dict:
    e = db.get_engine()
    return dict(mql=revops.mql_criteria(e), sla=revops.read(e, "sla_config"), rules=revops.read(e, "handoff_rules"),
                definitions=revops.read(e, "funnel_definitions"))


def revops_config() -> dict:
    return _config(version())


@st.cache_data(show_spinner=False, max_entries=4)
def _lifecycle(v: str) -> pd.DataFrame:
    return revops.classify(_model(v), _config(v)["mql"])


def lifecycle() -> pd.DataFrame:
    return _lifecycle(version())


@st.cache_data(show_spinner="Checking SLAs…", max_entries=4)
def _sla(v: str):
    m = _model(v)
    return revops.sla_status(m, _lifecycle(v), _config(v)["sla"], m["orders"].order_date.max())


def sla():
    return _sla(version())


@st.cache_data(show_spinner=False, max_entries=4)
def _risk(v: str) -> pd.DataFrame:
    m = _model(v)
    return revops.deal_risk(m, m["orders"].order_date.max(), _config(v)["sla"])


def risk() -> pd.DataFrame:
    return _risk(version())


@st.cache_data(show_spinner=False, max_entries=4)
def _fa(v: str) -> dict:
    m = _model(v)
    return revops.forecast_accuracy(m["orders"], m["orders"].order_date.max())


def forecast_accuracy() -> dict:
    return _fa(version())


def snapshot() -> dict:
    m = model()
    f_all = an.Filters(date_from=m["orders"].order_date.min(), date_to=m["orders"].order_date.max())
    k = an.kpis(an.filtered(m, f_all), m, f_all)
    return revops.snapshot(m, lifecycle(), sla()[0], risk(), mro_pred(), forecast_accuracy(), k["CAC"])


def engine():
    return db.get_engine()
