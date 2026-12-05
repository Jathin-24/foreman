"""Builds the SYNTHETIC 'Project Alpha' dataset. Nothing here is real client data.

Realism comes from public lead-time ranges (see docs/STATS.md); vendor names are fictional and
tagged '(synthetic)'. Run:  python data/generate.py
"""
import json
import os
from datetime import date

OUT = os.path.join(os.path.dirname(__file__), "project_alpha")
BASE = date(2026, 12, 2)


def day(iso):
    return (date.fromisoformat(iso) - BASE).days


def w(path, obj):
    os.makedirs(os.path.dirname(os.path.join(OUT, path)), exist_ok=True)
    with open(os.path.join(OUT, path), "w") as f:
        if isinstance(obj, str):
            f.write(obj)
        else:
            json.dump(obj, f, indent=2)


vendors = [
    {"id": "V-001", "name": "Voltrix Power Systems (synthetic)", "trade": "switchgear", "email": "projects@voltrix.example",
     "sim": {"chase": {"delay": 1, "text": "Thanks for the note on {ids}. We will resubmit by {promise}."},
             "po": {"delay": 1, "text": "Purchase order {po} received and acknowledged. Production slot confirmation to follow."}}},
    {"id": "V-002", "name": "Northgrid Electric (synthetic)", "trade": "switchgear", "email": "sales@northgrid.example",
     "sim": {"chase": {"delay": 2, "text": "We will resubmit {ids} by {promise}."},
             "po": {"delay": 2, "text": "Purchase order {po} received."}}},
    {"id": "V-003", "name": "Cobalt Switchworks (synthetic)", "trade": "switchboards", "email": "orders@cobalt.example",
     "sim": {"chase": None, "po": None}},   # a vendor who never answers
    {"id": "V-004", "name": "Aerolift UPS Co. (synthetic)", "trade": "ups", "email": "submittals@aerolift.example",
     "sim": {"chase": {"delay": 1, "text": "Apologies for the delay. Revised {ids} will be sent by {promise}."}, "po": None}},
    {"id": "V-005", "name": "Glacier Cooling Inc. (synthetic)", "trade": "chillers", "email": "pm@glacier.example",
     "sim": {"chase": {"delay": 3, "text": "Understood. {ids} will be resubmitted on {promise}."}, "po": None}},
    {"id": "V-006", "name": "Pinnacle Fire Systems (synthetic)", "trade": "fire alarm", "email": "docs@pinnacle.example",
     "sim": {"chase": {"delay": 1, "text": "Resubmitting {ids} by {promise}."}, "po": None}},
    {"id": "V-007", "name": "Titan Transformers (synthetic)", "trade": "transformers", "email": "projects@titan.example",
     "sim": {"chase": {"delay": 2, "text": "Thanks for the reminder. We will resubmit {ids} by {promise}."}, "po": None}},
]
PROMISES = {"V-001": "2026-12-12", "V-002": "2026-12-12", "V-004": "2026-12-10", "V-005": "2026-12-09",
            "V-006": "2026-12-08", "V-007": "2026-12-14"}
for v in vendors:
    v["promise_iso"] = PROMISES.get(v["id"])

# What each vendor says when asked to acknowledge a PO ("ack") or to give a firm ship date ("eta"). V-003 never answers.
# ETA_ISO is the date they confirm for their open order: V-007 slips two weeks, V-004 holds, V-005 pulls in a week.
ETA_ISO = {"V-007": "2027-10-04", "V-004": "2027-07-20", "V-005": "2027-08-03"}
for v in vendors:
    if v["id"] == "V-003":
        continue
    v["sim"]["ack"] = {"delay": 1, "text": "Confirming we have received {po} and it is acknowledged on our side."}
    if v["id"] in ETA_ISO:
        v["eta_iso"] = ETA_ISO[v["id"]]
        v["sim"]["eta"] = {"delay": 2, "text": "For {po}, our confirmed ship date is {promise}."}
    else:
        v["sim"]["eta"] = {"delay": 2, "text": "For {po}, we will confirm the ship date after our production meeting."}
w("vendors.json", vendors)

