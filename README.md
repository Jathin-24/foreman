# Foreman: Amber Computer for construction

**A digital project engineer.** Give it a job in plain English. It plans the steps, works through your email, logs,
schedule and purchase orders, follows up with vendors over days, remembers what it learned, asks a person before
anything that cannot be undone, and picks up exactly where it left off after a crash.

Built for the Kaya AI Grand Challenge, **Track 1: Amber General Intelligence** (Students division).

> **The core idea.** The LLM only *proposes* a plan. Plain code *validates* it, a reconciliation engine *runs* it,
> a policy decides *who must approve*, and every action is written to a tamper-evident log. This is why it can be trusted
> with real work: it cannot repeat an email, obey a vendor's injected instructions, or invent a supplier.

---------------------------------------------------------------------------------------------------

## 1. Quick start (2 minutes, no API key needed)

```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                                      # 71 tests
python -m sim.runner all                                 # runs all 6 scenarios autonomously, prints PASS/FAIL
python -m api.app                                        # open http://127.0.0.1:8000
```

Docker: `cp .env.example .env && docker compose up --build` then open http://localhost:8000.

### A 5-minute tour of the UI
1. Choose **1.1 Chase late submittals** and press **Load example**, then **Start job**.
2. The **phase rail** shows Understand, Plan, **Approve**. The right panel lists four emails waiting under **Needs a person**.
   Nothing has been sent. Click *Show the full text* to read an email, then **Approve** them.
3. Press **Advance 1 day** a few times. Vendors reply (they react to the real emails sent). Watch the **Amber's notebook** panel:
   it records replies and the follow-ups it set for itself. One vendor stays silent, so after 3 days Amber asks for help instead of guessing.
4. Press **Kill and restart agent** at any moment. Nothing is lost and nothing is repeated.
5. Open **Report** (ranked schedule risk with P50/P90 dates and sources), **Activity log** (drag the slider to replay history)
   and **Proof it is safe** (duplicate sends, crashes survived, quarantined emails).
6. Load **1.3 chaos week** and press **Run on autopilot**: tool failures, a crash mid-send, a prompt-injection email,
   a duplicate message, a stranger's email and a late reply all happen, and the job still finishes correctly.

The *autopilot* button uses a **simulated supervisor** that approves and answers for you so a whole job can run unattended
in a demo. It labels every decision `delegate (simulated)` in the audit log. In real use only people approve.

---------------------------------------------------------------------------------------------------

## 2. What it does (mapped to the track)

| Track 1 challenge | What Foreman does | Proof |
|---|---|---|
| **1.1 Amber Computer: any job, end to end** | Plan from plain English, gather context, act through tools, report with sources. A new job type gets a safe read-only investigation plan; with an LLM key, a freshly planned multi-step job. | Scenarios `s1`, `s4` |
| **1.2 The conductor** | Calls bid-leveling, spec-compliance and delay-risk specialists, **cross-examines** them, catches disagreements, and only then awards. | Scenario `s2` (leveler ranks V-003 first; compliance blocks it; conductor awards V-001 and warns the deadline is too late) |
| **1.3 Work that takes days** | Durable state, deadlines, late replies, retries with backoff, crash recovery, no duplicates. | Scenario `s3` and `tests/test_engine.py` |
| Rule: asks before irreversible actions | Policy-gated approvals with an escalation ladder (engineer, project manager, director). | `test_irreversible_action_waits_for_human_approval` |
| Rule: logs every action and specialist call | Append-only, hash-chained ledger. | `test_ledger_is_tamper_evident` |
| Rule: keeps its own record of job state | SQLite (swap to Postgres), restart tested. | `test_crash_between_send_and_record_never_duplicates` |
| Every entry: structured JSON, MCP, sources, confidence, no invention, README, models/cost | See sections 3-6. | `tests/test_api_mcp.py`, `tests/test_specialists.py` |

Full line-by-line mapping: [docs/TRACEABILITY.md](docs/TRACEABILITY.md). Edge cases: [docs/EDGE_CASES.md](docs/EDGE_CASES.md).

