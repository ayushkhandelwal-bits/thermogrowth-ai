"""Database access layer (SQLAlchemy). SQLite by default, PostgreSQL-ready.

Business records always live in the database, never only in session state.
A `data_version` stamp in `app_meta` is bumped on every mutation so cached
analytics can be invalidated reliably.
"""
from __future__ import annotations

import json
import re
from datetime import datetime

import pandas as pd
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine

import config

# Load order respects foreign keys
TABLE_ORDER = [
    "source_register", "products", "industries", "product_industry_mapping", "company_context",
    "sales_team", "distributors", "customers", "campaigns", "leads", "marketing_touchpoints",
    "website_sessions", "opportunities", "opportunity_stage_history", "quotations", "orders",
    "purchase_history", "customer_interactions", "product_costs", "lead_lifecycle",
]
CONFIG_TABLES = ["funnel_definitions", "handoff_rules", "sla_config", "actions", "action_updates", "revenue_targets",
                 "roadmap_items", "ai_audit_log"]
PUBLIC_TABLES = ["source_register", "products", "industries", "product_industry_mapping", "company_context"]
SYNTHETIC_TABLES = [t for t in TABLE_ORDER if t not in PUBLIC_TABLES]

DATE_COLUMNS = {
    "customers": ["acquisition_date", "first_order_date"],
    "campaigns": ["campaign_start_date", "campaign_end_date"],
    "leads": ["enquiry_date"],
    "marketing_touchpoints": ["interaction_date"],
    "website_sessions": ["session_date"],
    "opportunities": ["creation_date", "expected_close_date", "actual_close_date", "last_activity_date"],
    "opportunity_stage_history": ["entered_date", "exited_date"],
    "quotations": ["quotation_date"],
    "orders": ["order_date"],
    "purchase_history": ["purchase_date"],
    "customer_interactions": ["interaction_date", "followup_date"],
}

_ENGINE: Engine | None = None


def get_engine() -> Engine:
    global _ENGINE
    if _ENGINE is None:
        url = config.database_url()
        if url.startswith("sqlite"):
            config.DATA_DIR.mkdir(parents=True, exist_ok=True)
            eng = create_engine(url, future=True, connect_args={"check_same_thread": False})

            @event.listens_for(eng, "connect")
            def _fk_on(dbapi_conn, _):  # enforce referential integrity in SQLite
                cur = dbapi_conn.cursor()
                cur.execute("PRAGMA foreign_keys=ON")
                cur.close()
        else:
            eng = create_engine(url, future=True, pool_pre_ping=True)
        _ENGINE = eng
    return _ENGINE


def reset_engine():
    global _ENGINE
    if _ENGINE is not None:
        _ENGINE.dispose()
    _ENGINE = None


