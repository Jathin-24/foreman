"""Scenario 1 end to end: chase late submittals over simulated days, survive a restart."""
import os, tempfile
from capabilities.sim import SimMailbox, SimSubmittalLog
from core.engine import Engine
from core.policy import Policy
from core.registry import Capability, Registry

LOG = SimSubmittalLog([
    {"id": "SUB-12", "vendor": "vendor_03", "item": "480V switchgear", "due_day": -10, "status": "open"},
    {"id": "SUB-14", "vendor": "vendor_07", "item": "UPS", "due_day": -8, "status": "open"},
    {"id": "SUB-20", "vendor": "vendor_09", "item": "Chiller", "due_day": -2, "status": "open"},   # not late enough
])
MAIL = SimMailbox()


def fan_out(inputs, ctx):
    """Stand-in for the LLM planner: turns 'what is late' into one chase + wait + log update per item."""
    spawn = []
    for r in inputs["late"]:
        k = r["id"]
        spawn += [
            {"id": f"chase_{k}", "capability": "mailbox.send", "idempotency_key": f"chase:{k}:day{int(ctx.now)}",
             "inputs": {"to": r["vendor"], "subject": f"{k} overdue: {r['item']}"},
             "wait_for": {"event": "reply", "match": {"from": r["vendor"]}, "deadline_days": 3},
             "rationale": f"{k} is past due and {r['item']} is long-lead"},
            {"id": f"log_{k}", "capability": "submittal_log.update", "depends_on": [f"chase_{k}"],
             "inputs": {"id": k, "status": "vendor_replied"}, "rationale": f"Record the reply for {k}"}]
    return {"output": f"{len(inputs['late'])} late", "spawn_steps": spawn, "sources": []}


def make_engine(path):
    reg = Registry()
    for c in MAIL.capabilities() + LOG.capabilities():
        reg.register(c)
    reg.register(Capability("plan.fan_out", fan_out, "read_only", "Expand a list into per-item steps"))
    return Engine(path, reg, Policy())


def show(e, title):
    print(f"\n--- {title} (day {e.now():.1f}) ---")
    for s in e.snapshot("job-1")["steps"]:
        print(f"  {s['id']:<14}{s['status']}")
    for i in e.inbox():
        print(f"  [INBOX -> {i['role']}] {i['kind']}: {i['reason'][:90]}")


db = os.path.join(tempfile.mkdtemp(), "demo.db")
e = make_engine(db)
e.submit_job("Chase every submittal more than 7 days late and tell me which put the schedule at risk", [
    {"id": "find", "capability": "submittal_log.late", "inputs": {"min_days_late": 7}, "rationale": "Find overdue submittals"},
    {"id": "plan", "capability": "plan.fan_out", "inputs": {"late": "$find.output"}, "depends_on": ["find"],
     "rationale": "One chase per overdue submittal"}])
e.tick(); show(e, "Agent found 2 late submittals and drafted chases; awaiting sign-off")
for it in e.inbox():
    e.approve(it["id"], "pm")
e.tick(); show(e, "PM approved; emails sent; waiting on vendors")
print("  emails sent:", [m["to"] for m in MAIL.sent])

print("\n*** process killed and restarted ***")
e = make_engine(db)
e.advance(1)
e.deliver_event("job-1", "reply", {"from": "vendor_03", "text": "Resubmitting tomorrow"})
e.tick(); show(e, "After restart: vendor_03 replied; log updated; vendor_07 still silent")
e.advance(3); e.tick(); show(e, "3 days of silence from vendor_07 -> agent escalates to a person")
print("\nemails sent in total:", len(MAIL.sent), "(no duplicates)")
print("memory:", e.recall("job-1"))
print("ledger intact:", e.ledger.verify())
