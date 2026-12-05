// Builds Foreman_pitch_deck.pptx (10 slides). Run: node build_deck.js
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("/mnt/skills/public/pptx/scripts/apply_theme.js");

const THEME = {
  name: "Foreman", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "0F172A", lt1: "FFFFFF", dk2: "0B2545", lt2: "F8FAFC", accent1: "F59E0B", accent2: "0B2545",
            accent3: "15803D", accent4: "B91C1C", accent5: "1D4ED8", accent6: "475569", hlink: "1D4ED8", folHlink: "475569" },
};
const HEX = THEME.colors;
// Edit TEAM before building: names and college shown on slide 1
const TEAM = "Rambabu  |  KKR & KSR Institute of Technology and Sciences (KITS)";
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";            // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Foreman: Amber Computer for construction";
pres.author = "Rambabu (Students division)";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "TITLE_DARK", background: { color: C.text2 },
  objects: [],
  slideNumber: undefined,
  slideNumberless: true,
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: C.background2 },
  objects: [
    { text: { text: "Foreman  |  Kaya AI Grand Challenge  |  Track 1", options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 11, color: C.accent6, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.6, h: 0.3, fontSize: 11, color: C.accent6, align: "right", margin: 0 },
});

const card = (s, x, y, w, h, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
  x, y, w, h, rectRadius: 0.12, fill: { color: C.background1 }, line: { color: "E2E8F0", width: 1 },
  shadow: { type: "outer", color: "0F172A", opacity: 0.10, blur: 8, offset: 2, angle: 90 }, objectName: name });
const title = (s, t) => s.addText(t, { x: 0.6, y: 0.35, w: 12.1, h: 0.95, fontSize: 30, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0, valign: "top" });
const dot = (s, x, y, n, name) => {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: name });
  s.addText(String(n), { x, y, w: 0.5, h: 0.5, align: "center", valign: "middle", fontSize: 16, bold: true, color: C.text2, margin: 0 });
};

// ---------- 1. Title ----------
{
  const s = pres.addSlide({ masterName: "TITLE_DARK" });
  s.addShape(pres.shapes.OVAL, { x: 9.9, y: 0.9, w: 2.7, h: 2.7, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: "Hero circle" });
  s.addText("A", { x: 9.9, y: 0.9, w: 2.7, h: 2.7, align: "center", valign: "middle", fontSize: 110, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0 });
  s.addText("Foreman", { x: 0.8, y: 1.5, w: 8.6, h: 1.3, fontSize: 66, bold: true, color: C.background1, fontFace: THEME.headFontFace, margin: 0 });
  s.addText("Amber Computer for construction", { x: 0.8, y: 2.8, w: 8.6, h: 0.6, fontSize: 28, color: C.accent1, margin: 0 });
  s.addText("A digital project engineer that finishes the job, asks before anything can\u2019t be undone, and survives a restart.",
    { x: 0.8, y: 3.7, w: 8.4, h: 1.2, fontSize: 20, color: C.background2, margin: 0, valign: "top" });
  s.addText(TEAM, { x: 0.8, y: 5.75, w: 11.5, h: 0.4, fontSize: 16, bold: true, color: C.background1, margin: 0 });
  s.addText("Kaya AI Grand Challenge  |  Track 1: Amber General Intelligence  |  Students division", { x: 0.8, y: 6.3, w: 11.5, h: 0.4, fontSize: 14, color: C.background2, margin: 0 });
  s.addNotes("Open with the one-line promise: it finishes the job, asks first, and survives a restart. Mention we built one system covering all three Track 1 challenges, and that all numbers in this deck come from synthetic data we built ourselves.");
}

// ---------- 2. Problem in numbers ----------
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  title(s, "Procurement delay is a follow-up problem, and the numbers are large");
  const stats = [
    ["40%+", "of construction delays trace back to the supply chain", "Kaya CEO, Construction Executive"],
    ["50%+", "of 2025 data center projects slipped three months or more", "Construction Executive"],
    ["52 to 84+ weeks", "lead time for data-center-class switchgear (44 weeks average)", "Giga Energy"],
    ["35%", "of professionals\u2019 time is non-productive: over 14 hours a week", "Autodesk / FMI, 2018"],
  ];
  stats.forEach((st, i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 1.6 + Math.floor(i / 2) * 2.55;
    card(s, x, y, 5.95, 2.3, `Stat card ${i + 1}`);
    s.addText(st[0], { x: x + 0.3, y: y + 0.2, w: 5.4, h: 0.9, fontSize: 40, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0, valign: "middle" });
    s.addText(st[1], { x: x + 0.3, y: y + 1.1, w: 5.4, h: 0.7, fontSize: 16, color: C.text1, margin: 0, valign: "top" });
    s.addText("Source: " + st[2], { x: x + 0.3, y: y + 1.85, w: 5.4, h: 0.3, fontSize: 11, color: C.accent6, margin: 0 });
  });
  s.addNotes("These are public figures with sources in docs/STATS.md. Several are older (2018) and we label the year. Kaya's own CEO attributes over 40% of delays to the supply chain, which is exactly where Amber works.");
}

