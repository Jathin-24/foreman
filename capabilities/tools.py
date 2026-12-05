"""Tool capabilities: mailbox, submittal log, PO system, schedule (CPM), document search, vendor directory."""
import math
import re

from core.dates import to_day, to_iso
from core.registry import Capability, FatalToolError, ToolError
from .store import ProjectStore


# ---------------- mailbox ----------------
class SimMailbox:
    """Behaves like real email: it does NOT dedupe for us, so engine-level safety is genuinely tested."""

    def __init__(self, store: ProjectStore):
        self.store = store

    def _s(self):
        return self.store.load("mailbox.json", {"sent": [], "fail_next": 0})

    def fail_next(self, n):
        s = self._s()
        s["fail_next"] = s.get("fail_next", 0) + n
        self.store.save("mailbox.json", s)

    @property
    def sent(self):
        return self._s()["sent"]

    def send(self, inputs, ctx):
        s = self._s()
        if s.get("fail_next", 0) > 0:
            s["fail_next"] -= 1
            self.store.save("mailbox.json", s)
            raise ToolError("SMTP timeout (simulated)")
        vendor = self.store.recipient(inputs.get("to"))
        if not vendor:   # closed world: the agent can only write to people that exist in the directory
            raise FatalToolError(f"unknown recipient '{inputs.get('to')}' (not in the project directory)")
        res = {"output": {"message_id": f"msg-{len(s['sent']) + 1}", "to": vendor["id"], "email": vendor["email"],
                          "subject": inputs.get("subject", "")},
               "sources": [f"vendor:{vendor['id']}"]}
        s["sent"].append({"key": ctx.key, "job_id": ctx.job_id, "day": ctx.now, "to": vendor["id"], "email": vendor["email"],
                          "subject": inputs.get("subject", ""), "body": inputs.get("body", ""),
                          "category": inputs.get("category", "general"), "meta": inputs.get("meta", {}), "result": res})
        self.store.save("mailbox.json", s)
        return res

    def lookup(self, key):  # "did this already go out?" - a real adapter would search the Sent folder
        return next((m["result"] for m in self._s()["sent"] if m["key"] == key), None)

    def capabilities(self):
        return [Capability("mailbox.send", self.send, "irreversible",
                           "Send an email to a vendor (V-xxx) or project team contact (T-xxx) from the directory; never to unknown addresses. A person approves every send", self.lookup,
                           {"to": "directory id e.g. V-003 or T-001", "subject": "text", "body": "text",
                            "category": "chase|po|ack|eta|rfi|notice|general", "meta": "optional dict"},
                           describe=lambda i: f"Send an email to {i.get('to')}: \u201c{i.get('subject', '')}\u201d")]


# ---------------- submittal log ----------------
class SubmittalLog:
    OK = ("approved", "approved_as_noted")

    def __init__(self, store):
        self.store = store

    def late(self, inputs, ctx):
        min_days = inputs.get("min_days_late", 7)
        rows = []
        for r in self.store.load("submittals.json"):
            late = ctx.now - r["due_day"]
            if r["status"] not in self.OK and late > min_days:
                rows.append(dict(r, days_late=round(late)))
        rows.sort(key=lambda r: -r["days_late"])
        return {"output": rows, "sources": [f"submittal_log:{r['id']}" for r in rows], "confidence": 0.95}

    def update(self, inputs, ctx):
        rows, found = self.store.load("submittals.json"), False
        for r in rows:
            if r["id"] == inputs["id"]:
                r["status"], found = inputs["status"], True
                r.setdefault("history", []).append({"day": ctx.now, "status": inputs["status"], "note": inputs.get("note", "")})
        if not found:
            raise FatalToolError(f"submittal {inputs['id']} not found in log")
        self.store.save("submittals.json", rows)
        return {"output": {"id": inputs["id"], "status": inputs["status"]}, "sources": [f"submittal_log:{inputs['id']}"]}

    def capabilities(self):
        return [Capability("submittal_log.late", self.late, "read_only", "List submittals overdue by more than N days",
                           inputs={"min_days_late": "number"}),
                Capability("submittal_log.update", self.update, "reversible", "Update a submittal's status in the log",
                           inputs={"id": "SUB-xx", "status": "text", "note": "text"})]


