"""Planners turn plain English into a validated plan. The LLM proposes; code validates and the engine decides.

LLMPlanner     : OpenRouter model -> JSON plan -> validate -> repair loop -> (fallback) playbook
PlaybookPlanner: deterministic, offline, always available. Keyword-matched playbooks + a generic
                 investigate-and-report playbook for jobs it has never seen (it takes no irreversible action).
"""
import hashlib
import json
import re
from dataclasses import dataclass, field

from core.dates import to_iso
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


ROLES = [  # (pattern, directory role); first match wins. "project engineer" is the user's own role, not a recipient.
    (r"\barchitect", "architect"),
    (r"\bowner", "owner_representative"),
    (r"site (team|super\w*|office|manager|crew)|\bsuperintendent|\bforeman\b", "site_superintendent"),
    (r"engineer of record|electrical engineer|\bthe engineer\b|\bengineer\b", "engineer_of_record"),
]
UNSUPPORTED = r"\b(reschedul\w*|cancel\w*|expedit\w*|renegotiat\w*|terminat\w*|pay(ment)?s?\b|invoice\w*|sign (the|a) contract|issue a change order)\b"


def _role(goal):
    g = re.sub(r"project engineer", "", goal.lower())
    return next((role for pat, role in ROLES if re.search(pat, g)), None)


def _topic(goal, default_prefix=""):
    """What the message is about: the user's own words after about/regarding/that/of, never invented."""
    m = re.search(r"(?:\babout\b|\bregarding\b|\bre:|\bthat\b|\bof\b|:)\s+(.+?)(?:\s+and\s+(?:send|email|copy|then|tell|notify)\b.*)?[.!]?$", goal.strip(), re.I)
    t = (m.group(1) if m else goal).strip().rstrip(".")
    return (default_prefix + t)[:200]


