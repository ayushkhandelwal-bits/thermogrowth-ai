-- ThermoGrowth AI relational schema
-- Written in portable SQL (SQLite / PostgreSQL). Dates are ISO-8601 TEXT in SQLite;
-- change to DATE / TIMESTAMP when migrating to PostgreSQL.
-- Statements are separated by ';' and executed one at a time by db_manager.

-- ======================= PUBLIC REFERENCE LAYER =======================
CREATE TABLE IF NOT EXISTS source_register (
    source_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    url TEXT,
    source_type TEXT,
    date_accessed TEXT,
    information_extracted TEXT,
    verification_status TEXT
);

CREATE TABLE IF NOT EXISTS products (
    product_id TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    vertical TEXT NOT NULL,
    category TEXT NOT NULL,
    subcategory TEXT,
    application TEXT,
    product_description TEXT,
    technical_specifications TEXT,
    relevant_industries TEXT,
    official_product_url TEXT,
    official_source TEXT,
    source_document TEXT REFERENCES source_register(source_id),
    verification_status TEXT,
    is_publicly_verified INTEGER NOT NULL DEFAULT 0,
    last_verified_date TEXT
);

CREATE TABLE IF NOT EXISTS industries (
    industry_id TEXT PRIMARY KEY,
    industry_name TEXT NOT NULL UNIQUE,
    description TEXT,
    typical_temperature_measurement_requirements TEXT,
    relevant_product_categories TEXT,
    typical_applications TEXT,
    application_mapping TEXT,
    supporting_public_source TEXT,
    verification_status TEXT,
    requirements_note TEXT
);

CREATE TABLE IF NOT EXISTS product_industry_mapping (
    mapping_id INTEGER PRIMARY KEY,
    product_id TEXT NOT NULL REFERENCES products(product_id),
    industry_id TEXT NOT NULL REFERENCES industries(industry_id),
    application TEXT,
    relevance_score REAL CHECK (relevance_score BETWEEN 0 AND 1),
    mapping_source TEXT,
    confidence_level TEXT,
    UNIQUE (product_id, industry_id)
);

CREATE TABLE IF NOT EXISTS company_context (
    business_vertical TEXT,
    metric TEXT,
    reporting_period TEXT,
    reported_value REAL,
    unit TEXT,
    source_id TEXT REFERENCES source_register(source_id),
    source_url TEXT,
    source_date TEXT,
    disclosed_business_model TEXT,
    disclosed_distribution_model TEXT,
    disclosed_marketing_activity TEXT
);

-- ======================= SYNTHETIC BUSINESS LAYER =======================
CREATE TABLE IF NOT EXISTS sales_team (
    salesperson_id TEXT PRIMARY KEY,
    salesperson_name TEXT NOT NULL,
    region TEXT,
    product_specialisation TEXT,
    assigned_territory TEXT,
    active_status TEXT,
    capacity_leads_per_month INTEGER
);

