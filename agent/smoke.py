"""Live-LLM smoke test. Run this once with your OpenRouter key to verify the planner end to end and to measure
real latency, tokens and cost for the README.

    export OPENROUTER_API_KEY=sk-or-...
    export FOREMAN_MODELS="<model id 1>,<model id 2>"      # pick from openrouter.ai/models with tool/JSON support
    python -m agent.smoke
"""
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.llm import LLMClient  # noqa: E402
from agent.planner import LLMPlanner  # noqa: E402
from agent.session import Session  # noqa: E402

GOALS = [
    "Chase every submittal more than a week late, update the log as vendors reply, and tell me which ones put the schedule at risk.",
    "Get the 480 V switchgear package for Project Alpha ordered by 2027-03-15 within budget $1,150,000.",
    "Which long-lead items threaten the energization date, and what should we do about each?",
    "Prepare a delivery-readiness report for the Level 3 plant room.",
]


def main():
    llm = LLMClient(mode="live" if os.environ.get("OPENROUTER_API_KEY") else "off", cassette_dir=tempfile.mkdtemp())
    if not llm.available:
        print("No OPENROUTER_API_KEY set: the planner will use the offline playbook. Set the key to test the live path.")
        return 0
    s = Session(tempfile.mkdtemp(), llm=llm)
    planner = LLMPlanner(llm, lambda: s.registry, lambda: s.store.vendors())
    ok = 0
    for g in GOALS:
        t0 = time.time()
        plan = planner.plan(g)
        dt = time.time() - t0
        print(f"\n{g[:70]}...\n  source={plan.meta['source']} model={plan.meta.get('model')} repairs={plan.meta.get('repairs')} "
              f"steps={len(plan.steps)} time={dt:.1f}s" + (f"\n  fallback_reason={plan.meta.get('fallback_reason')}" if 'fallback_reason' in plan.meta else ""))
        ok += plan.meta["source"] == "llm"
    print("\nUsage:", json.dumps(llm.usage(), indent=2))
    print(f"\n{ok}/{len(GOALS)} plans came straight from the LLM (rest used the validated fallback).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