// ---------- 3. Cost of manual chasing ----------
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  title(s, "People lose days a month to chasing, searching and rework");
  card(s, 0.6, 1.55, 7.2, 5.1, "Chart card");
  s.addText("Hours lost per professional per week (FMI / PlanGrid, 2018)", { x: 0.9, y: 1.7, w: 6.6, h: 0.4, fontSize: 14, bold: true, color: C.text2, margin: 0 });
  s.addChart(pres.charts.BAR, [{ name: "Hours per week", labels: ["Looking for project data", "Resolving disagreements (about)", "Rework (about)"], values: [5.5, 5, 4] }], {
    x: 0.8, y: 2.15, w: 6.8, h: 4.3, barDir: "bar", chartColors: [HEX.accent2], showValue: true, dataLabelFormatCode: "0.0", dataLabelFontSize: 14, dataLabelColor: "0F172A",
    dataLabelFontFace: "+mn-lt", catAxisLabelFontSize: 14, catAxisLabelFontFace: "+mn-lt", catAxisLabelColor: "0F172A", valAxisHidden: true,
    valGridLine: { style: "none" }, showLegend: false, catAxisOrientation: "maxMin", barGapWidthPct: 60 });
  [["$177.5B", "US labor cost of these inefficiencies in 2018"], ["48%", "of rework traced to bad data and miscommunication"], ["9.7 days", "median wait for an RFI answer (Autodesk / FMI, 2021)"]].forEach((r, i) => {
    const y = 1.55 + i * 1.75;
    card(s, 8.1, y, 4.65, 1.55, `Callout ${i + 1}`);
    s.addText(r[0], { x: 8.35, y: y + 0.12, w: 4.2, h: 0.7, fontSize: 32, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0, valign: "middle" });
    s.addText(r[1], { x: 8.35, y: y + 0.82, w: 4.2, h: 0.6, fontSize: 14, color: C.text1, margin: 0, valign: "top" });
  });
  s.addNotes("The point: most of this is chasing information and people. An agent that does the chasing and shows its sources gives that time back. Sources: PlanGrid/FMI via Autodesk and Construction Dive (2018), Autodesk/FMI via Bluebeam (2021).");
}

// ---------- 4. Why agents break ----------
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  title(s, "Most agents break on a job site in three ways");
  const cols = [
    ["They forget", "Jobs last weeks. A chat agent loses everything when the window closes.", "Foreman keeps every step, wait and promise on disk. Kill it any time and it resumes."],
    ["They repeat", "A retry after a crash means a second email to the vendor, or a second purchase order.", "Write-ahead intents and idempotency keys. Zero duplicate sends across all eleven runs."],
    ["They overreach", "They act without sign-off and trust text inside vendor emails.", "Policy-gated approvals, an escalation ladder, and quarantine for suspicious messages."],
  ];
  cols.forEach((c, i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.6, 3.9, 5.0, `Column ${i + 1}`);
    dot(s, x + 0.3, 1.9, i + 1, `Number ${i + 1}`);
    s.addText(c[0], { x: x + 0.95, y: 1.9, w: 2.8, h: 0.5, fontSize: 22, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0, valign: "middle" });
    s.addText(c[1], { x: x + 0.3, y: 2.7, w: 3.3, h: 1.4, fontSize: 16, color: C.text1, margin: 0, valign: "top" });
    s.addText("Foreman", { x: x + 0.3, y: 4.25, w: 3.3, h: 0.35, fontSize: 14, bold: true, color: C.accent3, margin: 0 });
    s.addText(c[2], { x: x + 0.3, y: 4.65, w: 3.3, h: 1.7, fontSize: 16, color: C.text1, margin: 0, valign: "top" });
  });
  s.addNotes("These three failure modes are exactly what the Track 1 rules target: keep your own record of state, never do the same thing twice, ask before anything that cannot be undone.");
}

