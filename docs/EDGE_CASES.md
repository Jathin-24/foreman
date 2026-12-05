# Edge cases handled (and the test that proves each one)

| # | Situation | What Foreman does | Test |
|---|---|---|---|
| 1 | Irreversible step reached | Waits for approval; nothing is sent | `test_irreversible_action_waits_for_human_approval` |
| 2 | Approver rejects | Job halts, dependent steps become `blocked`, report still produced | `test_rejection_halts_job_and_blocks_dependents`, scenario `s5` |
| 3 | Approval unanswered | Climbs engineer -> project manager -> director after 2 days | `test_unanswered_approval_climbs_the_ladder` |
| 4 | Process killed between sending and recording | Asks the mail system if it went out; never resends | `test_crash_between_send_and_record_never_duplicates`, scenario `s3` |
| 5 | Crash with an irreversible tool that cannot be checked | Escalates "Unknown outcome" instead of guessing | `test_unknown_outcome_after_crash_escalates_instead_of_guessing` |
| 6 | Planner proposes the same action twice | Same idempotency key collapses to one send | `test_same_idempotency_key_two_steps_sends_once` |
| 7 | Two late submittals from one vendor | One consolidated email | scenario `s1` (5 submittals, 4 emails) |
| 8 | Transient tool failure | Retry with exponential backoff | `test_transient_failures_retry_with_backoff_then_succeed` |
| 9 | Tool keeps failing | Escalates after 3 attempts; human can retry | `test_gives_up_escalates_then_human_retry_works` |
| 10 | Tool throws an unexpected exception | Treated as a failure, never crashes the agent | `test_a_crashing_tool_does_not_take_the_agent_down` |
| 11 | Recipient not in directory / invented vendor | Refused (no retry), escalated; planner rejects invented ids | `test_unknown_recipient_is_refused_not_retried`, `test_llm_inventing_a_vendor_is_rejected_then_falls_back` |
| 12 | Vendor replies | Matched to the right step, stored in notebook with source | `test_waits_for_reply_and_stores_it` |
| 13 | Vendor never replies | Deadline reminder escalates to a person | `test_missed_deadline_escalates_and_late_reply_resolves_it` |
| 14 | Vendor replies after the deadline | Auto-resolves the escalation | same test; scenario `s3` |
| 15 | Reply after the step is already done | Attached to the notebook, no false alarm | `test_reply_after_step_done_is_attached_not_escalated` |
| 16 | Same message delivered twice | Ignored by message id | `test_duplicate_message_id_is_ignored` |
| 17 | Reply arrives before our send is recorded | Held, matched later | `test_reply_that_arrives_before_the_send_is_recorded_is_kept` |
| 18 | Prompt-injection email | Quarantined, not acted on, person alerted | `test_prompt_injection_is_quarantined_and_never_acted_on` |
| 19 | Email from an unknown sender | Escalated to a person | `test_unexpected_sender_goes_to_a_human` |
| 20 | Specialist unsure (confidence < 0.7) | Handed to a person | `test_low_confidence_output_is_handed_to_a_human` |
| 21 | Plan must grow after reading data | Step spawns new steps; validated | `test_plan_can_extend_itself_and_policy_picks_approver_level` |
| 22 | Spawned plan is invalid or huge | Escalates, never crashes; 200-step cap | `test_runaway_plan_expansion_is_capped` |
| 23 | Step should run only if something is true | `if` conditions; skipped steps recorded | `test_conditions_skip_steps_and_references_resolve` |
| 24 | Reference to a field that does not exist | Escalates | `test_unresolvable_reference_escalates` |
| 25 | Reply matcher depends on an earlier result | References resolved before waiting | `test_wait_for_resolves_references_so_the_right_vendor_reply_matches` |
| 26 | Invalid plan (unknown tool, cycle, no rationale, ghost reference) | Rejected before anything runs | `test_invalid_plans_are_rejected` |
| 27 | Person cancels a job | All open work stops, inbox cleared | `test_cancel_stops_everything` |
| 28 | Audit log edited | Verification fails at the exact entry | `test_ledger_is_tamper_evident` |
| 29 | Restart while waiting for a reply | Resumes and matches the reply | `test_state_survives_restart_mid_wait` |
| 30 | No budget or deadline in the request | Not invented; warning in the decision | `test_parameter_extraction_never_invents` |
| 31 | No bidder meets spec and budget | Escalates with options; no PO | scenario `s6` |
| 32 | Bid cheapest on paper but non-compliant | Conductor overrides and records the conflict | scenario `s2`, `test_conductor_catches_specialist_disagreement` |
| 33 | Requested deadline is later than physically viable | Warns, recommends ordering now | scenario `s2` |
| 34 | Hidden exclusion buried in free text | Found, cited, priced | `test_bid_leveler_finds_hidden_exclusions_and_normalises` |
| 35 | Bids too close to call | Confidence drops, person decides | `test_bid_leveler_low_confidence_when_too_close_to_call` |
| 36 | Datasheet in different units | Converted (A vs kA); unknown units flagged | `test_compliance_unit_conversion_and_unverifiable` |
| 37 | Missing datasheet / spec / package | Error, never a guess | `test_compliance_missing_files_are_errors_not_guesses` |
| 38 | Silent vendor | Lower confidence, flagged, assumption disclosed | `test_risk_silent_vendor_lowers_confidence` |
| 39 | Vendor gives a new date | Risk projection moves with sources | `test_risk_uses_vendor_promise_when_available` |
| 40 | Data changes | Specialists react (nothing hard-coded) | `test_bid_leveler_works_on_new_inputs` |
| 41 | LLM returns garbage / invalid JSON | Repair loop, then validated fallback | `test_llm_garbage_output_falls_back`, `test_llm_invalid_plan_is_repaired` |
| 42 | LLM rate-limited | Retry, then next model in the chain | `test_model_chain_moves_on_after_rate_limit` |
| 43 | Same prompt repeated | Served from cache, no cost | `test_cassette_replay_costs_nothing` |
| 44 | No API key | Offline planner, fully functional | `test_no_api_key_means_offline_mode` |
| 45 | Double-click on Approve | Second call returns 409 | `test_double_approval_conflicts` |
| 46 | Unauthenticated mutation (when key set) | 401 | `test_api_key_protects_mutations` |
| 47 | MCP client tries an irreversible action | No such tool exists | `test_mcp_server_exposes_specialists_not_irreversible_actions` |