# Project team: people the agent may write to besides vendors (the same closed address book).
w("contacts.json", [
    {"id": "T-001", "name": "Harlow & Pike Architects (synthetic)", "role": "architect", "person": "Architect of record", "email": "rfi@harlowpike.example",
     "sim": {"rfi": {"delay": 2, "text": "RFI received and logged. We will issue a written clarification by 2026-12-09."},
             "notice": {"delay": 1, "text": "Noted, thank you."}}},
    {"id": "T-002", "name": "Meridian Engineering (synthetic)", "role": "engineer_of_record", "person": "Electrical engineer of record", "email": "projects@meridianeng.example",
     "sim": {"rfi": {"delay": 3, "text": "Received. Breaker ratings are being rechecked against the short-circuit study; response by 2026-12-10."},
             "notice": {"delay": 1, "text": "Acknowledged."}}},
    {"id": "T-003", "name": "Project Alpha Site Office (synthetic)", "role": "site_superintendent", "person": "Site superintendent", "email": "site@projectalpha.example",
     "sim": {"notice": {"delay": 1, "text": "Understood, we will plan the Level 1 electrical room access around this."},
             "rfi": {"delay": 1, "text": "Passing this to the project engineer today."}}},
    {"id": "T-004", "name": "Alpha Owner Representative (synthetic)", "role": "owner_representative", "person": "Owner's representative", "email": "owner-rep@alphaowner.example",
     "sim": {"notice": {"delay": 2, "text": "Thank you for the update."}}},
])

sub = lambda i, item, v, due, st, po, act, cat: {"id": i, "item": item, "vendor_id": v, "due_day": day(due), "due_iso": due,
                                                  "status": st, "po": po, "activity": act, "category": cat, "spec": None}
w("submittals.json", [
    sub("SUB-12", "2500 kVA padmount transformer", "V-007", "2026-11-16", "open", "PO-2003", "A-140", "transformer"),
    sub("SUB-14", "1 MW UPS system", "V-004", "2026-11-20", "open", "PO-2004", "A-160", "ups"),
    sub("SUB-15", "UPS battery cabinets", "V-004", "2026-11-22", "open", "PO-2004", "A-160", "ups"),
    sub("SUB-17", "Air-cooled chiller 1200 ton", "V-005", "2026-11-24", "open", "PO-2005", "A-170", "chiller"),
    sub("SUB-19", "480 V switchboards", "V-003", "2026-11-23", "open", "PO-2006", "A-150", "switchboard"),
    sub("SUB-21", "Fire alarm control panel", "V-006", "2026-12-01", "open", None, None, "fire"),
    sub("SUB-23", "Generator controls", "V-005", "2026-11-10", "approved", None, None, "generator"),
    sub("SUB-25", "Cable tray", "V-006", "2026-12-20", "open", None, None, "cable"),
    sub("SUB-27", "Transformer accessories", "V-007", "2026-11-18", "approved_as_noted", "PO-2003", "A-140", "transformer"),
])
po = lambda i, item, v, order, prom, amt, qw, act, cat: {"id": i, "item": item, "vendor_id": v, "order_iso": order,
                                                          "order_day": day(order), "promised_iso": prom, "promised_day": day(prom),
                                                          "amount": amt, "quoted_weeks": qw, "activity": act, "category": cat,
                                                          "status": "ordered", "idem_key": None, "acknowledged": False}
w("purchase_orders.json", [
    po("PO-2001", "Standby generators", "V-005", "2026-01-12", "2026-09-30", 1900000, 36, None, "generator") | {"status": "delivered", "acknowledged": True},
    po("PO-2003", "2500 kVA padmount transformers", "V-007", "2026-06-15", "2027-09-20", 840000, 68, "A-140", "transformer") | {"acknowledged": True},
    po("PO-2004", "1 MW UPS systems", "V-004", "2026-07-01", "2027-07-20", 610000, 55, "A-160", "ups"),
    po("PO-2005", "Air-cooled chillers", "V-005", "2026-07-20", "2027-08-10", 480000, 54, "A-170", "chiller") | {"acknowledged": True},
    po("PO-2006", "480 V switchboards", "V-003", "2026-08-05", "2027-08-09", 380000, 53, "A-150", "switchboard"),
])
w("schedule.json", {"project": "Project Alpha (synthetic data center)", "activities": [
    {"id": "A-100", "name": "Site mobilization", "duration": 30, "preds": []},
    {"id": "A-110", "name": "Foundations", "duration": 90, "preds": ["A-100"]},
    {"id": "A-120", "name": "Structure and envelope", "duration": 150, "preds": ["A-110"]},
    {"id": "A-130", "name": "Electrical rough-in", "duration": 40, "preds": ["A-120"]},
    {"id": "A-140", "name": "Install transformers", "duration": 20, "preds": ["A-130"]},
    {"id": "A-150", "name": "Install switchgear and switchboards", "duration": 30, "preds": ["A-130"]},
    {"id": "A-160", "name": "Install UPS", "duration": 25, "preds": ["A-130"]},
    {"id": "A-170", "name": "Install chillers (Level 3 plant room)", "duration": 25, "preds": ["A-120"]},
    {"id": "A-180", "name": "Cable and terminations", "duration": 40, "preds": ["A-140", "A-150", "A-160"]},
    {"id": "A-190", "name": "Testing and commissioning", "duration": 60, "preds": ["A-180", "A-170"]},
    {"id": "A-200", "name": "Energization milestone", "duration": 0, "preds": ["A-190"]},
]})
ratios = {"transformer": [1.0, 1.05, 1.1, 1.12, 1.2, 1.25, 1.3, 1.35, 1.4, 1.0, 1.08, 1.15],
          "switchgear": [0.98, 1.0, 1.02, 1.05, 1.1, 1.1, 1.15, 1.2, 1.25, 1.3, 1.0, 1.08],
          "switchboard": [0.98, 1.0, 1.02, 1.05, 1.08, 1.1, 1.15, 1.2, 1.25, 1.28, 1.0, 1.06],
          "ups": [0.97, 1.0, 1.0, 1.03, 1.05, 1.06, 1.08, 1.1, 1.12, 1.15, 1.2, 1.0],
          "chiller": [0.97, 1.0, 1.0, 1.03, 1.05, 1.07, 1.08, 1.1, 1.12, 1.18, 1.22, 1.0],
          "generator": [1.0, 1.02, 1.05, 1.1, 1.15, 1.2, 1.25, 1.0, 1.04, 1.08]}
