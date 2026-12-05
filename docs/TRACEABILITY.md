# Requirements traceability

Every requirement from the Track 1 brief and the "What every entry must do" list, with where it lives and how it is checked.

## Track 1 text

| Requirement (brief) | Implementation | Evidence |
|---|---|---|
| Give it a job in plain English | `agent/planner.py` (LLM planner + playbooks); UI job box; `POST /api/jobs` | `s1`, `s2`, `s4`; `test_free_text_job_and_validation` |
| Plans the steps | Validated plan DAG with a rationale per step | `core/plan.py`, `test_invalid_plans_are_rejected` |
| Pulls context from any source | `doc.search`, `schedule.query`, `po.list`, `submittal_log.late`, `vendor.lookup`; add more as capabilities | `capabilities/tools.py` |
| Uses whatever tools the job needs | Capability registry; planner sees the manifest | `capabilities/__init__.py` |
| Carries work to the end over many steps and days | Reconciler, virtual clock, reminders, waits | `s3` (6 simulated days) |
| Same agent takes jobs it was never built for | LLM planner composes primitives; offline fallback runs a safe read-only investigation | `s4`; `test_unrecognised_job_gets_read_only_plan` |
| Handling the unexpected job | As above, plus `plan.*` expanders that grow the plan from data | `test_plan_can_extend_itself...` |
| Finding the right context, noticing what is missing | `unaddressed`/`missing` statuses, `unmapped_submittals`, assumptions listed in the report | `test_compliance_verdicts_and_citations` |
| Planning and adapting | Plan patches (`plan_patched`), conditions, blocked steps | `test_conditions_skip_steps...` |
| Working with specialists; what if wrong or disagree | Conductor cross-examination, conflicts recorded | `s2`, `test_conductor_catches_specialist_disagreement` |
| Staying with the job: track over days, recover, no repeat | Write-ahead intents, effect lookup, idempotency keys | `test_crash_between_send_and_record_never_duplicates` |
| Knowing when to ask | Policy rules, confidence floor, escalation ladder | `core/policy.py`, `test_low_confidence...` |
| **Rule:** asks a human before anything that can't be undone | Policy gate on every `irreversible` capability | `test_irreversible_action_waits_for_human_approval` |
| **Rule:** logs every action and every specialist call | Ledger: `intent`, `step_done` (with sources), `approval_*`, `event_*`, ... | `test_ledger_is_tamper_evident`, evidence ledgers |
| **Rule:** keeps its own record of job state | `jobs`, `steps`, `intents`, `memory` tables; restart rebuilds from disk | `test_state_survives_restart_mid_wait`, `test_autopilot_and_restart_and_export` |
| 1.1 emails sent with approval, records updated, short report, log of every step | `mailbox.send`, `submittal_log.update`, `report.compose`, ledger export | `s1`; `evidence/s1_late_submittals_report.md` |
| 1.2 plan, which specialist handled each step, how outputs were checked and combined, final result | Step list with capability, `conductor.decide`, report section "Decision and cross-checks" | `s2`; `evidence/s2_switchgear_package_report.md` |
| 1.2 disagreements caught instead of passed on | `conflicts` list | `s2` |
| 1.3 replies late, dates slip, documents missing, tool calls failing, stop and restart | Scenario events: `mail_failures`, `inbound`, `duplicate_last_reply`, armed crash | `s3` |
| 1.3 never does the same thing twice | `duplicate_sends == 0` is asserted in every scenario | all scenarios |
| 1.3 saved state and trail a project manager can follow | `/api/export`, UI Activity log with time-travel slider | UI |

## "Every entry must do"

| Requirement | Where | Evidence |
|---|---|---|
| Structured output (JSON) | Every capability returns `{output, sources, confidence}`; API is JSON | `tests/test_specialists.py` |
| Callable by another agent (MCP) | `mcp_server/server.py` (stdio and HTTP) | `test_mcp_server_exposes_specialists...` |
| Show sources for every answer | `sources[]` on every result; source chips in UI; citations (spec clause + datasheet page, bid line, schedule activity, PO, reply id) | `test_compliance_verdicts_and_citations` |
| Confidence score; hand off when unsure | `confidence` on results; floor 0.7 escalates; MCP returns `needs_human` | `test_low_confidence...`, MCP test |
| Never make things up | Closed-world directory checks, plan entity validation, no invented budget or date, deterministic specialists | `test_unknown_recipient...`, `test_parameter_extraction_never_invents` |
| Easy to run, README and setup | `README.md`, `Dockerfile`, `docker-compose.yml`, `Makefile`, 3 commands | README section 1 |
| Name the models, cost and response time | README section 4 (planner only; honest about what was and was not measured) | `python -m agent.smoke` |

## Submission items (due Sunday, December 6, 2026)

| Item | Status |
|---|---|
| Track and challenge | Track 01, challenges 1.1, 1.2 and 1.3 in one system |
| Division | Students |
| Code repository link | Push this folder to GitHub (see docs/SUBMISSION.md) |
| README with setup and how to run | Done |
| Demo video, up to 5 minutes | Script ready: docs/DEMO_SCRIPT.md (you record it) |
| Pitch deck, 8 to 10 slides | `deck/Foreman_pitch_deck.pptx` (10 slides) |
| Names and affiliations | Fill in on the form (placeholder list in docs/SUBMISSION.md) |

## Judging criteria

| Criterion | Our answer |
|---|---|
| Accuracy | Specialists verified on known answers and on modified data; 11 scenarios with machine-checked outcomes |
| Customer value | Plain-language approvals, one report a PM can act on, never emails twice |
| Trustworthiness | Sources everywhere, confidence floor, closed world, tamper-evident log, injection quarantine |
| Build quality | 120 tests, one-command run, CI, typed API, clear module boundaries, cost and speed stated honestly |
