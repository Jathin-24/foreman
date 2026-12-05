# Late submittals: status and schedule risk

## Summary
- Steps completed: 17 of 17 (this report excluded)
- Emails sent: 4
- Replies received: 4; no reply yet or at deadline: 0

## Overdue submittals
| ID | Item | Vendor | Days late |
|---|---|---|---|
| SUB-12 | 2500 kVA padmount transformer | V-007 | 16 |
| SUB-14 | 1 MW UPS system | V-004 | 12 |
| SUB-15 | UPS battery cabinets | V-004 | 10 |
| SUB-19 | 480 V switchboards | V-003 | 9 |
| SUB-17 | Air-cooled chiller 1200 ton | V-005 | 8 |

## Emails and responses
| Recipient | Subject | Outcome |
|---|---|---|
| V-003 | Overdue submittals on Project Alpha: SUB-19 | replied day 6.0: Apologies for the silence. We will resubmit SUB-19 by 2026-12-12. (date given: 2026-12-12) |
| V-004 | Overdue submittals on Project Alpha: SUB-14, SUB-15 | replied day 1.5: Apologies for the delay. Revised SUB-14, SUB-15 will be sent by 2026-12-10. (date given: 2026-12-10) |
| V-005 | Overdue submittals on Project Alpha: SUB-17 | replied day 3.0: Understood. SUB-17 will be resubmitted on 2026-12-09. (date given: 2026-12-09) |
| V-007 | Overdue submittals on Project Alpha: SUB-12 | replied day 2.0: Thanks for the reminder. We will resubmit SUB-12 by 2026-12-14. (date given: 2026-12-14) |

## Schedule risk (ranked, P50 / P90 arrival)
| Order | Item | Level | Arrival P50 | Arrival P90 | Latest start | Project delay P50 (d) | Confidence |
|---|---|---|---|---|---|---|---|
| PO-2003 | 2500 kVA padmount transformers | **critical** | 2027-11-27 | 2028-01-27 | 2027-10-18 | 40 | 0.85 |
| PO-2006 | 480 V switchboards | **high** | 2027-09-14 | 2027-10-27 | 2027-10-08 | 0 | 0.85 |
| PO-2005 | Air-cooled chillers | **watch** | 2027-09-09 | 2027-10-07 | 2027-11-22 | 0 | 0.85 |
| PO-2004 | 1 MW UPS systems | **low** | 2027-08-21 | 2027-09-12 | 2027-10-13 | 0 | 0.85 |

### Recommended actions
- **PO-2003 (critical):** Escalate V-007 to an executive contact, request expedite or partial shipment of 2500 kVA padmount transformers, evaluate alternates, and ask the scheduler to resequence downstream work.
- **PO-2006 (high):** Get a firm date in writing, hold weekly check-ins, and pre-qualify an alternate supplier.
- **PO-2005 (watch):** Monitor: confirm the resubmittal lands on the promised date; this item is consuming float.

### Why (drivers)
- PO-2003: vendor promised resubmittal 2026-12-14; SUB-12 is 22 days overdue; approval slips 28 days; historical transformer lead times overrun P50 x1.14, P90 x1.35 (n=12)
- PO-2006: vendor promised resubmittal 2026-12-12; SUB-19 is 15 days overdue; approval slips 19 days; historical switchboard lead times overrun P50 x1.07, P90 x1.25 (n=12)
- PO-2005: vendor promised resubmittal 2026-12-09; SUB-17 is 14 days overdue; approval slips 15 days; historical chiller lead times overrun P50 x1.06, P90 x1.17 (n=12)

### Assumptions
- Submittal review takes 14 days.
- Silent vendors are assumed to resubmit in 7 days.
- Lead-time ratios come from synthetic history (docs/DATA.md).

## Needs your attention
- nothing pending

## Sources
history:chiller, history:switchboard, history:transformer, history:ups, po:PO-2003, po:PO-2004, po:PO-2005, po:PO-2006, reply:in-0-V-005, reply:in-1-V-007, reply:in-3-V-004, reply:late-1, schedule:A-140, schedule:A-150, schedule:A-160, schedule:A-170, submittal_log:SUB-12, submittal_log:SUB-14, submittal_log:SUB-15, submittal_log:SUB-17, submittal_log:SUB-19