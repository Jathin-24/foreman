# Purchase orders: delivery dates

## Summary
- Steps completed: 15 of 15 (this report excluded)
- Emails sent: 4
- Replies received: 3; no reply yet or at deadline: 1

## Emails and responses
| Recipient | Subject | Outcome |
|---|---|---|
| V-003 | Request: confirmed delivery date for PO-2006 | no reply |
| V-004 | Request: confirmed delivery date for PO-2004 | replied day 2.0: For PO-2004, our confirmed ship date is 2027-07-20. (date given: 2027-07-20) |
| V-005 | Request: confirmed delivery date for PO-2005 | replied day 2.0: For PO-2005, our confirmed ship date is 2027-08-03. (date given: 2027-08-03) |
| V-007 | Request: confirmed delivery date for PO-2003 | replied day 2.0: For PO-2003, our confirmed ship date is 2027-10-04. (date given: 2027-10-04) |

## Schedule risk (ranked, P50 / P90 arrival)
| Order | Item | Level | Arrival P50 | Arrival P90 | Latest start | Project delay P50 (d) | Confidence |
|---|---|---|---|---|---|---|---|
| PO-2003 | 2500 kVA padmount transformers | **critical** | 2028-10-02 | 2028-12-05 | 2027-10-18 | 350 | 0.85 |
| PO-2004 | 1 MW UPS systems | **critical** | 2028-03-30 | 2028-04-21 | 2027-10-13 | 169 | 0.85 |
| PO-2005 | Air-cooled chillers | **critical** | 2028-04-25 | 2028-05-23 | 2027-11-22 | 155 | 0.85 |
| PO-2006 | 480 V switchboards | **high** | 2027-09-14 | 2027-10-27 | 2027-10-08 | 0 | 0.75 |

### Recommended actions
- **PO-2003 (critical):** Escalate V-007 to an executive contact, request expedite or partial shipment of 2500 kVA padmount transformers, evaluate alternates, and ask the scheduler to resequence downstream work.
- **PO-2004 (critical):** Escalate V-004 to an executive contact, request expedite or partial shipment of 1 MW UPS systems, evaluate alternates, and ask the scheduler to resequence downstream work.
- **PO-2005 (critical):** Escalate V-005 to an executive contact, request expedite or partial shipment of Air-cooled chillers, evaluate alternates, and ask the scheduler to resequence downstream work.
- **PO-2006 (high):** Get a firm date in writing, hold weekly check-ins, and pre-qualify an alternate supplier. Vendor has not answered: escalate by phone.

### Why (drivers)
- PO-2003: vendor promised resubmittal 2027-10-04; SUB-12 is 19 days overdue; approval slips 322 days; historical transformer lead times overrun P50 x1.14, P90 x1.35 (n=12)
- PO-2004: vendor promised resubmittal 2027-07-20; SUB-14 is 15 days overdue; approval slips 242 days; historical ups lead times overrun P50 x1.05, P90 x1.15 (n=12)
- PO-2005: vendor promised resubmittal 2027-08-03; SUB-17 is 11 days overdue; approval slips 252 days; historical chiller lead times overrun P50 x1.06, P90 x1.17 (n=12)
- PO-2006: no vendor reply; assumed resubmittal in 7 days; SUB-19 is 12 days overdue; approval slips 19 days; historical switchboard lead times overrun P50 x1.07, P90 x1.25 (n=12)

### Assumptions
- Submittal review takes 14 days.
- Silent vendors are assumed to resubmit in 7 days.
- Lead-time ratios come from synthetic history (docs/DATA.md).

## Purchase order records updated
- PO-2004: delivery date recorded as 2027-07-20
- PO-2005: delivery date recorded as 2027-08-03
- PO-2003: delivery date recorded as 2027-10-04

## Needs your attention
- nothing pending

## Sources
history:chiller, history:switchboard, history:transformer, history:ups, po:PO-2003, po:PO-2004, po:PO-2005, po:PO-2006, reply:in-1-V-004, reply:in-2-V-005, reply:in-3-V-007, schedule:A-140, schedule:A-150, schedule:A-160, schedule:A-170, submittal_log:SUB-12, submittal_log:SUB-14, submittal_log:SUB-17, submittal_log:SUB-19