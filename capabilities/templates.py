"""Deterministic email templates. Wording is fixed in code so the agent cannot improvise claims."""


def chase_email(vendor, rows):
    lines = "\n".join(f" - {r['id']} ({r['item']}), due {r['due_iso']}: {r['days_late']} days overdue" for r in rows)
    subject = "Overdue submittals on Project Alpha: " + ", ".join(r["id"] for r in rows)
    body = (f"Hello {vendor['name']},\n\nOur submittal log shows the following items are overdue on Project Alpha:\n{lines}\n\n"
            "Please reply with a firm resubmittal date (YYYY-MM-DD) for each item. These items are tied to purchase "
            "orders on the project schedule, so a confirmed date helps us protect your delivery slot.\n\n"
            "Thank you,\nAmber, Project Alpha procurement (automated assistant; replies are read by the project team)")
    return subject, body


def po_email(vendor, po):
    subject = f"Purchase order {po['id']} for {po['item']}"
    body = (f"Hello {vendor['name']},\n\nAttached is purchase order {po['id']} for {po['item']}, amount "
            f"{po['amount']:,.0f}. Please acknowledge receipt and confirm your production slot.\n\n"
            "Thank you,\nAmber, Project Alpha procurement")
    return subject, body
