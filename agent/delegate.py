"""A SIMULATED supervisor used for autopilot demos and tests.

In real use, approvals come from people via the UI/API. The delegate exists so a full job can be run end to end
unattended in a simulation. Every decision it makes is logged as by='delegate:<role> (simulated)'.
Anything no rule covers is left in the inbox for a human.
"""

DEFAULT_RULES = [
    {"kind": "approval", "action": "approve", "note": "within delegated authority (simulation)"},
    {"kind": "escalation", "contains": "Suspicious", "action": "skip", "note": "quarantined message acknowledged"},
    {"kind": "escalation", "contains": "Unexpected", "action": "skip", "note": "unknown sender acknowledged"},
    {"kind": "escalation", "contains": "failed", "action": "retry", "note": "tool outage cleared"},
    {"kind": "escalation", "contains": "Deadline passed", "action": "skip", "note": "log vendor as non-responsive; report as risk"},
    {"kind": "escalation", "contains": "Low confidence", "action": "accept", "note": "reviewed (simulation)"},
]


class Delegate:
    def __init__(self, rules=None):
        self.rules = rules if rules is not None else DEFAULT_RULES

    def decide(self, item):
        for r in self.rules:
            if r["kind"] != item["kind"]:
                continue
            if "contains" in r and r["contains"].lower() not in item["reason"].lower():
                continue
            return r["action"], r.get("note", "")
        return None
