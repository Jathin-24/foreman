# Demo video script (target 4:40, hard limit 5:00)

Every step below was checked against the running app (`python tests/e2e/ui_smoke.py` passes, 19 checks).
Record at 1080p, browser zoom 100%, one take per section; cut them together. Speak plainly. The story:
**"a colleague who never forgets, never repeats, and always asks first."**

## Before you record (5 minutes)
1. `python -m pytest -q` shows `120 passed` (keep the terminal ready for one 3-second shot).
2. Fresh state: `FOREMAN_HOME=$(mktemp -d) python -m api.app`, open http://127.0.0.1:8000.
3. Header should read **Demo mode · no sign-in** and **Planner: built-in playbooks** (or **Planner: AI** if you set a key).
4. Close notifications, hide bookmarks bar, keep the terminal out of frame except for the one shot.
5. Open `deck/Foreman_pitch_deck.pdf` slide 1 in another window for the opening.

## Script

| Time | On screen (what to click) | Say (word for word, or close) |
|---|---|---|
| **0:00-0:25** | Deck slide 1, then slide 2 for 5 seconds, then the app. | "Buying equipment for a data center is a chain of chores across email, logs and schedules, and supply chain causes over forty percent of construction delays. This is Foreman, a digital project engineer I built for Kaya's Track 1, Amber General Intelligence. Give it a job in plain English. It finishes the job, it asks before anything can't be undone, and it survives a restart." |
| **0:25-1:20** | **New job** > click the first example (late submittals) > **Show me the plan**. Point at the "Needs approval" tags. Press **Start this job**. Point at the first card under **Needs you**. | "I typed one sentence: chase every late submittal. Before it does anything, it shows me the plan, and which steps need approval. Now I start it. It found five late items and wrote four emails, one per vendor, so no vendor gets two. Nothing has been sent. Email can't be undone, so it asks me first, with the full text." |
| **1:20-2:10** | On the first card, change the subject line, then **Approve and send**. Approve the other three. Open **Simulation** > **+1 day** three times. Open **Emails**, then **Notebook**. | "I edited the subject and approved. What I approved is exactly what went out, and both versions are logged. Now three simulated days pass. Vendors reply on their own schedules, under the email they answer. Amber writes down each promised date in its notebook. One vendor stays silent, so instead of guessing, it asks me." |
| **2:10-2:45** | **Report** tab. Scroll the risk table; point at the transformer row. | "The report ranks schedule risk with P50 and P90 arrival dates, the reasons, and a source for every line. The transformer order is critical: about forty days of project delay. A project manager can act on this page." |
| **2:45-3:30** | **New job** > the switchgear example > **Start this job**. Show the **Report** tab's decision section. Then set **Acting as** to *Project manager* and point at the disabled **Approve order**. | "A bigger goal: buy the 480 V switchgear package. This is the conductor. It calls a bid-leveling specialist, a spec-compliance specialist and a delay-risk specialist, then cross-examines them. The cheapest bid is blocked because the datasheet has no arc-flash evidence. It awards the compliant vendor and warns the order deadline is already too late. The order is over a million dollars, so it needs a director. As a project manager, Approve is disabled, and the server enforces it too, not just the screen." |
| **3:30-4:10** | **New job**, type: *Draft an RFI to the architect about the short-circuit rating on the 480 V switchgear and send it.* Show the plan, start, show the card (spec clause in the text), approve. Then type: *Reschedule the switchgear delivery to April and notify the site team.* and show the warning on the plan. | "A job I didn't build a template for. It looked the architect up in the project directory, cited the exact spec clause, and asked me before sending. And when I ask for something it has no tool for, it says so: it cannot reschedule, so it refuses to tell the site team about a change that never happened." |
| **4:10-4:40** | **Simulation** > **Try a prompt-injection** > **Deliver**. Then **Crash and restart**. Then **Safety** tab > verify the log. Terminal: 3-second shot of `120 passed`. | "A vendor email tries to take over the agent. It's quarantined and shown to a person, never obeyed. I can kill the process at any time: state lives on disk and nothing is sent twice. The audit log is hash-chained and verifies from here. A hundred and twenty tests pass, and eleven scenarios run end to end with zero duplicate sends." |
| **4:40-4:55** | Deck slide 10 or the MCP tool list in the README. | "Every specialist is callable by Amber over MCP, returns structured JSON with sources and confidence, and refuses to guess. All data is synthetic. Thank you." |

## If something goes wrong on camera
* A vendor reply did not appear: press **+1 day** once more (replies are time-based).
* Wrong state: **Simulation > Reset and load**, then restart the section.
* Need to speed up the long job: **Run to the end** uses a simulated supervisor; say so aloud ("a simulated approver for the demo, labelled in the log").

## Honest notes to say if asked
* The mailbox, submittal log and POs are simulated; the adapters are the same shape as real Gmail/Procore.
* Time is simulated by button; there is no real-time scheduler yet.
* The LLM only plans. Specialists, engine and reports are deterministic code.
