# Changelog

## v1.2 – Agenda-led restructure
The app had grown to 19 pages with overlapping content (three funnels, two risk views, two cross-sell views, recommendations in three places).
It is now organised around one question – *where is revenue leaking, why, who owns the fix, did it work?*

- 19 pages → 8: Revenue Cockpit · 1 Demand · 2 Leads & handoff · 3 Pipeline · 4 Customers & MRO · 5 Plan · 6 Act · About, data & governance.
- New Revenue Cockpit with golden-thread cards (leak → cause → owner → result), five RevOps metrics, governed funnel + leakage chart, three decision cards; all other commercial detail folded into an expander; Copilot embedded.
- Agenda stepper and one-line question on every page.
- Duplicates removed: one funnel definition on the cockpit (stage funnel kept in Pipeline for stage durations), Project/OEM alerts merged into Deals at risk, single cross-sell view, insight cards only on the cockpit and reviews.
- Code: old pages became `views/*` modules with `render(slots)`; pages only compose them. No calculation was removed. `tests/test_structure.py` guards that every section is placed.
- Seeded three clearly labelled demo actions so the Act page shows the workflow on a fresh deploy.
- Chart legends moved below plots (fixes legend/title overlap).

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
