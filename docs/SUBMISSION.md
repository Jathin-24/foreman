# Submission checklist (deadline: Sunday, December 6, 2026)

**Status as of Dec 5:** 120 tests, 11 scenarios and the 19-check browser test all pass; deck updated to the current build (`deck/Foreman_pitch_deck.pptx`/`.pdf`); demo script rewritten (`docs/DEMO_SCRIPT.md`). Still on you: push to GitHub, record the video, optionally run `python -m agent.smoke --run` with a key, add teammate names.

## Plan for the remaining days
| When | Do |
|---|---|
| Today | Unzip, run the 3 quick-start commands, click through the UI once. Create a GitHub repo and push |
| Today | Get an LLM key (OpenRouter or Groq), run `python -m agent.smoke --run --json smoke.json`, paste the printed usage into README section 4. This is your proof of the "any job" claim |
| Today | Redeploy somewhere that can hold state (Render, Railway or Fly; **not Vercel**), see docs/DEPLOY.md, and click the tour in README section 1 on the live URL |
| Tomorrow | Record the demo video from docs/DEMO_SCRIPT.md (re-record freely; it takes 15 minutes) |
| Tomorrow | Open the deck, add team names and college, speaker-practice once |
| Dec 5 | Submit with a buffer; do not wait for the 6th |

## Form fields
* **Track and challenge:** Track 01, Amber General Intelligence: 1.1 Amber Computer, 1.2 The conductor, 1.3 Work that takes days (one system covering all three)
* **Division:** Students
* **Repository link:** your GitHub URL (make it public or add the judges' email hackathon@usekaya.ai)
* **Demo video:** up to 5 minutes (script ready)
* **Pitch deck:** `deck/Foreman_pitch_deck.pptx` (10 slides; export to PDF as well)
* **Team:** list both members with college

## Before you submit, verify
- [ ] `python -m pytest -q` shows 120 passed on a clean checkout
- [ ] `python -m sim.runner all` prints PASS eleven times
- [ ] `python tests/e2e/ui_smoke.py <your live URL>` prints ALL UI CHECKS PASSED (run it against a fresh server: it creates jobs)
- [ ] `docker compose up --build` serves the UI (if you plan to mention Docker)
- [ ] README section 4 has real numbers from `python -m agent.smoke --run` (or says clearly that live LLM was not measured)
- [ ] The live URL shows the header chip you intend: "Planner: AI" if you set a key, and "Demo mode" unless you set `FOREMAN_USERS`
- [ ] Deck slide 1 has team names; slide 8 says the data is synthetic
- [ ] Repo has no API keys (`.env` is git-ignored)

## What to say if a judge asks
* *"Is the LLM actually doing anything?"* It plans any job from the capability catalogue and repairs its own invalid plans; everything after is deterministic on purpose so it can be trusted with irreversible actions.
* *"Why not LangGraph?"* We needed exact restart semantics (write-ahead intents, effect lookup). The reconciler is about 500 readable lines and fully tested.
* *"Is the data real?"* No: synthetic, documented in docs/DATA.md; the specialists contain no demo-specific answers (we test with modified data).
* *"What happens at scale?"* docs/ARCHITECTURE.md section 8.
* *"What did you not do?"* Real Gmail/Procore adapters, a real-time scheduler (days are simulated in the demo), SSO (sign-in is per-person keys with enforced roles), multi-node scale-out, and measured live-LLM latency until you run `agent.smoke`.
* *"What if I give it a job it has no tool for?"* Try it: "Reschedule the switchgear delivery to April and notify the site team". It says which part it cannot do, does the read-only part, and refuses to send a notice about something that did not happen.
* *"Can an engineer approve a $1M order?"* No. Switch "Acting as" to Project manager on the switchgear job: the order needs a director, the button is disabled, and the server rejects it even if you call the API directly.

## Team (fill in)
| Name | College | Role |
|---|---|---|
| Rambabu | KKR & KSR Institute of Technology and Sciences (KITS) | Lead, agent design and build |
| (add teammate) | | |
