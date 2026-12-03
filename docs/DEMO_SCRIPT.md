# 5-minute demo video script

Record the screen at 1080p with the UI at `http://127.0.0.1:8000`. Keep the browser zoom at 100%. Speak plainly; the story is
"a colleague who never forgets, never repeats, and always asks first."

| Time | On screen | Say |
|---|---|---|
| 0:00-0:25 | Title slide, then the UI | "Procurement on a data center is a chain of chores across email, logs and schedules. Supply chain causes over 40% of delays. Foreman is a digital project engineer for that work, built for Kaya's Track 1." |
| 0:25-1:20 | Load **1.1 Chase late submittals**, Start job. Point at the phase rail and the four approval cards. Open *Show the full text* on one | "I gave it one sentence. It found five late submittals and planned four emails, one per vendor, because two are the same vendor. Nothing has been sent. It is asking me first because email cannot be undone." |
| 1:20-2:10 | Approve all four. Press **Advance 1 day** three times. Show the notebook filling up | "Vendors answer on their own schedules. Amber writes down what they promise and sets reminders for itself. One vendor stays silent, so after three days it asks me instead of guessing." |
| 2:10-2:50 | Open **Report** | "Here is the report: ranked schedule risk with P50 and P90 arrival dates, the reasons, and the sources for every line. The transformer order is critical: about 40 days of project delay." |
| 2:50-3:40 | Load **1.2 Conductor**, Run on autopilot, open the Report, scroll to *Disagreements caught* | "Now a bigger goal: buy the switchgear package. Three specialists work on it. The bid leveler ranks the cheapest bidder first. The compliance specialist finds its arc-flash evidence missing. The conductor refuses the cheap bid, awards the compliant one, and warns that the March 15 order deadline is later than the latest date that still holds the schedule. It caught the disagreement instead of passing it on." |
| 3:40-4:35 | Load **1.3 Chaos week**, Run on autopilot, open **Proof it is safe** | "Now chaos: the mail server fails twice, the process is killed right after an email goes out, a vendor email tries to hijack the agent, a message arrives twice, a stranger writes in, and a vendor replies late. Four emails sent, zero duplicates, one crash survived, one attack quarantined, and the late reply resolved the escalation automatically." |
| 4:35-4:50 | Press **Kill and restart agent**, then drag the Activity log slider | "Kill it any time: state lives on disk. The audit log is tamper-evident, and I can replay it step by step." |
| 4:50-5:00 | Specialists tab or MCP list | "Every specialist is callable over MCP, returns structured JSON with sources and confidence, and refuses to guess. Thank you." |

Checklist before recording: `python -m pytest -q` is green; fresh `Load example` before each scenario; close notifications; keep the terminal out of frame except
for one 3-second shot of `71 passed`.
