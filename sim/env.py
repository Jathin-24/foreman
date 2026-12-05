"""The simulated outside world: reactive vendors plus scripted chaos (failures, spam, duplicates, late replies).

Vendors react to what the agent actually sends: nothing is pre-scripted to match a specific plan.
State is persisted so the world survives agent restarts.
"""
import json
import os
import re

from core.dates import to_day

ISO = re.compile(r"\d{4}-\d{2}-\d{2}")


def parse_reply(text):
    """Plain-code extraction of structured fields from a vendor email (the LLM never reads inbound text)."""
    m = ISO.search(text or "")
    out = {"promised_iso": None, "promised_day": None}
    if m:
        try:
            out = {"promised_iso": m.group(0), "promised_day": to_day(m.group(0))}
        except ValueError:
            pass
    low = (text or "").lower()
    out["intent"] = "decline" if re.search(r"cannot|unable|will not|refuse", low) else "promise" if out["promised_iso"] else "ack"
    return out


class Environment:
    def __init__(self, path, scenario, store, mailbox):
        self.path, self.sc, self.store, self.mailbox = str(path), scenario or {}, store, mailbox
        self.state = {"scanned": 0, "scheduled": [], "fired": [], "delivered": [], "log": []}
        if os.path.exists(self.path):
            with open(self.path) as f:
                self.state = json.load(f)

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.state, f)
        os.replace(tmp, self.path)

    def future_events(self):
        pend = [s for s in self.state["scheduled"] if s["message_id"] not in self.state["delivered"]]
        script = [i for i, e in enumerate(self.sc.get("events", [])) if i not in self.state["fired"]]
        return bool(pend or script)

    def _deliver(self, engine, job, frm, text, message_id):
        data = {"from": frm, "message_id": message_id, "text": text, "day": engine.now(), **parse_reply(text)}
        ok = engine.deliver_event(job, "reply", data)
        self.state["log"].append({"day": engine.now(), "from": frm, "message_id": message_id, "text": text[:100], "accepted": ok})
        return data

    def step(self, engine):
        now = engine.now()
        jobs = engine.jobs()
        latest = jobs[-1]["id"] if jobs else None
        sent = self.mailbox.sent
        for i in range(self.state["scanned"], len(sent)):               # vendors react to real outbound mail
            m = sent[i]
            vendor = self.store.recipient(m["to"])
            prof = ((vendor or {}).get("sim") or {}).get(m["category"])
            if prof:
                date_for = (vendor.get("eta_iso") if m["category"] == "eta" else vendor.get("promise_iso")) or ""
                text = prof["text"].format(ids=", ".join(m["meta"].get("submittals", [])), promise=date_for,
                                           po=m["meta"].get("po", ""))
                self.state["scheduled"].append({"due": m["day"] + prof["delay"], "job": m["job_id"], "from": m["to"],
                                                "text": text, "message_id": f"in-{i}-{m['to']}"})
        self.state["scanned"] = len(sent)
        for idx, ev in enumerate(self.sc.get("events", [])):             # scripted chaos
            if idx in self.state["fired"] or ev["day"] > now:
                continue
            self.state["fired"].append(idx)
            t = ev["type"]
            if t == "mail_failures":
                self.mailbox.fail_next(ev["count"])
            elif t == "inbound" and latest:
                self._deliver(engine, latest, ev["from"], ev["text"], ev["message_id"])
            elif t == "duplicate_last_reply" and latest:
                last = next((l for l in reversed(self.state["log"]) if l["from"] == ev["from"] and l["accepted"]), None)
                if last:
                    full = next((s for s in self.state["scheduled"] if s["message_id"] == last["message_id"]), None)
                    if full:
                        self._deliver(engine, full["job"], full["from"], full["text"], full["message_id"])
        for s in self.state["scheduled"]:
            if s["message_id"] not in self.state["delivered"] and s["due"] <= now:
                self.state["delivered"].append(s["message_id"])
                self._deliver(engine, s["job"], s["from"], s["text"], s["message_id"])
        self._save()