// ---------- 5. Idea ----------
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  title(s, "The model proposes, code decides, people sign off");
  const boxes = [["Plain-English job", "\u201cChase every late submittal\u2026\u201d"], ["Planner", "LLM via OpenRouter, or offline playbook"], ["Validator", "Schema, cycles, unknown tools, invented vendors"],
                 ["Reconciler", "Runs steps, waits, retries, never repeats"], ["Specialists and tools", "Bid leveling, compliance, delay risk (MCP)"]];
  boxes.forEach((b, i) => {
    const x = 0.6 + i * 2.5;
    card(s, x, 1.7, 2.2, 2.2, `Flow box ${i + 1}`);
    s.addText(b[0], { x: x + 0.15, y: 1.85, w: 1.9, h: 0.6, fontSize: 17, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0, valign: "top" });
    s.addText(b[1], { x: x + 0.15, y: 2.5, w: 1.9, h: 1.3, fontSize: 14, color: C.text1, margin: 0, valign: "top" });
    if (i < 4) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 2.22, y: 2.65, w: 0.26, h: 0.35, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: `Arrow ${i + 1}` });
  });
  card(s, 0.6, 4.2, 5.95, 2.4, "Human gate card");
  s.addText("Human gate", { x: 0.9, y: 4.35, w: 5.3, h: 0.4, fontSize: 18, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0 });
  s.addText([{ text: "Irreversible actions always wait for approval", options: { bullet: true, breakLine: true } },
             { text: "Unanswered? Engineer, then project manager, then director", options: { bullet: true, breakLine: true } },
             { text: "Confidence below 0.7 goes to a person", options: { bullet: true } }],
    { x: 0.9, y: 4.8, w: 5.4, h: 1.7, fontSize: 15, color: C.text1, margin: 0, valign: "top", paraSpaceAfter: 6 });
  card(s, 6.8, 4.2, 5.95, 2.4, "Ledger card");
  s.addText("Tamper-evident ledger", { x: 7.1, y: 4.35, w: 5.3, h: 0.4, fontSize: 18, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0 });
  s.addText([{ text: "Every plan, intent, approval, reply and retry is logged", options: { bullet: true, breakLine: true } },
             { text: "Hash-chained: editing history is detected", options: { bullet: true, breakLine: true } },
             { text: "Replayable in the UI, step by step", options: { bullet: true } }],
    { x: 7.1, y: 4.8, w: 5.4, h: 1.7, fontSize: 15, color: C.text1, margin: 0, valign: "top", paraSpaceAfter: 6 });
  s.addNotes("Think Terraform for procurement work: a validated plan, human approval for risky changes, and a loop that keeps reality and the plan in sync. The LLM never runs anything; it only proposes JSON that must validate.");
}

// ---------- 6. Track coverage ----------
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  title(s, "One system covers all three Track 1 challenges");
  const hdr = (t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 }, fontSize: 14 } });
  const cell = (t, o = {}) => ({ text: t, options: { fontSize: 14, color: C.text1, valign: "top", ...o } });
  s.addTable([
    [hdr("Challenge"), hdr("What Foreman does"), hdr("Proof")],
    [cell("1.1 Amber Computer: any job, end to end", { bold: true }), cell("Six built-in job types, plus any job an AI planner can build from the same tools. Emails go out only after approval; records update; the report cites sources. Anything it cannot do is stated, never faked."), cell("RFI to the architect: found in the directory, spec clause cited, sent after approval. \u201cReschedule and notify site\u201d: refused to notify about a change that never happened")],
    [cell("1.2 The conductor", { bold: true }), cell("Calls bid leveling, spec compliance and delay-risk specialists, cross-examines them, catches disagreements, then awards."), cell("Cheapest bid rejected for missing evidence; award moved; deadline warning raised")],
    [cell("1.3 Work that takes days", { bold: true }), cell("Deadlines, late replies, retries with backoff, crash recovery, idempotent actions, restart from disk."), cell("Survived a crash mid-send, 2 tool failures, a duplicate message and a late reply: 0 duplicate sends")],
  ], { x: 0.6, y: 1.55, w: 12.1, colW: [2.9, 5.6, 3.6], border: { type: "solid", color: "E2E8F0", pt: 1 }, fill: { color: C.background1 }, rowH: [0.5, 1.4, 1.2, 1.3], margin: [0.08, 0.12, 0.08, 0.12] });
  s.addText("The same engine runs all three: only the plan and the specialists differ.", { x: 0.6, y: 6.35, w: 12.1, h: 0.4, fontSize: 16, italic: true, color: C.text2, margin: 0 });
  s.addNotes("Do not pick one sub-challenge: the conductor is the planner calling specialists, and durability is the engine under both. Numbers are from scenarios s1 to s4 in evidence/.");
}

