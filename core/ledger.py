"""Append-only, hash-chained audit log. Editing any past row breaks verification."""
import hashlib
import json


class Ledger:
    def __init__(self, con, clock):
        self.con, self.clock = con, clock

    def append(self, job_id, kind, data):
        row = self.con.execute("SELECT hash FROM ledger ORDER BY seq DESC LIMIT 1").fetchone()
        prev = row["hash"] if row else "GENESIS"
        ts, job = self.clock(), job_id or "-"
        payload = json.dumps({"ts": ts, "job": job, "kind": kind, "data": data}, sort_keys=True)
        h = hashlib.sha256((prev + payload).encode()).hexdigest()
        self.con.execute(
            "INSERT INTO ledger(ts,job_id,kind,data,prev_hash,hash) VALUES (?,?,?,?,?,?)",
            (ts, job, kind, json.dumps(data, sort_keys=True), prev, h))

    def verify(self):
        prev = "GENESIS"
        for r in self.con.execute("SELECT * FROM ledger ORDER BY seq"):
            payload = json.dumps({"ts": r["ts"], "job": r["job_id"], "kind": r["kind"],
                                  "data": json.loads(r["data"])}, sort_keys=True)
            if r["prev_hash"] != prev or hashlib.sha256((prev + payload).encode()).hexdigest() != r["hash"]:
                return False, r["seq"]
            prev = r["hash"]
        return True, None

    def timeline(self, job_id=None):
        q = "SELECT seq,ts,job_id,kind,data FROM ledger" + (" WHERE job_id=?" if job_id else "") + " ORDER BY seq"
        return [dict(r, data=json.loads(r["data"])) for r in self.con.execute(q, (job_id,) if job_id else ())]
