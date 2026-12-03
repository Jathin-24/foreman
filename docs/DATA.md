# Data: how it was built and what is assumed

**Everything is synthetic.** No confidential or client data is used. Run `python data/generate.py` to rebuild `data/project_alpha/` exactly.

| File | Contents | How it was made |
|---|---|---|
| `vendors.json` | 7 fictional vendors, tagged "(synthetic)", example.com addresses, reply behaviour profile (delay, wording, promised date; V-003 never answers) | Hand-authored to exercise normal, slow and silent vendors |
| `submittals.json` | 9 submittals, 5 more than 7 days late as of 2026-12-02, one approved, one "approved as noted", one not yet due, one under 7 days late | Hand-authored edge mix |
| `purchase_orders.json` | 5 POs (one delivered) linked to submittals and schedule activities | Hand-authored; amounts are plausible, not real |
| `schedule.json` | 11 activities, critical path computed in code (`cpm()`): early/late start and float | Hand-authored durations and logic |
| `lead_time_history.json` | Quoted vs actual weeks per equipment category (6-12 samples each) | Synthetic samples whose overrun ratios (about 0.97-1.40) are shaped by the public lead-time reports in `docs/STATS.md`. **Replace with real history before relying on the ranges** |
| `rfq.json`, `bids.json`, `scope_adders.json` | 480 V switchgear RFQ with 9 scope items; 3 bids with free-text inclusions, exclusions and clarifications; planning allowances for excluded scope | Hand-authored so each bid has a different hidden problem; adders are assumptions, not quotes |
| `specs/26_13_00.json`, `datasheets/V-00x.json` | Spec requirements with clause references; vendor datasheets with page numbers | Hand-authored; V-002 deviates (50 kA vs 65 kA), V-003 omits an arc-flash page and reports 65000 A (unit conversion) |
| `docs/*.md` | Spec text, RFQ text, project notes for search | Generated from the JSON above plus short notes |

## Assumptions the specialists make (shown in every report)

* Submittal review takes 14 days (`REVIEW_DAYS`).
* A silent vendor is assumed to resubmit in 7 days (`DEFAULT_RESUBMIT_LAG`), flagged and given lower confidence.
* Arrival = release day + fabrication days x historical overrun ratio; P50 and P90 use the 50th and 90th percentile ratios.
* A bid whose lead time "starts upon approved submittals" gets +14 days in the delivery analysis.
* Excluded or unaddressed scope is priced with the adders in `scope_adders.json`.

## Using real data
Replace the JSON files (same shapes) or write adapters that implement the same capability functions. The specialists contain no demo-specific logic:
changing the bids, datasheets or history changes the answers (tests: `test_bid_leveler_works_on_new_inputs`, `test_compliance_unit_conversion_and_unverifiable`).