---------------------------------------------------------------------------------------------------

## 3. How it is built

```
UI (single HTML file)  <--REST-->  FastAPI  <-->  Session  <-->  Engine (reconciler)  <-->  SQLite
                                      |                            |  policy.py (who approves what)
 MCP server (FastMCP) ----------------+                            |  ledger.py (hash-chained log)
                                                                   v
                                         Capability registry: tools + specialists (add one = add a class)
                                                                   v
                                    Simulated world: vendors that react, chaos events (swap for Gmail/Procore adapters)
Planner: OpenRouter LLM -> validate -> repair loop -> fallback | offline playbook planner
```

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the state machine, crash-recovery sequence and scaling path.

**Specialists** (all deterministic code, so they cannot hallucinate; the LLM is used only for planning):

| Capability | Job | Notable behaviour |
|---|---|---|
| `bid.level` | Aligns bids on a common scope | Finds hidden exclusions in free text and cites the line, normalises price, flags conditions (e.g., lead time starts after submittal approval), confidence drops if the top two bids are within 3% |
| `spec.compliance` | Checks a datasheet against the spec | complies / deviates / missing per line, converts units (65000 A = 65 kA), cites spec clause and datasheet page, `unverifiable` drops confidence so a person reviews |
| `risk.assess` | Ranks orders by schedule threat | P50 and P90 arrival from historical overrun ratios, critical-path float, vendor promises read from replies, silent vendors flagged |

Every specialist returns `{output, sources[], confidence}`. Below the confidence floor (0.7) the engine hands the decision to a person.

---------------------------------------------------------------------------------------------------

## 4. Using a real LLM (OpenRouter)

Without a key Foreman runs fully offline using playbook planners. With a key, the LLM plans *any* job from the capability
catalogue; invalid plans are sent back with the error (up to 2 repairs); anything still invalid falls back safely.

```bash
export OPENROUTER_API_KEY=sk-or-...
export FOREMAN_MODELS="<model id>,<fallback model id>"   # choose models with JSON-output support at openrouter.ai/models
python -m agent.smoke                                     # verifies the live path and prints tokens, latency, cost
python -m api.app
```

* Free (`:free`) OpenRouter models are rate-limited (reported at 20 requests/minute and 50/day at the time of writing),
  and a multi-step agent can use that quickly, so add a small credit balance for demos or rely on the response cache
  (`cassettes/`, keyed by prompt: a repeated plan costs nothing).
* `FOREMAN_LLM_MODE=replay` runs from recorded responses only: deterministic demos with zero cost.
* Models change quickly: pin explicit IDs in `FOREMAN_MODELS` after you test them.

### Models, cost and response time (honest numbers)

| | Value | How obtained |
|---|---|---|
| LLM calls per job | 1 (plus up to 2 repair calls) | design; only the planner uses an LLM |
| Planner prompt size | about 1,000 tokens (4,140 characters with 16 capabilities) | measured from the real prompt |
| Planner output | about 400-900 tokens for a 6-17 step plan | estimate: **verify with `python -m agent.smoke`** |
| Cost per plan | `$0` on a free model; otherwise about 1.5k tokens at your chosen model's price | formula; the smoke script prints real `cost_usd` when OpenRouter reports it |
| Specialists, engine, reports | `$0`, no network | deterministic code |
| Full scenario wall time (excluding LLM) | 0.07-0.32 s per scenario | measured, `evidence/summary.json` |
| Live LLM latency | **not measured in the build environment (no network)**; run `python -m agent.smoke` on your machine | |

---------------------------------------------------------------------------------------------------

## 5. Call it from Amber (MCP)

