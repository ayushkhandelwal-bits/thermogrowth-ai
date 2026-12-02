"""Build / rebuild the ThermoGrowth AI database.

Usage:  python -m database.seed_data --seed 42 --volume standard
"""
from __future__ import annotations

import argparse
import json

import pandas as pd

import config
from database import db_manager as db
from src import etl_pipeline
from src import revops
from src.data_generator import GenConfig, generate_all


def build_database(cfg: GenConfig | None = None, export_csv: bool = False) -> dict:
    cfg = cfg or GenConfig(seed=config.DEFAULT_SEED)
    db.init_schema(drop_existing=True)
    public = etl_pipeline.load_public_layer()
    synthetic = generate_all(cfg)
    synthetic["lead_lifecycle"] = revops.derive_lifecycle(synthetic["leads"], synthetic["opportunities"], cfg.seed)
    tables = {**public, **synthetic}
    report = etl_pipeline.validate_before_load(tables)
    db.write_tables(tables, replace=True)
    db.set_meta("generator_config", json.dumps(cfg.to_dict()))
    db.set_meta("seed", str(cfg.seed))
    db.log_activity("regenerate synthetic dataset", json.dumps(cfg.to_dict()))
    seed_revops()
    if export_csv:
        config.SYNTHETIC_DIR.mkdir(parents=True, exist_ok=True)
        for name, df in synthetic.items():
            df.to_csv(config.SYNTHETIC_DIR / f"{name}.csv", index=False)
    return report


def seed_revops() -> None:
    """Seed illustrative RevOps configuration (definitions, SLAs, routing, roadmap, targets) if absent."""
    o = db.read_table("orders")
    q = o.groupby(o.order_date.dt.to_period("Q")).revenue.sum() if len(o) else None
    revops.seed_config(db.get_engine(), q)
    seed_demo_actions()


def seed_demo_actions() -> None:
    """Seed a few clearly labelled example actions so the Act page demonstrates the workflow on a fresh deploy."""
    e = db.get_engine()
    if len(revops.read(e, "actions")):
        return
    from src import analytics as an
    from src import mro_prediction as mp

    m = an.build_model(db.read_all())
    as_of = m["orders"].order_date.max()
    lc = revops.classify(m, revops.mql_criteria(e))
    sla = revops.read(e, "sla_config")
    s, _ = revops.sla_status(m, lc, sla, as_of)
    risk = revops.deal_risk(m, as_of, sla)
    pred = mp.predict(m["lines"], m["products"], as_of)
    snap = revops.snapshot(m, lc, s, risk, pred, {}, float("nan"))
    for i, x in enumerate(revops.structured_insights(m, lc, s, risk, pred, {}, None)[:3]):
        aid = revops.create_action(e, source="Demo example (seeded)", title=x["title"], problem=x["observation"], evidence=x["observation"],
                                   root_cause=x["diagnosis"], intervention=x["decision"], responsible_function=x["function"], owner=x["owner"],
                                   priority="High", deadline=str((pd.Timestamp.today() + pd.Timedelta(days=30 + 15 * i)).date()),
                                   expected_impact=x["outcome"], metric_key=x["metric_key"], baseline_value=snap.get(x["metric_key"]),
                                   customer_facing=x.get("customer_facing", 0))
        if i == 0:
            revops.update_action(e, aid, {"status": "In progress", "progress_pct": 40.0,
                                          "outcome_notes": "Demo example: leakage review scheduled with Marketing & Sales heads"})


def ensure_database() -> None:
    """Create and seed the database on first run (e.g. fresh Streamlit Cloud deploy).
    Also migrates databases created before the RevOps layer existed."""
    db.init_schema(drop_existing=False)
    if not db.is_initialised():
        build_database()
        return
    if db.count_rows("lead_lifecycle") == 0:
        seed = int(db.get_meta("seed", str(config.DEFAULT_SEED)) or config.DEFAULT_SEED)
        lc = revops.derive_lifecycle(db.read_table("leads"), db.read_table("opportunities"), seed)
        db.write_tables({"lead_lifecycle": lc}, replace=False)
    seed_revops()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=config.DEFAULT_SEED)
    ap.add_argument("--volume", choices=["standard", "large", "stress"], default="standard")
    ap.add_argument("--export-csv", action="store_true")
    a = ap.parse_args()
    preset = list(config.VOLUME_PRESETS.values())[["standard", "large", "stress"].index(a.volume)]
    rep = build_database(GenConfig(seed=a.seed, **preset), export_csv=a.export_csv)
    print(rep["referential"].status.value_counts().to_dict(), rep["rules"].status.value_counts().to_dict())
