import os

from capabilities import build_registry
from capabilities.store import ProjectStore
from capabilities.tools import SimMailbox
from core.engine import Engine
from core.policy import Policy


def build(tmp_path, hooks=None, store=None, mailbox=None, extra=(), policy=None):
    store = store or ProjectStore(os.path.join(str(tmp_path), "state"))
    mb = mailbox or SimMailbox(store)
    reg = build_registry(store, mb)
    for c in extra:
        reg.register(c)
    return Engine(os.path.join(str(tmp_path), "f.db"), reg, Policy(policy), hooks), mb, store


def send_step(sid="s1", key=None, to="V-007", **kw):
    return {"id": sid, "capability": "mailbox.send", "inputs": {"to": to, "subject": "Submittal 14", "body": "x"},
            "rationale": "Submittal 14 is 9 days late", **({"idempotency_key": key} if key else {}), **kw}


def approve_all(e, by="pm"):
    for it in e.inbox():
        if it["kind"] == "approval":
            e.approve(it["id"], by)