// ---------- 7. Results ----------
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  title(s, "Measured results from eleven autonomous runs");
  const hdr = (t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 }, fontSize: 14 } });
  const cell = (t, o = {}) => ({ text: t, options: { fontSize: 14, color: C.text1, valign: "middle", ...o } });
  const rows = [
    ["Late submittals", "Done; 1 escalation", "5 late items, 4 emails, 4 approvals, 0 duplicates"],
    ["Switchgear package", "Done; PO to compliant vendor", "Cheapest bid blocked (missing arc-flash evidence); 2 specialist conflicts caught"],
    ["Chaos week (6 days)", "Done", "1 crash, 2 tool retries, 1 injection quarantined, 1 duplicate ignored, 0 duplicate sends"],
    ["Unseen job", "Done; read-only report", "0 emails, 0 orders"],
    ["Director rejects the PO", "Halted safely", "Dependent steps blocked, 0 orders"],
    ["Budget too low", "Asked a person", "No compliant bid in budget: no award, no order"],
    ["PO acknowledgements", "Done; 1 escalation", "2 emails, 1 PO recorded as acknowledged, silent vendor escalated"],
    ["RFI to architect", "Done", "1 email after approval, reply recorded"],
    ["Notice to site team", "Done", "1 email after approval"],
    ["Delivery dates", "Done; 1 escalation", "4 emails, PO dates updated from replies"],
    ["Part of request has no tool", "Scope note shown", "0 emails; nothing claimed that was not done"],
  ];
  s.addTable([[hdr("Scenario"), hdr("Outcome"), hdr("Key numbers")]].concat(rows.map(r => [cell(r[0], { bold: true, fontSize: 12 }), cell(r[1], { fontSize: 12 }), cell(r[2], { fontSize: 12 })])),
    { x: 0.6, y: 1.4, w: 12.1, colW: [2.9, 2.9, 6.3], border: { type: "solid", color: "E2E8F0", pt: 1 }, fill: { color: C.background1 }, rowH: [0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4], margin: [0.03, 0.1, 0.03, 0.1] });
  s.addText("Synthetic data (Project Alpha). 120 automated tests pass. Each run takes under 0.4 seconds excluding LLM calls. Audit log intact in every run.",
    { x: 0.6, y: 6.35, w: 12.1, h: 0.5, fontSize: 13, color: C.accent6, margin: 0, valign: "top" });
  s.addNotes("All outcomes are machine-checked expectations in scenarios/*.json and tests/test_scenarios.py. Re-run with: python -m sim.runner all. Say clearly that data is synthetic.");
}

// ---------- 8. Trust ----------
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  title(s, "Trust you can audit: sources, confidence, nothing invented");
  const pts = [["Sources on every finding", "Spec clause, datasheet page, bid line, PO, schedule activity, reply id."],
               ["Honest confidence", "Below 0.7 the decision goes to a person. Silent vendors lower it."],
               ["Closed world", "Unknown vendors are refused by the planner and by the tools."],
               ["Injection quarantine", "Vendor text is data: never obeyed, never given to the planner."],
               ["Deterministic specialists", "Same inputs, same answer; changing the data changes the answer."]];
  pts.forEach((p, i) => {
    const y = 1.55 + i * 1.02;
    dot(s, 0.6, y + 0.1, i + 1, `Point number ${i + 1}`);
    s.addText(p[0], { x: 1.3, y, w: 4.6, h: 0.4, fontSize: 17, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0 });
    s.addText(p[1], { x: 1.3, y: y + 0.4, w: 4.6, h: 0.55, fontSize: 14, color: C.text1, margin: 0, valign: "top" });
  });
  card(s, 6.3, 1.55, 6.45, 4.95, "Example card");
  s.addText("One line of a compliance finding", { x: 6.55, y: 1.7, w: 6.0, h: 0.4, fontSize: 14, bold: true, color: C.text2, margin: 0 });
  s.addText([
    { text: "{", options: { breakLine: true } },
    { text: "  \"requirement\": \"Short-circuit rating\",", options: { breakLine: true } },
    { text: "  \"required\": \">= 65 kA\",", options: { breakLine: true } },
    { text: "  \"provided\": \"50 kA\",", options: { breakLine: true } },
    { text: "  \"status\": \"deviates\",", options: { breakLine: true } },
    { text: "  \"citation\": {", options: { breakLine: true } },
    { text: "    \"spec\": \"26 13 00 \u00a72.2.A\",", options: { breakLine: true } },
    { text: "    \"datasheet\": \"Northgrid NG-480 rev B p.4\"", options: { breakLine: true } },
    { text: "  }", options: { breakLine: true } },
    { text: "}" }],
    { x: 6.55, y: 2.2, w: 6.0, h: 3.0, fontSize: 14, fontFace: "Courier New", color: C.text1, margin: 0, valign: "top" });
  s.addText("Data is synthetic and documented in docs/DATA.md. Tests change the data and check the answers change.", { x: 6.55, y: 5.45, w: 6.0, h: 0.9, fontSize: 14, color: C.accent6, margin: 0, valign: "top" });
  s.addNotes("60 edge cases are catalogued with the test that proves each one in docs/EDGE_CASES.md. The injection scanner is pattern based, so we treat it as defence in depth: quarantined text never reaches the planner or any tool.");
}

