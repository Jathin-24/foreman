# 480 V switchgear package: award recommendation and order

## Summary
- Steps completed: 11 of 11 (this report excluded)
- Emails sent: 1
- Vendor replies received: 1; no reply yet or at deadline: 0

## Emails and responses
| Vendor | Subject | Outcome |
|---|---|---|
| V-001 | Purchase order PO-2007 for 480 V switchgear package | replied day 1.0: promised no date given |

## Bid leveling
| Vendor | Bid | Excluded scope | Adjusted | Flags |
|---|---|---|---|---|
| V-003 | 880,000 | S5, S6, S7, S8, S9 | 1,028,000 | down payment 50% exceeds 30% guideline; bid valid only 14 days; scope not addressed: S9 |
| V-001 | 1,020,000 | S7, S8 | 1,087,000 | lead time starts only after approved submittals (adds review cycle) |
| V-002 | 1,085,000 | S6, S9 | 1,148,000 | lead time starts only after approved submittals (adds review cycle) |

## Decision and cross-checks
- **V-003**: blocked - spec evidence incomplete for 26 13 00 §2.5.C (Arc-flash mitigation): Cobalt CX-480 datasheet rev A (synthetic) (parameter not found)
- **V-001**: eligible - complies with spec and fits budget
- **V-002**: rejected - deviates from 26 13 00 §2.2.A: requires >= 65 kA, provides 50 kA (Northgrid NG-480 datasheet rev B (synthetic) p.4)
- **Award: V-001 (Voltrix Power Systems (synthetic))** bid 1,020,000, normalised 1,087,000, budget 1,150,000.
  - Warning: Requested order-by date 2027-03-15 is later than the latest viable order date 2027-01-06 for V-001 (P50). Order now to hold A-150.
  - Warning: Delivery risk high: P90 arrival 2027-10-12 vs need 2027-10-08.

### Disagreements caught between specialists
- bid_leveler ranked V-003 first on price, but it is blocked: spec evidence incomplete for 26 13 00 §2.5.C (Arc-flash mitigation): Cobalt CX-480 datasheet rev A (synthetic) (parameter not found). Award moved to V-001.
- Requested order-by date 2027-03-15 is later than the latest viable order date 2027-01-06 for V-001 (P50). Order now to hold A-150.

## Order
- PO-2007 placed with V-001 for 1,020,000 on 2026-12-02 (approved by a person).

## Reference documents consulted
- doc:rfq_480v.md#L1: # RFQ-480V-01 - 480 V switchgear package (synthetic)
- doc:26_13_00_switchgear.md#L1: # Spec 26 13 00 - 480 V Switchgear (synthetic)
- doc:rfq_480v.md#L3: Scope items S1-S9 must be priced. Bidders must state exclusions explicitly.
- doc:rfq_480v.md#L4: Award recommendation must consider spec compliance (26 13 00), budget and delivery against activity A-150.

## Needs your attention
- nothing pending

## Sources
bid:V-001, bid:V-002, bid:V-003, doc:26_13_00_switchgear.md#L1, doc:rfq_480v.md#L1, doc:rfq_480v.md#L3, doc:rfq_480v.md#L4, history:switchgear, rfq:RFQ-480V-01, schedule:A-150, scope_adders, spec:26_13_00