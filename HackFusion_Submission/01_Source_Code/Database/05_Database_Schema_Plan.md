# Step 1.6 — Database Schema & State Machine Plan

## Database Design Rules
- Target **PostgreSQL** with SQLAlchemy 2.0 + Alembic migrations.
- **UUID primary keys**, foreign keys, indexes, constraints, UTC timestamps.
- Append-only `status_history` and `audit_logs`.
- Preserve individual grievance rows even when linked into an `incident_group`.
- Never store passwords, OTPs, tokens, or secrets in `audit_logs` or `agent_traces`.

## 21 Core Tables
1. `users` — UUID, full_name, email, mobile, password_hash, role (`CITIZEN`/`OFFICER`/`ADMIN`), is_active, is_verified
2. `citizen_profiles` — user_id, district, taluka, village_ward, preferred_language, consent_accepted_at
3. `departments` — code, name, description, jurisdiction_scope, contact_email, source_ref, is_demo
4. `officers` — user_id, department_id, designation, district, taluka, is_reviewer
5. `grievance_categories` — code, name, subcategory, parent_id, department_id, is_sensitive, hide_identity, default_sla_hours, version, source_row_json
6. `grievances` — reference_number (generated ONLY on confirm), citizen_id, category_id, department_id, assigned_officer_id, original_text, original_language, translated_text, status, priority, is_sensitive, hide_identity, policy_status, ai_confidence, sla_deadline, sla_risk_level
7. `grievance_locations` — grievance_id, district, taluka, village_ward, address_landmark, lat, lng
8. `attachments` — grievance_id, filename, content_type, size_bytes, storage_key (outside web root), kind
9. `assignments` — grievance_id, department_id, officer_id, assigned_by, idempotency_key (unique)
10. `status_history` — grievance_id, from_status, to_status, actor_id, actor_role, remarks, created_at
11. `historical_cases` — source_id (unique), title, description, category_code, department_code, district, resolution_summary, resolution_days
12. `incident_groups` — incident_code, title, department_id, status (`CANDIDATE`/`CONFIRMED`/`SEPARATED`/`FALSE_POSITIVE`), confidence, reviewed_by
13. `incident_grievances` — incident_id, grievance_id, semantic_score, geo_score, temporal_score, combined_score
14. `sla_rules` — department_id, category_id, duration_hours, warning_threshold_pct, escalation_level_1_hours, version
15. `escalations` — grievance_id, level, reason, recommended_by, status
16. `ai_decisions` — grievance_id, workflow_id, agent_name, model_name, recommendation_json, confidence, explanation, policy_rule, outcome
17. `audit_logs` — actor (`AI_SYSTEM` or user UUID), actor_role, agent_name, model_name, grievance_id, action, confidence, explanation, policy_rule, tool_result, workflow_id
18. `notifications` — user_id, grievance_id, channel (`IN_APP`/`EMAIL_MOCK`/`WHATSAPP_MOCK`/`WEBHOOK_MOCK`), template, title, body, delivery_status
19. `feedback` — grievance_id, citizen_id, rating, satisfied, comments
20. `disputes` — grievance_id, citizen_id, reason, evidence_note, reopened_from_status, status
21. `agent_traces` — workflow_id, trace_id, grievance_id, agent_name, status, latency_ms, token_usage, error_message, redacted_payload_json
22. `policy_configs` — key, label, value, description, version, updated_by

## Grievance Lifecycle State Machine
```text
DRAFT
  -> [explicit citizen confirm] SUBMITTED
  -> AI_ANALYSIS
       -> [sensitive / identity-hidden / low confidence] AWAITING_REVIEW
       -> [eligible & authorized] READY_FOR_ASSIGNMENT -> ASSIGNED
  -> UNDER_INVESTIGATION
  -> ACTION_IN_PROGRESS
  -> RESOLUTION_PROPOSED
  -> CITIZEN_CONFIRMATION_PENDING
       -> [satisfied] RESOLVED
       -> [dissatisfied / dispute] DISPUTED / REOPENED -> ESCALATED (if policy)
```
