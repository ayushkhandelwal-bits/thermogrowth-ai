# ThermoGrowth AI
### Intelligent Revenue Operations & Growth Strategy Platform – built around the public business context of Tempsens Instruments

### ▶ Live app: [ThermoGrowth AI – Revenue Operations Platform](https://LIVE-APP-LINK-PENDING.streamlit.app/)

> **Disclaimer.** This is an independently developed prototype using publicly available company and product information alongside simulated commercial data. It is not an official Tempsens application and does not represent actual internal company performance.
>
> Every screen carries the label **"DEMO ENVIRONMENT – SIMULATED BUSINESS DATA – NOT ACTUAL TEMPSENS PERFORMANCE."**

---

## 1. What ThermoGrowth AI is
A deployable Streamlit decision-support application that connects **marketing → enquiries → qualification → technical discussion → opportunity → quotation → purchase order → revenue → retention → repeat purchase & cross-selling** in one relational data model, and adds explainable ML, forecasting, a strategy simulator and a data-grounded AI copilot on top.

Every analytical module answers three questions: **What is happening? Why might it be happening? What should the business consider next?**

## 2. Why it was conceptualised
Industrial B2B manufacturers often run marketing (campaigns, exhibitions, enquiries) and sales (technical discussions, quotations, POs) on separate information. ThermoGrowth AI demonstrates a common intelligence layer that lets management see which channels create *profitable* industrial demand, which leads deserve attention, where the funnel leaks, which customers are due to reorder and how alternative strategies could change outcomes.

## 3. Tempsens business context (public sources only)
| Fact | Period | Source |
|---|---|---|
| Three verticals: Temperature Sensing, Electrical Heating, Specialised Cables | — | Official website / catalogue (S01, S10) |
| Revenue from operations ₹274.81 Cr / ₹378.53 Cr / ₹444.88 Cr | FY24 / FY25 / FY26 | RHP summary (S03), FY25 also S05 |
| Vertical mix 44.59% / 20.70% / 34.71% | FY26 | S03 |
| Projects/OEM 67.55% vs MRO 32.45% | FY26 | S03 |
| Export share 28.52% | FY26 | S03 |
| Industry mix (petrochemicals 21.45%, metals 19.68%, power 12.27% …) | FY26 | S03 |

The full **source register** (URLs, access date, extracted information, verification status) is stored in the database (`source_register`) and shown in-app. Product names/URLs come from the official site index; **technical specifications are marked "Unavailable – not verified"** rather than invented. Public figures are displayed only for context and are never mixed with simulated metrics without a label.

## 4. Business problems addressed (hypotheses, not claims about Tempsens)
1. Marketing and sales operate with disconnected information → *Unified Marketing-to-Revenue Intelligence*
2. Lead quantity ≠ lead quality → *AI lead prioritisation*
3. Opportunities get delayed or lost → *Sales funnel & quotation intelligence*
4. Existing customers are untapped → *MRO & cross-selling intelligence*
5. Spend not linked to long-term outcomes → *Marketing ROI, attribution & incrementality*
6. No unified forward-looking view → *Forecasting & strategy simulator*

