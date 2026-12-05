"""Scenario runner: plan -> run autonomously -> check expectations -> write a report.

    python -m sim.runner s1_late_submittals            # one scenario
    python -m sim.runner all --out runs/               # everything, writes runs/summary.json
"""
import argparse
import glob
import json
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agent.session import Session  # noqa: E402


def load(name):
    path = name if os.path.exists(name) else os.path.join(ROOT, "scenarios", name + ".json")
    with open(path) as f:
        return json.load(f)


def check(sc, s, run):
    """Evaluate the scenario's 'expect' block. Returns list of (name, ok, detail)."""
    e, m = sc.get("expect", {}), s.metrics()
    snap = s.engine.snapshot(s.job_id)
    out = []
    add = lambda n, ok, d: out.append({"check": n, "ok": bool(ok), "detail": d})
    if "job_status" in e:
        add("job_status", snap["job"]["status"] == e["job_status"], f"{snap['job']['status']} (want {e['job_status']})")
    if "emails_sent" in e:
        add("emails_sent", m["emails_sent"] == e["emails_sent"], f"{m['emails_sent']} (want {e['emails_sent']})")
    if "max_emails_per_vendor" in e:
        add("max_emails_per_vendor", max(m["emails_per_vendor"].values(), default=0) <= e["max_emails_per_vendor"], m["emails_per_vendor"])
    if "duplicate_sends" in e:
        add("no_duplicate_sends", m["duplicate_sends"] == e["duplicate_sends"], m["duplicate_sends"])
    if "report_present" in e:
        add("report_present", (snap["report"] is not None) == e["report_present"], "report composed" if snap["report"] else "missing")
    if "ledger_intact" in e:
        add("ledger_intact", m["ledger_intact"] == e["ledger_intact"], m["ledger_intact"])
    if "po_count" in e:
        add("po_count", m["pos_created"] == e["po_count"], f"{m['pos_created']} (want {e['po_count']})")
    for key, name in (("crashes_survived", "crashes_survived"), ("injections_quarantined", "injections_quarantined"),
                      ("duplicate_events_ignored", "duplicate_events_ignored"), ("late_replies_recovered", "late_replies_recovered")):
        if key in e:
            add(name, m[key] == e[key], f"{m[key]} (want {e[key]})")
    if "escalations" in e:
        add("escalations", m["escalations"] == e["escalations"], f"{m['escalations']} (want {e['escalations']})")
    if "min_tool_retries" in e:
        add("tool_retries", m["tool_retries"] >= e["min_tool_retries"], m["tool_retries"])
    if "emails_to" in e:
        got = sorted({m["to"] for m in s.mailbox.sent})
        add("emails_to", got == sorted(e["emails_to"]), f"{got} (want {sorted(e['emails_to'])})")
    pos = {p["id"]: p for p in s.store.load("purchase_orders.json")}
    for po in e.get("po_acknowledged", []):
        add(f"ack_{po}", pos[po].get("acknowledged") is True, pos[po].get("acknowledged"))
    for po in e.get("po_not_acknowledged", []):
        add(f"not_ack_{po}", not pos[po].get("acknowledged"), pos[po].get("acknowledged"))
    for po, iso in e.get("po_promised", {}).items():
        add(f"promised_{po}", pos[po].get("promised_iso") == iso, f"{pos[po].get('promised_iso')} (want {iso})")
    if "coverage_note" in e:
        add("coverage_note", bool(snap["job"]["meta"].get("coverage_note")) == e["coverage_note"], snap["job"]["meta"].get("coverage_note", "")[:60] or "none")
    dec = next((d["result"]["output"] for d in s.engine.step_details(s.job_id) if d["capability"] == "conductor.decide" and d["result"]), None)
    if "award_vendor" in e:
        got = (dec or {}).get("award", {}) or {}
        add("award_vendor", got.get("vendor_id") == e["award_vendor"], got.get("vendor_id"))
    if "min_conflicts" in e:
        add("conflicts_caught", len((dec or {}).get("conflicts", [])) >= e["min_conflicts"], len((dec or {}).get("conflicts", [])))
    if "risk_level" in e:
        risk = next((d["result"]["output"] for d in s.engine.step_details(s.job_id) if d["capability"] == "risk.assess" and d["result"]), None)
        levels = {i["po"]: i["level"] for i in (risk or {}).get("items", [])}
        for po, lvl in e["risk_level"].items():
            add(f"risk_{po}", levels.get(po) == lvl, f"{levels.get(po)} (want {lvl})")
    return out


def run(name, out_dir=None, llm=None, keep=False):
    sc = load(name)
    home = tempfile.mkdtemp(prefix=f"foreman_{sc['id']}_")
    s = Session(home, sc, llm=llm)
    t0 = time.time()
    s.start()
    if sc.get("crash_after_send"):
        s.arm_crash(sc["crash_after_send"])
    run_info = s.autopilot(max_days=sc.get("max_days", 14), use_delegate=True)
    run_info["wall_s"] = round(time.time() - t0, 2)
    checks = check(sc, s, run_info)
    snap = s.engine.snapshot(s.job_id)
    result = {"scenario": sc["id"], "title": sc["title"], "goal": sc["goal"], "planner": snap["job"]["meta"], "run": run_info,
              "metrics": s.metrics(), "checks": checks, "passed": all(c["ok"] for c in checks),
              "steps": [{"id": x["id"], "capability": x["capability"], "status": x["status"]} for x in snap["steps"]],
              "report_markdown": (snap["report"] or {}).get("output", {}).get("markdown"), "llm": s.llm.usage()}
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, sc["id"] + ".json"), "w") as f:
            json.dump(result, f, indent=2)
        with open(os.path.join(out_dir, sc["id"] + "_ledger.json"), "w") as f:
            json.dump(s.engine.ledger.timeline(), f, indent=1)
        if result["report_markdown"]:
            with open(os.path.join(out_dir, sc["id"] + "_report.md"), "w") as f:
                f.write(result["report_markdown"])
    if not keep:
        s.engine.con.close()
        shutil.rmtree(home, ignore_errors=True)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    names = [os.path.basename(p)[:-5] for p in sorted(glob.glob(os.path.join(ROOT, "scenarios", "*.json")))] if a.scenario == "all" else [a.scenario]
    results = [run(n, a.out) for n in names]
    for r in results:
        print(f"\n{'PASS' if r['passed'] else 'FAIL'}  {r['scenario']}  ({r['title']})  planner={r['planner'].get('source')}  "
              f"day={r['run']['day']}  wall={r['run']['wall_s']}s")
        for c in r["checks"]:
            print(f"   [{'x' if c['ok'] else ' '}] {c['check']}: {c['detail']}")
    if a.out:
        with open(os.path.join(a.out, "summary.json"), "w") as f:
            json.dump([{k: r[k] for k in ("scenario", "title", "passed", "metrics", "run", "planner")} for r in results], f, indent=2)
    sys.exit(0 if all(r["passed"] for r in results) else 1)


if __name__ == "__main__":
    main()
