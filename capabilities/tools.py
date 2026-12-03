"""Tool capabilities: mailbox, submittal log, PO system, schedule (CPM), document search, vendor directory."""
import math
import re

from core.dates import to_iso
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
        vendor = self.store.vendor(inputs.get("to"))
        if not vendor:   # closed world: the agent can only write to people that exist in the directory
            raise FatalToolError(f"unknown recipient '{inputs.get('to')}' (not in vendor directory)")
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
                           "Send an email to a vendor from the directory (never to unknown addresses)", self.lookup,
                           {"to": "vendor id e.g. V-003", "subject": "text", "body": "text", "category": "chase|po|general",
                            "meta": "optional dict"},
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
        rows = [p for p in self.store.load("purchase_orders.json")
                if (not inputs.get("vendor_id") or p["vendor_id"] == inputs["vendor_id"])
                and (inputs.get("include_delivered") or p["status"] != "delivered")]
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

    def lookup(self, key):
        for p in self.store.load("purchase_orders.json"):
            if p.get("idem_key") == key:
                return {"output": p, "sources": [f"po:{p['id']}"], "confidence": 0.95}
        return None

    def capabilities(self):
        return [Capability("po.list", self.list, "read_only", "List open purchase orders", inputs={"vendor_id": "optional"}),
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


class DocSearch:
    def __init__(self, store):
        self.store = store

    def search(self, inputs, ctx):
        q = [t for t in TOKEN.findall(inputs["query"].lower()) if len(t) > 2]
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