// ---------- 9. Product ----------
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  title(s, "Built for the project manager: simple, visible, in plain language");
  card(s, 0.6, 1.55, 7.9, 5.2, "Screenshot frame");
  s.addImage({ path: "ui_screenshot.png", x: 0.75, y: 1.65, w: 7.6, h: 4.75, objectName: "UI screenshot", altText: "Foreman interface: plan progress, activity and an editable email waiting for approval" });
  s.addText("Real screenshot: an RFI to the architect waiting for approval, editable", { x: 0.75, y: 6.4, w: 7.6, h: 0.3, fontSize: 11, color: C.accent6, margin: 0 });
  const notes = [["Plan preview", "See every step and who must approve it before anything runs."],
                 ["Needs you", "Full email, editable; role-checked by the server."],
                 ["Report that stays current", "Updates after replies and decisions, with sources."],
                 ["Audit and safety", "Verify the tamper-evident log from the UI."]];
  notes.forEach((n, i) => {
    const y = 1.55 + i * 1.2;
    s.addText(n[0], { x: 8.9, y, w: 3.9, h: 0.4, fontSize: 17, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0 });
    s.addText(n[1], { x: 8.9, y: y + 0.4, w: 3.9, h: 0.7, fontSize: 14, color: C.text1, margin: 0, valign: "top" });
  });
  s.addNotes("Navy and amber on a light background, system fonts, one screen. Every status has a plain-English label; nothing requires reading JSON.");
}

// ---------- 10. Models, cost, next ----------
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  title(s, "Models, cost, and where it goes next");
  card(s, 0.6, 1.55, 5.95, 5.05, "Models card");
  s.addText("Models and cost", { x: 0.9, y: 1.7, w: 5.3, h: 0.45, fontSize: 20, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0 });
  s.addText([
    { text: "LLM only plans: 1 call per job, about 1,000 prompt tokens", options: { bullet: true, breakLine: true } },
    { text: "Via OpenRouter with a model chain, response cache and offline fallback", options: { bullet: true, breakLine: true } },
    { text: "Specialists, engine and reports are code: $0, no network", options: { bullet: true, breakLine: true } },
    { text: "Free models work for development; rate limits make a small credit balance wise for demos", options: { bullet: true, breakLine: true } },
    { text: "Live LLM latency to be reported from the submission machine", options: { bullet: true } }],
    { x: 0.9, y: 2.3, w: 5.4, h: 4.2, fontSize: 17, color: C.text1, margin: 0, valign: "top", paraSpaceAfter: 14 });
  card(s, 6.8, 1.55, 5.95, 5.05, "Roadmap card");
  s.addText("Next", { x: 7.1, y: 1.7, w: 5.3, h: 0.45, fontSize: 20, bold: true, color: C.text2, fontFace: THEME.headFontFace, margin: 0 });
  s.addText([
    { text: "Gmail and Procore adapters behind the same interface", options: { bullet: true, breakLine: true } },
    { text: "Postgres and multiple workers for many jobs at once", options: { bullet: true, breakLine: true } },
    { text: "SSO and key rotation", options: { bullet: true, breakLine: true } },
    { text: "Local open-weight models for private data center deployments", options: { bullet: true, breakLine: true } },
    { text: "More specialists: lead-time prediction, vendor pre-qualification", options: { bullet: true } }],
    { x: 7.1, y: 2.3, w: 5.4, h: 4.2, fontSize: 17, color: C.text1, margin: 0, valign: "top", paraSpaceAfter: 14 });
  s.addNotes("Be upfront: live OpenRouter latency was not measurable in our build environment; we verified the live path against a stub and ship a smoke test. Close with: it finishes the job, asks first, and never does the same thing twice. Add team names here before submitting.");
}

(async () => {
  await pres.writeFile({ fileName: "Foreman_pitch_deck.pptx" });
  await applyTheme("Foreman_pitch_deck.pptx", THEME);
  console.log("deck written");
})();