# ---------------- purchase orders ----------------
class POSystem:
    def __init__(self, store):
        self.store = store

    def list(self, inputs, ctx):
        pat = re.compile(inputs["item_match"], re.I) if inputs.get("item_match") else None
        rows = [p for p in self.store.load("purchase_orders.json")
                if (not inputs.get("vendor_id") or p["vendor_id"] == inputs["vendor_id"])
                and (inputs.get("include_delivered") or p["status"] != "delivered")
                and (not inputs.get("unacknowledged") or not p.get("acknowledged"))
                and (pat is None or pat.search(p["item"]))]
        return {"output": rows, "sources": [f"po:{p['id']}" for p in rows], "confidence": 0.95}

    def create(self, inputs, ctx):
        vid, amount = inputs.get("vendor_id"), inputs.get("amount")
        if not self.store.vendor(vid):
            raise FatalToolError(f"unknown vendor '{vid}'")
        if not isinstance(amount, (int, float)) or amount <= 0:
            raise FatalToolError("PO amount must be a positive number")
        check, budget = inputs.get("budget_check_amount", amount), inputs.get("budget")
        if budget and check > budget:
            raise FatalToolError(f"total {check:,.0f} exceeds budget {budget:,.0f}")
        rows = self.store.load("purchase_orders.json")
        n = max(int(p["id"].split("-")[1]) for p in rows) + 1
        po = {"id": f"PO-{n}", "item": inputs["item"], "vendor_id": vid, "order_day": ctx.now, "order_iso": to_iso(ctx.now),
              "amount": amount, "status": "ordered", "idem_key": ctx.key, "activity": inputs.get("activity"),
              "category": inputs.get("category")}
        rows.append(po)
        self.store.save("purchase_orders.json", rows)
        return {"output": po, "sources": [f"po:{po['id']}", f"rfq:{inputs.get('rfq', '-')}"], "confidence": 0.95}

    def _mutate(self, po_id, fn):
        rows = self.store.load("purchase_orders.json")
        po = next((p for p in rows if p["id"] == po_id), None)
        if not po:
            raise FatalToolError(f"purchase order {po_id} not found")
        fn(po)
        self.store.save("purchase_orders.json", rows)
        return po

    def mark_ack(self, inputs, ctx):
        po = self._mutate(inputs["po_id"], lambda p: p.update(acknowledged=True, ack_day=ctx.now))
        return {"output": {"po": po["id"], "acknowledged": True}, "sources": [f"po:{po['id']}"], "confidence": 0.95}

    def update_delivery(self, inputs, ctx):
        """Record a vendor's confirmed ship date. The date must be a real ISO date from the vendor's reply, never invented."""
        iso = inputs.get("promised_iso")
        try:
            day = to_day(iso)
        except (TypeError, ValueError):
            raise FatalToolError(f"'{iso}' is not a valid YYYY-MM-DD delivery date")

        def apply(p):
            p.setdefault("history", []).append({"day": ctx.now, "was": p.get("promised_iso"), "now": iso, "why": inputs.get("reason", "")})
            p.update(promised_iso=iso, promised_day=day)
        po = self._mutate(inputs["po_id"], apply)
        return {"output": {"po": po["id"], "promised_iso": iso}, "sources": [f"po:{po['id']}"], "confidence": 0.9}

    def lookup(self, key):
        for p in self.store.load("purchase_orders.json"):
            if p.get("idem_key") == key:
                return {"output": p, "sources": [f"po:{p['id']}"], "confidence": 0.95}
        return None

    def capabilities(self):
        return [Capability("po.list", self.list, "read_only", "List open purchase orders (optionally only unacknowledged ones, or items matching a regex)",
                           inputs={"vendor_id": "optional", "unacknowledged": "optional true", "item_match": "optional regex on item name"}),
                Capability("po.mark_acknowledged", self.mark_ack, "reversible", "Record that a vendor acknowledged a purchase order",
                           inputs={"po_id": "PO-xxxx"}),
                Capability("po.update_delivery", self.update_delivery, "reversible",
                           "Record a vendor-confirmed delivery date on a purchase order (history is kept)",
                           inputs={"po_id": "PO-xxxx", "promised_iso": "YYYY-MM-DD from a vendor reply", "reason": "text"}),
                Capability("po.create", self.create, "irreversible", "Place a purchase order (commits money)", self.lookup,
                           {"vendor_id": "V-xxx", "item": "text", "amount": "number", "budget": "number",
                            "budget_check_amount": "number", "rfq": "RFQ id"},
                           describe=lambda i: f"Place a purchase order with {i.get('vendor_id')} for {i.get('amount', 0):,.0f} ({i.get('item')})")]


