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
python -m pytest -q                                      # 120 tests
python -m sim.runner all                                 # runs all 11 scenarios autonomously, prints PASS/FAIL
python -m api.app                                        # open http://127.0.0.1:8000
```

Docker: `cp .env.example .env && docker compose up --build` then open http://localhost:8000.

### A 5-minute tour of the UI

The screen has three parts: **Jobs** on the left, the selected job in the middle, and **Needs you** on the right. Whatever Amber
cannot do on its own lands in *Needs you*; on a phone that queue comes first.

1. Press **New job**, click an example (or type your own request) and press **Show me the plan**. Nothing runs yet. Each step says
   whether it will need approval and from whom, and if part of your request has no tool the plan says so.
2. Press **Start this job**. The first email is waiting under **Needs you** with its full text. You can **edit the subject and message**
   before approving; what you approve is exactly what is sent, and both versions are in the audit log.
3. Open the **Simulation** panel (demo builds only) and press **+3 days**. Recipients reply to the real emails that were sent. Open **Emails**
   to see each reply under the message it answers, **Plan** for step-by-step status, **Report** for the result, **Activity** for the
   history in plain words (with a "technical detail" switch), **Notebook** for what Amber has noted, and **Safety** for the proof.
4. Switch **Acting as** (top right) to *Project manager* on the 480 V switchgear job: the purchase order needs a *director*, and the Approve
   button is disabled with the reason. The server enforces this too, not just the screen.
5. In Simulation press **Try a prompt-injection**, then **Deliver**: the message is quarantined and a person is asked, it is never obeyed.
6. Press **Crash and restart** at any moment. Nothing is lost and nothing is repeated.

**Run to the end** uses a *simulated supervisor* that approves and answers for you so a whole job can run unattended in a demo. Every such decision
is labelled `delegate (simulated)` in the audit log. In real use only people approve.

Browser test of this whole tour: `python tests/e2e/ui_smoke.py http://localhost:8000` (needs `pip install playwright && playwright install chromium`).

---------------------------------------------------------------------------------------------------

## 2. What it does (mapped to the track)

| Track 1 challenge | What Foreman does | Proof |
|---|---|---|
| **1.1 Amber Computer: any job, end to end** | Plan from plain English, gather context, act through tools, report with sources. Built-in playbooks cover six job types (late submittals, order a package, chase PO acknowledgements, chase delivery dates, RFI to a named role, notice to a named role). **Anything else:** with an AI key a freshly planned multi-step job built from the same tools; without one, a read-only investigation plus a plain statement of what was not done (it never sends a message about something it did not do). | Scenarios `s1`, `s4`, `s7` to `s11`; `tests/test_v2.py` |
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

## 4. Using a real LLM (any OpenAI-compatible provider)

Without a key Foreman runs fully offline using playbook planners. With a key, the LLM plans *any* job from the capability
catalogue (including the project directory and the email composer); invalid plans are sent back with the error (up to 2 repairs);
anything still invalid falls back safely. A closing report step is added automatically if the model forgets it.

```bash
export OPENROUTER_API_KEY=sk-or-...          # or GROQ_API_KEY=gsk_...   or FOREMAN_LLM_API_KEY + FOREMAN_LLM_BASE_URL
export FOREMAN_MODELS="<model id>,<fallback model id>"
python -m agent.smoke --run --json smoke.json   # plans 6 jobs no playbook covers (two are traps), executes them, prints tokens, latency, cost
python -m api.app
```

The two traps check that the model does not invent a tool (paying an invoice) or a person (an unlisted contact). The script exits non-zero
if any job fails, so run it before you record your demo and paste the numbers it prints into the table below.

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
| Live LLM latency | **not measured in the build environment (no network)**; `python -m agent.smoke --run --json smoke.json` measures it on your machine | |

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
| `OPENROUTER_API_KEY` / `GROQ_API_KEY` / `FOREMAN_LLM_API_KEY` | none | enables the LLM planner (first one found is used) |
| `FOREMAN_LLM_BASE_URL` | provider default | any OpenAI-compatible endpoint (Ollama, vLLM, ...) |
| `FOREMAN_MODELS` | provider default | model chain, tried in order |
| `FOREMAN_LLM_MODE` | `auto` | `auto`, `live`, `replay`, `off` |
| `FOREMAN_USERS` | none | **real sign-in**: JSON `{"<key>": {"name": "Asha Rao", "role": "project_manager"}}`. The key decides name and role; every `/api` call needs `X-API-Key` |
| `FOREMAN_API_KEY` | none | alternative: one shared key for state-changing calls (roles are then self-declared; demo grade) |
| `FOREMAN_SIM_CONTROLS` | `1` | `0` hides the simulated-clock panel and disables those endpoints (use for a production build) |
| `FOREMAN_RATE_LIMIT` | `240` | state-changing requests per minute per client address |
| `FOREMAN_HOME` | `./runtime` | where the database, ledger and project data live (put this on a persistent disk) |
| `FOREMAN_LOG_LEVEL` | `INFO` | one JSON line per request, with a request id (`X-Request-ID`) |

With none of the sign-in variables set the UI shows **Demo mode · no sign-in** in the header, because anyone who can reach the page could pick a role.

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
api/app.py     FastAPI service      mcp_server/server.py     ui/ (index.html, app.css, app.js)
data/          generate.py + project_alpha/ (synthetic dataset, incl. contacts.json)       scenarios/  11 acceptance scenarios
tests/         120 tests + e2e/ui_smoke.py (browser)   evidence/   recorded scenario runs, reports and ledgers
docs/          ARCHITECTURE  EDGE_CASES  TRACEABILITY  DATA  STATS  DEMO_SCRIPT  SUBMISSION     deck/  pitch deck
```

## 9. Known limitations (stated plainly)

* **Not verified against a live model.** The live LLM path was verified against a scripted transport (repair loop, model fallback, caching,
  invented-person rejection, an unseen job executed end to end), not against a real service, because the build environment had no network.
  `python -m agent.smoke --run` is the evidence run; do it once with your key.
* **The outside world is simulated.** Mailbox, submittal log, POs and the people in `contacts.json` are simulated; recipients reply according to
  profiles in `data/project_alpha/`. The adapter boundary is clean (`send` / `lookup(idempotency_key)`), but real Gmail/Procore adapters are not included.
* **Time is simulated in the demo.** Days advance by button; there is no real-time scheduler. A production deployment would add one ticker that calls `Session.step(0)`.
* **Built-in playbooks are a fixed set** (six job types). Without an AI key, any other request gets a read-only investigation and an explicit scope note.
* All data is **synthetic** (see docs/DATA.md). Lead-time overrun ratios and scope adders are planning assumptions, not quotes.
* **Single node.** One process owns the agent and a SQLite file (WAL mode). That is right for a demo or a small team. It must run as one instance with a
  persistent disk; do not run it on serverless platforms such as Vercel (see docs/DEPLOY.md). docs/ARCHITECTURE.md describes the path to Postgres and several workers.
* **Sign-in is static keys.** `FOREMAN_USERS` binds a person and role to a key, which is enough to stop impersonation and over-approval, but there is no SSO, key rotation UI or session expiry.
* The rate limiter is in memory (per process), and the prompt-injection scanner is defence in depth only: the real protection is that no tool ever takes instructions from inbound text.
* If a person skips an escalated step and that vendor later replies, Amber asks a person again rather than silently changing a decision already made.
