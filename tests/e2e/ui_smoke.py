"""Browser smoke test of the whole operator workflow. Not part of `pytest` (needs a browser).

    pip install playwright && playwright install chromium
    FOREMAN_HOME=/tmp/fm PORT=8765 python -m api.app &       # fresh state directory
    python tests/e2e/ui_smoke.py http://localhost:8765 [screenshot_dir]
"""
import sys

from playwright.sync_api import expect, sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765"
SHOTS = sys.argv[2] if len(sys.argv) > 2 else None
problems = []


def shot(page, name):
    if SHOTS:
        page.screenshot(path=f"{SHOTS}/{name}.png", full_page=False)


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        problems.append(msg)


with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 1440, "height": 900})
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(URL)
    page.wait_for_selector("#goal")
    page.click("#sim-wrap > summary")                                     # open the simulation panel

    # 1. plan preview (nothing runs yet)
    page.click('[data-act="example"][data-id="4"]')
    check(page.input_value("#goal").startswith("Draft an RFI to the architect"), "example fills the request box")
    page.click('[data-act="preview"]')
    page.wait_for_selector("#preview-card")
    check(page.locator("#preview-card .plan > li").count() == 5, "RFI plan has 5 steps")
    check("Needs approval" in page.inner_text("#preview-card"), "plan marks the step that needs approval")
    check("Nothing is waiting" in page.inner_text("#needs"), "previewing did not create anything for a person to approve")
    shot(page, "1_plan_preview")

    # 2. start, then edit and approve the email
    page.click('[data-act="run-job"]')
    page.wait_for_selector("#needs textarea")
    check("Waiting for you" in page.inner_text("#main .pill"), "job shows 'Waiting for you'")
    check("short-circuit" in page.input_value("#needs textarea").lower(), "the full draft email is shown before approval")
    shot(page, "2_needs_you")
    page.fill('#needs input[data-field="subject"]', "RFI: short-circuit rating, reply needed by Friday")
    check("edited by you" in page.inner_text("#needs"), "editing is flagged on the card")
    page.click('[data-act="approve"]')
    page.wait_for_selector("text=Nothing is waiting for you")
    page.click('#tab-emails')
    page.wait_for_selector(".mail")
    check("reply needed by Friday" in page.inner_text(".mail .subj"), "the edited subject is what was sent")

    # 3. simulated time: the architect replies; the report appears
    page.click('[data-act="sim-step"][data-days="3"]')
    page.wait_for_selector("#main .pill:has-text('Done')", timeout=8000)
    page.click('#tab-emails')
    check("Reply" in page.inner_text(".mail .reply"), "the reply is shown under the email")
    page.click('#tab-report')
    page.wait_for_selector(".md table")
    check("T-001" in page.inner_text(".md"), "report lists the recipient")
    shot(page, "3_report")
    page.click('#tab-activity')
    check("edited the subject" in page.inner_text("#panel") or "edited the" in page.inner_text("#panel"), "activity records the edit in plain words")
    shot(page, "4_activity")

    # 4. role gating on a director-level approval
    page.click('[data-act="new-job"]')
    page.click('[data-act="example"][data-id="1"]')
    page.click('[data-act="preview"]'); page.wait_for_selector("#preview-card"); page.click('[data-act="run-job"]')
    for _ in range(6):                                                    # approve the cheap emails until the purchase order appears
        page.wait_for_selector("#needs .need")
        if "Place purchase order" in page.inner_text("#needs"):
            break
        page.select_option("#who-role", "director")
        page.click('#needs [data-act="approve"]')
        page.wait_for_timeout(500)
    page.select_option("#who-role", "project_manager")
    page.wait_for_timeout(300)
    card = page.inner_text("#needs")
    check("Place purchase order" in card and "Needs Director or above" in card, "PM sees that the order needs a director")
    check(page.locator('#needs [data-act="approve"]').is_disabled(), "PM cannot press Approve on a director item")
    shot(page, "5_role_gate")
    page.select_option("#who-role", "director")
    page.wait_for_timeout(300)
    check(not page.locator('#needs [data-act="approve"]').is_disabled(), "a director can")

    # 5. honest handling of a job it cannot fully do
    page.click('[data-act="new-job"]')
    page.fill("#goal", "Reschedule the switchgear delivery to April and notify the site team.")
    page.click('[data-act="preview"]'); page.wait_for_selector("#preview-card")
    check("cannot be done" in page.inner_text("#preview-card"), "preview warns that part of the request has no tool")
    shot(page, "6_cannot_do")

    # 6. safety tab and audit verification
    page.click(".job >> nth=-1"); page.click("#tab-safety")
    page.click('#panel [data-act="verify"]')
    page.wait_for_selector(".banner.ok:has-text('verified')")
    check(True, "audit log verifies from the UI")

    # 7. injection attempt is quarantined, not obeyed
    page.click('[data-act="sim-inject"]')
    page.click('[data-act="sim-mail"]')
    page.get_by_text("Suspicious message from V-003 quarantined", exact=False).wait_for(timeout=6000)
    check("quarantined" in page.inner_text("#needs").lower() or "suspicious" in page.inner_text("#needs").lower(), "suspicious vendor message is quarantined for a person")

    # 8. other themes and sizes
    page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(300); shot(page, "7_mobile")
    check(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 2"), "no horizontal scroll on a phone")
    ctx = b.new_context(color_scheme="dark", viewport={"width": 1440, "height": 900}); dp = ctx.new_page(); dp.goto(URL); dp.wait_for_selector("#main"); shot(dp, "8_dark")

    check(not errs, f"no console errors or CSP violations {errs[:3]}")
    b.close()

print("\nFAILED: %d" % len(problems) if problems else "\nALL UI CHECKS PASSED")
sys.exit(1 if problems else 0)