CREATE TABLE IF NOT EXISTS distributors (
    distributor_id TEXT PRIMARY KEY,
    distributor_name TEXT NOT NULL,
    region TEXT,
    geography TEXT,
    product_coverage TEXT,
    active_customer_count INTEGER,
    status TEXT,
    onboarding_date TEXT
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    customer_name TEXT NOT NULL,
    customer_type TEXT,
    industry_id TEXT NOT NULL REFERENCES industries(industry_id),
    region TEXT,
    state TEXT,
    country TEXT,
    company_size_band TEXT,
    acquisition_date TEXT,
    customer_status TEXT,
    first_order_date TEXT,
    is_existing_customer INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS campaigns (
    campaign_id TEXT PRIMARY KEY,
    campaign_name TEXT NOT NULL,
    marketing_channel TEXT NOT NULL,
    product_id TEXT REFERENCES products(product_id),
    industry_id TEXT REFERENCES industries(industry_id),
    campaign_start_date TEXT,
    campaign_end_date TEXT,
    budget REAL CHECK (budget >= 0),
    actual_spend REAL CHECK (actual_spend >= 0),
    impressions INTEGER,
    clicks INTEGER,
    enquiries INTEGER,
    qualified_leads INTEGER,
    campaign_status TEXT
);

CREATE TABLE IF NOT EXISTS leads (
    lead_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    product_id TEXT NOT NULL REFERENCES products(product_id),
    campaign_id TEXT REFERENCES campaigns(campaign_id),
    source_channel TEXT,
    enquiry_date TEXT NOT NULL,
    enquiry_type TEXT,
    business_type TEXT,
    estimated_value REAL,
    urgency TEXT,
    technical_requirement TEXT,
    purchase_timeline TEXT,
    assigned_salesperson_id TEXT REFERENCES sales_team(salesperson_id),
    first_response_hours REAL,
    qualification_status TEXT,
    lead_score REAL,
    conversion_status TEXT
);

CREATE TABLE IF NOT EXISTS marketing_touchpoints (
    touchpoint_id TEXT PRIMARY KEY,
    customer_id TEXT REFERENCES customers(customer_id),
    lead_id TEXT REFERENCES leads(lead_id),
    campaign_id TEXT REFERENCES campaigns(campaign_id),
    channel TEXT,
    interaction_type TEXT,
    interaction_date TEXT,
    touchpoint_sequence INTEGER
);

CREATE TABLE IF NOT EXISTS website_sessions (
    session_id TEXT PRIMARY KEY,
    visitor_id TEXT,
    session_date TEXT,
    source_channel TEXT,
    landing_page TEXT,
    product_interest TEXT REFERENCES products(product_id),
    industry_interest TEXT,
    pages_viewed INTEGER,
    catalogue_download INTEGER,
    enquiry_submitted INTEGER
);

CREATE TABLE IF NOT EXISTS opportunities (
    opportunity_id TEXT PRIMARY KEY,
    lead_id TEXT NOT NULL REFERENCES leads(lead_id),
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    product_id TEXT NOT NULL REFERENCES products(product_id),
    salesperson_id TEXT REFERENCES sales_team(salesperson_id),
    business_type TEXT CHECK (business_type IN ('Project/OEM','MRO')),
    opportunity_value REAL,
    stage TEXT,
    probability REAL CHECK (probability BETWEEN 0 AND 1),
    creation_date TEXT,
    expected_close_date TEXT,
    actual_close_date TEXT,
    outcome TEXT CHECK (outcome IN ('Won','Lost','Open')),
    lost_reason TEXT,
    project_name TEXT,
    technical_spec_status TEXT,
    vendor_registration_status TEXT,
    competitor TEXT,
    last_activity_date TEXT
);

CREATE TABLE IF NOT EXISTS opportunity_stage_history (
    opportunity_id TEXT NOT NULL REFERENCES opportunities(opportunity_id),
    stage TEXT NOT NULL,
    entered_date TEXT,
    exited_date TEXT
);

CREATE TABLE IF NOT EXISTS quotations (
    quotation_id TEXT PRIMARY KEY,
    opportunity_id TEXT NOT NULL REFERENCES opportunities(opportunity_id),
    quotation_date TEXT,
    product_id TEXT REFERENCES products(product_id),
    quantity INTEGER,
    quoted_value REAL,
    discount REAL CHECK (discount BETWEEN 0 AND 1),
    revision_number INTEGER,
    technical_approval_status TEXT,
    commercial_status TEXT,
    quotation_status TEXT,
    rejection_reason TEXT,
    competitor_selected TEXT,
    days_to_quote INTEGER
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    opportunity_id TEXT REFERENCES opportunities(opportunity_id),  -- NULL for direct repeat / replenishment orders
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    product_id TEXT NOT NULL REFERENCES products(product_id),
    order_date TEXT NOT NULL,
    quantity INTEGER,
    order_value REAL,
    revenue REAL,
    cost REAL,
    gross_profit REAL,
    business_type TEXT,
    order_type TEXT,
    sales_channel TEXT CHECK (sales_channel IN ('Direct','Distributor')),
    distributor_id TEXT REFERENCES distributors(distributor_id),
    order_status TEXT,
    discount REAL
);

CREATE TABLE IF NOT EXISTS purchase_history (
    transaction_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    product_id TEXT NOT NULL REFERENCES products(product_id),
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    purchase_date TEXT,
    quantity INTEGER,
    transaction_value REAL,
    order_type TEXT
);

CREATE TABLE IF NOT EXISTS customer_interactions (
    interaction_id TEXT PRIMARY KEY,
    customer_id TEXT REFERENCES customers(customer_id),
    lead_id TEXT REFERENCES leads(lead_id),
    opportunity_id TEXT REFERENCES opportunities(opportunity_id),
    salesperson_id TEXT REFERENCES sales_team(salesperson_id),
    interaction_date TEXT,
    interaction_type TEXT,
    discussion_topic TEXT,
    outcome TEXT,
    next_action TEXT,
    followup_date TEXT
);

CREATE TABLE IF NOT EXISTS product_costs (
    product_id TEXT PRIMARY KEY REFERENCES products(product_id),
    simulated_unit_cost REAL,
    simulated_average_selling_price REAL,
    simulated_margin REAL,
    effective_date TEXT,
    assumption_label TEXT
);

-- ======================= APPLICATION STATE =======================
CREATE TABLE IF NOT EXISTS scenarios (
    scenario_id INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_name TEXT NOT NULL UNIQUE,
    assumptions_json TEXT NOT NULL,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS app_meta (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS activity_log (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT,
    action TEXT,
    detail TEXT
);

CREATE INDEX IF NOT EXISTS ix_leads_customer ON leads(customer_id);
CREATE INDEX IF NOT EXISTS ix_leads_date ON leads(enquiry_date);
CREATE INDEX IF NOT EXISTS ix_leads_campaign ON leads(campaign_id);
CREATE INDEX IF NOT EXISTS ix_opps_lead ON opportunities(lead_id);
CREATE INDEX IF NOT EXISTS ix_opps_customer ON opportunities(customer_id);
CREATE INDEX IF NOT EXISTS ix_quotes_opp ON quotations(opportunity_id);
CREATE INDEX IF NOT EXISTS ix_orders_customer ON orders(customer_id);
CREATE INDEX IF NOT EXISTS ix_orders_date ON orders(order_date);
CREATE INDEX IF NOT EXISTS ix_ph_customer ON purchase_history(customer_id);
CREATE INDEX IF NOT EXISTS ix_ph_order ON purchase_history(order_id);
CREATE INDEX IF NOT EXISTS ix_tp_lead ON marketing_touchpoints(lead_id);
CREATE INDEX IF NOT EXISTS ix_int_customer ON customer_interactions(customer_id);

-- ======================= REVOPS LAYER (governance, SLAs, actions, cadence) =======================
-- Synthetic lead lifecycle: sales acceptance decisions and timing (simulated; editable in the UI)
CREATE TABLE IF NOT EXISTS lead_lifecycle (
    lead_id TEXT PRIMARY KEY REFERENCES leads(lead_id),
    assignment_hours REAL,
    sales_decision TEXT CHECK (sales_decision IN ('Accepted','Rejected','Pending')),
    decision_hours REAL,
    rejection_reason TEXT,
    decided_by TEXT,
    decision_source TEXT
);

-- Funnel stage definitions (Lead, MQL, SAL, SQL, Opportunity, Won, Lost) – illustrative, editable
CREATE TABLE IF NOT EXISTS funnel_definitions (
    stage TEXT PRIMARY KEY,
    stage_order INTEGER,
    definition TEXT,
    entry_criteria TEXT,
    exit_rule TEXT,
    owner_function TEXT,
    industrial_adaptation TEXT
);

-- Marketing → Sales handoff / routing rules (evaluated first-match by priority)
CREATE TABLE IF NOT EXISTS handoff_rules (
    rule_id TEXT PRIMARY KEY,
    priority INTEGER,
    rule_name TEXT,
    condition_type TEXT,
    parameter TEXT,
    route_to TEXT,
    sla_key TEXT,
    active INTEGER DEFAULT 1
);

-- Service level agreements – ILLUSTRATIVE thresholds, not Tempsens policy
CREATE TABLE IF NOT EXISTS sla_config (
    sla_key TEXT PRIMARY KEY,
    sla_name TEXT,
    threshold REAL CHECK (threshold > 0),
    unit TEXT,
    applies_to TEXT,
    escalation_multiple REAL DEFAULT 2,
    escalate_to TEXT,
    active INTEGER DEFAULT 1
);

-- Action Centre: findings converted into owned, tracked business actions
CREATE TABLE IF NOT EXISTS actions (
    action_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT,
    source TEXT,
    title TEXT NOT NULL,
    problem TEXT,
    evidence TEXT,
    root_cause TEXT,
    intervention TEXT,
    responsible_function TEXT,
    owner TEXT,
    priority TEXT,
    deadline TEXT,
    expected_impact TEXT,
    status TEXT,
    progress_pct REAL DEFAULT 0,
    metric_key TEXT,
    baseline_value REAL,
    target_value REAL,
    latest_value REAL,
    latest_measured_at TEXT,
    customer_facing INTEGER DEFAULT 0,
    approval_status TEXT,
    approved_by TEXT,
    approved_at TEXT,
    outcome_notes TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS action_updates (
    update_id INTEGER PRIMARY KEY AUTOINCREMENT,
    action_id INTEGER REFERENCES actions(action_id),
    ts TEXT,
    field TEXT,
    old_value TEXT,
    new_value TEXT,
    note TEXT
);

-- Quarterly revenue targets – ILLUSTRATIVE, editable
CREATE TABLE IF NOT EXISTS revenue_targets (
    quarter TEXT PRIMARY KEY,
    revenue_target REAL,
    note TEXT
);

-- 30-60-90 day RevOps roadmap
CREATE TABLE IF NOT EXISTS roadmap_items (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    phase TEXT,
    milestone TEXT,
    owner TEXT,
    due_day INTEGER,
    status TEXT,
    deliverable TEXT,
    linked_module TEXT,
    notes TEXT
);

-- AI governance audit trail
CREATE TABLE IF NOT EXISTS ai_audit_log (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT,
    component TEXT,
    event TEXT,
    detail TEXT,
    output_type TEXT
);
