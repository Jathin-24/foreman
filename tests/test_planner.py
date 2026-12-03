import json
import os

import pytest

from agent.llm import LLMClient, LLMError
from agent.planner import LLMPlanner, PlaybookPlanner, _budget, _min_days
from capabilities import build_registry
from capabilities.store import ProjectStore
from capabilities.tools import SimMailbox
from core.plan import validate_plan


@pytest.fixture
def world(tmp_path):
    st = ProjectStore(os.path.join(str(tmp_path), "s"))
    return st, build_registry(st, SimMailbox(st))


GOALS = {
    "Chase every submittal more than a week late, update the log as vendors reply, and tell me which ones put the schedule at risk": "chase_late_submittals",
    "Get the 480 V switchgear package for Project Alpha ordered by 2027-03-15 within budget $1.15M": "conductor_package",
    "Prepare a delivery-readiness report for the Level 3 plant room": "investigate_and_report",
    "Which long-lead items threaten energization?": "investigate_and_report",
}


@pytest.mark.parametrize("goal,pb", GOALS.items())
def test_playbook_plans_are_valid(world, goal, pb):
    st, reg = world
    p = PlaybookPlanner().plan(goal)
    validate_plan(p.steps, reg)
    assert p.meta["playbook"] == pb and all(s["rationale"] for s in p.steps)


def test_parameter_extraction_never_invents():
    assert _budget("within budget $1.15M") == 1_150_000 and _budget("budget 1,150,000") == 1_150_000
    assert _budget("within budget X") is None and _budget("order the switchgear") is None
    assert _min_days("more than 10 days late") == 10 and _min_days("more than a week late") == 7
    plan = PlaybookPlanner().plan("Get the switchgear package ordered")
    decide = next(s for s in plan.steps if s["id"] == "decide")
    assert decide["inputs"]["budget"] is None and decide["inputs"]["order_by_iso"] is None


def test_unrecognised_job_gets_read_only_plan(world):
    st, reg = world
    plan = PlaybookPlanner().plan("Do something completely new")
    caps = {reg.get(s["capability"]).reversibility for s in plan.steps}
    assert "irreversible" not in caps


def stub(responses):
    calls = []
    def tr(url, headers, body, timeout):
        calls.append(body)
        r = responses[min(len(calls) - 1, len(responses) - 1)]
        if isinstance(r, tuple):
            return r
        return 200, {"choices": [{"message": {"content": r}}], "usage": {"prompt_tokens": 100, "completion_tokens": 50, "cost": 0.001}, "model": "stub/m"}
    return tr, calls


def planner(world, tmp_path, responses, **kw):
    st, reg = world
    tr, calls = stub(responses)
    llm = LLMClient(api_key="k", models=["stub/a", "stub/b"], mode="live", cassette_dir=str(tmp_path / "c"), transport=tr, sleep=lambda s: None, **kw)
    return LLMPlanner(llm, lambda: reg, lambda: st.vendors()), llm, calls


def test_llm_plan_accepted_when_valid(world, tmp_path):
    good = json.dumps({"steps": PlaybookPlanner().plan("chase late submittals").steps})
    p, llm, calls = planner(world, tmp_path, [good])
    plan = p.plan("chase late submittals")
    assert plan.meta["source"] == "llm" and plan.meta["repairs"] == 0 and llm.usage()["prompt_tokens"] == 100


def test_llm_invalid_plan_is_repaired(world, tmp_path):
    bad = json.dumps({"steps": [{"id": "a", "capability": "nope", "rationale": "x"}]})
    good = "```json\n" + json.dumps({"steps": PlaybookPlanner().plan("chase late submittals").steps}) + "\n```"
    p, _, calls = planner(world, tmp_path, [bad, good])
    plan = p.plan("chase late submittals")
    assert plan.meta["source"] == "llm" and plan.meta["repairs"] == 1
    assert "invalid" in calls[1]["messages"][-1]["content"]            # the error was fed back to the model


def test_llm_inventing_a_vendor_is_rejected_then_falls_back(world, tmp_path):
    bad = json.dumps({"steps": [{"id": "a", "capability": "mailbox.send", "inputs": {"to": "V-999", "subject": "s", "body": "b"}, "rationale": "r"}]})
    p, _, _ = planner(world, tmp_path, [bad])
    plan = p.plan("email somebody")
    assert plan.meta["source"] == "playbook_fallback" and "V-999" in plan.meta["fallback_reason"]


def test_llm_garbage_output_falls_back(world, tmp_path):
    p, _, _ = planner(world, tmp_path, ["I am sorry, I cannot help."])
    assert p.plan("anything").meta["source"] == "playbook_fallback"


def test_model_chain_moves_on_after_rate_limit(world, tmp_path):
    good = json.dumps({"steps": PlaybookPlanner().plan("chase late submittals").steps})
    p, llm, calls = planner(world, tmp_path, [(429, {"error": "rate"}), (429, {"error": "rate"}), good])
    plan = p.plan("chase late submittals")
    assert plan.meta["source"] == "llm" and [c["model"] for c in calls][-1] == "stub/b"


def test_cassette_replay_costs_nothing(world, tmp_path):
    good = json.dumps({"steps": PlaybookPlanner().plan("chase late submittals").steps})
    p, llm, calls = planner(world, tmp_path, [good])
    p.plan("chase late submittals"); p.plan("chase late submittals")
    assert len(calls) == 1 and llm.usage()["cached_calls"] == 1


def test_no_api_key_means_offline_mode():
    llm = LLMClient(api_key="", mode="auto")
    assert llm.mode == "off" and not llm.available
    with pytest.raises(LLMError):
        llm.chat_json([{"role": "user", "content": "x"}])
