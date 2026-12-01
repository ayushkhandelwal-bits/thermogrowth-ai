"""ETL: public reference layer ingestion, upload handling and pre-load validation."""
from __future__ import annotations

import pandas as pd

import config
from src import data_validation as dv
from src import reference_data as ref

PUBLIC_FILES = {
    "products": "public_product_master.csv",
    "industries": "public_industry_master.csv",
    "product_industry_mapping": "product_industry_mapping.csv",
    "company_context": "public_company_context.csv",
    "source_register": "source_register.csv",
}


def load_public_layer() -> dict[str, pd.DataFrame]:
    """Load the public layer from data/public CSVs (the import mechanism), falling back to
    the verified records embedded in src/reference_data.py. CSVs are (re)exported if absent."""
    out = {}
    if not all((config.PUBLIC_DIR / f).exists() for f in PUBLIC_FILES.values()):
        ref.export_public_csvs(config.PUBLIC_DIR)
    for table, fname in PUBLIC_FILES.items():
        out[table] = pd.read_csv(config.PUBLIC_DIR / fname, keep_default_na=True)
    # the synthetic generator relies on product ids/categories from the embedded master
    known = set(ref.products_df().product_id)
    if not set(out["products"].product_id) >= known:
        # an imported master must keep the reference ids the simulator uses; append missing ones
        base = ref.products_df()
        out["products"] = pd.concat([out["products"], base[~base.product_id.isin(out["products"].product_id)]], ignore_index=True)
    return out


def validate_before_load(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    rep = dv.validate_all(tables)
    fails = rep["referential"].query("status == 'Fail'")
    if len(fails):
        raise ValueError(f"Referential integrity failures: {fails.check.tolist()}")
    return rep


def import_public_product_master(df: pd.DataFrame) -> list[str]:
    """Validate a user-supplied product master (CSV/JSON import). Returns errors."""
    need = ["product_id", "product_name", "vertical", "category", "verification_status", "source_document"]
    errs = [f"Missing column {c}" for c in need if c not in df.columns]
    if not errs:
        if df.product_id.duplicated().any():
            errs.append("Duplicate product_id values")
        bad_v = set(df.vertical) - set(ref.VERTICALS)
        if bad_v:
            errs.append(f"Unknown verticals: {bad_v}")
        bad_c = set(df.category) - set(ref.category_relevance())
        if bad_c:
            errs.append(f"Unknown categories (no simulation parameters): {bad_c}")
        if "technical_specifications" in df.columns:
            pass
        else:
            errs.append("technical_specifications column required (use 'Unavailable – not verified' when unknown)")
    return errs
