"""Macro capabilities: plan expansion, the conductor's cross-check, and the report composer.

Plan expanders add steps once their inputs are known (dynamic re-planning). The conductor never trusts a
single specialist: it cross-examines their outputs in code and records every disagreement.
"""
import json

from core.dates import to_day, to_iso
from core.registry import Capability, FatalToolError
from .templates import chase_email, po_email
from .tools import Composer


class Planning:
    def __init__(self, store):
        self.store = store

    # ---------- chase fan-out (Track 1.1) ----------
    def chase_fanout(self, inputs, ctx):
        late = inputs["late"]
        by_vendor = {}
        for r in late:
            by_vendor.setdefault(r["vendor_id"], []).append(r)
        steps, chases = [], []
        for vid, rows in sorted(by_vendor.items()):
            vendor = self.store.vendor(vid)
            if not vendor:
                raise FatalToolError(f"late submittal references unknown vendor {vid}")
            ids = sorted(r["id"] for r in rows)
            subject, body = chase_email(vendor, rows)
            cid = f"chase_{vid}"
            chases.append(cid)
            steps.append({"id": cid, "capability": "mailbox.send",
                          "idempotency_key": f"chase:{vid}:{'+'.join(ids)}:wk{int(ctx.now // 7)}",
                          "inputs": {"to": vid, "subject": subject, "body": body, "category": "chase", "meta": {"submittals": ids}},
                          "wait_for": {"event": "reply", "match": {"from": vid}, "deadline_days": 3},
                          "rationale": f"One consolidated email to {vendor['name']} covering {', '.join(ids)} "
                                       f"(max {max(r['days_late'] for r in rows)} days overdue)."})
            for r in rows:
                steps.append({"id": f"log_{r['id']}", "capability": "submittal_log.update", "depends_on": [cid],
                              "if": f"${cid}.reply",
                              "inputs": {"id": r["id"], "status": "vendor_replied", "note": f"${cid}.reply.text"},
                              "rationale": f"Record the vendor's reply for {r['id']} in the submittal log."})
                steps.append({"id": f"lognr_{r['id']}", "capability": "submittal_log.update", "depends_on": [cid],
                              "run_when": "settled", "if": {"not": f"${cid}.reply"},
                              "inputs": {"id": r["id"], "status": "no_response_escalated", "note": "vendor silent past deadline"},
                              "rationale": f"Record that {vid} did not answer for {r['id']}."})
        return {"output": {"vendors": sorted(by_vendor), "emails_planned": len(chases)}, "sources": [f"submittal_log:{r['id']}" for r in late],
                "spawn_steps": steps, "add_deps": {"risk": [s["id"] for s in steps]}, "confidence": 0.95}

    # ---------- purchase-order follow-up fan-out (acknowledgements and delivery dates) ----------
    def po_fanout(self, inputs, ctx):
        mode = inputs.get("mode", "ack")
        if mode not in ("ack", "eta"):
            raise FatalToolError(f"unknown follow-up mode '{mode}' (use ack or eta)")
        by_vendor = {}
        for po in inputs["orders"]:
            by_vendor.setdefault(po["vendor_id"], []).append(po)
        steps, mails = [], []
        for vid, pos in sorted(by_vendor.items()):
            vendor = self.store.vendor(vid)
            if not vendor:
                raise FatalToolError(f"purchase order references unknown vendor {vid}")
            ids = sorted(p["id"] for p in pos)
            lines = [f"{p['id']}: {p['item']}, ordered {p['order_iso']}" + (f", currently promised {p['promised_iso']}" if p.get("promised_iso") else "") for p in pos]
            topic = (f"acknowledgement of purchase order{'s' if len(ids) > 1 else ''} {', '.join(ids)}" if mode == "ack"
                     else f"confirmed delivery date for {', '.join(ids)}")
            ask = ("Please reply to confirm that you have received and accepted each purchase order." if mode == "ack"
                   else "Please reply with a firm ship date (YYYY-MM-DD) for each order.")
            tid, mid = f"text_{vid}", f"mail_{vid}"
            mails.append(mid)
            steps.append({"id": tid, "capability": "mail.compose",
                          "inputs": {"to": vid, "kind": "request", "topic": topic, "points": lines, "ask": ask, "category": mode,
                                     "meta": {"po": ", ".join(ids)}},
                          "rationale": f"Write one consolidated {'acknowledgement' if mode == 'ack' else 'delivery-date'} request to {vendor['name']} covering {', '.join(ids)}."})
            steps.append({"id": mid, "capability": "mailbox.send", "depends_on": [tid], "inputs": f"${tid}.output",
                          "idempotency_key": f"po-{mode}:{vid}:{'+'.join(ids)}:wk{int(ctx.now // 7)}",
                          "wait_for": {"event": "reply", "match": {"from": vid}, "deadline_days": 3},
                          "rationale": f"Send it to {vid} and wait for their reply."})
            if mode == "ack":
                for pid in ids:
                    steps.append({"id": f"ack_{pid}", "capability": "po.mark_acknowledged", "depends_on": [mid],
                                  "if": {"in": [f"${mid}.reply.intent", ["ack", "promise"]]}, "inputs": {"po_id": pid},
                                  "rationale": f"Record {pid} as acknowledged once {vid} confirms."})
            elif len(ids) == 1:   # one order per email: a date in the reply can only mean that order
                steps.append({"id": f"eta_{ids[0]}", "capability": "po.update_delivery", "depends_on": [mid],
                              "if": {"eq": [f"${mid}.reply.intent", "promise"]},
                              "inputs": {"po_id": ids[0], "promised_iso": f"${mid}.reply.promised_iso", "reason": f"confirmed by {vid} in reply"},
                              "rationale": f"Record the date {vid} gave for {ids[0]} (only when the reply contains a real date)."})
        deps = [s["id"] for s in steps]
        out = {"output": {"vendors": sorted(by_vendor), "emails_planned": len(mails), "orders": sorted(p["id"] for pos in by_vendor.values() for p in pos)},
               "sources": [f"po:{p['id']}" for pos in by_vendor.values() for p in pos], "confidence": 0.95}
        if steps:
            out["spawn_steps"] = steps
            out["add_deps"] = {t: deps for t in inputs.get("hold", ["report"])}
        return out

    # ---------- bid fan-out (Track 1.2) ----------
    def bid_fanout(self, inputs, ctx):
        leveled = inputs["leveled"]
        rfq = self.store.load("rfq.json")
        steps, ids = [], []
        for b in leveled["bids"]:
            sid = f"compliance_{b['vendor_id']}"
            ids.append(sid)
            steps.append({"id": sid, "capability": "spec.compliance", "inputs": {"spec_id": rfq["spec_id"], "vendor_id": b["vendor_id"]},
                          "rationale": f"Check {b['vendor_id']}'s datasheet against spec {rfq['spec_id']} before it can be awarded."})
        steps.append({"id": "window", "capability": "risk.assess",
                      "inputs": {"mode": "award_window", "activity": rfq["activity"], "category": rfq["category"],
                                 "candidates": [{"vendor_id": b["vendor_id"], "lead_weeks": b["lead_weeks"], "extra_days": b["extra_days"]}
                                                for b in leveled["bids"]]},
                      "rationale": f"Compute delivery P50/P90 and latest order date for each bidder against {rfq['activity']}."})
        ids.append("window")
        return {"output": {"specialists_called": ids}, "sources": [f"rfq:{rfq['id']}"], "spawn_steps": steps,
                "add_deps": {"decide": ids}, "confidence": 0.95}

    # ---------- the conductor ----------
    def decide(self, inputs, ctx):
        res = ctx.results()
        comp = {k.split("_", 1)[1]: v["output"] for k, v in res.items() if k.startswith("compliance_") and v.get("output")}
        win = {c["vendor_id"]: c for c in (res.get("window", {}).get("output") or {}).get("candidates", [])}
        leveled, budget = inputs["leveled"], inputs.get("budget")
        order_by = to_day(inputs["order_by_iso"]) if inputs.get("order_by_iso") else None
        cands, conflicts = [], []
        no_budget = budget is None
        for b in leveled["bids"]:
            vid, c, w = b["vendor_id"], comp.get(b["vendor_id"]), win.get(b["vendor_id"])
            within = budget is None or b["adjusted_price"] <= budget
            why = []
            if c is None:
                verdict, why = "blocked", ["no compliance result available"]
            elif c["overall"] == "deviates":
                bad = [l for l in c["lines"] if l["status"] == "deviates"]
                verdict = "rejected"
                why = [f"deviates from {l['citation']['spec']}: requires {l['required']}, provides {l['provided']} ({l['citation']['datasheet']})" for l in bad]
            elif c["overall"] == "incomplete":
                miss = [l for l in c["lines"] if l["status"] in ("missing", "unverifiable")]
                verdict = "blocked"
                why = [f"spec evidence incomplete for {l['citation']['spec']} ({l['requirement']}): {l['citation']['datasheet']}" for l in miss]
            elif not within:
                verdict, why = "rejected", [f"adjusted price {b['adjusted_price']:,.0f} exceeds budget {budget:,.0f}"]
            else:
                verdict, why = "eligible", ["complies with spec and fits budget"]
            cands.append({"vendor_id": vid, "rank_by_price": b["rank"], "bid_price": b["bid_price"], "adjusted_price": b["adjusted_price"],
                          "within_budget": within, "compliance": c["overall"] if c else None, "verdict": verdict, "reasons": why,
                          "schedule": w, "flags": b["flags"]})
        eligible = [c for c in cands if c["verdict"] == "eligible"]
        top = leveled["recommendation"]["vendor_id"]
        award, warnings, escalate = None, [], None
        if eligible:
            pick = min(eligible, key=lambda c: c["adjusted_price"])
            w = pick["schedule"] or {}
            if pick["vendor_id"] != top:
                t = next(c for c in cands if c["vendor_id"] == top)
                conflicts.append({"between": ["bid_leveler", "spec_compliance"],
                                  "detail": f"bid_leveler ranked {top} first on price, but it is {t['verdict']}: {'; '.join(t['reasons'])}. "
                                            f"Award moved to {pick['vendor_id']}."})
            if w and order_by is not None and order_by > w["latest_order_day"]:
                msg = (f"Requested order-by date {to_iso(order_by)} is later than the latest viable order date "
                       f"{w['latest_order_iso']} for {pick['vendor_id']} (P50). Order now to hold {inputs.get('activity', 'the schedule')}.")
                conflicts.append({"between": ["request", "risk.assess"], "detail": msg})
                warnings.append(msg)
            if w and w.get("level") in ("high", "critical"):
                warnings.append(f"Delivery risk {w['level']}: P90 arrival {w['arrival_if_ordered_now_p90_iso']} vs need {(res.get('window', {}).get('output') or {}).get('need_start_iso')}.")
            if no_budget:
                warnings.append("No budget was given in the request, so the budget check was skipped. Confirm the budget before approving.")
            if order_by is None:
                warnings.append("No order-by date was given, so no deadline check was made.")
            vendor = self.store.vendor(pick["vendor_id"])
            award = {"vendor_id": pick["vendor_id"], "name": vendor["name"], "bid_price": pick["bid_price"],
                     "adjusted_price": pick["adjusted_price"], "lead_weeks": next(b["lead_weeks"] for b in leveled["bids"] if b["vendor_id"] == pick["vendor_id"]),
                     "latest_order_iso": w.get("latest_order_iso"), "order_now": bool(w and order_by is not None and order_by > w["latest_order_day"]),
                     "warnings": warnings}
        else:
            blocked = [c for c in cands if c["verdict"] == "blocked"]
            escalate = ("No bidder is both spec-compliant and within budget. " +
                        ("Clarification needed from: " + ", ".join(c["vendor_id"] for c in blocked) + ". " if blocked else "") +
                        "Decide whether to request clarifications, re-bid, or adjust budget.")
            conflicts.append({"between": ["bid_leveler", "spec_compliance"], "detail": escalate})
        out = {"award": award, "candidates": cands, "conflicts": conflicts, "budget": budget, "order_by_iso": inputs.get("order_by_iso")}
        r = {"output": out, "sources": sorted({s for c in cands for s in (c["schedule"] or {}).get("sources", [])} |
                                              set(leveled.get("sources", [])) | {"spec:26_13_00"}),
             "confidence": 0.85 if award else 0.9, "facts": {"decision": award["vendor_id"] if award else None}}
        if escalate:
            r["escalate"] = escalate
        return r

    # ---------- PO transmittal helper ----------
    def po_mail(self, inputs, ctx):
        """Builds the email for a PO from the PO record (templated, no free text)."""
        po, vendor = inputs["po"], self.store.vendor(inputs["po"]["vendor_id"])
        subject, body = po_email(vendor, po)
        return {"output": {"to": vendor["id"], "subject": subject, "body": body, "category": "po", "meta": {"po": po["id"]}},
                "sources": [f"po:{po['id']}"], "confidence": 0.99}

    def capabilities(self):
        return [Capability("plan.po_fanout", self.po_fanout, "read_only",
                           "Expand open purchase orders into one email per vendor (mode ack = ask them to acknowledge, eta = ask for a firm ship date) plus record updates when they reply",
                           inputs={"orders": "output of po.list", "mode": "ack|eta", "hold": "optional list of later step ids that must wait"}),
                Capability("plan.chase_fanout", self.chase_fanout, "read_only", "Expand overdue submittals into one email per vendor plus log updates",
                           inputs={"late": "output of submittal_log.late"}),
                Capability("plan.bid_fanout", self.bid_fanout, "read_only", "Expand a leveled bid package into compliance and schedule checks",
                           inputs={"leveled": "output of bid.level"}),
                Capability("conductor.decide", self.decide, "read_only", "Cross-examine specialist outputs, catch disagreements, decide award",
                           inputs={"leveled": "output of bid.level", "budget": "number", "order_by_iso": "YYYY-MM-DD"}),
                Capability("mail.compose_po", self.po_mail, "read_only", "Compose the templated PO email", inputs={"po": "output of po.create"})]


