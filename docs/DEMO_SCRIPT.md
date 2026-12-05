# 5-minute demo video script

Record the screen at 1080p with the UI at `http://127.0.0.1:8000` (or your live URL). Keep the browser zoom at 100%. Speak plainly; the story is
"a colleague who never forgets, never repeats, and always asks first."

| Time | On screen | Say |
|---|---|---|
| 0:00-0:25 | Title slide, then the UI | "Procurement on a data center is a chain of chores across email, logs and schedules. Supply chain causes over 40% of delays. Foreman is a digital project engineer for that work, built for Kaya's Track 1." |
| 0:25-1:25 | **New job**, click the first example (late submittals), **Show me the plan**, then **Start this job**. Point at the plan's "Needs approval" tags, then at the email card under **Needs you** | "I gave it one sentence and it showed me the plan before doing anything. It found five late submittals and planned four emails, one per vendor. Nothing has been sent. Here is the full email, and I can edit it. It is asking me first because email cannot be undone." |
| 1:25-2:15 | Edit one subject line, **Approve and send** each card. Open **Simulation**, press **+1 day** three times. Open **Emails** and **Notebook** | "I changed the wording and approved; what I approved is exactly what went out. Vendors answer on their own schedules. Amber writes down what they promise and sets reminders for itself. One vendor stays silent, so after three days it asks me instead of guessing." |
| 2:15-2:50 | **Report** tab | "The report ranks schedule risk with P50 and P90 arrival dates, the reasons, and the sources for every line. The transformer order is critical: about 40 days of project delay." |
| 2:50-3:30 | **New job**, the switchgear example. Approve the emails as Director, stop at the purchase order. Switch **Acting as** to *Project manager* | "A bigger goal: buy the switchgear package. The conductor refuses the cheapest bid because the compliance specialist found missing arc-flash evidence, awards the compliant vendor, and warns the order deadline is too late. The order is over fifty thousand dollars, so it needs a director: look, as a project manager the button is disabled, and the server enforces it too." |
| 3:30-4:10 | **New job**: type "Draft an RFI to the architect about the short-circuit rating on the 480 V switchgear and send it." Show the plan, start, approve. Then type "Reschedule the switchgear delivery to April and notify the site team." and show the plan's warning | "This job is not one of the three I started with. It looked the architect up in the project directory, cited the exact spec clause, and asked me before sending. And when I ask for something it has no tool for, it says so, and refuses to notify the site about a reschedule that never happened." |
| 4:10-4:45 | Simulation: **Try a prompt-injection**, **Deliver**; then **Crash and restart**; open **Safety**, press **Verify** | "A vendor email tries to hijack the agent: quarantined and shown to a person, never obeyed. Kill the process any time: state is on disk, nothing repeats. The audit log is tamper-evident and verifies from here." |
| 4:45-5:00 | Specialists or MCP list | "Every specialist is callable over MCP, returns structured JSON with sources and confidence, and refuses to guess. Thank you." |

Checklist before recording: `python -m pytest -q` is green; start from a fresh server (`FOREMAN_HOME` pointing at an empty folder, or Simulation > Reset and load); close notifications; keep the terminal out of frame except
for one 3-second shot of `120 passed`.
