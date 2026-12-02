"""View: data management (sections: Inventory & quality, Controls, Simulation assumptions, Schema & SQL, Architecture, Activity log).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import io
import json
import zipfile
import pandas as pd
import streamlit as st
from sqlalchemy import inspect
import config
from components import state, ui
from database import db_manager as db
from database.seed_data import build_database
from src import data_validation as dv
from src import etl_pipeline
from src.data_generator import ASSUMPTIONS, GenConfig

SECTIONS = ['Inventory & quality', 'Controls', 'Simulation assumptions', 'Schema & SQL', 'Architecture', 'Activity log']


def render(slots: dict | None = None):
    slots = slots or {}
    tables = {t: db.read_table(t) for t in db.TABLE_ORDER}
    if 'Inventory & quality' in slots:
        with slots['Inventory & quality']:
            inv = dv.data_quality(tables)
            inv["classification"] = inv.table.map(lambda t: "Public (sourced)" if t in db.PUBLIC_TABLES else "Synthetic (simulated)")
            cov = dv.date_coverage(tables).set_index("table")
            inv["date_from"] = inv.table.map(cov.min_date)
            inv["date_to"] = inv.table.map(cov.max_date)
            ui.kpi_row([("Tables", str(len(inv))), ("Records", f"{inv.records.sum():,}"), ("Data version", db.get_version()[:14]),
                        ("Last refresh", db.get_meta("last_refresh", "—")), ("Seed", db.get_meta("seed", "—"))])
            st.dataframe(inv[["table", "classification", "records", "columns", "missing_cells", "pct_missing", "duplicate_keys", "date_from", "date_to"]],
                         hide_index=True, width="stretch")
            st.caption("Missing cells are expected for optional fields (e.g. lost_reason on won deals, opportunity_id on direct repeat orders, actual_close_date on open opportunities).")
            st.markdown("##### Referential integrity")
            ri = dv.referential_integrity(tables)
            st.dataframe(ri, hide_index=True, width="stretch")
            st.markdown("##### Business-rule & reconciliation checks")
            st.dataframe(dv.business_rule_checks(tables), hide_index=True, width="stretch")
            st.markdown("##### Data source register")
            st.dataframe(tables["source_register"], hide_index=True, width="stretch", column_config={"url": st.column_config.LinkColumn()})
    if 'Controls' in slots:
        with slots['Controls']:
            c1, c2 = st.columns(2)
            with c1:
                with st.container(border=True):
                    st.markdown("**Regenerate synthetic dataset**")
                    seed = st.number_input("Random seed", 0, 10_000_000, int(db.get_meta("seed", str(config.DEFAULT_SEED)) or 42), key="dm_seed")
                    vol = st.selectbox("Data volume", list(config.VOLUME_PRESETS), key="dm_vol")
                    months = st.slider("Months of history", 12, 24, 18, key="dm_months")
                    st.caption("Same seed + settings reproduce the same dataset. Larger volumes take longer (stress test ≈1–2 min).")
                    confirm = st.checkbox("I understand this replaces all synthetic business data (public reference data and saved scenarios are kept).", key="dm_conf")
                    if st.button("Regenerate", type="primary", disabled=not confirm, key="dm_regen"):
                        with st.spinner("Generating, validating and loading…"):
                            keep = db.list_scenarios()
                            rep = build_database(GenConfig(seed=int(seed), months=months, **config.VOLUME_PRESETS[vol]))
                            for _, r in keep.iterrows():
                                db.save_scenario(r.scenario_name, json.loads(r.assumptions_json))
                        state.invalidate()
                        st.success(f"Regenerated. Integrity checks: {rep['referential'].status.value_counts().to_dict()}; rules: {rep['rules'].status.value_counts().to_dict()}")
                        st.rerun()
                with st.container(border=True):
                    st.markdown("**Reset demo data**")
                    st.caption("Restores the default dataset (seed 42, standard volume, 18 months).")
                    c_ok = st.text_input("Type RESET to confirm", key="dm_reset_txt")
                    if st.button("Reset demo data", disabled=c_ok != "RESET", key="dm_reset"):
                        with st.spinner("Resetting…"):
                            build_database(GenConfig(seed=42))
                        state.invalidate()
                        st.success("Demo data reset.")
                        st.rerun()
                with st.container(border=True):
                    st.markdown("**Validate relationships now**")
                    if st.button("Run validation", key="dm_val"):
                        r = dv.validate_all(tables)
                        fails = (r["referential"].status == "Fail").sum() + (r["rules"].status == "Fail").sum()
                        (st.success if fails == 0 else st.error)(f"{fails} failing checks")
                        st.dataframe(pd.concat([r["referential"][["check", "status"]], r["rules"][["check", "status"]]]), hide_index=True, width="stretch")
            with c2:
                with st.container(border=True):
                    st.markdown("**Upload CSV**")
                    tbl = st.selectbox("Target table", db.TABLE_ORDER, key="dm_up_tbl")
                    mode = st.radio("Mode", ["append", "replace"], horizontal=True, key="dm_up_mode",
                                    help="Replace deletes existing rows of that table (blocked if dependent tables reference them)")
                    up = st.file_uploader("CSV file", type=["csv"], key="dm_up_file")
                    if up is not None:
                        df = pd.read_csv(up)
                        cols = [c["name"] for c in inspect(db.get_engine()).get_columns(tbl)]
                        errs = dv.validate_upload(tbl, df, tables, cols, mode)
                        if tbl == "products" and not errs:
                            errs += etl_pipeline.import_public_product_master(df)
                        st.dataframe(df.head(20), hide_index=True, width="stretch")
                        if errs:
                            st.error("Validation failed – nothing was written:\n\n- " + "\n- ".join(errs))
                        else:
                            st.success(f"Validation passed: {len(df)} rows.")
                            if st.button("Write to database", type="primary", key="dm_up_write"):
                                try:
                                    if mode == "replace":
                                        db.write_tables({tbl: df}, replace=True)
                                    else:
                                        db.write_tables({tbl: df}, replace=False)
                                    db.log_activity("csv upload", f"{tbl} {mode} {len(df)} rows")
                                    state.invalidate()
                                    st.success("Written. Dashboards now reflect the new records.")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Database rejected the write (constraint violation?): {e}")
                with st.container(border=True):
                    st.markdown("**Download / export**")
                    dtbl = st.selectbox("Table", db.TABLE_ORDER, key="dm_dl_tbl")
                    st.download_button(f"Download {dtbl}.csv", tables[dtbl].to_csv(index=False).encode(), f"{dtbl}.csv", "text/csv", key="dm_dl")
                    buf = io.BytesIO()
                    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                        for n, d in tables.items():
                            z.writestr(f"{n}.csv", d.to_csv(index=False))
                    st.download_button("Export all tables (ZIP)", buf.getvalue(), "thermogrowth_tables.zip", "application/zip", key="dm_zip")
                    st.caption("Public product-master template: export `products`, edit verified fields, re-upload in replace mode. "
                               "Keep `technical_specifications` as 'Unavailable – not verified…' unless sourced from an official datasheet.")
    if 'Simulation assumptions' in slots:
        with slots['Simulation assumptions']:
            ui.tags("Simulated")
            st.markdown("All internal commercial data is generated by `src/data_generator.py` using the rules below. "
                        "Category prices, margins and reorder intervals are **simulated assumptions**, not Tempsens pricing.")
            st.dataframe(pd.DataFrame(ASSUMPTIONS, columns=["rule", "simulation logic"]), hide_index=True, width="stretch")
            from src.data_generator import CATEGORY_PARAMS, CHANNELS

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("Category simulation parameters")
                st.dataframe(pd.DataFrame(CATEGORY_PARAMS).T.rename(columns={"asp": "median MRO line value ₹", "margin": "gross margin", "reorder": "reorder days",
                                                                             "mro": "MRO propensity"}), width="stretch")
            with c2:
                st.markdown("Channel simulation parameters")
                st.dataframe(pd.DataFrame(CHANNELS).T.drop(columns=["touch"]), width="stretch")
            st.markdown("Generator configuration of the current dataset")
            st.json(json.loads(db.get_meta("generator_config", "{}") or "{}"))
    if 'Schema & SQL' in slots:
        with slots['Schema & SQL']:
            st.markdown("Relational schema (`database/schema.sql`) – SQLite by default, PostgreSQL-ready via `DATABASE_URL`.")
            insp = inspect(db.get_engine())
            tsel = st.selectbox("Table", db.TABLE_ORDER + ["scenarios", "app_meta", "activity_log"], key="dm_schema_t")
            cols = pd.DataFrame(insp.get_columns(tsel))[["name", "type", "nullable", "primary_key"]].astype(str)
            fks = pd.DataFrame(insp.get_foreign_keys(tsel))
            c1, c2 = st.columns(2)
            c1.dataframe(cols, hide_index=True, width="stretch")
            if len(fks):
                c2.dataframe(fks[["constrained_columns", "referred_table", "referred_columns"]].astype(str), hide_index=True, width="stretch")
            with st.expander("Full schema.sql"):
                st.code(config.SCHEMA_PATH.read_text(), language="sql")
            st.markdown("##### Read-only SQL explorer")
            sql = st.text_area("SELECT query", "SELECT industry_id, COUNT(*) AS customers FROM customers GROUP BY industry_id ORDER BY customers DESC", key="dm_sql")
            if st.button("Run query", key="dm_sql_run"):
                try:
                    st.dataframe(db.readonly_query(sql), hide_index=True, width="stretch")
                except Exception as e:
                    st.error(str(e))
            st.caption("Only single SELECT/WITH statements are executed; mutating keywords are rejected; results are capped at 1,000 rows.")
    if 'Architecture' in slots:
        with slots['Architecture']:
            st.graphviz_chart("""
        digraph G { rankdir=TB; node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#CBD5E1"];
          pub [label="Public sources\\n(website, catalogue, offer-document summaries)", fillcolor="#E0ECF5"];
          syn [label="Synthetic business data\\n(data_generator.py, seeded)", fillcolor="#FDF0DC"];
          ing [label="Data ingestion\\n(CSV/JSON import, etl_pipeline.py)", fillcolor="#F1F5F9"];
          val [label="Validation & ETL\\n(referential integrity, reconciliation)", fillcolor="#F1F5F9"];
          db  [label="Relational database\\n(SQLite → PostgreSQL)", fillcolor="#DCEFED"];
          am  [label="Analytical data model\\n(analytics.py: enriched facts & KPIs)", fillcolor="#DCEFED"];
          ml  [label="Machine learning & AI\\n(lead scoring, segmentation, forecasting,\\nMRO prediction, attribution, copilot)", fillcolor="#DCEFED"];
          ui  [label="Streamlit dashboards & scenario engine", fillcolor="#0F766E", fontcolor="white"];
          dec [label="Management decisions", fillcolor="#0B1F33", fontcolor="white"];
          pub -> ing; syn -> ing; ing -> val -> db -> am -> ml -> ui -> dec; am -> ui; }
        """)
            layers = pd.DataFrame([
                ("Public sources + synthetic data", "Traceable public facts (source register) and clearly labelled simulated transactions.", "reference_data.py, data_generator.py"),
                ("Data ingestion", "Loads public CSVs (import mechanism), generated tables and user uploads.", "etl_pipeline.py, Data Management page"),
                ("Validation & ETL", "Foreign-key, primary-key, numeric and business-rule checks before anything is written.", "data_validation.py"),
                ("Relational database", "Normalised tables with PK/FK/CHECK constraints and indexes; data_version stamp for cache invalidation.", "schema.sql, db_manager.py"),
                ("Analytical data model", "Denormalised, filterable fact views (leads, opportunities, quotations, orders, lines) and consistent KPI formulas.", "analytics.py"),
                ("Machine learning & AI", "Explainable models with temporal validation; LLM restricted to narrating computed results.", "lead_scoring.py, forecasting.py, mro_prediction.py, ai_engine.py"),
                ("Dashboards & scenario engine", "13 interactive modules; scenario engine with saved scenarios.", "pages/, scenario_engine.py"),
                ("Management decisions", "Recommendations with evidence, confidence and risks; transferable to the simulator.", "strategy_engine.py"),
            ], columns=["layer", "role", "implementation"])
            st.dataframe(layers, hide_index=True, width="stretch")
            st.markdown("##### RevOps technology architecture – six layers")
            st.graphviz_chart("""
        digraph R { rankdir=LR; compound=true; node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, color="#CBD5E1"];
          subgraph cluster1 { label="1 · Data sources"; style=rounded; color="#94A3B8";
            ds1 [label="Website forms & product pages", fillcolor="#F1F5F9"]; ds2 [label="Exhibitions / seminars", fillcolor="#F1F5F9"];
            ds3 [label="Ads, LinkedIn, email", fillcolor="#F1F5F9"]; ds4 [label="Distributors & OEM referrals", fillcolor="#F1F5F9"]; }
          subgraph cluster2 { label="2 · Systems of record"; style=rounded; color="#94A3B8";
            sr1 [label="CRM (future)", fillcolor="#FDF0DC"]; sr2 [label="ERP: orders, invoices (future)", fillcolor="#FDF0DC"];
            sr3 [label="Marketing automation (future)", fillcolor="#FDF0DC"]; sr4 [label="Demo: SQLite / PostgreSQL schema", fillcolor="#DCEFED"]; }
          subgraph cluster3 { label="3 · Integration & data"; style=rounded; color="#94A3B8";
            in1 [label="ETL & validation\n(etl_pipeline, data_validation)", fillcolor="#DCEFED"]; in2 [label="Customer / lead identity keys", fillcolor="#DCEFED"]; }
          subgraph cluster4 { label="4 · Intelligence"; style=rounded; color="#94A3B8";
            ai1 [label="Lead scoring · forecasting\nMRO prediction · attribution", fillcolor="#DCEFED"]; ai2 [label="Deal risk · SLA engine\n(rule-based)", fillcolor="#DCEFED"]; }
          subgraph cluster5 { label="5 · Action"; style=rounded; color="#94A3B8";
            ac1 [label="Routing & handoff rules", fillcolor="#DCEFED"]; ac2 [label="Action Centre (owners,\napprovals, deadlines)", fillcolor="#DCEFED"]; ac3 [label="Alerts / tasks in CRM (future)", fillcolor="#FDF0DC"]; }
          subgraph cluster6 { label="6 · Reporting"; style=rounded; color="#94A3B8";
            rp1 [label="Executive & cadence dashboards", fillcolor="#0F766E", fontcolor="white"]; rp2 [label="Strategy simulator · Copilot", fillcolor="#0F766E", fontcolor="white"]; }
          ds1 -> sr1 [lhead=cluster2, ltail=cluster1]; sr2 -> in1 [lhead=cluster3, ltail=cluster2]; in1 -> ai1 [lhead=cluster4, ltail=cluster3];
          ai1 -> ac1 [lhead=cluster5, ltail=cluster4]; ac2 -> rp1 [lhead=cluster6, ltail=cluster5]; rp1 -> ds1 [style=dashed, label="feedback loop", constraint=false]; }
        """)
            st.caption("Teal = implemented in this prototype · amber = potential future integration. No live CRM, ERP or marketing-platform integration exists in this demo.")
            st.dataframe(pd.DataFrame([
                ("1 · Data sources", "Simulated enquiries, touchpoints, web sessions, exhibitions, referrals", "Live web forms (UTM), event lead capture apps, distributor portal"),
                ("2 · Systems of record", "Relational demo database (schema.sql) standing in for CRM/ERP", "CRM (leads, opportunities, activities), ERP (orders, invoices, costs)"),
                ("3 · Integration & data", "ETL, validation, referential checks, data-version caching", "API / CDC connectors, customer master & de-duplication"),
                ("4 · Intelligence", "Lead scoring, forecasting, MRO prediction, attribution, deal risk, SLA engine", "Scheduled retraining with drift monitoring"),
                ("5 · Action", "Routing rules, Action Centre with approvals & audit, recommendations", "Write-back of tasks/alerts to CRM; email/WhatsApp only after human approval"),
                ("6 · Reporting", "Executive, cadence, governance, simulator and copilot views", "Scheduled review packs, BI tool embedding"),
            ], columns=["layer", "in ThermoGrowth AI today", "potential future integration"]), hide_index=True, width="stretch")

            st.markdown("##### Future integration architecture (not currently connected)")
            integ = pd.DataFrame([
                ("ERP (orders, invoices, costs)", "Nightly batch / CDC into orders, purchase_history, product_costs", "order_id, customer_id, product_id"),
                ("CRM (leads, opportunities, activities)", "API sync of leads, opportunities, stage history, interactions", "lead_id, opportunity_id"),
                ("Website enquiry forms", "Webhook → leads with UTM / campaign capture", "campaign_id, source_channel"),
                ("Google Analytics", "Daily export of sessions, landing pages, conversions", "session_id, visitor_id"),
                ("Google Ads", "Ads API → campaigns spend, impressions, clicks", "campaign_id"),
                ("LinkedIn campaign data", "Marketing API → campaigns & touchpoints", "campaign_id"),
                ("Email platform", "API → touchpoints (sends, clicks)", "lead_id / contact"),
                ("Distributor systems", "Portal / EDI uploads → distributor orders & stock", "distributor_id"),
                ("Finance & invoicing", "Invoice-level revenue recognition & margins", "order_id"),
            ], columns=["system", "integration pattern", "join keys"])
            st.dataframe(integ, hide_index=True, width="stretch")
            st.caption("No ERP, CRM or marketing integration is assumed to exist. Real deployment would need data contracts, identity resolution "
                       "(customer master), consent management and governance.")
    if 'Activity log' in slots:
        with slots['Activity log']:
            with db.get_engine().connect() as conn:
                log = pd.read_sql("SELECT * FROM activity_log ORDER BY log_id DESC LIMIT 200", conn)
            st.dataframe(log, hide_index=True, width="stretch")