def _schema_statements() -> list[str]:
    sql = config.SCHEMA_PATH.read_text(encoding="utf-8")
    sql = re.sub(r"--[^\n]*", "", sql)
    stmts = [s.strip() for s in sql.split(";") if s.strip()]
    if not config.database_url().startswith("sqlite"):
        stmts = [s.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY") for s in stmts]
    return stmts


def init_schema(drop_existing: bool = False) -> None:
    eng = get_engine()
    with eng.begin() as conn:
        if drop_existing:
            for t in reversed(TABLE_ORDER):
                conn.execute(text(f"DROP TABLE IF EXISTS {t}"))
        for stmt in _schema_statements():
            conn.execute(text(stmt))


def table_exists(name: str) -> bool:
    from sqlalchemy import inspect

    return inspect(get_engine()).has_table(name)


def is_initialised() -> bool:
    try:
        return table_exists("orders") and count_rows("orders") > 0
    except Exception:
        return False


def count_rows(table: str) -> int:
    with get_engine().connect() as conn:
        return int(conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() or 0)


def _to_sql_ready(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[c]):
            out[c] = out[c].dt.strftime("%Y-%m-%d").where(out[c].notna(), None)
    return out.astype(object).where(pd.notna(out), None)


def write_tables(tables: dict[str, pd.DataFrame], replace: bool = True) -> None:
    """Write tables in FK-safe order. With replace=True existing rows are deleted first."""
    eng = get_engine()
    with eng.begin() as conn:
        if replace:
            for t in reversed(TABLE_ORDER):
                if t in tables:
                    conn.execute(text(f"DELETE FROM {t}"))
        for t in TABLE_ORDER:
            if t in tables:
                df = _to_sql_ready(tables[t])
                cols = _table_columns(conn, t)
                df = df[[c for c in df.columns if c in cols]]
                if len(df):
                    df.to_sql(t, conn, if_exists="append", index=False, chunksize=5000)
    bump_version()


def _table_columns(conn, table: str) -> list[str]:
    from sqlalchemy import inspect

    return [c["name"] for c in inspect(conn).get_columns(table)]


def read_table(table: str) -> pd.DataFrame:
    with get_engine().connect() as conn:
        df = pd.read_sql(text(f"SELECT * FROM {table}"), conn)
    for c in DATE_COLUMNS.get(table, []):
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


def read_all() -> dict[str, pd.DataFrame]:
    return {t: read_table(t) for t in TABLE_ORDER}


# ------------------------------- metadata / versioning -------------------------------
def set_meta(key: str, value: str) -> None:
    with get_engine().begin() as conn:
        conn.execute(text("DELETE FROM app_meta WHERE key=:k"), {"k": key})
        conn.execute(text("INSERT INTO app_meta(key, value) VALUES (:k, :v)"), {"k": key, "v": value})


def get_meta(key: str, default: str | None = None) -> str | None:
    try:
        with get_engine().connect() as conn:
            r = conn.execute(text("SELECT value FROM app_meta WHERE key=:k"), {"k": key}).fetchone()
        return r[0] if r else default
    except Exception:
        return default


def get_version() -> str:
    return get_meta("data_version", "0") or "0"


def bump_version() -> str:
    v = datetime.now().strftime("%Y%m%d%H%M%S%f")
    set_meta("data_version", v)
    set_meta("last_refresh", datetime.now().isoformat(timespec="seconds"))
    return v


def log_activity(action: str, detail: str = "") -> None:
    with get_engine().begin() as conn:
        conn.execute(text("INSERT INTO activity_log(ts, action, detail) VALUES (:t, :a, :d)"),
                     {"t": datetime.now().isoformat(timespec="seconds"), "a": action, "d": detail[:1000]})


# ------------------------------- controlled mutations -------------------------------
_UPDATABLE = {
    "leads": {"qualification_status", "assigned_salesperson_id", "conversion_status", "lead_score"},
    "lead_lifecycle": {"sales_decision", "rejection_reason", "decision_hours", "decided_by", "decision_source"},
}


def update_record(table: str, key_col: str, key: str, values: dict) -> None:
    """Whitelisted, parameterised update used by the Lead Management UI."""
    allowed = _UPDATABLE.get(table, set())
    bad = set(values) - allowed
    if bad:
        raise ValueError(f"Columns not updatable: {bad}")
    sets = ", ".join(f"{c}=:{c}" for c in values)
    with get_engine().begin() as conn:
        conn.execute(text(f"UPDATE {table} SET {sets} WHERE {key_col}=:_key"), {**values, "_key": key})
    log_activity(f"update {table}", f"{key}: {values}")
    bump_version()


def insert_interaction(row: dict) -> str:
    with get_engine().begin() as conn:
        n = conn.execute(text("SELECT COUNT(*) FROM customer_interactions")).scalar() or 0
        iid = f"I{int(n) + 1:06d}"
        while conn.execute(text("SELECT 1 FROM customer_interactions WHERE interaction_id=:i"), {"i": iid}).fetchone():
            n += 1
            iid = f"I{int(n) + 1:06d}"
        row = {**row, "interaction_id": iid}
        cols = ", ".join(row)
        vals = ", ".join(f":{c}" for c in row)
        conn.execute(text(f"INSERT INTO customer_interactions ({cols}) VALUES ({vals})"), row)
    log_activity("insert interaction", iid)
    bump_version()
    return iid


# ------------------------------- scenarios -------------------------------
def list_scenarios() -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text("SELECT * FROM scenarios ORDER BY scenario_id"), conn)


def save_scenario(name: str, assumptions: dict) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    payload = json.dumps(assumptions)
    with get_engine().begin() as conn:
        exists = conn.execute(text("SELECT 1 FROM scenarios WHERE scenario_name=:n"), {"n": name}).fetchone()
        if exists:
            conn.execute(text("UPDATE scenarios SET assumptions_json=:j, updated_at=:t WHERE scenario_name=:n"),
                         {"j": payload, "t": now, "n": name})
        else:
            conn.execute(text("INSERT INTO scenarios(scenario_name, assumptions_json, created_at, updated_at) "
                              "VALUES (:n, :j, :t, :t)"), {"n": name, "j": payload, "t": now})


def rename_scenario(old: str, new: str) -> None:
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE scenarios SET scenario_name=:new WHERE scenario_name=:old"), {"new": new, "old": old})


def delete_scenario(name: str) -> None:
    with get_engine().begin() as conn:
        conn.execute(text("DELETE FROM scenarios WHERE scenario_name=:n"), {"n": name})


def load_scenario(name: str) -> dict | None:
    with get_engine().connect() as conn:
        r = conn.execute(text("SELECT assumptions_json FROM scenarios WHERE scenario_name=:n"), {"n": name}).fetchone()
    return json.loads(r[0]) if r else None


# ------------------------------- read-only SQL -------------------------------
_FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|grant|truncate)\b", re.I)


def readonly_query(sql: str, limit: int = 1000) -> pd.DataFrame:
    """Execute a single SELECT statement. Mutating keywords and multiple statements are rejected."""
    s = sql.strip().rstrip(";")
    if ";" in s:
        raise ValueError("Only a single statement is allowed.")
    if not re.match(r"^\s*(select|with)\b", s, re.I):
        raise ValueError("Only SELECT / WITH queries are allowed.")
    if _FORBIDDEN.search(s):
        raise ValueError("Query contains a forbidden keyword.")
    with get_engine().connect() as conn:
        return pd.read_sql(text(f"SELECT * FROM ({s}) AS q LIMIT {int(limit)}"), conn)
