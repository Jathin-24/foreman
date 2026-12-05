"""ProjectStore: the 'outside world' (project systems) persisted as JSON files in a state dir.

It lives outside the engine's database on purpose: when the agent process dies and restarts, the
vendor mailbox and PO system keep their state, exactly like real external systems.
"""
import json
import os
import shutil

DATA = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "project_alpha")


class ProjectStore:
    def __init__(self, state_dir, data_dir=DATA):
        self.dir = str(state_dir)
        if not os.path.isdir(self.dir) or not os.path.exists(os.path.join(self.dir, "vendors.json")):
            os.makedirs(os.path.dirname(self.dir) or ".", exist_ok=True)
            if os.path.isdir(self.dir):
                shutil.rmtree(self.dir)
            shutil.copytree(data_dir, self.dir)

    def load(self, name, default=None):
        p = os.path.join(self.dir, name)
        if not os.path.exists(p):
            return default
        with open(p) as f:
            return json.load(f)

    def save(self, name, obj):
        tmp = os.path.join(self.dir, name + ".tmp")
        with open(tmp, "w") as f:
            json.dump(obj, f, indent=1)
        os.replace(tmp, os.path.join(self.dir, name))   # atomic

    # convenience
    def vendors(self):
        return {v["id"]: v for v in self.load("vendors.json")}

    def vendor(self, vid):
        return self.vendors().get(vid)

    def contacts(self):
        return {c["id"]: c for c in self.load("contacts.json", [])}

    def contact(self, cid):
        return self.contacts().get(cid)

    def recipient(self, rid):
        """The closed address book: vendors (V-xxx) and project team contacts (T-xxx). Nothing else can be written to."""
        return self.vendor(rid) or self.contact(rid)

    def directory_ids(self):
        return set(self.vendors()) | set(self.contacts())

    def docs(self):
        d = os.path.join(self.dir, "docs")
        out = {}
        for fn in sorted(os.listdir(d)):
            with open(os.path.join(d, fn)) as f:
                out[fn] = f.read().splitlines()
        return out