class PlaybookPlanner:
    """Offline planner: intent-routed playbooks. It never guesses: anything it cannot map to tools is said out loud."""
    name = "playbook"

    def plan(self, goal, registry=None, context=None):
        g = goal.lower()
        asks_unsupported = re.search(UNSUPPORTED, g)
        role = _role(goal)
        wants_po = re.search(r"\bpos?\b|purchase order|\borders?\b|vendors?", g)

        def done(steps, name, partial=None):
            meta = {"source": "playbook", "playbook": name}
            if asks_unsupported:
                verb = asks_unsupported.group(0)
                meta["coverage_note"] = (f"You also asked to '{verb}'. I have no tool for that, so it is not done here; "
                                         "everything else in the request is planned normally. A person needs to handle that part.")
            if partial:
                meta["coverage_note"] = partial
            return Plan(steps, meta)

        if re.search(r"(switchgear|switchboard|package).*(order|buy|procure|award|get)|get the .*package|order(ed)? by", g) and "switchgear" in g:
            return done(self._package(goal), "conductor_package")
        if re.search(r"submittal", g) and re.search(r"chase|late|overdue|follow", g):
            return done(self._chase(goal), "chase_late_submittals")
        if wants_po and re.search(r"acknowledg|confirm\w*\s+(of\s+)?(receipt|receiving)|confirm\w* (they|that they)? ?(have )?receiv", g):
            return done(self._po_followup(goal, "ack"), "chase_po_acknowledgements")
        if wants_po and re.search(r"(delivery|ship\w*|lead)[ -]?(date|time)s?|\beta\b|firm (delivery|ship)|when .* (deliver|ship)", g):
            return done(self._po_followup(goal, "eta"), "po_delivery_dates")
        if role and not asks_unsupported and re.search(r"\brfi\b|request for information|clarif\w+|ask the", g):
            return done(self._contact(goal, role, "rfi"), "rfi_to_contact")
        if role and not asks_unsupported and re.search(r"notify|inform|let .{1,30} know|\btell\b|\bmessage\b|send (a |an )?(note|update|email)|\bemail\b|write to", g):
            return done(self._contact(goal, role, "notice"), "notify_contact")
        why = "was not matched to a job type I can plan offline"
        if asks_unsupported:
            why = (f"includes an action I have no tool for ('{asks_unsupported.group(0)}'), and sending a message about something I did not do "
                   "would be misleading")
        elif role is None and re.search(r"notify|inform|\btell\b|\brfi\b|email|message", g):
            why = "did not say who it should go to (architect, engineer of record, site superintendent or owner's representative)"
        return Plan(self._investigate(goal), {
            "source": "playbook", "playbook": "investigate_and_report",
            "note": "Unrecognised job type: running read-only investigation; no irreversible actions.",
            "coverage_note": (f"This request {why}, so this job is limited to a read-only investigation (schedule, open orders, late submittals, "
                              "project documents). Nothing is sent or changed. Turn on the AI planner, or rephrase using a supported job "
                              "(chase submittals, order a package, chase PO acknowledgements or delivery dates, send an RFI or a notice to a named role), "
                              "to have Amber take action.")})

    def _po_followup(self, goal, mode):
        eta = mode == "eta"
        steps = [{"id": "orders", "capability": "po.list", "inputs": {} if eta else {"unacknowledged": True},
                  "rationale": "List open purchase orders" + ("" if eta else " that no vendor has acknowledged") + " (source of truth: PO system)."},
                 {"id": "fan", "capability": "plan.po_fanout", "inputs": {"orders": "$orders.output", "mode": mode, "hold": ["risk" if eta else "report"]},
                  "depends_on": ["orders"],
                  "rationale": "One email per vendor, plus record updates once they reply (a date is only recorded if the reply contains one)."}]
        if eta:
            steps.append({"id": "risk", "capability": "risk.assess", "inputs": {"mode": "orders", "scope": "all_orders"}, "depends_on": ["fan"],
                          "run_when": "settled", "rationale": "Re-rank schedule risk using the dates vendors confirmed."})
        steps.append({"id": "report", "capability": "report.compose", "inputs": {"title": "Purchase orders: " + ("delivery dates" if eta else "acknowledgements")},
                      "depends_on": ["risk" if eta else "fan"], "run_when": "settled", "rationale": "Report what was asked, what came back and what is still open."})
        return steps

    def _contact(self, goal, role, kind):
        topic = _topic(goal)
        steps = []
        if kind == "rfi":
            steps.append({"id": "ctx", "capability": "doc.search", "inputs": {"query": topic, "k": 4},
                          "rationale": "Find the passages in the project documents the RFI should cite (nothing is cited from memory)."})
        steps.append({"id": "who", "capability": "directory.find", "inputs": {"role": role},
                      "rationale": f"Look up the {role.replace('_', ' ')} in the project directory (the agent may only write to people listed there)."})
        points = "$ctx.output" if kind == "rfi" else []
        steps.append({"id": "text", "capability": "mail.compose", "depends_on": ["who"] + (["ctx"] if kind == "rfi" else []),
                      "inputs": {"to": "$who.output.0.id", "kind": kind, "topic": topic, "points": points},
                      "rationale": f"Write the {'RFI' if kind == 'rfi' else 'notice'} in fixed wording using only the topic you gave" + (" and the cited passages." if kind == "rfi" else ".")})
        steps.append({"id": "send", "capability": "mailbox.send", "depends_on": ["text"], "inputs": "$text.output",
                      "idempotency_key": f"{kind}:{role}:{hashlib.sha1(topic.encode()).hexdigest()[:8]}",
                      "wait_for": {"event": "reply", "match": {"from": "$who.output.0.id"}, "deadline_days": 5 if kind == "rfi" else 3},
                      "rationale": "Send it after a person approves, then wait for the reply."})
        steps.append({"id": "report", "capability": "report.compose", "inputs": {"title": ("RFI" if kind == "rfi" else "Notice") + f" to {role.replace('_', ' ')}"},
                      "depends_on": ["send"], "run_when": "settled", "rationale": "Report what was sent and what came back."})
        return steps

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
            {"id": "po_ack", "capability": "po.mark_acknowledged", "depends_on": ["po_mail"],
             "if": {"in": ["$po_mail.reply.intent", ["ack", "promise"]]}, "inputs": {"po_id": "$po.output.id"},
             "rationale": "Record the order as acknowledged once the vendor confirms (so nobody chases an order that is already confirmed)."},
            {"id": "report", "capability": "report.compose", "inputs": {"title": "480 V switchgear package: award recommendation and order"},
             "depends_on": ["po_ack"], "run_when": "settled", "rationale": "Explain how the result was reached, with sources."}]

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
- Use ONLY capabilities listed. Reference earlier outputs as "$step_id.output.field" (strings starting with $); list items as "$step_id.output.0.id".
- NEVER invent vendors, contacts, products, model numbers, dates or amounts. Ids must come from tool outputs or the directory below.
- Irreversible capabilities (emails, purchase orders) are fine to plan: the engine asks a human before running them. Only plan an action the tools can really do;
  if part of the job has no tool (for example paying an invoice), leave it out and say so in the rationale of the report step.
