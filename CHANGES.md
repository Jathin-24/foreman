# Release 2: what changed and why

Copy these files over your project (same paths). **Delete `demo.py`** (it imported a module that no longer exists).
Nothing else is removed. Then run: `pip install -r requirements.txt && python -m pytest -q && python -m sim.runner all` (expect 120 passed, 11 PASS).

## Gaps from the review, now closed

| Gap | What was done |
|---|---|
| "Any job" only worked for three keyword playbooks | Added a project **directory** (`contacts.json`: architect, engineer of record, site superintendent, owner's rep), a safe **email composer**, PO tools (record acknowledgement, record a vendor-confirmed delivery date), two more playbooks (PO acknowledgements, delivery dates), RFI and notice playbooks routed by intent, and a far better AI-planner prompt (directory with roles, real date, worked example, auto-added report) |
| Unknown jobs silently produced a generic report | The plan, job page and report now say what was **not** done. A request containing an action with no tool ("reschedule…") never triggers a message about it |
| Report was a stale snapshot | Rebuilt automatically after a late reply, a person's decision, or a new item for a person (revision shown) |
| Anyone could approve anything | The engine enforces the approval ladder: a PM cannot approve a director item (UI and API). Real sign-in via `FOREMAN_USERS` binds name and role to a key |
| Approvers could not fix an email | Edit subject and body before approving; what is sent is what was approved; both versions logged |
| Vercel cannot run this architecture | Hardened Docker image, `render.yaml`, `fly.toml`, `docs/DEPLOY.md` explaining why and how |
| Live LLM never exercised | `python -m agent.smoke --run` plans six jobs no playbook covers (two are traps), executes them and prints latency/cost. Provider-agnostic (OpenRouter, Groq, any OpenAI-compatible URL) |
| Weak injection scanner | Unicode folding, invisible characters, payment-redirection ("our bank details changed"), exfiltration patterns |

## Bugs I found and fixed along the way
* `doc.search` did not drop stop-words, so "the" made unrelated lines rank as relevant. Emails and reports now cite only passages about the topic.
* A job that finished with an unresolved late reply could not be reflected in its report.
* `.env.example` set `FOREMAN_HOME=./runtime`, which under Docker silently put state outside the volume, and pinned an OpenRouter model that would break a Groq key.
* `data/generate.py` would have overwritten the data these features need; it now produces it (verified identical).
* `demo.py` was dead code.

## The UI (rebuilt: `ui/index.html`, `ui/app.css`, `ui/app.js`)
Jobs on the left, the job in the middle, **Needs you** on the right (first on phones). Plan preview before anything runs, with approval requirements shown per step. Full, editable email on every approval card, with a live "edited by you" flag. Role-aware buttons that explain why they are disabled. Tabs: Overview, Plan, Report, Activity (plain words, optional technical detail), Emails (replies under the message they answer), Notebook, Safety (verify the audit log). Simulation tools are separated and hidden in production. Light and dark, keyboard and screen-reader friendly, no inline scripts or styles (strict CSP). Verified in a real browser: 19 end-to-end checks, phone width, dark mode.

## Files

**Changed:** `.env.example` `.github/workflows/ci.yml` `Dockerfile` `docker-compose.yml` `Makefile` `README.md` `agent/llm.py` `agent/planner.py` `agent/session.py` `agent/smoke.py` `api/app.py` `capabilities/__init__.py` `capabilities/planning.py` `capabilities/store.py` `capabilities/tools.py` `core/db.py` `core/engine.py` `core/plan.py` `core/safety.py` `data/generate.py` `data/project_alpha/purchase_orders.json` `data/project_alpha/vendors.json` `mcp_server/server.py` `sim/env.py` `sim/runner.py` `ui/index.html` `docs/ARCHITECTURE.md` `docs/DEMO_SCRIPT.md` `docs/EDGE_CASES.md` `docs/SUBMISSION.md` `docs/TRACEABILITY.md` and everything in `evidence/` (regenerated)

**New:** `data/project_alpha/contacts.json` `scenarios/s7…s11*.json` `tests/test_v2.py` `tests/e2e/ui_smoke.py` `ui/app.css` `ui/app.js` `.dockerignore` `fly.toml` `render.yaml` `docs/DEPLOY.md` `docs/DECK_UPDATES.md` `docs/screenshots/*` `CHANGES.md`

**Deleted:** `demo.py`

## Not done (be upfront about these)
* **Not run against a live model** (no network here). Run `python -m agent.smoke --run` before you record and paste the output into README section 4.
* **Docker image not built here.** The app boots cleanly from a clean copy and passes readiness; build it once yourself.
* **The pitch deck is stale** (old UI screenshot, "six runs"). `docs/DECK_UPDATES.md` has the exact edits for slides 4, 6, 7, 9, 10.
* Still simulated: mailbox, submittal log, POs, and time (no real-time scheduler). Still single-node SQLite. Sign-in is static keys, not SSO.