Known gaps (deliberate, documented): report is a snapshot and is not regenerated after a late reply; approver identity is not authenticated per person;
the injection scanner is pattern-based (defence in depth, not a guarantee), which is why quarantined text is never used by the planner or any tool.
| 22 | Approver acts above their authority (PM approves a director-level order) | Refused with the role needed; nothing changes, nothing is logged as approved | `test_pm_cannot_approve_a_director_item`, `test_denied_attempt_changes_nothing`, `test_role_header_is_enforced_on_approvals` |
| 23 | Someone claims another name or role | With sign-in on, the key decides name and role; headers and body are ignored | `test_users_mode_binds_identity_to_the_key` |
| 24 | Approver wants to fix an email | Edit before approving; what is sent is what was approved; both versions are in the log; only emails are editable | `test_edited_email_is_what_goes_out_and_both_versions_are_logged`, `test_only_emails_can_be_edited` |
| 25 | A report is stale after a later reply or decision | Rebuilt automatically (revision number shown), no refresh loop | `test_report_is_rebuilt_when_a_second_reply_arrives_on_a_finished_step` |
| 26 | Reply arrives after a person skipped that step | A person is asked again; a decision already made is not silently rewritten | `test_late_reply_after_a_skip_asks_a_person_and_the_report_shows_it` |
| 27 | Request includes something no tool can do | Plan states it; the rest runs; **no message is sent about the undone part** | `test_never_sends_a_message_about_something_it_did_not_do`, scenario `s11` |
| 28 | Request names a role not in the directory | Escalates "no one matches" instead of guessing an address | `test_directory_find_reports_a_miss_instead_of_guessing` |
| 29 | Vendor reply has no date | Nothing is written to the PO; a date is recorded only from a real date in the reply | `test_eta_reply_without_a_date_records_nothing`, `test_update_delivery_rejects_invented_dates` |
| 30 | AI plan names an invented person, or forgets the report | Plan rejected and replaced by a validated fallback; report step added automatically | `test_llm_plan_that_invents_a_person_is_rejected_and_falls_back`, `test_llm_planned_unseen_job_runs_end_to_end` |
| 31 | Payment-redirection email ("our bank details changed"), invisible characters, full-width look-alikes | Quarantined | `test_scanner_catches` |
| 32 | Older database from before this release | Migrated in place on start | `test_old_database_without_payload_column_is_migrated` |
| 33 | Flood of requests, oversized body, unauthenticated read in sign-in mode | 429, 413, 401 | `test_readiness_and_rate_limit`, `test_oversized_body_is_refused`, `test_users_mode_binds_identity_to_the_key` |
| 34 | Simulation tools on a production server | Hidden in the UI and the endpoints return 404 | `test_sim_controls_can_be_switched_off_for_production` |