# ---------------- schedule (critical path) ----------------
def cpm(activities):
    """Forward/backward pass. Returns {id: {ES, EF, LS, LF, float}}."""
    acts = {a["id"]: a for a in activities}
    es, ef = {}, {}

    def fwd(i):
        if i not in es:
            es[i] = max([fwd(p) for p in acts[i]["preds"]] + [0])
            ef[i] = es[i] + acts[i]["duration"]
        return ef[i]

    for i in acts:
        fwd(i)
    finish = max(ef.values())
    succs = {i: [j for j in acts if i in acts[j]["preds"]] for i in acts}
    lf, ls = {}, {}

    def bwd(i):
        if i not in lf:
            lf[i] = min([bwd(s) - acts[s]["duration"] for s in succs[i]] + [finish])
            ls[i] = lf[i] - acts[i]["duration"]
        return lf[i]

    for i in acts:
        bwd(i)
    return {i: {"ES": es[i], "EF": ef[i], "LS": ls[i], "LF": lf[i], "float": ls[i] - es[i]} for i in acts}


class Schedule:
    def __init__(self, store):
        self.store = store

    def table(self):
        s = self.store.load("schedule.json")
        c = cpm(s["activities"])
        return [dict(a, **c[a["id"]], ES_iso=to_iso(c[a["id"]]["ES"]), LS_iso=to_iso(c[a["id"]]["LS"])) for a in s["activities"]]

    def query(self, inputs, ctx):
        rows = self.table()
        ids = inputs.get("ids")
        rows = [r for r in rows if not ids or r["id"] in ids]
        return {"output": rows, "sources": [f"schedule:{r['id']}" for r in rows], "confidence": 0.95}

    def capabilities(self):
        return [Capability("schedule.query", self.query, "read_only",
                           "Activities with critical-path dates (early/late start, float)", inputs={"ids": "optional list"})]


# ---------------- document search ----------------
TOKEN = re.compile(r"[a-z0-9]+")
STOP = frozenset("the and for with that this from are was were has have had not but you your our all any can will its into than then them they there their about which when what who how also onto over per via".split())


class DocSearch:
    def __init__(self, store):
        self.store = store

    def search(self, inputs, ctx):
        q = [t for t in TOKEN.findall(inputs["query"].lower()) if len(t) > 2 and t not in STOP]
        docs = self.store.docs()
        n = len(docs)
        df = {t: sum(1 for ls in docs.values() if any(t in TOKEN.findall(l.lower()) for l in ls)) for t in q}
        hits = []
        for fn, lines in docs.items():
            for i, line in enumerate(lines, 1):
                toks = TOKEN.findall(line.lower())
                score = sum(toks.count(t) * math.log(1 + n / (1 + df[t])) for t in q)
                if score > 0:
                    hits.append({"doc": fn, "line": i, "text": line.strip(), "score": round(score, 3),
                                 "source": f"doc:{fn}#L{i}"})
        hits.sort(key=lambda h: -h["score"])
        hits = hits[: inputs.get("k", 5)]
        return {"output": hits, "sources": [h["source"] for h in hits], "confidence": 0.9 if hits else 0.0}

    def capabilities(self):
        return [Capability("doc.search", self.search, "read_only", "Keyword search over project documents (specs, RFQs, notes)",
                           inputs={"query": "text", "k": "number"})]


class VendorDirectory:
    def __init__(self, store):
        self.store = store

    def lookup(self, inputs, ctx):
        v = self.store.vendor(inputs["vendor_id"])
        if not v:
            return {"output": None, "sources": [], "confidence": 0.0, "escalate": f"Vendor {inputs['vendor_id']} is not in the directory"}
        return {"output": {k: v[k] for k in ("id", "name", "trade", "email")}, "sources": [f"vendor:{v['id']}"], "confidence": 0.99}

    def capabilities(self):
        return [Capability("vendor.lookup", self.lookup, "read_only", "Look up a vendor in the closed directory",
                           inputs={"vendor_id": "V-xxx"})]