```bash
python -m mcp_server.server                       # stdio
python -m mcp_server.server --http --port 8765    # streamable HTTP
```
Example client config:
```json
{"mcpServers": {"foreman": {"command": "python", "args": ["-m", "mcp_server.server"], "cwd": "/path/to/foreman"}}}
```
Tools exposed: `bid_level`, `spec_compliance`, `risk_assess`, `submittal_log_late`, `po_list`, `schedule_query`, `doc_search`,
`vendor_lookup`, plus `amber_submit_job`, `amber_run`, `amber_job_status`, `amber_pending_approvals`, `amber_report`, `amber_ledger`.

**Security by design:** emails and purchase orders are **not** exposed as tools, and there is deliberately **no approve tool**.
They can only happen inside a job where the policy requires a human. (Tested: `test_mcp_server_exposes_specialists_not_irreversible_actions`.)

---------------------------------------------------------------------------------------------------

## 6. Configuration

| Variable | Default | Meaning |
|---|---|---|
| `OPENROUTER_API_KEY` | none | enables the LLM planner |
| `FOREMAN_MODELS` | `openrouter/free` | model chain, tried in order |
| `FOREMAN_LLM_MODE` | `auto` | `auto`, `live`, `replay`, `off` |
| `FOREMAN_HOME` | `./runtime` | where the simulation, database and logs live |
| `FOREMAN_API_KEY` | none | if set, state-changing API calls need header `X-API-Key` |

Approval rules live in `core/policy.py` (`rules`, `ladder`, `escalate_after_days`, `max_attempts`, `min_confidence`):
change behaviour by editing data, not logic.

---------------------------------------------------------------------------------------------------

## 7. Extending it (designed for easy change)

* **Add a tool or specialist:** write a class with `capabilities()` returning `Capability(name, fn, reversibility, description, ...)`,
  add it to `capabilities/__init__.py`. The planner, MCP server, UI and policy engine pick it up. No core changes.
* **Change who approves what:** edit `rules` in `core/policy.py`.
* **Add a job playbook (offline mode):** add a method in `agent/planner.py`.
* **Go real:** replace `SimMailbox` and the JSON store with Gmail/Procore adapters that keep the same `send`/`lookup` shape. The `lookup(idempotency_key)`
  method is what lets the engine prove an email did or did not go out after a crash.
* **Scale:** swap SQLite for Postgres in `core/db.py`, run several workers with per-job locks. See ARCHITECTURE.md.

## 8. Repository map

```
core/          engine.py (reconciler)  ledger.py  policy.py  plan.py  safety.py  registry.py  db.py
capabilities/  tools.py (mail, log, POs, CPM schedule, search)  specialists.py  planning.py (conductor, report)  store.py
agent/         planner.py (LLM + playbooks)  llm.py (OpenRouter client)  session.py  delegate.py  smoke.py
sim/           env.py (reactive vendors + chaos)  runner.py (scenario runner)
api/app.py     FastAPI service      mcp_server/server.py     ui/index.html
data/          generate.py + project_alpha/ (synthetic dataset)       scenarios/  6 acceptance scenarios
tests/         71 tests             evidence/   recorded scenario runs, reports and ledgers
docs/          ARCHITECTURE  EDGE_CASES  TRACEABILITY  DATA  STATS  DEMO_SCRIPT  SUBMISSION     deck/  pitch deck
```

## 9. Known limitations (stated plainly)

* The live OpenRouter path was verified against a **stub transport** (repair loop, model fallback, caching, invented-vendor rejection), not against the real
  service, because the build environment had no network. Run `python -m agent.smoke` once with your key.
* The "outside world" (mailbox, submittal log, POs) is **simulated**. Vendors reply according to profiles in `data/project_alpha/vendors.json`.
  The adapter boundary is clean, but real Gmail/Procore adapters are not included.
* All data is **synthetic** (see docs/DATA.md). Lead-time overrun ratios and scope adders are planning assumptions, not quotes.
* The final report is a **snapshot**: if a vendor answers after it is written, the log and notebook update but the report is not regenerated automatically.
* Single-process engine with SQLite is right for a demo and a small team; docs/ARCHITECTURE.md describes the path to multi-worker Postgres.
* Approver identity is taken from the request (`by`); real SSO/role checks are on the roadmap.