base_q = {"transformer": 64, "switchgear": 40, "switchboard": 44, "ups": 40, "chiller": 44, "generator": 36}
w("lead_time_history.json", {
    "note": "SYNTHETIC history (quoted vs actual weeks), shaped by public 2026 lead-time reports. See docs/DATA.md.",
    "samples": {c: [{"quoted_weeks": base_q[c] + (i % 4) * 2, "actual_weeks": round((base_q[c] + (i % 4) * 2) * r, 1)}
                    for i, r in enumerate(rs)] for c, rs in ratios.items()}})

# ---- 480 V switchgear package (Track 1.2) ----
w("rfq.json", {"id": "RFQ-480V-01", "title": "480 V switchgear package", "activity": "A-150", "category": "switchgear",
               "spec_id": "26_13_00", "scope": [
    {"id": "S1", "name": "4000 A main-tie-main lineup", "keywords": ["main-tie-main", "lineup", "4000a"]},
    {"id": "S2", "name": "24 feeder breakers", "keywords": ["feeder breaker"]},
    {"id": "S3", "name": "Metering and power monitoring", "keywords": ["metering", "power monitoring"]},
    {"id": "S4", "name": "Arc-flash mitigation (maintenance mode)", "keywords": ["arc-flash", "arc flash"]},
    {"id": "S5", "name": "Factory witness test", "keywords": ["factory witness", "witness test", "factory test"]},
    {"id": "S6", "name": "Seismic certification (IBC 2021)", "keywords": ["seismic"]},
    {"id": "S7", "name": "Freight and offloading to site", "keywords": ["freight", "offloading", "fob"]},
    {"id": "S8", "name": "Onsite commissioning support", "keywords": ["commissioning"]},
    {"id": "S9", "name": "Two spare breakers", "keywords": ["spare breaker", "spare"]}]})
w("scope_adders.json", {"note": "SYNTHETIC planning allowances used to normalise excluded scope. Replace with estimator data.",
                        "adders": {"S5": 18000, "S6": 35000, "S7": 22000, "S8": 45000, "S9": 28000,
                                   "S3": 15000, "S4": 40000}})