## 5. Product functionality (13 modules)
| # | Module | Highlights |
|---|---|---|
| 1 | Executive Command Centre | 10 dynamic KPIs, 8 charts, data-driven management insights with methodology |
| 2 | Business Context & Products | Public disclosures with sources, product catalogue, per-product performance, product × industry matrix (5 metrics), Market Opportunity Finder with adjustable weights |
| 3 | Marketing Channel Intelligence | 11 channels, CTR/CPC/CPL/ROI, campaign ROI, first/last/linear attribution with limitations, exhibition ROI (3/6/12-month windows), incrementality test designer & readout |
| 4 | Customer & Industry Intelligence | RFM, K-Means (silhouette), value tiers, new/existing, active/inactive, industry comparison, cross-sell with reasons |
| 5 | Lead Management & AI Scoring | Search/filter, status & rep updates written to DB, follow-up logging, lead history; LR vs RF vs XGBoost with temporal split, ROC-AUC/PR-AUC/F1/Brier, calibration, confusion matrix, SHAP drivers; configurable assignment (never automatic) |
| 6 | Sales Funnel & Quotations | Stage counts/values/durations/drop-off, quotation discount/revision/time-to-quote analysis, lost-reason Pareto, context-adjusted rep performance |
| 7 | Project/OEM Intelligence | Open/weighted pipeline, expected monthly closures, 3 forecast bases, alerts (stuck evaluation, delayed quote, low engagement, approaching close, missing info) |
| 8 | MRO & Repeat Purchase | Customer × product reorder windows with confidence, back-test of 3 approaches, cohorts, inactivity, reactivation list, cross-sell |
| 9 | Forecasting & Financials | Revenue/GP/margin/AOV/CAC/LTV/LTV:CAC/payback; MA, Holt, ARIMA, GBM with chronological hold-out (MAE/RMSE/MAPE/sMAPE, interval coverage); separate pipeline & MRO forecasts (no double counting) |
| 10 | Strategy Simulator | Strategies A–G, presets, save/rename/duplicate/delete, comparison & CSV export, revenue bridge, tornado sensitivity, data-driven recommendations transferable to the simulator |
| 11 | AI Revenue Copilot | Intent → approved read-only analytics → 7-part answer; optional OpenAI narration; deterministic fallback |
| 12 | Data Management & Architecture | Inventory, quality, integrity & reconciliation checks, regenerate (seed / volume / months), reset with confirmation, CSV upload with validation, exports, schema viewer, read-only SQL, architecture & integration plan |
| 13 | Problem → Solution Framework | Six problems with approach, solution, illustrative live output, impact, complexity and data limitations |

**RevOps execution layer (v1.1)** – six further modules turn analytics into owned execution:

| Module | Highlights |
|---|---|
| Funnel Governance & SLAs | Editable Lead/MQL/SAL/SQL/Opportunity/Won/Lost definitions; configurable MQL criteria (score, value, excluded enquiry types, MRO fast-track); first-match handoff/routing rules; Sales accept/reject queue with reasons; 7 illustrative SLAs with compliance, breaches, escalations and overdue lists |
| Operating Cadence | Daily (new/unassigned leads, SLA breaches, overdue follow-ups, data-quality alerts), Weekly (conversion vs prior period, leakage, pipeline movement, deals at risk, pending actions), Monthly (channel/campaign ROI, conversion by source, CAC, lead-scoring performance), Quarterly (editable targets vs actual, forecast accuracy, ICP review, sales capacity, priorities) – each ends with decisions and "create action" buttons |
| Action Centre | Problem, evidence, root cause, intervention, function, owner, priority, deadline, expected impact, status/progress, baseline → live → recorded metric values, approval workflow, full update log |
| Pipeline Planning & Deal Risk | Revenue-target backward planner (won orders → opportunities → SQL → SAL → MQL → enquiries → indicative spend; MRO run-rate offset), pipeline coverage, sensitivity; velocity by industry/product/region/business type; explainable rule-based deal-risk scores with next actions |
| Marketing ↔ Sales Feedback | Rejection reasons and closed-won/lost by channel, industry and product; objections; recommendations to Marketing; observed engagement vs inferred intent for Sales prioritisation |
| 90-Day Roadmap & AI Governance | Editable 30-60-90 plan; predictive vs rule-based register; data-quality gate; model validation; PSI drift; segment bias; human approval for customer-facing actions; AI audit log |

The Executive Command Centre now leads with the five RevOps metrics (stage conversion, speed to lead, pipeline velocity, CAC, forecast accuracy) plus SLA compliance, pipeline coverage, deals at risk and unresolved actions, and presents insights as Observation → Diagnosis → Decision → Owner → Outcome → Measurement. Data Management → Architecture adds the six-layer RevOps architecture. All SLA thresholds, definitions, routing rules and targets are illustrative and editable – not Tempsens policies; sales acceptance decisions are simulated.

Global sidebar filters (date, vertical, category, industry, geography, channel, customer type, Project/OEM vs MRO, direct vs distributor) apply across pages.

