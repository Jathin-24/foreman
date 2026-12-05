# Report: Reschedule the switchgear delivery to April and notify the site team.

## Summary
- Steps completed: 5 of 5 (this report excluded)
- Emails sent: 0

> **Scope note:** This request includes an action I have no tool for ('reschedule'), and sending a message about something I did not do would be misleading, so this job is limited to a read-only investigation (schedule, open orders, late submittals, project documents). Nothing is sent or changed. Turn on the AI planner, or rephrase using a supported job (chase submittals, order a package, chase PO acknowledgements or delivery dates, send an RFI or a notice to a named role), to have Amber take action.

## Overdue submittals
| ID | Item | Vendor | Days late |
|---|---|---|---|
| SUB-12 | 2500 kVA padmount transformer | V-007 | 16 |
| SUB-14 | 1 MW UPS system | V-004 | 12 |
| SUB-15 | UPS battery cabinets | V-004 | 10 |
| SUB-19 | 480 V switchboards | V-003 | 9 |
| SUB-17 | Air-cooled chiller 1200 ton | V-005 | 8 |
| SUB-21 | Fire alarm control panel | V-006 | 1 |

## Schedule risk (ranked, P50 / P90 arrival)
| Order | Item | Level | Arrival P50 | Arrival P90 | Latest start | Project delay P50 (d) | Confidence |
|---|---|---|---|---|---|---|---|
| PO-2003 | 2500 kVA padmount transformers | **critical** | 2027-11-22 | 2028-01-22 | 2027-10-18 | 35 | 0.75 |
| PO-2006 | 480 V switchboards | **high** | 2027-09-11 | 2027-10-24 | 2027-10-08 | 0 | 0.75 |
| PO-2005 | Air-cooled chillers | **watch** | 2027-09-09 | 2027-10-07 | 2027-11-22 | 0 | 0.75 |
| PO-2004 | 1 MW UPS systems | **low** | 2027-08-20 | 2027-09-11 | 2027-10-13 | 0 | 0.75 |

### Recommended actions
- **PO-2003 (critical):** Escalate V-007 to an executive contact, request expedite or partial shipment of 2500 kVA padmount transformers, evaluate alternates, and ask the scheduler to resequence downstream work.
- **PO-2006 (high):** Get a firm date in writing, hold weekly check-ins, and pre-qualify an alternate supplier. Vendor has not answered: escalate by phone.
- **PO-2005 (watch):** Monitor: confirm the resubmittal lands on the promised date; this item is consuming float.

### Why (drivers)
- PO-2003: no vendor reply; assumed resubmittal in 7 days; SUB-12 is 16 days overdue; approval slips 23 days; historical transformer lead times overrun P50 x1.14, P90 x1.35 (n=12)
- PO-2006: no vendor reply; assumed resubmittal in 7 days; SUB-19 is 9 days overdue; approval slips 16 days; historical switchboard lead times overrun P50 x1.07, P90 x1.25 (n=12)
- PO-2005: no vendor reply; assumed resubmittal in 7 days; SUB-17 is 8 days overdue; approval slips 15 days; historical chiller lead times overrun P50 x1.06, P90 x1.17 (n=12)

### Assumptions
- Submittal review takes 14 days.
- Silent vendors are assumed to resubmit in 7 days.
- Lead-time ratios come from synthetic history (docs/DATA.md).

## Reference documents consulted
- doc:rfq_480v.md#L4: Award recommendation must consider spec compliance (26 13 00), budget and delivery against activity A-150.
- doc:26_13_00_switchgear.md#L1: # Spec 26 13 00 - 480 V Switchgear (synthetic)
- doc:project_notes.md#L4: Switchgear lineup is installed in the Level 1 electrical room (A-150).
- doc:rfq_480v.md#L1: # RFQ-480V-01 - 480 V switchgear package (synthetic)

## Needs your attention
- nothing pending

## Sources
doc:26_13_00_switchgear.md#L1, doc:project_notes.md#L4, doc:rfq_480v.md#L1, doc:rfq_480v.md#L4, history:chiller, history:switchboard, history:transformer, history:ups, po:PO-2003, po:PO-2004, po:PO-2005, po:PO-2006, schedule:A-140, schedule:A-150, schedule:A-160, schedule:A-170, submittal_log:SUB-12, submittal_log:SUB-14, submittal_log:SUB-15, submittal_log:SUB-17, submittal_log:SUB-19, submittal_log:SUB-21