- To write to someone: directory.find (or a known id) -> mail.compose -> mailbox.send with inputs "$compose_step.output". Never put free text claims in an email
  that no tool output supports.
- Prefer macros (plan.chase_fanout, plan.po_fanout, plan.bid_fanout, conductor.decide) when they fit; otherwise compose primitives.
- Wait for replies with wait_for on the mailbox.send step; record outcomes with po.update_delivery / po.mark_acknowledged / submittal_log.update using "if".
- Always end with a report.compose step (run_when "settled") that depends on the last steps, so a person sees what happened.
- Today is {today} (day {day}). Dates are YYYY-MM-DD.

Example job: "Ask the architect about the door hardware schedule conflict and send it"
{{"steps": [
 {{"id": "ctx", "capability": "doc.search", "inputs": {{"query": "door hardware schedule conflict", "k": 4}}, "rationale": "Find the passages to cite."}},
 {{"id": "who", "capability": "directory.find", "inputs": {{"role": "architect"}}, "rationale": "Find the architect in the directory."}},
 {{"id": "text", "capability": "mail.compose", "depends_on": ["ctx", "who"], "inputs": {{"to": "$who.output.0.id", "kind": "rfi", "topic": "door hardware schedule conflict", "points": "$ctx.output"}}, "rationale": "Draft the RFI from the cited passages."}},
 {{"id": "send", "capability": "mailbox.send", "depends_on": ["text"], "inputs": "$text.output", "wait_for": {{"event": "reply", "match": {{"from": "$who.output.0.id"}}, "deadline_days": 5}}, "rationale": "Send after approval and wait for the reply."}},
 {{"id": "report", "capability": "report.compose", "inputs": {{"title": "RFI to architect"}}, "depends_on": ["send"], "run_when": "settled", "rationale": "Report what was sent and answered."}}]}}

Capabilities:
{caps}
Directory (the only people you may write to): {vendors}
"""


class LLMPlanner:
    name = "llm"

    def __init__(self, llm: LLMClient, registry_getter, vendors_getter, fallback=None, max_repairs=2):
        self.llm, self.reg, self.vendors = llm, registry_getter, vendors_getter
        self.fallback, self.max_repairs = fallback or PlaybookPlanner(), max_repairs

    def prompt(self, goal, day=0):
        caps = "\n".join(f"- {c['name']} [{c['reversibility']}]: {c['description']} inputs={json.dumps(c['inputs'])}"
                         for c in self.reg().manifest())
        people = self.vendors()
        directory = "; ".join(f"{i} ({(r.get('role') or r.get('trade') or '')}, {r['name'].replace(' (synthetic)', '')})" for i, r in sorted(people.items()))
        return [{"role": "system", "content": SYSTEM.format(today=to_iso(day), day=day, caps=caps, vendors=directory)},
                {"role": "user", "content": goal}]

    @staticmethod
    def parse(text):
        t = text.strip()
        t = re.sub(r"^```(?:json)?|```$", "", t, flags=re.M).strip()
        data = json.loads(t)
        return data["steps"] if isinstance(data, dict) else data

    @staticmethod
    def _ensure_report(steps):
        """Models forget the closing report. A person must always get one, so add it deterministically."""
        if not isinstance(steps, list) or not steps or any(isinstance(x, dict) and x.get("capability") == "report.compose" for x in steps):
            return steps
        used = {d for x in steps if isinstance(x, dict) for d in x.get("depends_on", [])}
        leaves = [x["id"] for x in steps if isinstance(x, dict) and "id" in x and x["id"] not in used]
        return steps + [{"id": "report", "capability": "report.compose", "inputs": {"title": "Job report"}, "depends_on": leaves,
                         "run_when": "settled", "rationale": "Report what happened (added automatically; the planner omitted a report)."}]

    def plan(self, goal, registry=None, context=None):
        messages, last_err = self.prompt(goal, (context or {}).get("day", 0)), None
        try:
            for attempt in range(self.max_repairs + 1):
                text, info = self.llm.chat_json(messages)
                try:
                    steps = self.parse(text)
                    steps = self._ensure_report(steps)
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