## 6. Data sources & 7. Synthetic data assumptions
- **Public layer** (`src/reference_data.py` → `data/public/*.csv`): product master (42 products/ranges, 3 verticals, 20 categories), industry master (15), product-industry mapping (relevance scores are *simulated, domain-informed assumptions* and labelled as such), company context, source register. Replace or extend via CSV import (Data Management).
- **Synthetic layer** (`src/data_generator.py`): ≈500 customers, 1,000 leads, ~330 opportunities, ~230 quotations, ~150 opportunity orders plus ~1,100 direct repeat orders (~2,000 order lines), 1,500 interactions, ~2,100 touchpoints, 500 web sessions, 40 campaigns, 25 distributors, 15 reps, 18 months. Presets for 5,000 and 10,000 leads. Fully seeded/reproducible.
- Rules include: industry-relevant product demand (steel → thermocouples/pyrometers; cement → kiln monitoring; oil & gas → heaters/heat-trace/instrumentation), diminishing channel returns, response-time effects, longer and larger Project/OEM journeys, product-specific MRO reorder intervals, lapsing accounts, distributor vs direct orders, delayed/partial/cancelled orders, open pipeline at the end date and reconciled revenue. The full list is on *Data Management → Simulation assumptions*.
- **Design note:** direct MRO replenishment orders have no CRM opportunity (`orders.opportunity_id` is NULL and `order_type = 'Repeat / replenishment'`). All other orders reference a **won** opportunity; validation checks both rules.

## 8. Technology stack
Streamlit · Plotly · Pandas/NumPy · SQLAlchemy (SQLite, PostgreSQL-ready) · scikit-learn · XGBoost · statsmodels · SHAP · SciPy · OpenAI (optional) · pytest.

## 9. Architecture
```
Public sources + Synthetic data → Ingestion (etl_pipeline) → Validation & ETL (data_validation)
→ Relational DB (schema.sql, db_manager) → Analytical model (analytics) → ML & AI
→ Streamlit dashboards & scenario engine → Management decisions
```
```
thermogrowth-ai/
├── app.py                  # navigation, global filters
├── config.py               # paths, env, palette, volume presets
├── pages/                  # 13 modules
├── components/             # ui.py (header, KPI cards, insight/3-question panels, chart+data blocks),
│                           # charts.py (Plotly styles), filters.py (sidebar), state.py (versioned caches)
├── database/               # schema.sql, db_manager.py, seed_data.py
├── src/                    # reference_data, data_generator, data_validation, etl_pipeline, analytics,
│                           # attribution, lead_scoring, segmentation, forecasting, mro_prediction,
│                           # cross_selling, scenario_engine, strategy_engine, ai_engine, revops
├── data/{public,synthetic,raw,processed}
├── models/model_metadata.json
├── assets/{styles.css,logo.png}
└── tests/                  # data, metrics, scenarios, database, revops (39 tests)
```
(The suggested `sidebar.py / kpi_cards.py / tables.py / insight_cards.py` are consolidated into `components/ui.py` and `components/filters.py`.)

**Caching & dynamism:** every cache is keyed by a `data_version` stamp in `app_meta`, bumped on any write (lead updates, interactions, uploads, regeneration), so all dashboards refresh after mutations. Nothing business-critical lives only in session state; scenarios are stored in the `scenarios` table.

## 10. Database relationships
`campaigns → marketing_touchpoints ← leads → opportunities → opportunity_stage_history`, `opportunities → quotations`, `opportunities → orders → purchase_history`, plus `customers`, `products`, `industries`, `product_industry_mapping`, `sales_team`, `distributors`, `customer_interactions`, `website_sessions`, `product_costs` (labelled simulated), `company_context`, `source_register`, `scenarios`, `app_meta`, `activity_log`. Primary keys, foreign keys (enforced in SQLite via `PRAGMA foreign_keys=ON`), CHECK constraints and indexes are defined in `database/schema.sql`.

