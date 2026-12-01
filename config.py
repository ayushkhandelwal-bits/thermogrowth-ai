"""Central configuration for ThermoGrowth AI.

All paths are relative to the project root so the app runs from a clean clone
and on Streamlit Community Cloud. Secrets come from environment variables
(or Streamlit secrets) – never from source code.
"""
from __future__ import annotations

import os
from pathlib import Path

try:  # optional .env support for local development
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
PUBLIC_DIR = DATA_DIR / "public"
SYNTHETIC_DIR = DATA_DIR / "synthetic"
MODELS_DIR = ROOT_DIR / "models"
ASSETS_DIR = ROOT_DIR / "assets"
SCHEMA_PATH = ROOT_DIR / "database" / "schema.sql"

APP_NAME = "ThermoGrowth AI"
APP_TAGLINE = "Intelligent Revenue Operations & Growth Strategy Platform"

DEMO_LABEL = "DEMO ENVIRONMENT – SIMULATED BUSINESS DATA – NOT ACTUAL TEMPSENS PERFORMANCE."
DISCLAIMER = (
    "This is an independently developed prototype using publicly available company and product "
    "information alongside simulated commercial data. It is not an official Tempsens application "
    "and does not represent actual internal company performance."
)


def _secret(name: str, default: str | None = None) -> str | None:
    """Read a setting from env vars first, then Streamlit secrets (if present)."""
    val = os.getenv(name)
    if val:
        return val
    try:
        import streamlit as st

        return st.secrets.get(name, default)  # type: ignore[attr-defined]
    except Exception:
        return default


def database_url() -> str:
    url = _secret("DATABASE_URL")
    if url:
        return url
    return f"sqlite:///{(DATA_DIR / 'thermogrowth.db').as_posix()}"


def openai_api_key() -> str | None:
    return _secret("OPENAI_API_KEY")


def openai_model() -> str:
    return _secret("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini"


DEFAULT_SEED = int(os.getenv("TG_SEED", "42"))

# Data-volume presets used by the generator / Data Management page
VOLUME_PRESETS = {
    "Standard (≈1,000 leads)": dict(n_customers=500, n_leads=1000, n_campaigns=40, n_sessions=500, n_interactions=1500),
    "Large (≈5,000 leads)": dict(n_customers=1500, n_leads=5000, n_campaigns=80, n_sessions=2500, n_interactions=6000),
    "Stress test (≈10,000 leads)": dict(n_customers=2500, n_leads=10000, n_campaigns=120, n_sessions=5000, n_interactions=12000),
}

# Brand palette (restrained navy + teal)
COLORS = {
    "navy": "#0B1F33",
    "teal": "#0F766E",
    "teal_light": "#5EADA5",
    "slate": "#64748B",
    "amber": "#B7791F",
    "red": "#B42318",
    "grid": "#E5E9F0",
    "bg": "#F6F8FA",
}
SERIES = ["#0F766E", "#1E3A5F", "#5EADA5", "#B7791F", "#64748B", "#8FB8DE", "#9A3412", "#334155"]
VERTICAL_COLORS = {
    "Temperature Sensing Solutions": "#0F766E",
    "Electrical Heating Solutions": "#B7791F",
    "Specialised Cable Solutions": "#1E3A5F",
}
