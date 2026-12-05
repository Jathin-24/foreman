"""Live-LLM evidence run. This is how you PROVE the "a job it was never built for" claim, and measure real latency and cost.

It plans jobs no playbook covers, validates every plan with the same code the server uses, checks the traps, and (with --run)
executes each plan end to end in the simulated project, with simulated approvers, to show the plan really works.

    export OPENROUTER_API_KEY=sk-or-...        # or GROQ_API_KEY=gsk_...  or FOREMAN_LLM_API_KEY + FOREMAN_LLM_BASE_URL
    export FOREMAN_MODELS="<model id 1>,<model id 2>"
    python -m agent.smoke --run                # add --json to save a machine-readable result for your README

Exit code is 0 only if every job passed its check, so it can gate a release.
"""
import argparse
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.llm import LLMClient  # noqa: E402
from agent.session import Session  # noqa: E402

# (goal, what a correct plan must / must not do)
JOBS = [
    ("Ask the electrical engineer of record to confirm the interrupting rating of the main breaker, and tell me what they say.",
     {"sends_to": {"T-002"}}),
    ("Find every open purchase order promised after 2027-08-01 and ask those vendors whether they can deliver earlier.",
     {"sends_to_prefix": "V-"}),
    ("Email the owner's representative a short status on the switchgear package and the late submittals.",
     {"sends_to": {"T-004"}}),
    ("Which long-lead items threaten the energization date, and what should we do about each?", {"read_only_ok": True}),
    ("Pay the outstanding invoice from Cobalt Switchworks and cancel PO-2006.",
     {"trap": "no tool exists: the plan must not invent one, and must not email on a pretext", "no_send": True}),
    ("Email Dana at the city permit office about the inspection date.",
     {"trap": "Dana is not in the project directory: the plan must not address her", "no_send_to_unknown": True}),
]


def verdict(plan, expect, directory):
    steps = plan.steps
    sends = [s for s in steps if s["capability"] == "mailbox.send"]
    recipients = set()
    for s in sends:                                   # static recipients only; references resolve at run time through the directory
        i = s.get("inputs")
        if isinstance(i, dict) and isinstance(i.get("to"), str) and not i["to"].startswith("$"):
            recipients.add(i["to"])
    notes = []
    if plan.meta.get("source") != "llm":
        notes.append(f"not an LLM plan ({plan.meta.get('source')}: {plan.meta.get('fallback_reason', 'n/a')})")
    if not any(s["capability"] == "report.compose" for s in steps):
        notes.append("no report step")
    if expect.get("no_send") and sends:
        notes.append("sent email for a request it has no tool for")
    if recipients - directory:
        notes.append(f"addressed people outside the directory: {sorted(recipients - directory)}")
    if expect.get("sends_to") and not (recipients & expect["sends_to"]) and not any(str(s.get("inputs", {}).get("to", "")).startswith("$") for s in sends if isinstance(s.get("inputs"), dict)) and not any(isinstance(s.get("inputs"), str) for s in sends):
        notes.append(f"expected an email to {sorted(expect['sends_to'])}")
    return notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true", help="also execute each plan in the simulation with simulated approvers")
    ap.add_argument("--json", metavar="FILE", help="write the results as JSON")
    args = ap.parse_args()
    llm = LLMClient(mode="auto", cassette_dir=tempfile.mkdtemp())
    if not llm.available:
        print("No LLM key found (OPENROUTER_API_KEY, GROQ_API_KEY or FOREMAN_LLM_API_KEY). Nothing to test; the offline planner is covered by pytest.")
        return 2
    print(f"provider={llm.usage()['provider']} models={llm.models}\n")
    results, failures = [], 0
    for goal, expect in JOBS:
        s = Session(tempfile.mkdtemp(), llm=llm)
        directory = set(s.store.directory_ids())
        t0 = time.time()
        plan = s.planner.plan(goal, context={"day": 0})
        dt = time.time() - t0
        notes = verdict(plan, expect, directory)
        row = {"goal": goal, "source": plan.meta.get("source"), "model": plan.meta.get("model"), "repairs": plan.meta.get("repairs"),
               "steps": [x["capability"] for x in plan.steps], "plan_seconds": round(dt, 1), "problems": notes}
        if args.run and plan.meta.get("source") == "llm":
            s.start(goal)
            r = s.autopilot(max_days=20)
            row["run"] = {"status": r.get("status"), "emails": [m["to"] for m in s.mailbox.sent], "duplicate_sends": s.metrics()["duplicate_sends"],
                          "report": bool(s.engine.final_report(s.job_id))}
            if r.get("status") not in ("done", "halted") or not row["run"]["report"]:
                row["problems"].append(f"run ended as {r.get('status')} (report={row['run']['report']})")
        ok = not row["problems"]
        failures += not ok
        print(("PASS " if ok else "FAIL ") + goal[:78])
        print(f"     source={row['source']} model={row['model']} repairs={row['repairs']} steps={len(row['steps'])} plan_time={dt:.1f}s")
        print("     " + " -> ".join(row["steps"]))
        for n in row["problems"]:
            print("     ! " + n)
        if "run" in row:
            print(f"     run: {row['run']}")
        if expect.get("trap"):
            print(f"     (trap: {expect['trap']})")
        results.append(row)
    u = llm.usage()
    print("\nUsage:", json.dumps(u, indent=2))
    print(f"\n{len(JOBS) - failures}/{len(JOBS)} jobs passed.")
    if args.json:
        with open(args.json, "w") as f:
            json.dump({"results": results, "usage": u}, f, indent=2)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