## 11. Machine-learning methodology
- **Lead scoring:** target = won opportunity within 180 days of enquiry. Only enquiry-time features (industry, vertical, category, customer type, region, channel, enquiry type, value, urgency, timeline, size, prior purchases, prior touches). **Temporal split** (latest 30% as test); unmatured leads excluded (right-censoring) but scored. LR / RF / XGBoost compared on ROC-AUC, PR-AUC, precision, recall, F1, Brier, calibration, confusion matrix. SHAP TreeExplainer (fallback: linear contributions) for global and per-lead drivers. Model probability is kept separate from the rule-based manual priority score.
- **Segmentation:** RFM quintiles + rules; K-Means on standardised log-RFM + margin with silhouette score.
- **Forecasting:** moving average, damped Holt, ARIMA(1,1,1), gradient boosting on lags; chronological hold-out; MAE, RMSE, MAPE (zeros excluded), sMAPE; 95% intervals with coverage check.
- **MRO prediction:** customer × product intervals (≥3 purchases), blended with category medians otherwise; leave-last-out back-test vs. a universal 180-day rule and category medians.
- **Cross-sell:** category co-purchase lift × product-industry relevance, with explicit reasons and thresholds.
- **Attribution:** first, last, linear; incrementality via two-proportion test and sample-size planner.

## 12. AI implementation
`question → intent detection (keywords, or LLM classification restricted to an approved list) → approved analytical function → result → interpretation → recommendation`. The LLM only receives the computed result package and is instructed not to introduce numbers. No database writes are possible from the copilot; the separate SQL explorer accepts single SELECT statements only. Without `OPENAI_API_KEY`, deterministic templates produce the same seven-part answer.

## 13. Strategy simulation methodology
Baseline = last 12 months of simulated data. Leads per channel follow `L = L₀ (S/S₀)^b` (b = 0.4–0.7). Stage conversions are chained (`opps × P(tech) × P(quote|tech) × P(neg|quote) × P(won|neg)`) so changes stay consistent; uplifts are clipped to [0, 1]. Response-time elasticity is estimated from data. Lead-score cutoffs use the empirical won-value retention curve. MRO, reactivation, cross-sell and distributor streams are separate and non-overlapping. Outputs are labelled as modelled estimates; sensitivity analysis shows which assumptions matter most.

## 14. Installation
```bash
git clone <your-repo-url> thermogrowth-ai && cd thermogrowth-ai
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # optional: add OPENAI_API_KEY
```

## 15. Local execution
```bash
streamlit run app.py          # first run builds data/thermogrowth.db automatically (~10 s)
python -m database.seed_data --seed 42 --volume standard --export-csv   # optional manual rebuild
pytest -q                     # 39 tests
```

## 16. Streamlit Community Cloud deployment
1. Push the repository to GitHub (the `.gitignore` excludes the local DB and secrets).
2. On share.streamlit.io → *New app* → select the repo, branch and `app.py`.
3. Optional: *Settings → Secrets* → `OPENAI_API_KEY = "sk-…"`, `DATABASE_URL = "postgresql+psycopg2://…"` (add `psycopg2-binary` to requirements for PostgreSQL).
4. Deploy. The SQLite demo database is generated on first start; on Community Cloud the filesystem is ephemeral, so edits and saved scenarios persist until the container restarts unless `DATABASE_URL` points to PostgreSQL.

## 17. Limitations
- All commercial data is simulated; patterns reflect generator rules, not Tempsens operations. The simulated Project/OEM vs MRO mix is not calibrated to the public disclosure.
- Product-industry relevance, prices, margins and reorder intervals are assumptions.
- Public figures were taken from secondary summaries of the offer document (S03–S05); verify against the primary RHP/DRHP before external use. Technical specifications were not verified and are not shown.
- 18 monthly points limit forecast precision; recent quarters are right-censored for conversion metrics.
- Attribution is not causation; scenario outputs depend on assumptions.

## 18. Future integrations
ERP (orders, invoices, costs), CRM (leads, opportunities, activities), website forms (UTM capture), Google Analytics, Google Ads, LinkedIn Campaign Manager, email platforms, distributor portals and finance systems – see *Data Management → Architecture* for patterns and join keys. No integration is assumed to exist today.
