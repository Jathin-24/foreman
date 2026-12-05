"""The reconciliation engine: the 'digital project engineer'.

The LLM only proposes plans. This engine decides what runs, enforces policy, remembers everything
in SQLite, and never repeats an irreversible action (write-ahead intents + effect lookup).
"""
import json
from dataclasses import dataclass, field
from typing import Any

from .db import connect, tx
from .ledger import Ledger
from .plan import validate_plan
from .policy import Policy
from .registry import FatalToolError, PlanError, Registry, ToolError
from .safety import scan

SETTLED = ("done", "skipped", "escalated", "rejected", "blocked")
OK_TERMINAL = ("done", "skipped")


class PermissionDenied(Exception):
    """The acting person's role is below what the policy requires for this item."""


class SimulatedCrash(BaseException):
    """Raised by test hooks to emulate the process being killed mid-step."""


@dataclass
class Ctx:
    key: str
    now: float
    job_id: str
    step_id: str
    engine: Any = field(default=None, repr=False)

    def memory(self):
        return self.engine.recall(self.job_id)

    def results(self):
        return self.engine.step_results(self.job_id)


class Engine:
    def __init__(self, db_path: str, registry: Registry, policy: Policy = None, hooks: dict = None):
        self.con = connect(db_path)
        self.registry, self.policy, self.hooks = registry, policy or Policy(), hooks or {}
        if not self.con.execute("SELECT 1 FROM meta WHERE key='now'").fetchone():
            self.con.execute("INSERT INTO meta VALUES ('now','0.0')")
        self.ledger = Ledger(self.con, self.now)

    # ---------- clock ----------
    def now(self) -> float:
        return float(self.con.execute("SELECT value FROM meta WHERE key='now'").fetchone()["value"])

    def advance(self, days: float):
        with tx(self.con):
            self.con.execute("UPDATE meta SET value=? WHERE key='now'", (str(self.now() + days),))
            self.ledger.append(None, "clock_advanced", {"to_day": self.now()})

    # ---------- jobs & plans ----------
    def submit_job(self, goal, steps, job_id=None, meta=None):
        with tx(self.con):
            n = self.con.execute("SELECT COUNT(*) c FROM jobs").fetchone()["c"]
            job_id = job_id or f"job-{n + 1}"
            self._validate(steps, set())
            self.con.execute("INSERT INTO jobs VALUES (?,?,?,?,?)",
                             (job_id, goal, "running", self.now(), json.dumps(meta or {})))
            for s in steps:
                self._insert_step(job_id, s)
            self.ledger.append(job_id, "job_submitted", {"goal": goal, "plan": steps, "planner": meta or {}})
        return job_id

    def _validate(self, steps, existing):
        validate_plan(steps, self.registry, existing, self.policy["max_steps_per_job"])

    def _insert_step(self, job_id, s):
        self.con.execute(
            "INSERT INTO steps(job_id,id,capability,inputs,depends_on,idem_key,wait_for,rationale,status,cond,run_when) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (job_id, s["id"], s["capability"], json.dumps(s.get("inputs", {})),
             json.dumps(s.get("depends_on", [])), s.get("idempotency_key") or f"{job_id}:{s['id']}",
             json.dumps(s["wait_for"]) if s.get("wait_for") else None, s["rationale"], "pending",
             json.dumps(s["if"]) if s.get("if") else None, s.get("run_when")))

    def cancel(self, job_id, by, note=""):
        with tx(self.con):
            self.con.execute("UPDATE steps SET status='skipped' WHERE job_id=? AND status IN "
                             "('pending','awaiting_approval','waiting_event','escalated')", (job_id,))
            self.con.execute("UPDATE human_items SET status='resolved',decided_by=?,note='job cancelled' "
                             "WHERE job_id=? AND status='pending'", (by, job_id))
            self.con.execute("UPDATE jobs SET status='cancelled' WHERE id=?", (job_id,))
            self.ledger.append(job_id, "job_cancelled", {"by": by, "note": note})

    # ---------- memory, reminders, results ----------
    def remember(self, job_id, key, value, source):
        self.con.execute("INSERT OR REPLACE INTO memory VALUES (?,?,?,?,?)",
                         (job_id, key, json.dumps(value), source, self.now()))

    def recall(self, job_id, key=None):
        if key:
            r = self.con.execute("SELECT value FROM memory WHERE job_id=? AND key=?", (job_id, key)).fetchone()
            return json.loads(r["value"]) if r else None
        return {r["key"]: json.loads(r["value"]) for r in
                self.con.execute("SELECT key,value FROM memory WHERE job_id=?", (job_id,))}

    def step_results(self, job_id):
        return {r["id"]: json.loads(r["result"]) for r in
                self.con.execute("SELECT id,result FROM steps WHERE job_id=? AND result IS NOT NULL", (job_id,))}

    def step_details(self, job_id):
        return [{"id": r["id"], "capability": r["capability"], "status": r["status"],
                 "result": json.loads(r["result"]) if r["result"] else None, "inputs": json.loads(r["inputs"])}
                for r in self.con.execute("SELECT id,capability,status,result,inputs FROM steps WHERE job_id=? ORDER BY rowid", (job_id,))]

    def remind(self, job_id, in_days, note, step_id=None):
        with tx(self.con):
            self.con.execute("INSERT INTO reminders(job_id,step_id,due_at,kind,note) VALUES (?,?,?,?,?)",
                             (job_id, step_id, self.now() + in_days, "note", note))
            self.ledger.append(job_id, "reminder_set", {"in_days": in_days, "note": note})

    def reminders(self, job_id):
        return [dict(r) for r in self.con.execute(
            "SELECT step_id,due_at,kind,note FROM reminders WHERE job_id=? AND fired=0 ORDER BY due_at", (job_id,))]

    def deliver_event(self, job_id, kind, data):
        """An inbound message or signal from the outside world (e.g., a vendor reply)."""
        data = dict(data)
        flags = scan(data.get("text", ""))
        if flags:
            data["_flags"] = flags
        msg_id = data.get("message_id")
        with tx(self.con):
            if msg_id and self.con.execute("SELECT 1 FROM events WHERE job_id=? AND msg_id=?", (job_id, msg_id)).fetchone():
                self.ledger.append(job_id, "duplicate_event_ignored", {"message_id": msg_id})
                return False
            self.con.execute("INSERT INTO events(ts,job_id,kind,data,msg_id) VALUES (?,?,?,?,?)",
                             (self.now(), job_id, kind, json.dumps(data), msg_id))
            self.ledger.append(job_id, "event_received", {"kind": kind, "from": data.get("from"),
                                                          "message_id": msg_id, "flags": flags})
        return True

    # ---------- humans ----------
    def _open_item(self, job_id, step_id, kind, level, reason, detail=None, payload=None):
        self.con.execute("INSERT INTO human_items(job_id,step_id,kind,level,reason,status,created_at,detail,payload) "
                         "VALUES (?,?,?,?,?,?,?,?,?)",
                         (job_id, step_id, kind, level, reason, "pending", self.now(), detail, json.dumps(payload) if payload else None))
        self._mark_report_stale(job_id)     # a report written earlier must show the new "needs a person" item
        self.ledger.append(job_id, f"{kind}_requested",
                           {"step": step_id, "level": level, "role": self.policy["ladder"][level], "reason": reason})

    def _escalate_step(self, job_id, step_id, reason):
        self.con.execute("UPDATE steps SET status='escalated' WHERE job_id=? AND id=?", (job_id, step_id))
        self._open_item(job_id, step_id, "escalation", 0, reason)

    def inbox(self, role=None):
        rows = self.con.execute("SELECT * FROM human_items WHERE status='pending' ORDER BY id").fetchall()
        out = [dict(r, role=self.policy["ladder"][r["level"]], payload=json.loads(r["payload"]) if r["payload"] else None) for r in rows]
        return [r for r in out if role in (None, r["role"])]

    def _item(self, item_id, kind):
        r = self.con.execute("SELECT * FROM human_items WHERE id=?", (item_id,)).fetchone()
        if not r or r["status"] != "pending" or r["kind"] != kind:
            raise ValueError(f"item {item_id} is not a pending {kind}")
        return r

    def _check_role(self, item, role):
        """role=None is the trusted internal path (tests, simulated delegate). Real callers always pass a role."""
        if role is None:
            return
        ladder = self.policy["ladder"]
        if role not in ladder:
            raise PermissionDenied(f"unknown role '{role}'")
        if ladder.index(role) < item["level"]:
            raise PermissionDenied(f"this needs {ladder[item['level']].replace('_', ' ')} or above; you are acting as {role.replace('_', ' ')}")

    def _mark_report_stale(self, job_id):
        if self.con.execute("SELECT 1 FROM steps WHERE job_id=? AND capability='report.compose' AND status='done'", (job_id,)).fetchone():
            self.con.execute("INSERT OR REPLACE INTO meta VALUES (?, '1')", (f"report_stale:{job_id}",))

    def approve(self, item_id, by, note="", role=None, edits=None):
        """Approve a pending approval. `edits` ({"subject":..., "body":...}) lets the approver fix an email before it goes out;
        what was sent is what the approver saw, and both versions are in the audit log."""
        with tx(self.con):
            r = self._item(item_id, "approval")
            self._check_role(r, role)
            if edits:
                st = self.con.execute("SELECT * FROM steps WHERE job_id=? AND id=?", (r["job_id"], r["step_id"])).fetchone()
                if not st or st["capability"] != "mailbox.send":
                    raise ValueError("only emails can be edited before approval")
                before = self._resolve(r["job_id"], json.loads(st["inputs"]))
                fields = {k: str(v).strip()[:5000] for k, v in edits.items() if k in ("subject", "body") and str(v).strip()}
                if fields and any(before.get(k) != v for k, v in fields.items()):
                    self.con.execute("UPDATE steps SET inputs=? WHERE job_id=? AND id=?", (json.dumps({**before, **fields}), r["job_id"], r["step_id"]))
                    self.ledger.append(r["job_id"], "approval_edited", {"step": r["step_id"], "by": by, "fields": sorted(fields),
                                                                         "before": {k: before.get(k) for k in fields}, "after": fields})
            self.con.execute("UPDATE human_items SET status='approved',decided_by=?,decided_at=?,note=? WHERE id=?",
                             (by, self.now(), note, item_id))
            self.con.execute("UPDATE steps SET approved=1,status='pending' WHERE job_id=? AND id=? AND status='awaiting_approval'",
                             (r["job_id"], r["step_id"]))
            self.ledger.append(r["job_id"], "approval_granted", {"step": r["step_id"], "by": by, "role": role, "note": note})
            self._mark_report_stale(r["job_id"])

    def reject(self, item_id, by, note="", role=None):
        with tx(self.con):
            r = self._item(item_id, "approval")
            self._check_role(r, role)
            self.con.execute("UPDATE human_items SET status='rejected',decided_by=?,decided_at=?,note=? WHERE id=?",
                             (by, self.now(), note, item_id))
            self.con.execute("UPDATE steps SET status='rejected' WHERE job_id=? AND id=?", (r["job_id"], r["step_id"]))
            self.ledger.append(r["job_id"], "approval_rejected", {"step": r["step_id"], "by": by, "role": role, "note": note})
            self._mark_report_stale(r["job_id"])

    def resolve(self, item_id, by, action, note="", role=None):
        """Human answer to an escalation: retry | accept | skip | abort."""
        new = {"retry": "pending", "accept": "done", "skip": "skipped", "abort": "rejected"}[action]
        with tx(self.con):
            r = self._item(item_id, "escalation")
            self._check_role(r, role)
            self.con.execute("UPDATE human_items SET status='resolved',decided_by=?,decided_at=?,note=? WHERE id=?",
                             (by, self.now(), f"{action}: {note}", item_id))
            if r["step_id"]:
                self.con.execute("UPDATE steps SET status=?,attempts=0,next_attempt_at=0 WHERE job_id=? AND id=?",
                                 (new, r["job_id"], r["step_id"]))
                if action == "retry":  # the human asserts the earlier attempt did not take effect
                    self.con.execute("UPDATE intents SET status='retryable' WHERE job_id=? AND step_id=? AND status='intended'",
                                     (r["job_id"], r["step_id"]))
            self.ledger.append(r["job_id"], "escalation_resolved", {"step": r["step_id"], "by": by, "role": role, "action": action})
            self._mark_report_stale(r["job_id"])

    # ---------- the loop ----------
    def tick(self) -> bool:
        """One reconciliation pass. Safe to call repeatedly and after any restart. Returns True if anything changed."""
        before = self.con.execute("SELECT COALESCE(MAX(seq),0) m FROM ledger").fetchone()["m"]
        self._process_events()          # a reply arriving at the deadline counts as on time: events before reminders
        self._fire_reminders()
        self._escalate_stale_items()
        for _ in range(100):
            progressed = self._process_events()
            rows = self.con.execute("SELECT * FROM steps WHERE status IN ('pending','awaiting_approval') "
                                    "ORDER BY job_id,rowid").fetchall()
            for st in rows:
                st = self.con.execute("SELECT * FROM steps WHERE job_id=? AND id=?", (st["job_id"], st["id"])).fetchone()
                if st["status"] not in ("pending", "awaiting_approval"):
                    continue   # changed earlier in this pass; always act on the freshest row (deps can be rewired by add_deps)
                if st["run_when"] != "settled" and self._dep_dead(st):
                    with tx(self.con):
                        self.con.execute("UPDATE steps SET status='blocked' WHERE job_id=? AND id=?", (st["job_id"], st["id"]))
                        self.ledger.append(st["job_id"], "step_blocked", {"step": st["id"], "reason": "a dependency was rejected"})
                    progressed = True
                    continue
                if self._deps_ready(st) and st["next_attempt_at"] <= self.now():
                    progressed |= self._advance(dict(st))
            if not progressed:
                break
        self._refresh_reports()
        self._update_jobs()
        return self.con.execute("SELECT COALESCE(MAX(seq),0) m FROM ledger").fetchone()["m"] != before

    def _refresh_reports(self):
        """A report is a snapshot. When something it describes changes afterwards (late reply, a person's decision),
        rebuild it so nobody reads a stale picture. Earlier text is not lost: the ledger records every refresh."""
        for m in self.con.execute("SELECT key FROM meta WHERE key LIKE 'report_stale:%'").fetchall():
            job = m["key"].split(":", 1)[1]
            st = self.con.execute("SELECT * FROM steps WHERE job_id=? AND capability='report.compose' AND status='done' "
                                  "ORDER BY rowid DESC LIMIT 1", (job,)).fetchone()
            self.con.execute("DELETE FROM meta WHERE key=?", (m["key"],))
            if not st:
                continue
            try:
                prev = json.loads(st["result"])
                res = self.registry.get("report.compose").fn(self._resolve(job, json.loads(st["inputs"])),
                                                              Ctx(f"refresh:{job}", self.now(), job, st["id"], self))
            except Exception as e:  # a failed refresh must never hurt the job; the old report stays
                self.ledger.append(job, "report_refresh_failed", {"step": st["id"], "error": f"{type(e).__name__}: {e}"})
                continue
            res["revision"], res["refreshed_day"] = prev.get("revision", 1) + 1, self.now()
            with tx(self.con):
                self.con.execute("UPDATE steps SET result=? WHERE job_id=? AND id=?", (json.dumps(res), job, st["id"]))
                self.ledger.append(job, "report_refreshed", {"step": st["id"], "revision": res["revision"]})

    def _dep_dead(self, st):
        for d in json.loads(st["depends_on"]):
            r = self.con.execute("SELECT status FROM steps WHERE job_id=? AND id=?", (st["job_id"], d)).fetchone()
            if r and r["status"] in ("rejected", "blocked"):
                return True
        return False

    def _deps_ready(self, st):
        ok = SETTLED if st["run_when"] == "settled" else OK_TERMINAL
        for d in json.loads(st["depends_on"]):
            r = self.con.execute("SELECT status FROM steps WHERE job_id=? AND id=?", (st["job_id"], d)).fetchone()
            if not r or r["status"] not in ok:
                return False
        return True

    def _resolve(self, job_id, v, lenient=False):
        if isinstance(v, str) and v.startswith("$"):
            sid, _, path = v[1:].partition(".")
            r = self.con.execute("SELECT result FROM steps WHERE job_id=? AND id=?", (job_id, sid)).fetchone()
            cur = json.loads(r["result"]) if r and r["result"] else None
            try:
                if cur is None:
                    raise KeyError(sid)
                for p in filter(None, path.split(".")):
                    cur = cur[int(p)] if isinstance(cur, list) else cur[p]
            except (KeyError, IndexError, TypeError, ValueError):
                if lenient:
                    return None
                raise FatalToolError(f"cannot resolve reference {v}: upstream step produced no such field")
            return cur
        if isinstance(v, dict):
            return {k: self._resolve(job_id, x, lenient) for k, x in v.items()}
        if isinstance(v, list):
            return [self._resolve(job_id, x, lenient) for x in v]
        return v

    def _cond_ok(self, job_id, cond):
        """cond is a reference (truthy test), {"not": ref}, {"eq": [ref, value]} or {"in": [ref, [values]]}.
        An unresolved reference is None, so eq/in against a real value are False (never 'accidentally true')."""
        if isinstance(cond, dict):
            if "not" in cond:
                return not self._resolve(job_id, cond["not"], lenient=True)
            if "eq" in cond:
                return self._resolve(job_id, cond["eq"][0], lenient=True) == cond["eq"][1]
            if "in" in cond:
                return self._resolve(job_id, cond["in"][0], lenient=True) in cond["in"][1]
        return bool(self._resolve(job_id, cond, lenient=True))

    def _advance(self, st):
        job, sid = st["job_id"], st["id"]
        cap = self.registry.get(st["capability"])
        if st["status"] == "awaiting_approval":
            return False  # waiting on a human; approve()/reject() change the status
        if st["cond"] and not self._cond_ok(job, json.loads(st["cond"])):
            with tx(self.con):
                self.con.execute("UPDATE steps SET status='skipped' WHERE job_id=? AND id=?", (job, sid))
                self.ledger.append(job, "step_skipped_condition", {"step": sid, "condition": json.loads(st["cond"])})
            return True
        try:
            inputs = self._resolve(job, json.loads(st["inputs"]))
        except FatalToolError as e:
            with tx(self.con):
                self._escalate_step(job, sid, f"{st['capability']}: {e}")
            return True
        if not st["approved"]:
            d = self.policy.evaluate(cap, inputs)
            if d.require_approval:
                with tx(self.con):
                    self.con.execute("UPDATE steps SET status='awaiting_approval' WHERE job_id=? AND id=?", (job, sid))
                    what = cap.describe(inputs) if cap.describe else f"Run {cap.name}"
                    detail = inputs.get("body") if isinstance(inputs, dict) and inputs.get("body") else json.dumps(inputs, indent=1)
                    payload = {"capability": cap.name, "reversibility": cap.reversibility, "policy": d.reason}
                    if cap.name == "mailbox.send" and isinstance(inputs, dict):
                        payload.update(to=inputs.get("to"), editable={"subject": inputs.get("subject", ""), "body": inputs.get("body", "")})
                    self._open_item(job, sid, "approval", d.level,
                                    f"{what}. Why: {st['rationale']} [{d.reason}; {cap.name}]", detail[:2500], payload)
                return True
        return self._execute(st, cap, inputs)

    def _execute(self, st, cap, inputs):
        job, key = st["job_id"], st["idem_key"]
        intent = self.con.execute("SELECT * FROM intents WHERE idem_key=?", (key,)).fetchone()
        if intent and intent["status"] == "done":
            self.ledger.append(job, "dedup_hit", {"step": st["id"], "key": key})
            self._complete(st, json.loads(intent["result"]))
            return True
        if intent is None:
            with tx(self.con):
                self.con.execute("INSERT INTO intents VALUES (?,?,?,?,?,?,?)",
                                 (key, job, st["id"], cap.name, "intended", None, self.now()))
                self.ledger.append(job, "intent", {"step": st["id"], "capability": cap.name, "inputs": inputs})
        elif intent["status"] == "intended":  # an earlier run died between 'intent' and 'result'
            prior = cap.lookup(key) if cap.lookup else None
            if prior is not None:
                self.ledger.append(job, "effect_recovered", {"step": st["id"], "key": key})
                self._record(key, prior)
                self._complete(st, prior)
                return True
            if cap.reversibility == "irreversible" and not cap.lookup:
                with tx(self.con):
                    self._escalate_step(job, st["id"], f"Unknown outcome: {cap.name} may or may not have run before a "
                                        "crash and cannot be verified. Check the external system, then retry or accept.")
                return True
        else:  # 'retryable'
            self.con.execute("UPDATE intents SET status='intended' WHERE idem_key=?", (key,))
        try:
            result = cap.fn(inputs, Ctx(key, self.now(), job, st["id"], self))
        except ToolError as e:
            self.con.execute("UPDATE intents SET status='retryable' WHERE idem_key=?", (key,))
            return self._failed(st, str(e))
        except FatalToolError as e:
            self.con.execute("UPDATE intents SET status='retryable' WHERE idem_key=?", (key,))
            with tx(self.con):
                self._escalate_step(job, st["id"], f"{cap.name} refused: {e}")
            return True
        except Exception as e:  # a bug or surprise inside a tool must never take the agent down
            self.con.execute("UPDATE intents SET status='retryable' WHERE idem_key=?", (key,))
            return self._failed(st, f"unexpected {type(e).__name__}: {e}")
        if self.hooks.get("after_effect"):
            self.hooks["after_effect"](st["id"])  # tests kill the process here
        self._record(key, result)
        self._complete(st, result)
        return True

    def _record(self, key, result):
        self.con.execute("UPDATE intents SET status='done',result=? WHERE idem_key=?", (json.dumps(result), key))

    def _failed(self, st, err):
        attempts = st["attempts"] + 1
        with tx(self.con):
            if attempts >= self.policy["max_attempts"]:
                self.con.execute("UPDATE steps SET attempts=? WHERE job_id=? AND id=?", (attempts, st["job_id"], st["id"]))
                self._escalate_step(st["job_id"], st["id"], f"{st['capability']} failed {attempts} times: {err}")
            else:
                wait = self.policy["backoff_days"] * 2 ** (attempts - 1)
                self.con.execute("UPDATE steps SET attempts=?,next_attempt_at=? WHERE job_id=? AND id=?",
                                 (attempts, self.now() + wait, st["job_id"], st["id"]))
                self.ledger.append(st["job_id"], "tool_failed_will_retry",
                                   {"step": st["id"], "error": err, "retry_in_days": wait})
        return True

    def _complete(self, st, result):
        job, sid = st["job_id"], st["id"]
        wf = json.loads(st["wait_for"]) if st["wait_for"] else None
        conf = result.get("confidence") if isinstance(result, dict) else None
        with tx(self.con):
            self.con.execute("UPDATE steps SET result=?,approved=1 WHERE job_id=? AND id=?",
                             (json.dumps(result), job, sid))
            for k, v in (result.get("facts") or {}).items():
                self.remember(job, k, v, f"step:{sid}")
            if result.get("add_deps"):  # let this step make later steps wait for the work it spawned
                for target, extra in result["add_deps"].items():
                    r = self.con.execute("SELECT depends_on FROM steps WHERE job_id=? AND id=?", (job, target)).fetchone()
                    if r:
                        deps = sorted(set(json.loads(r["depends_on"])) | set(extra))
                        self.con.execute("UPDATE steps SET depends_on=? WHERE job_id=? AND id=?", (json.dumps(deps), job, target))
            if result.get("spawn_steps"):
                spawn = result["spawn_steps"]
                for s in spawn:
                    s.setdefault("depends_on", [sid])
                try:
                    self._validate(spawn, {r["id"] for r in self.con.execute("SELECT id FROM steps WHERE job_id=?", (job,))})
                except PlanError as e:   # a bad expansion must never crash the agent: stop and ask a person
                    self._escalate_step(job, sid, f"Plan expansion rejected: {e}")
                    return
                for s in spawn:
                    self._insert_step(job, s)
                self.ledger.append(job, "plan_patched", {"parent": sid, "added": [s["id"] for s in spawn]})
            if result.get("escalate"):
                self._escalate_step(job, sid, result["escalate"])
                return
            if conf is not None and conf < self.policy["min_confidence"]:
                self._escalate_step(job, sid, f"Low confidence ({conf}) from {st['capability']}; a person should review")
                return
            if wf:
                wf = self._resolve(job, wf, lenient=True)          # e.g. match {"from": "$decide.output.award.vendor_id"}
                if any(v is None for v in (wf.get("match") or {}).values()):
                    self._escalate_step(job, sid, f"Cannot tell whose reply to wait for in step {sid} (unresolved reference)")
                    return
                self.con.execute("UPDATE steps SET wait_for=? WHERE job_id=? AND id=?", (json.dumps(wf), job, sid))
                self.con.execute("UPDATE steps SET status='waiting_event' WHERE job_id=? AND id=?", (job, sid))
                self.con.execute("INSERT INTO reminders(job_id,step_id,due_at,kind,note) VALUES (?,?,?,?,?)",
                                 (job, sid, self.now() + wf.get("deadline_days", 3), "deadline", wf["event"]))
                self.ledger.append(job, "waiting_for", {"step": sid, "event": wf["event"], "match": wf.get("match")})
                return
            self.con.execute("UPDATE steps SET status='done' WHERE job_id=? AND id=?", (job, sid))
            self.ledger.append(job, "step_done", {"step": sid, "capability": st["capability"],
                                                   "sources": result.get("sources", []), "confidence": conf})

    # ---------- time & inbox handling ----------
    def _finish_with_reply(self, st, ev, data, how):
        job = st["job_id"]
        r = self.con.execute("SELECT result FROM steps WHERE job_id=? AND id=?", (job, st["id"])).fetchone()
        res = json.loads(r["result"]) if r and r["result"] else {}
        res["reply"] = {k: v for k, v in data.items() if k != "text"} | {"text": data.get("text", "")}
        self.con.execute("UPDATE steps SET status='done',result=? WHERE job_id=? AND id=?", (json.dumps(res), job, st["id"]))
        self.con.execute("UPDATE reminders SET fired=2 WHERE job_id=? AND step_id=? AND kind='deadline'", (job, st["id"]))
        self.remember(job, f"{st['id']}.reply", data, f"event:{ev['id']}")
        self.con.execute("UPDATE events SET consumed=1 WHERE id=?", (ev["id"],))
        self.ledger.append(job, how, {"step": st["id"], "event": ev["id"]})

    def _process_events(self) -> bool:
        consumed_any = False
        for ev in self.con.execute("SELECT * FROM events WHERE consumed=0 ORDER BY id").fetchall():
            data, job = json.loads(ev["data"]), ev["job_id"]
            with tx(self.con):
                if data.get("_flags"):  # quarantine: never matched to steps, never read by the planner
                    self.con.execute("UPDATE events SET consumed=1 WHERE id=?", (ev["id"],))
                    self._open_item(job, None, "escalation", 0,
                                    f"Suspicious message from {data.get('from')} quarantined ({', '.join(data['_flags'])}). "
                                    "It was NOT acted on. A person should review it.")
                    continue
                cands = []
                for st in self.con.execute("SELECT * FROM steps WHERE job_id=? AND wait_for IS NOT NULL", (job,)):
                    wf = json.loads(st["wait_for"])
                    if wf["event"] == ev["kind"] and all(data.get(k) == v for k, v in wf.get("match", {}).items()):
                        cands.append(st)
                by = {s: [c for c in cands if c["status"] == s] for s in ("waiting_event", "escalated", "done", "pending", "awaiting_approval")}
                if by["waiting_event"]:
                    self._finish_with_reply(by["waiting_event"][0], ev, data, "event_matched")
                elif by["escalated"]:  # the vendor answered after we gave up waiting
                    st = by["escalated"][0]
                    self._finish_with_reply(st, ev, data, "late_reply_resolved_escalation")
                    self._mark_report_stale(job)
                    self.con.execute("UPDATE human_items SET status='resolved',decided_by='agent',decided_at=?,"
                                     "note='resolved: reply arrived after deadline' WHERE job_id=? AND step_id=? AND status='pending'",
                                     (self.now(), job, st["id"]))
                elif by["done"]:
                    self.remember(job, f"{by['done'][0]['id']}.late_reply", data, f"event:{ev['id']}")
                    self.con.execute("UPDATE events SET consumed=1 WHERE id=?", (ev["id"],))
                    self.ledger.append(job, "late_reply_attached", {"step": by["done"][0]["id"], "event": ev["id"]})
                    self._mark_report_stale(job)
                elif by["pending"] or by["awaiting_approval"]:
                    continue  # the reply beat our own send being recorded; keep it for later
                else:
                    self.con.execute("UPDATE events SET consumed=1 WHERE id=?", (ev["id"],))
                    self._open_item(job, None, "escalation", 0,
                                    f"Unexpected {ev['kind']} from {data.get('from')}: {str(data.get('text', ''))[:160]}")
            if self.con.execute("SELECT consumed FROM events WHERE id=?", (ev["id"],)).fetchone()["consumed"]:
                consumed_any = True
        return consumed_any

    def _fire_reminders(self):
        for r in self.con.execute("SELECT * FROM reminders WHERE fired=0 AND due_at<=?", (self.now(),)).fetchall():
            with tx(self.con):
                self.con.execute("UPDATE reminders SET fired=1 WHERE id=?", (r["id"],))
                if r["kind"] == "deadline":
                    st = self.con.execute("SELECT * FROM steps WHERE job_id=? AND id=?", (r["job_id"], r["step_id"])).fetchone()
                    if st and st["status"] == "waiting_event":
                        self._escalate_step(r["job_id"], r["step_id"],
                                            f"Deadline passed with no '{r['note']}' for step {r['step_id']}")
                else:
                    self.ledger.append(r["job_id"], "reminder_fired", {"note": r["note"]})

    def _escalate_stale_items(self):
        top = len(self.policy["ladder"]) - 1
        for it in self.con.execute("SELECT * FROM human_items WHERE status='pending'").fetchall():
            if it["level"] < top and self.now() - it["created_at"] >= self.policy["escalate_after_days"]:
                with tx(self.con):
                    self.con.execute("UPDATE human_items SET status='escalated' WHERE id=?", (it["id"],))
                    self.con.execute("INSERT INTO human_items(job_id,step_id,kind,level,reason,status,created_at,detail) "
                                     "VALUES (?,?,?,?,?,?,?,?)",
                                     (it["job_id"], it["step_id"], it["kind"], it["level"] + 1,
                                      f"Unanswered by {self.policy['ladder'][it['level']]}: {it['reason']}", "pending", self.now(), it["detail"]))
                    self.ledger.append(it["job_id"], "escalated_up", {
                        "from": self.policy["ladder"][it["level"]], "to": self.policy["ladder"][it["level"] + 1]})

    def _update_jobs(self):
        for j in self.con.execute("SELECT id FROM jobs WHERE status NOT IN ('done','halted','cancelled')").fetchall():
            sts = {r["status"] for r in self.con.execute("SELECT status FROM steps WHERE job_id=?", (j["id"],))}
            new = ("halted" if "rejected" in sts else "needs_human" if "escalated" in sts
                   else "done" if sts <= {"done", "skipped"} else "running")
            self.con.execute("UPDATE jobs SET status=? WHERE id=?", (new, j["id"]))

    # ---------- read model for the UI / API ----------
    def jobs(self):
        out = []
        for r in self.con.execute("SELECT id,goal,status,created_at FROM jobs ORDER BY rowid"):
            d = dict(r)
            c = self.con.execute("SELECT COUNT(*) n, SUM(status IN ('done','skipped')) done FROM steps WHERE job_id=?", (r["id"],)).fetchone()
            d.update(steps_total=c["n"], steps_done=c["done"] or 0,
                     waiting_on_you=self.con.execute("SELECT COUNT(*) n FROM human_items WHERE job_id=? AND status='pending'", (r["id"],)).fetchone()["n"])
            out.append(d)
        return out

    def final_report(self, job_id):
        for r in self.con.execute("SELECT result FROM steps WHERE job_id=? AND capability='report.compose' "
                                  "AND result IS NOT NULL ORDER BY rowid DESC", (job_id,)):
            return json.loads(r["result"])
        return None

    def snapshot(self, job_id):
        row = self.con.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        job = dict(row)
        job["meta"] = json.loads(job.get("meta") or "{}")
        steps = []
        for r in self.con.execute("SELECT id,capability,status,attempts,rationale,depends_on,wait_for,result FROM steps "
                                  "WHERE job_id=? ORDER BY rowid", (job_id,)):
            d = dict(r)
            res = json.loads(d.pop("result")) if r["result"] else None
            d["depends_on"] = json.loads(d["depends_on"])
            d["wait_for"] = json.loads(d["wait_for"]) if d["wait_for"] else None
            d["confidence"] = res.get("confidence") if isinstance(res, dict) else None
            d["sources"] = (res.get("sources") or [])[:12] if isinstance(res, dict) else []
            steps.append(d)
        order, placed, byid = [], set(), {x["id"]: x for x in steps}
        def place(x):                      # dependency order, original order as tie-breaker
            if x["id"] in placed:
                return
            placed.add(x["id"])
            for d in x["depends_on"]:
                if d in byid:
                    place(byid[d])
            order.append(x)
        for x in steps:
            place(x)
        steps = order
        return {"job": job, "day": self.now(), "steps": steps,
                "inbox": [i for i in self.inbox() if i["job_id"] == job_id],
                "memory": self.recall(job_id), "reminders": self.reminders(job_id),
                "report": self.final_report(job_id)}