# ---------------- project directory (people the agent is allowed to write to) ----------------
class Directory:
    def __init__(self, store):
        self.store = store

    def find(self, inputs, ctx):
        role, rid = (inputs.get("role") or "").lower().replace(" ", "_"), inputs.get("id")
        rows = []
        for r in list(self.store.vendors().values()) + list(self.store.contacts().values()):
            kind = "vendor" if r["id"].startswith("V-") else "team"
            r_role = r.get("role") or r.get("trade", "")
            if (rid and r["id"] == rid) or (role and (role in r_role.lower() or r_role.lower() in role)):
                rows.append({"id": r["id"], "name": r["name"], "kind": kind, "role": r_role, "email": r["email"]})
        if not rows:
            return {"output": [], "sources": [], "confidence": 0.0,
                    "escalate": f"No one in the project directory matches {inputs.get('role') or inputs.get('id')}. Add them to the directory or name someone else."}
        return {"output": rows, "sources": [f"directory:{r['id']}" for r in rows], "confidence": 0.95}

    def capabilities(self):
        return [Capability("directory.find", self.find, "read_only",
                           "Find people the agent may write to, by role (architect, engineer_of_record, site_superintendent, owner_representative, or a vendor trade) or by id",
                           inputs={"role": "text, optional", "id": "V-xxx or T-xxx, optional"})]


class Composer:
    """Builds outbound email from structured facts using fixed wording. Every send still needs a person's approval."""
    SIGN = "Thank you,\nAmber, Project Alpha procurement (automated assistant; replies are read by the project team)"
    KINDS = {"rfi": ("RFI", "We are raising a request for information on Project Alpha regarding: {topic}."),
             "notice": ("Notice", "For your information on Project Alpha: {topic}."),
             "request": ("Request", "We need your help on Project Alpha with: {topic}."),
             "followup": ("Follow-up", "Following up on Project Alpha: {topic}.")}

    def __init__(self, store):
        self.store = store

    @staticmethod
    def _clean(t):
        t = re.sub(r"^\s*(?:[-*\u2022]\s+)+", "", str(t).strip())      # source docs are markdown: drop list markers and bold
        return " ".join(t.replace("**", "").split())

    @classmethod
    def _point(cls, p):
        if isinstance(p, dict):
            t = cls._clean(p.get("text", ""))
            return f"{t} ({p['source']})" if t and p.get("source") else t
        return cls._clean(p)

    @staticmethod
    def _relevant(points):
        """doc.search always returns its top-k. Only cite hits that are about the topic: at least half the best hit's score."""
        scored = [p["score"] for p in points if isinstance(p, dict) and isinstance(p.get("score"), (int, float))]
        if not scored or len(scored) != len(points):
            return points
        top = max(scored)
        return [p for p in points if p["score"] >= 0.5 * top]

    def compose(self, inputs, ctx):
        rid, kind = inputs.get("to"), (inputs.get("kind") or "request").lower()
        who = self.store.recipient(rid)
        if not who:
            raise FatalToolError(f"cannot address an email to '{rid}': not in the project directory")
        if kind not in self.KINDS:
            raise FatalToolError(f"unknown email kind '{kind}' (use one of {', '.join(self.KINDS)})")
        topic = " ".join(str(inputs.get("topic") or "").split())[:200]
        if not topic:
            raise FatalToolError("an email needs a topic")
        label, opener = self.KINDS[kind]
        raw_points = self._relevant((inputs.get("points") or [])[:8])
        points = [t for t in (self._point(p) for p in raw_points) if t][:8]
        lines = [f"Hello {who['name'].replace(' (synthetic)', '')},", "", opener.format(topic=topic)]
        if points:
            lines += ["", "Relevant references from our project documents:"] + [f" - {t[:300]}" for t in points]
        if inputs.get("ask"):
            lines += ["", " ".join(str(inputs["ask"]).split())[:500]]
        elif kind in ("rfi", "request", "followup"):
            lines += ["", "Please reply with your response or a firm date (YYYY-MM-DD) by which we can expect one."]
        lines += ["", self.SIGN]
        subject = f"{label}: {topic}"[:120]
        return {"output": {"to": who["id"], "subject": subject, "body": "\n".join(lines), "category": inputs.get("category") or kind,
                           "meta": dict(inputs.get("meta") or {}, kind=kind)},
                "sources": [f"directory:{who['id']}"] + [p["source"] for p in raw_points if isinstance(p, dict) and p.get("source")][:8],
                "confidence": 0.95 if points or inputs.get("ask") else 0.8}

    def capabilities(self):
        return [Capability("mail.compose", self.compose, "read_only",
                           "Compose an email (rfi|notice|request|followup) to a directory contact from a topic and supporting points; feed the output to mailbox.send",
                           inputs={"to": "V-xxx or T-xxx", "kind": "rfi|notice|request|followup", "topic": "short text",
                                   "points": "optional list of strings or doc.search hits", "ask": "optional text"})]
