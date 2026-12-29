# Step 1.8 — Phased Implementation Roadmap & Demo Scenarios

## 9-Phase Roadmap
| Phase | Focus | Exit Condition |
| --- | --- | --- |
| **Phase 1** | Discovery, dataset audit, architecture & plans | All Phase 1 docs completed *(this folder)* |
| **Phase 2** | Design tokens, public site, responsive portal layouts | Clean build, working navigation, i18n (`en`/`mr`/`hi`) |
| **Phase 3** | Database (21+ tables), FastAPI, JWT, RBAC, CSV importer | API & RBAC pytest suite passes |
| **Phase 4** | Citizen workflow (13 steps, AI chat + voice + form, tracking, dispute) | End-to-end citizen journey verified |
| **Phase 5** | 8 AI agents, RAG, duplicate clustering, policy gate, SLA risk | 3 demo scenarios pass automated tests |
| **Phase 6** | Officer & Admin operational portals | All visible controls connected to real APIs |
| **Phase 7** | Audit logging, Langfuse redacted traces & mock notifications | Traces, audits & notifications visible in UI |
| **Phase 8** | QA, security review, error/empty/loading states | Zero blocking defects |
| **Phase 9** | README, `.env.example`, deployment configs & live demo prep | Judge-ready prototype |

## 3 Mandatory End-to-End Demo Scenarios
- **Scenario A — Routine Water-Supply Complaint (`GRV-2026-DEMO01`):**
  Citizen submits Marathi pipeline-leak complaint → language detected → RAG evidence returned → policy approves → authorized auto-routing + audit log created.
- **Scenario B — Sensitive Complaint (`GRV-2026-DEMO02`):**
  Citizen submits confidential bribery/misconduct report → master category flags `is_sensitive=true` & `hide_identity=true` → identity masked from unauthorized roles → mandatory Human Review Queue (never auto-closed).
- **Scenario C — Duplicate Incident Group (`GRV-2026-DEMO01` + `GRV-2026-DEMO03`):**
  Two water-supply complaints in Ward 12 clustered into a candidate Incident Group (`D = 0.60S + 0.25G + 0.15T`) while preserving both individual grievance IDs, tracking links, and SLA monitoring.
