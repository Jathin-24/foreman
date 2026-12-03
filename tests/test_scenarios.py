"""The acceptance tests: each scenario runs the whole agent autonomously and must meet its expectations."""
import glob
import os

import pytest

from sim.runner import ROOT, run

NAMES = [os.path.basename(p)[:-5] for p in sorted(glob.glob(os.path.join(ROOT, "scenarios", "*.json")))]


@pytest.mark.parametrize("name", NAMES)
def test_scenario(name):
    r = run(name)
    failed = [c for c in r["checks"] if not c["ok"]]
    assert not failed, failed


def test_scenarios_are_deterministic():
    a, b = run("s3_chaos_week"), run("s3_chaos_week")
    assert a["metrics"] == b["metrics"] and a["steps"] == b["steps"]


def test_chaos_report_reflects_the_late_reply():
    r = run("s3_chaos_week")
    assert "V-003" in r["report_markdown"]
    assert r["metrics"]["effects_recovered_after_crash"] == 1 and r["metrics"]["duplicate_sends"] == 0


def test_conductor_catches_specialist_disagreement():
    md = run("s2_switchgear_package")["report_markdown"]
    assert "Disagreements caught" in md and "bid_leveler ranked V-003 first" in md and "latest viable order date" in md
