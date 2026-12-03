"""Policy-as-code: who must approve what. Change behaviour by editing config, not code."""
from dataclasses import dataclass

DEFAULTS = {
    "ladder": ["project_engineer", "project_manager", "director"],
    "escalate_after_days": 2.0,
    "max_attempts": 3,
    "backoff_days": 0.25,
    "min_confidence": 0.7,
    "max_steps_per_job": 200,
    "rules": [  # first match wins
        {"match": {"amount_over": 50000}, "level": 2, "reason": "Spend over $50k needs director sign-off"},
        {"match": {"capability": "po.create"}, "level": 1, "reason": "Placing an order commits money"},
        {"match": {"reversibility": "irreversible"}, "level": 0, "reason": "Irreversible action"},
    ],
}


@dataclass
class Decision:
    require_approval: bool
    level: int = 0
    reason: str = ""


class Policy:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULTS, **(cfg or {})}

    def __getitem__(self, k):
        return self.cfg[k]

    def evaluate(self, cap, inputs) -> Decision:
        for rule in self.cfg["rules"]:
            if self._match(rule["match"], cap, inputs):
                return Decision(True, rule.get("level", 0), rule["reason"])
        return Decision(False)

    @staticmethod
    def _match(m, cap, inputs):
        if "capability" in m and m["capability"] != cap.name:
            return False
        if "reversibility" in m and m["reversibility"] != cap.reversibility:
            return False
        if "amount_over" in m and not (isinstance(inputs.get("amount"), (int, float)) and inputs["amount"] > m["amount_over"]):
            return False
        return True