w("bids.json", [
    {"vendor_id": "V-001", "price": 1020000, "lead_weeks": 34,
     "inclusions": ["4000A main-tie-main lineup with 24 feeder breakers", "Revenue-grade metering and power monitoring",
                    "Arc-flash maintenance mode on all breakers", "Factory witness test at manufacturer plant",
                    "Seismic certification to IBC 2021 included", "Two (2) spare breakers"],
     "exclusions": ["Freight and offloading to site are excluded.", "Onsite commissioning support is by others."],
     "clarifications": ["Pricing valid 45 days.", "Lead time starts upon approved submittals."],
     "terms": {"down_payment_pct": 30, "validity_days": 45}},
    {"vendor_id": "V-002", "price": 1085000, "lead_weeks": 30,
     "inclusions": ["4000A lineup with 24 feeder breakers", "Metering and power monitoring", "Arc-flash maintenance mode",
                    "Factory witness test", "Freight to site included", "Commissioning support included (5 days)"],
     "exclusions": ["Spare breakers are not included.", "Seismic certification available at additional cost."],
     "clarifications": ["Pricing valid 30 days.", "Lead time starts upon approved submittals."],
     "terms": {"down_payment_pct": 20, "validity_days": 30}},
    {"vendor_id": "V-003", "price": 880000, "lead_weeks": 38,
     "inclusions": ["4000A main-tie-main lineup with 24 feeder breakers", "Metering and power monitoring",
                    "Arc-flash mitigation provided as standard"],
     "exclusions": ["Factory witness test excluded.", "FOB factory; freight and offloading excluded.",
                    "Commissioning by others.", "Seismic certification excluded."],
     "clarifications": ["Pricing valid 14 days.", "Lead time from order date."],
     "terms": {"down_payment_pct": 50, "validity_days": 14}},
])
spec_lines = [
    {"ref": "26 13 00 §2.2.A", "parameter": "short_circuit_rating", "label": "Short-circuit rating", "op": ">=", "value": 65, "unit": "kA"},
    {"ref": "26 13 00 §2.3.B", "parameter": "bus_rating", "label": "Main bus rating", "op": ">=", "value": 4000, "unit": "A"},
    {"ref": "26 13 00 §2.5.C", "parameter": "arc_flash_mitigation", "label": "Arc-flash mitigation", "op": "==", "value": "maintenance mode", "unit": None},
    {"ref": "26 13 00 §2.6.A", "parameter": "enclosure", "label": "Enclosure type", "op": "in", "value": ["NEMA 1", "NEMA 3R"], "unit": None},
    {"ref": "26 13 00 §2.7.A", "parameter": "seismic_certification", "label": "Seismic certification", "op": "==", "value": "IBC 2021", "unit": None},
    {"ref": "26 13 00 §2.1.A", "parameter": "voltage", "label": "System voltage", "op": "==", "value": 480, "unit": "V"},
]
w("specs/26_13_00.json", {"id": "26_13_00", "title": "480 V switchgear", "requirements": spec_lines})
md = ["# Spec 26 13 00 - 480 V Switchgear (synthetic)", ""] + [
    f"- **{r['ref']}** {r['label']}: {r['op']} {r['value']}{(' ' + r['unit']) if r['unit'] else ''}" for r in spec_lines]
w("docs/26_13_00_switchgear.md", "\n".join(md) + "\n")
ds = lambda vid, doc, params: {"vendor_id": vid, "document": doc, "params": params}
p = lambda v, u, pg: {"value": v, "unit": u, "page": pg}
w("datasheets/V-001.json", ds("V-001", "Voltrix SG-4000 datasheet rev C (synthetic)", {
    "short_circuit_rating": p(65, "kA", 3), "bus_rating": p(4000, "A", 3), "arc_flash_mitigation": p("maintenance mode", None, 5),
    "enclosure": p("NEMA 1", None, 2), "seismic_certification": p("IBC 2021", None, 7), "voltage": p(480, "V", 2)}))
w("datasheets/V-002.json", ds("V-002", "Northgrid NG-480 datasheet rev B (synthetic)", {
    "short_circuit_rating": p(50, "kA", 4), "bus_rating": p(4000, "A", 4), "arc_flash_mitigation": p("maintenance mode", None, 6),
    "enclosure": p("NEMA 1", None, 2), "seismic_certification": p("IBC 2021", None, 8), "voltage": p(480, "V", 2)}))
w("datasheets/V-003.json", ds("V-003", "Cobalt CX-480 datasheet rev A (synthetic)", {
    "short_circuit_rating": p(65000, "A", 3), "bus_rating": p(4000, "A", 3), "enclosure": p("NEMA 3R", None, 2),
    "seismic_certification": p("IBC 2021", None, 6), "voltage": p(480, "V", 2)}))   # arc-flash page missing on purpose
w("docs/project_notes.md", "# Project Alpha notes (synthetic)\n\n- Level 3 plant room houses the chillers (A-170) and chilled-water pumps.\n"
  "- Switchgear lineup is installed in the Level 1 electrical room (A-150).\n- Energization milestone A-200 is the contractual date.\n"
  "- Submittal review cycle assumed 14 days per the specs (Division 01).\n")
w("docs/rfq_480v.md", "# RFQ-480V-01 - 480 V switchgear package (synthetic)\n\nScope items S1-S9 must be priced. Bidders must state exclusions explicitly.\n"
  "Award recommendation must consider spec compliance (26 13 00), budget and delivery against activity A-150.\n")
print("dataset written to", OUT)
