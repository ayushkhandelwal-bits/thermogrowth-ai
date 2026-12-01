# Changelog

## v1.1 – RevOps ownership & execution layer
Reviewed against "Marketing–Sales Funnel Owner (Revenue Operations)". Existing modules, datasets and calculations were preserved and reused.

| # | Requirement | Already present | Missing | Added |
|---|---|---|---|---|
| 1 | Funnel governance | Opportunity stages; lead qualification status; manual priority score | Lead/MQL/SAL/SQL definitions, acceptance/rejection, handoff rules | `funnel_definitions`, `handoff_rules`, `lead_lifecycle` tables; configurable MQL criteria; routing preview; accept/reject queue with reasons |
| 2 | SLA management | First-response hours on leads | SLA config, compliance, breaches, escalations | `sla_config` (7 illustrative SLAs); compliance engine; open breaches; escalation alerts; overdue MQLs |
| 3 | Action ownership | Recommendations with evidence (simulator) | Owned, tracked actions | `actions` + `action_updates`; Action Centre; create-from-insight buttons; before/after metrics |
| 4 | Operating cadence | Static dashboards | Daily/weekly/monthly/quarterly reviews | Operating Cadence page with decision summaries; editable `revenue_targets`; ICP and capacity review |
| 5 | Feedback loop | Lost reasons; channel/industry analytics | Two-way feedback, rejection reasons, observed vs inferred engagement | Marketing ↔ Sales Feedback page |
| 6 | Backward planning | Scenario simulator (forward) | Target → funnel volumes, coverage | Revenue Target Planner with MRO offset, coverage and sensitivity |
| 7 | Velocity & deal risk | Overall velocity; Project/OEM alerts | Velocity by segment; explained risk score | `velocity_by`, rule-based `deal_risk` with reasons and next action |
| 8 | Architecture | Data-flow diagram, integration table | Six-layer RevOps view | Six-layer diagram + implemented-vs-future table |
| 9 | 90-day roadmap | — | All | Editable `roadmap_items` with phases, owners, status, deliverables |
| 10 | AI governance | Temporal validation, SHAP, LLM restricted to computed results | Approvals, gates, drift/bias, audit, output register | Approval gate enforced in code; data-quality gate; validation thresholds; PSI drift; segment bias; `ai_audit_log` |
| 11 | Executive view | KPIs, insights | Five RevOps metrics, SLA, coverage, risk, actions; O→D→D→O→O→M format | RevOps priority strip and structured insight cards |

Existing databases are migrated automatically on start (lifecycle derived, illustrative config seeded). Tests: 29 → 39.