# =====================================================================================
class Reporter:
    """Builds the report a project manager reads. Only states what the step results and sources support."""

    def __init__(self, store):
        self.store = store

    def compose(self, inputs, ctx):
        eng, job = ctx.engine, ctx.job_id
        steps = eng.step_details(job)
        by_cap = lambda cap: [s for s in steps if s["capability"] == cap and s["result"]]
        out, md, src = {}, [f"# {inputs.get('title', 'Job report')}", ""], set()
        sent = [s for s in steps if s["capability"] == "mailbox.send" and s["result"]]   # any step that actually sent mail
        work = [s for s in steps if s["capability"] != "report.compose"]
        done = sum(1 for s in work if s["status"] in ("done", "skipped"))
        md += ["## Summary", f"- Steps completed: {done} of {len(work)} (this report excluded)", f"- Emails sent: {len(sent)}"]
        meta = json.loads(eng.con.execute("SELECT meta FROM jobs WHERE id=?", (job,)).fetchone()["meta"] or "{}")
        if meta.get("coverage_note"):
            md += ["", "> **Scope note:** " + meta["coverage_note"]]
        replies = [s for s in sent if (s["result"] or {}).get("reply")]
        silent = [s for s in sent if not (s["result"] or {}).get("reply")]
        if sent:
            md.append(f"- Replies received: {len(replies)}; no reply yet or at deadline: {len(silent)}")
        for s in by_cap("submittal_log.late")[:1]:
            rows = s["result"]["output"]
            out["late_submittals"] = rows
            src |= set(s["result"]["sources"])
            md += ["", "## Overdue submittals", "| ID | Item | Vendor | Days late |", "|---|---|---|---|"]
            md += [f"| {r['id']} | {r['item']} | {r['vendor_id']} | {r['days_late']} |" for r in rows]
        if sent:
            md += ["", "## Emails and responses", "| Recipient | Subject | Outcome |", "|---|---|---|"]
            for s in sent:
                rep = (s["result"] or {}).get("reply")
                to = s["result"]["output"]["to"]
                said = " ".join((rep or {}).get("text", "").split())[:110].replace("|", "/")
                late = eng.recall(job, f"{s['id']}.late_reply")
                later = (f"; **later reply day {late.get('day', '?')}**: " + " ".join(late.get("text", "").split())[:110].replace("|", "/")
                         + (f" (date given: {late['promised_iso']})" if late.get("promised_iso") else "")) if late else ""
                md.append(f"| {to} | {s['result']['output'].get('subject', '')[:60]} | " +
                          (f"replied day {rep.get('day', '?')}: {said or 'no text'}" + (f" (date given: {rep['promised_iso']})" if rep.get("promised_iso") else "") if rep else "no reply") + later + " |")
            out["emails"] = [{"to": s["result"]["output"]["to"], "replied": bool((s["result"] or {}).get("reply"))} for s in sent]
        for s in by_cap("risk.assess"):
            o = s["result"]["output"]
            src |= set(s["result"]["sources"])
            if o["mode"] == "orders":
                out["risk"] = o
                md += ["", "## Schedule risk (ranked, P50 / P90 arrival)",
                       "| Order | Item | Level | Arrival P50 | Arrival P90 | Latest start | Project delay P50 (d) | Confidence |",
                       "|---|---|---|---|---|---|---|---|"]
                md += [f"| {i['po']} | {i['item']} | **{i['level']}** | {i['arrival_p50_iso']} | {i['arrival_p90_iso']} | "
                       f"{i['latest_start_iso']} | {i['project_delay_p50_days']} | {i['confidence']} |" for i in o["items"]]
                md += ["", "### Recommended actions"] + [f"- **{i['po']} ({i['level']}):** {i['suggestion']}" for i in o["items"] if i["level"] != "low"]
                md += ["", "### Why (drivers)"] + [f"- {i['po']}: " + "; ".join(i["drivers"]) for i in o["items"] if i["level"] != "low"]
                if o["assumptions"]:
                    md += ["", "### Assumptions"] + [f"- {a}" for a in o["assumptions"]]
        for s in by_cap("bid.level")[:1]:
            o = s["result"]["output"]
            src |= set(s["result"]["sources"])
            md += ["", "## Bid leveling", "| Vendor | Bid | Excluded scope | Adjusted | Flags |", "|---|---|---|---|---|"]
            md += [f"| {b['vendor_id']} | {b['bid_price']:,.0f} | {', '.join(b['excluded'] + b['unaddressed']) or '-'} | {b['adjusted_price']:,.0f} | {'; '.join(b['flags']) or '-'} |"
                   for b in o["bids"]]
        for s in by_cap("conductor.decide")[:1]:
            o = s["result"]["output"]
            src |= set(s["result"]["sources"])
            out["decision"] = o
            md += ["", "## Decision and cross-checks"]
            for c in o["candidates"]:
                md.append(f"- **{c['vendor_id']}**: {c['verdict']} - " + "; ".join(c["reasons"]))
            if o["award"]:
                a = o["award"]
                md.append(f"- **Award: {a['vendor_id']} ({a['name']})** bid {a['bid_price']:,.0f}, normalised {a['adjusted_price']:,.0f}, budget {format(o['budget'], ',.0f') if o['budget'] else 'not given'}.")
                md += [f"  - Warning: {w}" for w in a["warnings"]]
            md += ["", "### Disagreements caught between specialists"] + ([f"- {c['detail']}" for c in o["conflicts"]] or ["- none"])
        upd = by_cap("po.update_delivery") + by_cap("po.mark_acknowledged")
        if upd:
            md += ["", "## Purchase order records updated"]
            for s in upd:
                o = s["result"]["output"]
                src |= set(s["result"]["sources"])
                md.append(f"- {o['po']}: delivery date recorded as {o['promised_iso']}" if "promised_iso" in o else f"- {o['po']}: marked acknowledged")
        pos = by_cap("po.create")
        if pos:
            p = pos[0]["result"]["output"]
            md += ["", "## Order", f"- {p['id']} placed with {p['vendor_id']} for {p['amount']:,.0f} on {p['order_iso']} (approved by a person)."]
        for s in by_cap("doc.search")[:1]:
            src |= set(s["result"]["sources"])
            hits = Composer._relevant(s["result"]["output"][:4])      # same relevance rule the emails use: do not list passages that are not about the topic
            md += ["", "## Reference documents consulted"] + [f"- {h['source']}: {Composer._clean(h['text'])[:110]}" for h in hits]
        pend = [i for i in eng.inbox() if i["job_id"] == job]
        md += ["", "## Needs your attention"] + ([f"- ({i['role']}) {i['reason'][:200]}" for i in pend] or ["- nothing pending"])
        out["needs_attention"] = [i["reason"] for i in pend]
        md += ["", "## Sources", ", ".join(sorted(src)) or "n/a"]
        return {"output": {**out, "markdown": "\n".join(md)}, "sources": sorted(src)}

    def capabilities(self):
        return [Capability("report.compose", self.compose, "read_only", "Compose the final report from this job's step results",
                           inputs={"title": "text"})]
