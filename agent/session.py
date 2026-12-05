"""Session: one running Amber (engine + simulated world + planner). Used by the CLI, API, MCP server and tests."""
import json
import os
import time
from pathlib import Path

from capabilities import build_registry
from capabilities.store import ProjectStore
from capabilities.tools import SimMailbox
from core.engine import Engine, SimulatedCrash
from core.policy import Policy
from sim.env import Environment
from .delegate import Delegate
from .llm import LLMClient
from .planner import LLMPlanner, PlaybookPlanner

TERMINAL = ("done", "halted", "cancelled")


class Session:
    def __init__(self, home, scenario=None, llm=None, policy_cfg=None):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.scenario = scenario or {}
        self.llm = llm or LLMClient()
        self.policy_cfg = policy_cfg
        self.crash_steps, self.crashes = set(), 0
        self.delegate = Delegate(self.scenario.get("delegate"))
        self.job_id = None
        self._build()
        jobs = self.engine.jobs()
        if jobs:
            self.job_id = jobs[-1]["id"]

    def _build(self):
        self.store = ProjectStore(self.home / "state")
        self.mailbox = SimMailbox(self.store)
        self.registry = build_registry(self.store, self.mailbox)
        self.engine = Engine(str(self.home / "foreman.db"), self.registry, Policy(self.policy_cfg),
                             {"after_effect": self._maybe_crash})
        self.env = Environment(self.home / "env_state.json", self.scenario, self.store, self.mailbox)
        if self.llm.available:
            self.planner = LLMPlanner(self.llm, lambda: self.registry, lambda: {**self.store.vendors(), **self.store.contacts()})
        else:
            self.planner = PlaybookPlanner()

    # ---- crash / restart (Track 1.3) ----
    def arm_crash(self, step_ids):
        self.crash_steps |= set(step_ids)

    def _maybe_crash(self, step_id):
        if step_id in self.crash_steps:
            self.crash_steps.discard(step_id)
            raise SimulatedCrash()

    def restart(self):
        """Throw away the process state and rebuild everything from disk, as after a real crash."""
        self.engine.con.close()
        self._build()
        self.engine.ledger.append(self.job_id, "agent_restarted", {"day": self.engine.now()})

    # ---- jobs ----
    def start(self, goal=None):
        goal = goal or self.scenario["goal"]
        plan = self.planner.plan(goal, context={"day": self.engine.now()})
        self.job_id = self.engine.submit_job(goal, plan.steps, meta=plan.meta)
        return self.job_id

    def preview(self, goal):
        """Plan a job WITHOUT starting it, so a person can read what Amber intends to do (and what will need sign-off)."""
        from core.plan import validate_plan
        plan = self.planner.plan(goal, context={"day": self.engine.now()})
        validate_plan(plan.steps, self.registry, frozenset(), self.engine.policy["max_steps_per_job"])
        steps = []
        for st in plan.steps:
            cap = self.registry.get(st["capability"])
            inp = st.get("inputs") if isinstance(st.get("inputs"), dict) else {}
            d = self.engine.policy.evaluate(cap, inp)
            steps.append({"id": st["id"], "capability": cap.name, "rationale": st["rationale"], "depends_on": st.get("depends_on", []),
                          "reversibility": cap.reversibility, "needs_approval": d.require_approval,
                          "approver": self.engine.policy["ladder"][d.level] if d.require_approval else None,
                          "approval_reason": d.reason if d.require_approval else None,
                          "waits_for_reply": bool(st.get("wait_for"))})
        note = ("Macro steps (for example one email per vendor) expand into more steps once their inputs are known; "
                "every email still needs approval.") if any(c["capability"].startswith("plan.") for c in steps) else None
        return {"goal": goal, "planner": plan.meta, "steps": steps, "note": note,
                "irreversible_steps": sum(1 for c in steps if c["reversibility"] == "irreversible")}

    def select_job(self, job_id):
        if not any(j["id"] == job_id for j in self.engine.jobs()):
            raise KeyError(job_id)
        self.job_id = job_id

    def status(self):
        if not self.job_id:
            return None
        return self.engine.snapshot(self.job_id)["job"]["status"]

    # ---- driving the loop ----
    def _delegate_pass(self):
        acted = False
        for it in self.engine.inbox():
            d = self.delegate.decide(it)
            if not d:
                continue
            action, note = d
            by = f"delegate:{it['role']} (simulated)"
            if it["kind"] == "approval":
                (self.engine.approve if action == "approve" else self.engine.reject)(it["id"], by, note)
            else:
                self.engine.resolve(it["id"], by, action, note)
            acted = True
        return acted

    def cycle(self, use_delegate=False):
        self.env.step(self.engine)
        changed = self.engine.tick()
        if use_delegate:
            changed |= self._delegate_pass()
        return changed

    def step(self, days=0.0, use_delegate=False):
        if days:
            self.engine.advance(days)
        for _ in range(20):
            if not self.cycle(use_delegate):
                break

    def autopilot(self, max_days=30, use_delegate=True, step_days=0.5, max_iters=4000):
        t0, iters = time.time(), 0
        while iters < max_iters:
            iters += 1
            try:
                changed = self.cycle(use_delegate)
            except SimulatedCrash:
                self.crashes += 1
                self.restart()
                continue
            if self.status() in TERMINAL:
                break
            if changed:
                continue
            pending_world = self.env.future_events() or self.engine.reminders(self.job_id)
            if self.engine.inbox() and (not use_delegate or not pending_world):
                break    # blocked on a person (or nothing else can happen): hand back
            if self.engine.now() >= max_days or (not pending_world and not self.engine.inbox()):
                break
            self.engine.advance(step_days)
        return {"status": self.status(), "day": self.engine.now(), "wall_s": round(time.time() - t0, 2), "iterations": iters}

    # ---- read models ----
    def metrics(self):
        tl = self.engine.ledger.timeline()
        kinds = {}
        for e in tl:
            kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
        sent = self.mailbox.sent
        per_vendor = {}
        for m in sent:
            per_vendor[m["to"]] = per_vendor.get(m["to"], 0) + 1
        ok, bad = self.engine.ledger.verify()
        return {"emails_sent": len(sent), "emails_per_vendor": per_vendor,
                "duplicate_sends": len(sent) - len({m["key"] for m in sent}),
                "approvals_requested": kinds.get("approval_requested", 0), "approvals_granted": kinds.get("approval_granted", 0),
                "escalations": kinds.get("escalation_requested", 0), "escalated_up_ladder": kinds.get("escalated_up", 0),
                "dedup_hits": kinds.get("dedup_hit", 0), "effects_recovered_after_crash": kinds.get("effect_recovered", 0),
                "crashes_survived": self.crashes, "tool_retries": kinds.get("tool_failed_will_retry", 0),
                "injections_quarantined": sum(1 for e in tl if e["kind"] == "escalation_requested" and "Suspicious" in e["data"].get("reason", "")),
                "duplicate_events_ignored": kinds.get("duplicate_event_ignored", 0),
                "late_replies_recovered": kinds.get("late_reply_resolved_escalation", 0),
                "plan_patches": kinds.get("plan_patched", 0), "ledger_entries": len(tl), "ledger_intact": ok,
                "steps_blocked": kinds.get("step_blocked", 0), "pos_created": sum(1 for p in self.store.load("purchase_orders.json") if p.get("idem_key"))}

    def state(self, job_id=None):
        jid = job_id or self.job_id
        sent = self.mailbox.sent
        mine = [m for m in sent if m["job_id"] == jid] if jid else sent
        out = {"day": self.engine.now(), "job_id": jid, "jobs": self.engine.jobs(),
               "scenario": {k: self.scenario.get(k) for k in ("id", "title", "goal")},
               "metrics": self.metrics(), "llm": self.llm.usage(), "capabilities": self.registry.manifest(),
               "emails": mine[-25:], "inbox_all": self.engine.inbox(),
               "ledger": self.engine.ledger.timeline()[-600:], "crash_armed": sorted(self.crash_steps)}
        if jid:
            out["snapshot"] = self.engine.snapshot(jid)
        return out
