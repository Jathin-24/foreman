"""Vertical specialist agents (Track 3 style), callable by the conductor or by Amber over MCP.

Design rules every specialist follows:
  * structured JSON out  * every finding carries sources  * a confidence score (low => human)
  * closed world: only entities present in the project data can appear in output
  * no built-in answers: all results are computed from the inputs/data at call time
"""
import math
import re
import statistics

from core.dates import to_iso
from core.registry import Capability, FatalToolError
from .tools import Schedule

REVIEW_DAYS = 14            # submittal review cycle (Division 01 assumption, see docs/DATA.md)
DEFAULT_RESUBMIT_LAG = 7    # assumed days for a silent vendor to resubmit
UNIT = {"A": 1, "kA": 1e3, "V": 1, "kV": 1e3, "W": 1, "kW": 1e3, "MW": 1e6}
OK_STATUS = ("approved", "approved_as_noted")


def quantile(xs, q):
    xs = sorted(xs)
    pos = (len(xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


# =====================================================================================
class DelayRisk:
    """Schedule & delivery risk with honest ranges (P50/P90), not single guesses."""

    def __init__(self, store):
        self.store, self.sched = store, Schedule(store)

    def ratios(self, cat):
        samples = (self.store.load("lead_time_history.json")["samples"]).get(cat, [])
        r = [s["actual_weeks"] / s["quoted_weeks"] for s in samples]
        if len(r) < 3:
            return 1.10, 1.30, len(r)
        return quantile(r, 0.5), quantile(r, 0.9), len(r)

    def run(self, inputs, ctx):
        acts = {a["id"]: a for a in self.sched.table()}
        if inputs.get("mode") == "award_window":
            return self._window(inputs, ctx, acts)
        return self._orders(inputs, ctx, acts)

    @staticmethod
    def _level(a50, a90, es, ls):
        return "critical" if a50 > ls else "high" if a90 > ls else "watch" if a50 > es else "low"

    def _orders(self, inputs, ctx, acts):
        now = ctx.now
        subs = {s["id"]: s for s in self.store.load("submittals.json")}
        pos = [p for p in self.store.load("purchase_orders.json") if p["status"] != "delivered"]
        promises = {}
        for k, v in ctx.memory().items():
            if k.endswith(".reply") and isinstance(v, dict) and v.get("promised_day") is not None:
                promises[v["from"]] = (v["promised_day"], v.get("message_id"))
        if inputs.get("scope") == "submittals":
            ids = {s["id"] for s in (inputs.get("late") or [])}
            want_pos = {subs[i]["po"] for i in ids if i in subs and subs[i]["po"]}
            pos = [p for p in pos if p["id"] in want_pos]
        items, unmapped = [], []
        for s in (inputs.get("late") or []):
            if not subs.get(s["id"], {}).get("po"):
                unmapped.append(s["id"])
        for p in pos:
            r50, r90, n = self.ratios(p["category"])
            pending = [s for s in subs.values() if s["po"] == p["id"] and s["status"] not in OK_STATUS]
            drivers, sources, assumed = [], [f"po:{p['id']}", f"history:{p['category']}"], False
            if pending:
                s = max(pending, key=lambda x: now - x["due_day"])
                base_appr = s["due_day"] + REVIEW_DAYS
                prom = promises.get(p["vendor_id"])
                if prom:
                    resubmit = max(now, prom[0]); sources.append(f"reply:{prom[1]}")
                    drivers.append(f"vendor promised resubmittal {to_iso(prom[0])}")
                else:
                    resubmit, assumed = now + DEFAULT_RESUBMIT_LAG, True
                    drivers.append(f"no vendor reply; assumed resubmittal in {DEFAULT_RESUBMIT_LAG} days")
                proj_appr = resubmit + REVIEW_DAYS
                slip = max(0, proj_appr - base_appr)
                fab = max(30, p["promised_day"] - base_appr)
                release = proj_appr
                sources.append(f"submittal_log:{s['id']}")
                drivers.append(f"{s['id']} is {round(now - s['due_day'])} days overdue; approval slips {round(slip)} days")
            else:
                slip, fab = 0, max(30, p["promised_day"] - max(now, p["order_day"]))
                release = p["promised_day"] - fab
            a50, a90 = release + fab * r50, release + fab * r90
            a = acts.get(p["activity"])
            es, ls = (a["ES"], a["LS"]) if a else (a50 + 999, a50 + 999)
            level = self._level(a50, a90, es, ls)
            if a:
                sources.append(f"schedule:{a['id']}")
            drivers.append(f"historical {p['category']} lead times overrun P50 x{r50:.2f}, P90 x{r90:.2f} (n={n})")
            # silence after we chased a vendor is a real warning sign (-0.2); an item nobody has asked yet is only an assumption (-0.1)
            conf = 0.85 - ((0.2 if inputs.get("scope") == "submittals" else 0.1) if assumed else 0) - (0.1 if n < 8 else 0)
            items.append({
                "po": p["id"], "item": p["item"], "vendor_id": p["vendor_id"], "activity": p["activity"],
                "activity_name": a["name"] if a else None, "float_days": a["float"] if a else None,
                "need_start_iso": to_iso(es) if a else None, "latest_start_iso": to_iso(ls) if a else None,
                "arrival_p50_iso": to_iso(a50), "arrival_p90_iso": to_iso(a90),
                "slack_p50_days": round(es - a50) if a else None, "project_delay_p50_days": max(0, round(a50 - ls)) if a else 0,
                "project_delay_p90_days": max(0, round(a90 - ls)) if a else 0,
                "level": level, "drivers": drivers, "suggestion": self._suggest(level, p, assumed),
                "vendor_silent": assumed, "confidence": round(max(conf, 0.5), 2), "needs_human_review": conf < 0.7,
                "sources": sources})
        order = {"critical": 0, "high": 1, "watch": 2, "low": 3}
        items.sort(key=lambda i: (order[i["level"]], -i["project_delay_p50_days"]))
        conf = statistics.median([i["confidence"] for i in items]) if items else 0.9
        allsrc = sorted({s for i in items for s in i["sources"]})
        return {"output": {"mode": "orders", "items": items, "unmapped_submittals": unmapped,
                           "schedule_at_risk": [i["po"] for i in items if i["level"] in ("critical", "high")],
                           "counts": {k: sum(1 for i in items if i["level"] == k) for k in order},
                           "worst_project_delay_p50_days": max([i["project_delay_p50_days"] for i in items], default=0),
                           "assumptions": [f"Submittal review takes {REVIEW_DAYS} days.",
                                           f"Silent vendors are assumed to resubmit in {DEFAULT_RESUBMIT_LAG} days.",
                                           "Lead-time ratios come from synthetic history (docs/DATA.md)."]},
                "sources": allsrc, "confidence": round(conf, 2)}

    @staticmethod
    def _suggest(level, p, assumed):
        if level == "critical":
            return (f"Escalate {p['vendor_id']} to an executive contact, request expedite or partial shipment of {p['item']}, "
                    "evaluate alternates, and ask the scheduler to resequence downstream work.")
        if level == "high":
            return "Get a firm date in writing, hold weekly check-ins, and pre-qualify an alternate supplier." + (
                " Vendor has not answered: escalate by phone." if assumed else "")
        if level == "watch":
            return "Monitor: confirm the resubmittal lands on the promised date; this item is consuming float."
        return "No action needed beyond routine tracking."

    def _window(self, inputs, ctx, acts):
        a = acts.get(inputs["activity"])
        if not a:
            raise FatalToolError(f"unknown activity {inputs['activity']}")
        r50, r90, n = self.ratios(inputs["category"])
        out = []
        for c in inputs["candidates"]:
            lead = c["lead_weeks"] * 7 + c.get("extra_days", 0)
            a50, a90 = ctx.now + lead * r50, ctx.now + lead * r90
            out.append({"vendor_id": c["vendor_id"], "lead_days": lead,
                        "arrival_if_ordered_now_p50_iso": to_iso(a50), "arrival_if_ordered_now_p90_iso": to_iso(a90),
                        "slack_p50_days": round(a["ES"] - a50), "level": self._level(a50, a90, a["ES"], a["LS"]),
                        "latest_order_day": round(a["ES"] - lead * r50), "latest_order_iso": to_iso(a["ES"] - lead * r50),
                        "sources": [f"schedule:{a['id']}", f"history:{inputs['category']}", f"bid:{c['vendor_id']}"]})
        return {"output": {"mode": "award_window", "activity": a["id"], "need_start_iso": to_iso(a["ES"]),
                           "candidates": out, "ratios": {"p50": round(r50, 3), "p90": round(r90, 3), "n": n}},
                "sources": sorted({s for o in out for s in o["sources"]}), "confidence": 0.8 if n >= 8 else 0.6}

    def capabilities(self):
        return [Capability("risk.assess", self.run, "read_only",
                           "Delay-risk specialist: ranks orders by schedule threat using P50/P90 arrival ranges, or evaluates award timing windows",
                           inputs={"mode": "orders|award_window", "scope": "submittals|all_orders", "late": "list from submittal_log.late",
                                   "activity": "A-xxx (award_window)", "candidates": "[{vendor_id, lead_weeks, extra_days}]"})]


# =====================================================================================
class SpecCompliance:
    """Checks a supplier datasheet against the spec line by line, citing both documents."""

    def __init__(self, store):
        self.store = store

    @staticmethod
    def _num(v, unit):
        if unit is None:
            return v, None
        if unit not in UNIT:
            return None, None
        return v * UNIT[unit], unit

    def run(self, inputs, ctx):
        spec = self.store.load(f"specs/{inputs['spec_id']}.json")
        if not spec:
            raise FatalToolError(f"unknown spec {inputs['spec_id']}")
        ds = self.store.load(f"datasheets/{inputs['vendor_id']}.json")
        if not ds:
            raise FatalToolError(f"no datasheet on file for {inputs['vendor_id']}")
        lines, sources = [], [f"spec:{spec['id']}", f"datasheet:{ds['vendor_id']}"]
        for req in spec["requirements"]:
            prov = ds["params"].get(req["parameter"])
            cite = {"spec": req["ref"], "datasheet": ds["document"] + (f" p.{prov['page']}" if prov else " (parameter not found)")}
            line = {"ref": req["ref"], "requirement": req["label"], "required": f"{req['op']} {req['value']}{' ' + req['unit'] if req['unit'] else ''}",
                    "provided": None, "status": "missing", "citation": cite}
            if prov:
                line["provided"] = f"{prov['value']}{' ' + prov['unit'] if prov['unit'] else ''}"
                line["status"] = self._judge(req, prov)
            lines.append(line)
        counts = {k: sum(1 for l in lines if l["status"] == k) for k in ("complies", "deviates", "missing", "unverifiable")}
        overall = "deviates" if counts["deviates"] else "incomplete" if counts["missing"] or counts["unverifiable"] else "complies"
        conf = 0.55 if counts["unverifiable"] else 0.9
        return {"output": {"vendor_id": ds["vendor_id"], "spec_id": spec["id"], "overall": overall, "counts": counts, "lines": lines},
                "sources": sources, "confidence": conf}

    def _judge(self, req, prov):
        op, want = req["op"], req["value"]
        if isinstance(want, (int, float)):
            if not isinstance(prov["value"], (int, float)):
                return "unverifiable"
            a, _ = self._num(prov["value"], prov["unit"])
            b, _ = self._num(want, req["unit"])
            if a is None or b is None or (prov["unit"] is None) != (req["unit"] is None):
                return "unverifiable"
            return "complies" if (a >= b if op == ">=" else a <= b if op == "<=" else a == b) else "deviates"
        got = str(prov["value"]).strip().lower()
        if op == "in":
            return "complies" if got in [w.lower() for w in want] else "deviates"
        return "complies" if got == str(want).lower() else "deviates"

    def capabilities(self):
        return [Capability("spec.compliance", self.run, "read_only",
                           "Compliance specialist: marks each spec line complies / deviates / missing with citations to both documents",
                           inputs={"spec_id": "e.g. 26_13_00", "vendor_id": "V-xxx"})]


# =====================================================================================
class BidLeveler:
    """Lines bids up on a common scope, catches hidden exclusions and conditions, recommends an award."""

    EXCL_MARK = re.compile(r"(exclud|not included|by others|additional cost|fob|not provided|by owner)", re.I)

    def __init__(self, store):
        self.store = store

    def run(self, inputs, ctx):
        rfq = self.store.load("rfq.json")
        if inputs.get("package") != rfq["id"]:
            raise FatalToolError(f"unknown package {inputs.get('package')}; known: {rfq['id']}")
        adders = self.store.load("scope_adders.json")["adders"]
        res = []
        for bid in self.store.load("bids.json"):
            vid = bid["vendor_id"]
            if not self.store.vendor(vid):
                raise FatalToolError(f"bid from unknown vendor {vid}")
            scope, excluded, unaddressed, evidence = [], [], [], []
            for item in rfq["scope"]:
                kw = item["keywords"]
                ex = next(((i, t) for i, t in enumerate(bid["exclusions"]) if any(k in t.lower() for k in kw)), None)
                inc = next((t for t in bid["inclusions"] if any(k in t.lower() for k in kw)), None)
                if ex:
                    status = "excluded"; excluded.append(item["id"])
                    evidence.append({"scope": item["id"], "text": ex[1], "source": f"bid:{vid}#exclusions[{ex[0]}]"})
                elif inc:
                    status = "included"
                else:
                    status = "unaddressed"; unaddressed.append(item["id"])
                scope.append({"id": item["id"], "name": item["name"], "status": status})
            gaps = excluded + unaddressed
            add = {s: adders[s] for s in gaps if s in adders}
            unpriced = [s for s in gaps if s not in adders]
            adjusted = bid["price"] + sum(add.values())
            clar = " ".join(bid["clarifications"])
            starts_after = bool(re.search(r"starts?\s+(upon|after)\s+approved", clar, re.I))
            flags = []
            if bid["terms"]["down_payment_pct"] > 30:
                flags.append(f"down payment {bid['terms']['down_payment_pct']}% exceeds 30% guideline")
            if bid["terms"]["validity_days"] < 30:
                flags.append(f"bid valid only {bid['terms']['validity_days']} days")
            if starts_after:
                flags.append("lead time starts only after approved submittals (adds review cycle)")
            if unaddressed:
                flags.append(f"scope not addressed: {', '.join(unaddressed)}")
            res.append({"vendor_id": vid, "bid_price": bid["price"], "lead_weeks": bid["lead_weeks"], "scope": scope,
                        "excluded": excluded, "unaddressed": unaddressed, "evidence": evidence, "adders": add,
                        "unpriced_gaps": unpriced, "adjusted_price": adjusted, "flags": flags,
                        "extra_days": REVIEW_DAYS if starts_after else 0,
                        "sources": [f"bid:{vid}", f"rfq:{rfq['id']}", "scope_adders"]})
        res.sort(key=lambda b: b["adjusted_price"])
        for i, b in enumerate(res, 1):
            b["rank"] = i
        top = res[0]
        margin = (res[1]["adjusted_price"] - top["adjusted_price"]) / top["adjusted_price"] if len(res) > 1 else 1
        conf = 0.82 - (0.1 if top["unaddressed"] else 0) - (0.1 if top["unpriced_gaps"] else 0)
        if margin < 0.03:
            conf = min(conf, 0.6)
        reasons = [f"lowest normalised price {top['adjusted_price']:,.0f} (bid {top['bid_price']:,.0f} + {sum(top['adders'].values()):,.0f} for excluded scope)",
                   f"margin to next bid {margin:.1%}"] + top["flags"]
        return {"output": {"package": rfq["id"], "bids": res, "recommendation": {"vendor_id": top["vendor_id"], "reasons": reasons},
                           "assumptions": ["Adders for excluded scope are planning allowances (scope_adders.json), not quotes."]},
                "sources": sorted({s for b in res for s in b["sources"]}), "confidence": round(conf, 2)}

    def capabilities(self):
        return [Capability("bid.level", self.run, "read_only",
                           "Bid-leveling specialist: normalises scope, finds hidden exclusions, recommends an award with reasons",
                           inputs={"package": "RFQ id e.g. RFQ-480V-01"})]
