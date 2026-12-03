"""Specialists: correct on the data, sourced, honest about uncertainty, and not hard-coded to the demo."""
import copy
import json
import os

import pytest

from capabilities.specialists import BidLeveler, DelayRisk, SpecCompliance, quantile
from capabilities.store import ProjectStore
from core.engine import Ctx
from core.registry import FatalToolError


class FakeEngine:
    def __init__(self, mem=None):
        self.mem = mem or {}
    def recall(self, j): return self.mem
    def step_results(self, j): return {}


def ctx(now=0.0, mem=None):
    return Ctx("k", now, "j", "s", FakeEngine(mem))


@pytest.fixture
def store(tmp_path):
    return ProjectStore(os.path.join(str(tmp_path), "state"))


def test_quantile_interpolates():
    assert quantile([1, 2, 3, 4], 0.5) == 2.5 and quantile([5], 0.9) == 5


def test_bid_leveler_finds_hidden_exclusions_and_normalises(store):
    out = BidLeveler(store).run({"package": "RFQ-480V-01"}, ctx())["output"]
    by = {b["vendor_id"]: b for b in out["bids"]}
    assert by["V-001"]["excluded"] == ["S7", "S8"] and by["V-001"]["adjusted_price"] == 1020000 + 22000 + 45000
    assert by["V-003"]["unaddressed"] == ["S9"] and by["V-003"]["adjusted_price"] > by["V-003"]["bid_price"]
    assert out["recommendation"]["vendor_id"] == "V-003"            # cheapest on paper: the conductor must challenge it
    assert all(e["source"].startswith("bid:") for b in out["bids"] for e in b["evidence"])
    assert any("starts only after approved submittals" in f for f in by["V-001"]["flags"])


def test_bid_leveler_works_on_new_inputs(store):
    bids = store.load("bids.json")
    bids[0]["exclusions"].append("Spare breakers are excluded.")
    bids[0]["inclusions"] = [i for i in bids[0]["inclusions"] if "spare" not in i.lower()]
    store.save("bids.json", bids)
    by = {b["vendor_id"]: b for b in BidLeveler(store).run({"package": "RFQ-480V-01"}, ctx())["output"]["bids"]}
    assert "S9" in by["V-001"]["excluded"]                           # not hard-coded: reacts to changed data


def test_bid_leveler_low_confidence_when_too_close_to_call(store):
    bids = store.load("bids.json")
    bids[1]["price"] = 940000          # V-002 now within ~3% of V-003 after normalisation
    store.save("bids.json", bids)
    r = BidLeveler(store).run({"package": "RFQ-480V-01"}, ctx())
    assert r["confidence"] <= 0.6


def test_bid_leveler_rejects_unknown_package_and_vendor(store):
    with pytest.raises(FatalToolError):
        BidLeveler(store).run({"package": "RFQ-999"}, ctx())
    bids = store.load("bids.json")
    bids[0]["vendor_id"] = "V-999"
    store.save("bids.json", bids)
    with pytest.raises(FatalToolError):
        BidLeveler(store).run({"package": "RFQ-480V-01"}, ctx())


@pytest.mark.parametrize("vid,overall", [("V-001", "complies"), ("V-002", "deviates"), ("V-003", "incomplete")])
def test_compliance_verdicts_and_citations(store, vid, overall):
    r = SpecCompliance(store).run({"spec_id": "26_13_00", "vendor_id": vid}, ctx())
    assert r["output"]["overall"] == overall
    assert all(l["citation"]["spec"].startswith("26 13 00") and l["citation"]["datasheet"] for l in r["output"]["lines"])


def test_compliance_unit_conversion_and_unverifiable(store):
    ds = store.load("datasheets/V-003.json")
    r = SpecCompliance(store).run({"spec_id": "26_13_00", "vendor_id": "V-003"}, ctx())
    scc = next(l for l in r["output"]["lines"] if l["requirement"] == "Short-circuit rating")
    assert scc["status"] == "complies"                               # 65000 A == 65 kA
    ds["params"]["bus_rating"] = {"value": 4000, "unit": "furlongs", "page": 3}
    store.save("datasheets/V-003.json", ds)
    r = SpecCompliance(store).run({"spec_id": "26_13_00", "vendor_id": "V-003"}, ctx())
    assert r["confidence"] < 0.7 and any(l["status"] == "unverifiable" for l in r["output"]["lines"])


def test_compliance_missing_files_are_errors_not_guesses(store):
    with pytest.raises(FatalToolError):
        SpecCompliance(store).run({"spec_id": "26_13_00", "vendor_id": "V-007"}, ctx())
    with pytest.raises(FatalToolError):
        SpecCompliance(store).run({"spec_id": "99_99_99", "vendor_id": "V-001"}, ctx())


def late(ids):
    return [{"id": i} for i in ids]


def test_risk_ranking_ranges_and_sources(store):
    r = DelayRisk(store).run({"mode": "orders", "scope": "submittals", "late": late(["SUB-12", "SUB-14", "SUB-17", "SUB-19"])}, ctx())
    items = {i["po"]: i for i in r["output"]["items"]}
    assert r["output"]["items"][0]["po"] == "PO-2003" and items["PO-2003"]["level"] == "critical"
    assert items["PO-2006"]["level"] == "high" and items["PO-2004"]["level"] == "low"
    for i in items.values():
        assert i["arrival_p50_iso"] <= i["arrival_p90_iso"] and i["sources"]          # a range, never a single guess


def test_risk_uses_vendor_promise_when_available(store):
    base = DelayRisk(store).run({"mode": "orders", "scope": "submittals", "late": late(["SUB-12"])}, ctx())["output"]["items"][0]
    mem = {"chase_V-007.reply": {"from": "V-007", "promised_day": 40, "message_id": "m"}}      # promises resubmittal on day 40
    later = DelayRisk(store).run({"mode": "orders", "scope": "submittals", "late": late(["SUB-12"])}, ctx(0, mem))["output"]["items"][0]
    assert later["arrival_p50_iso"] > base["arrival_p50_iso"] and "reply:m" in later["sources"] and not later["vendor_silent"]


def test_risk_silent_vendor_lowers_confidence(store):
    items = {i["po"]: i for i in DelayRisk(store).run({"mode": "orders", "scope": "submittals", "late": late(["SUB-19"])}, ctx())["output"]["items"]}
    assert items["PO-2006"]["vendor_silent"] and items["PO-2006"]["needs_human_review"]


def test_risk_award_window_and_latest_order_date(store):
    out = DelayRisk(store).run({"mode": "award_window", "activity": "A-150", "category": "switchgear",
                                "candidates": [{"vendor_id": "V-001", "lead_weeks": 34, "extra_days": 14}]}, ctx())["output"]
    c = out["candidates"][0]
    assert c["latest_order_iso"] < "2027-03-15" and c["arrival_if_ordered_now_p50_iso"] < c["arrival_if_ordered_now_p90_iso"]
    with pytest.raises(FatalToolError):
        DelayRisk(store).run({"mode": "award_window", "activity": "A-999", "category": "switchgear", "candidates": []}, ctx())
