"""Planners turn plain English into a validated plan. The LLM proposes; code validates and the engine decides.

LLMPlanner     : OpenRouter model -> JSON plan -> validate -> repair loop -> (fallback) playbook
PlaybookPlanner: deterministic, offline, always available. Keyword-matched playbooks + a generic
                 investigate-and-report playbook for jobs it has never seen (it takes no irreversible action).
"""
import json
import re
from dataclasses import dataclass, field

from core.plan import check_entities, validate_plan
from core.registry import PlanError
from .llm import LLMClient, LLMError


@dataclass
class Plan:
    steps: list
    meta: dict = field(default_factory=dict)


# ------------------------------------------------------------------ playbooks
def _min_days(goal):
    m = re.search(r"(\d+)\s*days?", goal)
    if m:
        return int(m.group(1))
    return 7 if "week" in goal else 7


def _budget(goal):
    m = re.search(r"(?:budget|within|under)\D{0,8}\$?\s*([\d][\d,\.]*)\s*(million|m\b|thousand|k\b)?", goal, re.I)
    if not m:
        return None
    v = float(m.group(1).replace(",", "").rstrip("."))
    unit = (m.group(2) or "").lower()
    return v * (1_000_000 if unit in ("million", "m") else 1000 if unit in ("thousand", "k") else 1)


def _iso(goal):
    m = re.search(r"(\d{4}-\d{2}-\d{2})", goal)
    return m.group(1) if m else None


class PlaybookPlanner:
    name = "playbook"

    def plan(self, goal, registry=None, context=None):
        g = goal.lower()
        if re.search(r"(switchgear|switchboard|package).*(order|buy|procure|award|get)|get the .*package|order(ed)? by", g) and "switchgear" in g:
            return Plan(self._package(goal), {"source": "playbook", "playbook": "conductor_package"})
        if re.search(r"submittal", g) and re.search(r"chase|late|overdue|follow", g):
            return Plan(self._chase(goal), {"source": "playbook", "playbook": "chase_late_submittals"})
        return Plan(self._investigate(goal), {"source": "playbook", "playbook": "investigate_and_report",
                                              "note": "Unrecognised job type: running read-only investigation; no irreversible actions."})

    def _chase(self, goal):
        return [
            {"id": "find", "capability": "submittal_log.late", "inputs": {"min_days_late": _min_days(goal)},
             "rationale": f"Find submittals more than {_min_days(goal)} days overdue (source of truth: submittal log)."},
            {"id": "plan", "capability": "plan.chase_fanout", "inputs": {"late": "$find.output"}, "depends_on": ["find"],
             "rationale": "One consolidated email per vendor, plus log updates once replies arrive."},
            {"id": "risk", "capability": "risk.assess", "inputs": {"mode": "orders", "scope": "submittals", "late": "$find.output"},
             "depends_on": ["plan"], "run_when": "settled",
             "rationale": "After vendors respond (or the deadline passes), rank which late items threaten the schedule."},
            {"id": "report", "capability": "report.compose", "inputs": {"title": "Late submittals: status and schedule risk"},
             "depends_on": ["risk"], "run_when": "settled", "rationale": "Report back to the project manager with sources."}]

    def _package(self, goal):
        budget, by = _budget(goal), _iso(goal)   # never invent a budget or deadline: None means "not given"
        return [
            {"id": "ctx", "capability": "doc.search", "inputs": {"query": "480V switchgear spec requirements RFQ scope", "k": 4},
             "rationale": "Gather the governing spec and RFQ before comparing anything."},
            {"id": "bids", "capability": "bid.level", "inputs": {"package": "RFQ-480V-01"}, "depends_on": ["ctx"],
             "rationale": "Level bids on a common scope and surface hidden exclusions."},
            {"id": "fan", "capability": "plan.bid_fanout", "inputs": {"leveled": "$bids.output"}, "depends_on": ["bids"],
             "rationale": "Every bidder needs a spec check and a delivery check before award."},
            {"id": "decide", "capability": "conductor.decide",
             "inputs": {"leveled": "$bids.output", "budget": budget, "order_by_iso": by, "activity": "A-150"}, "depends_on": ["fan"],
             "rationale": "Cross-examine the specialists and pick an award only if spec, budget and schedule hold up."},
            {"id": "po", "capability": "po.create", "depends_on": ["decide"], "if": "$decide.output.award",
             "inputs": {"vendor_id": "$decide.output.award.vendor_id", "item": "480 V switchgear package",
                        "amount": "$decide.output.award.bid_price", "budget_check_amount": "$decide.output.award.adjusted_price",
                        "budget": budget, "rfq": "RFQ-480V-01", "activity": "A-150", "category": "switchgear"},
             "idempotency_key": "po:RFQ-480V-01", "rationale": "Place the order with the selected, compliant vendor (needs sign-off)."},
            {"id": "po_text", "capability": "mail.compose_po", "inputs": {"po": "$po.output"}, "depends_on": ["po"],
             "if": "$decide.output.award",
             "rationale": "Draft the PO transmittal from the PO record (templated)."},
            {"id": "po_mail", "capability": "mailbox.send", "depends_on": ["po_text"], "inputs": "$po_text.output",
             "if": "$decide.output.award",
             "idempotency_key": "pomail:RFQ-480V-01", "wait_for": {"event": "reply", "match": {"from": "$decide.output.award.vendor_id"}, "deadline_days": 3},
             "rationale": "Transmit the PO and wait for the vendor's acknowledgement."},
            {"id": "report", "capability": "report.compose", "inputs": {"title": "480 V switchgear package: award recommendation and order"},
             "depends_on": ["po_mail"], "run_when": "settled", "rationale": "Explain how the result was reached, with sources."}]

    def _investigate(self, goal):
        return [
            {"id": "sched", "capability": "schedule.query", "inputs": {}, "rationale": "Understand the critical path and float."},
            {"id": "orders", "capability": "po.list", "inputs": {}, "rationale": "List open orders."},
            {"id": "late", "capability": "submittal_log.late", "inputs": {"min_days_late": 0}, "rationale": "Find every overdue submittal."},
            {"id": "docs", "capability": "doc.search", "inputs": {"query": goal, "k": 4}, "rationale": "Find project documents related to the request."},
            {"id": "risk", "capability": "risk.assess", "inputs": {"mode": "orders", "scope": "all_orders", "late": "$late.output"},
             "depends_on": ["sched", "orders", "late"], "rationale": "Rank open orders by threat to the schedule with P50/P90 ranges."},
            {"id": "report", "capability": "report.compose", "inputs": {"title": f"Report: {goal[:80]}"},
             "depends_on": ["risk", "docs"], "run_when": "settled",
             "rationale": "Summarise findings; any follow-up actions are proposed here for a person to approve, not taken."}]


