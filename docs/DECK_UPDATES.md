# The pitch deck needs five edits (it was built before release 2)

`deck/Foreman_pitch_deck.pptx` still describes the old UI and old numbers. Change these before you export the PDF again.
Use new screenshots from the running app (1440 px wide works well): the *Needs you* view with an email draft, and the role-gate view.

| Slide | Currently says | Change to |
|---|---|---|
| 4 | "Zero duplicate sends across all six runs." | "Zero duplicate sends across all eleven runs." |
| 6, row 1.1 | "An unknown job type gets a safe read-only investigation." and proof "unseen job produced a report with 0 emails" | "Six built-in job types, plus any job an AI planner can build from the same tools. Anything it cannot do is stated, never faked." Proof: "RFI to the architect: looked up in the directory, cited the exact spec clause, sent only after approval. Reschedule request: refused to notify the site about a change that never happened." |
| 7 | Title "Measured results from six autonomous runs" and a table of six rows | "eleven autonomous runs". Add rows: PO acknowledgements (2 emails, 1 PO recorded as acknowledged, 1 escalation for a silent vendor); RFI to architect (1 email, reply recorded); Delivery dates (4 emails, 2 PO dates updated from replies); Part of request has no tool (0 emails, scope note shown) |
| 9 | Old screenshot and the labels "Phase rail", "Needs a person", "Amber's notebook", "Advance days" | New screenshot. Labels: **Plan preview** (see every step and who must approve before it runs); **Needs you** (full email, editable, role-checked); **Report that stays current**; **Audit and safety** (verify the log from the UI) |
| 10 | Next: "Per-person sign-in and approval rights" | Remove it from "Next": per-person keys with enforced roles are built. Replace with "SSO and key rotation" |
