# Submission checklist (deadline: Sunday, December 6, 2026)

## Plan for the remaining days
| When | Do |
|---|---|
| Today | Unzip, run the 3 quick-start commands, click through the UI once. Create a GitHub repo and push |
| Today | Get an OpenRouter key, run `python -m agent.smoke`, paste the printed usage table into README section 4 |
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
- [ ] `python -m pytest -q` shows 71 passed on a clean checkout
- [ ] `python -m sim.runner all` prints PASS six times
- [ ] `docker compose up --build` serves the UI (if you plan to mention Docker)
- [ ] README section 4 has real numbers from `python -m agent.smoke` (or says clearly that live LLM was not measured)
- [ ] Deck slide 1 has team names; slide 8 says the data is synthetic
- [ ] Repo has no API keys (`.env` is git-ignored)

## What to say if a judge asks
* *"Is the LLM actually doing anything?"* It plans any job from the capability catalogue and repairs its own invalid plans; everything after is deterministic on purpose so it can be trusted with irreversible actions.
* *"Why not LangGraph?"* We needed exact restart semantics (write-ahead intents, effect lookup). The reconciler is about 500 readable lines and fully tested.
* *"Is the data real?"* No: synthetic, documented in docs/DATA.md; the specialists contain no demo-specific answers (we test with modified data).
* *"What happens at scale?"* docs/ARCHITECTURE.md section 8.
* *"What did you not do?"* Real Gmail/Procore adapters, per-person authentication, measured live-LLM latency in the build environment.

## Team (fill in)
| Name | College | Role |
|---|---|---|
| | | |
| | | |