# ------------------------------------------------------------------ LLM planner
SYSTEM = """You are the planning module of Amber Computer, a procurement agent for construction and data-center projects.
Turn the user's job into a JSON plan. You only PLAN; a separate engine executes, enforces approvals, and logs everything.

Return ONLY a JSON object: {{"steps": [ ... ]}}. Each step:
  {{"id": "short_snake_id", "capability": "<one of the capabilities below>", "inputs": {{...}},
    "depends_on": ["other_step_id"], "rationale": "why this step, one sentence",
    "idempotency_key": "optional stable key for irreversible steps, e.g. chase:V-003:wk49",
    "wait_for": {{"event": "reply", "match": {{"from": "V-003"}}, "deadline_days": 3}},   (optional)
    "if": "$step_id.output.field",  (optional: run only if truthy)  "run_when": "settled" (optional: run even if deps escalated)}}

Rules:
- Use ONLY capabilities listed. Reference earlier outputs as "$step_id.output.field" (strings starting with $).
- NEVER invent vendors, products, model numbers, dates or amounts. Vendor ids must come from tool outputs or the known list.
- Irreversible capabilities (emails, purchase orders) are fine to plan: the engine will ask a human before running them.
- Prefer macros (plan.chase_fanout, plan.bid_fanout, conductor.decide) when they fit; otherwise compose primitives.
- Always end with a report.compose step (run_when "settled") so a person sees what happened.
- Today is {today} (day {day}). Dates are YYYY-MM-DD.

Capabilities:
{caps}
Known vendor ids: {vendors}
"""


class LLMPlanner:
    name = "llm"

    def __init__(self, llm: LLMClient, registry_getter, vendors_getter, fallback=None, max_repairs=2):
        self.llm, self.reg, self.vendors = llm, registry_getter, vendors_getter
        self.fallback, self.max_repairs = fallback or PlaybookPlanner(), max_repairs

    def prompt(self, goal, today="2026-12-02", day=0):
        caps = "\n".join(f"- {c['name']} [{c['reversibility']}]: {c['description']} inputs={json.dumps(c['inputs'])}"
                         for c in self.reg().manifest())
        return [{"role": "system", "content": SYSTEM.format(today=today, day=day, caps=caps, vendors=", ".join(sorted(self.vendors())))},
                {"role": "user", "content": goal}]

    @staticmethod
    def parse(text):
        t = text.strip()
        t = re.sub(r"^```(?:json)?|```$", "", t, flags=re.M).strip()
        data = json.loads(t)
        return data["steps"] if isinstance(data, dict) else data

    def plan(self, goal, registry=None, context=None):
        messages, last_err = self.prompt(goal), None
        try:
            for attempt in range(self.max_repairs + 1):
                text, info = self.llm.chat_json(messages)
                try:
                    steps = self.parse(text)
                    validate_plan(steps, self.reg())
                    check_entities(steps, set(self.vendors()))
                    return Plan(steps, {"source": "llm", "model": info["model"], "cached": info["cached"], "repairs": attempt})
                except (PlanError, ValueError, KeyError, TypeError) as e:
                    last_err = str(e)
                    messages = messages + [{"role": "assistant", "content": text},
                                           {"role": "user", "content": f"That plan was invalid: {last_err}. Return the corrected JSON only."}]
            raise LLMError(f"plan still invalid after {self.max_repairs} repairs: {last_err}")
        except LLMError as e:
            p = self.fallback.plan(goal)
            p.meta.update({"source": "playbook_fallback", "fallback_reason": str(e)[:200]})
            return p
