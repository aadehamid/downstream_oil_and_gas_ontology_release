// Exercise the numbered answer slots in a built, offline intake form.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdir, mkdtemp, readdir, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { basename, dirname, join } from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    browser: { type: "string" },
    shots: { type: "string" },
    "added-role-output": { type: "string" },
    help: { type: "boolean", short: "h" },
  },
});
if (values.help) {
  console.log("Usage: node test_intake_browser.mjs FORM [BROWSER_PATH | --browser chrome|msedge] [--shots DIRECTORY] [--added-role-output FILE]");
  process.exit(0);
}
const [form, executablePath] = positionals;
assert.ok(form && positionals.length <= 2, "Supply the built HTML form and at most one browser path.");
assert.equal(basename(form), "kpi-intake-form.html", "Use the browser form at its built filename.");
assert.ok(!values.browser || ["chrome", "msedge"].includes(values.browser), "Choose chrome or msedge.");
assert.ok(!values.browser || !executablePath, "Supply either a browser channel or an executable path.");
const { chromium } = createRequire(import.meta.url)("playwright-core");
const problems = [];
let browser;
let browserName;
const channels = executablePath ? [null] : values.browser ? [values.browser] : ["chrome", "msedge"];
for (const channel of channels) {
  try {
    browser = await chromium.launch({ executablePath, channel: channel ?? undefined, headless: true });
    browserName = channel ?? executablePath;
    break;
  } catch (error) {
    problems.push((channel ?? executablePath) + ": " + error.message.split("\n")[0]);
  }
}
assert.ok(browser, "Install Google Chrome or Microsoft Edge.\n" + problems.join("\n"));
if (problems.length) console.error("Browser launch attempts that failed:\n" + problems.join("\n"));
const network = [], errors = [];
try {
  if (values.shots) {
    await mkdir(values.shots, { recursive: true });
    const existing = await readdir(values.shots);
    assert.ok(!existing.some((name) => name.startsWith("intake-") && name.endsWith(".png")),
      "Choose a screenshot directory without previous intake screenshots.");
  }
  const formUrl = pathToFileURL(form).href;
  const guideUrl = pathToFileURL(join(dirname(form), "how-to-use-the-form.html")).href;
  const context = await offlineContext(browser, [formUrl, guideUrl], network, errors);
  const page = await context.newPage();
  await page.emulateMedia({ colorScheme: "dark" });
  const shot = async (name, target = page) => {
    if (values.shots) await target.screenshot({ path: join(values.shots, "intake-" + name + ".png"), fullPage: true });
  };
  await page.goto(formUrl);
  assert.equal(await page.locator("html").getAttribute("data-theme"), "light");
  assert.equal(await page.locator("#theme").inputValue(), "light");
  assert.equal(await page.locator("h1").innerText(), "KPI intake form");
  assert.equal(await page.locator("[data-section]").count(), 7);
  assert.equal(await page.locator("#save").innerText(), "Save answers to file");
  assert.equal(await page.locator("#load").innerText(), "Load answers file");
  assert.ok(await page.locator('[data-part="request-details"]').evaluate((node) => node.open));
  const objectiveProgress = page.locator('[data-section="2"] .section-progress');
  assert.equal(await objectiveProgress.innerText(), "3 required answers left · 2 optional unanswered");
  await page.locator('[data-question="2.1"] input').fill("Browser rehearsal measure");
  await page.locator('[data-question="2.2"] textarea').fill("How often the stored volume is replaced in a month.");
  assert.equal(await objectiveProgress.innerText(), "1 required answer left · 2 optional unanswered");
  await page.locator('[data-question="2.5"] textarea').fill("Prevent stockouts at a terminal.");
  assert.equal(await objectiveProgress.innerText(), "Required answers complete · 2 optional unanswered");
  const factsProgress = page.locator('[data-section="3"] .section-progress');
  assert.equal(await factsProgress.innerText(), "6 required answers left · 5 optional unanswered");
  assert.ok(await page.locator('[data-question="3.9"] input[value="draft"]').isChecked());
  await page.locator('[data-question="3.7"] input[value="anyone"]').check();
  assert.equal(await factsProgress.innerText(), "5 required answers left · 5 optional unanswered");
  await shot("kpi-intake");
  assert.deepEqual(await page.locator("#tabs [role=tab]").allTextContents(), [
    "KPI intake", "Domain activation", "Process map request", "Term change", "Reference item",
    "New module", "The roles", "What we will ask you",
  ]);
  const base = "https://w3id.org/ds-bp/ontology/measure-role/";
  const analysis = base + "analysis", benchmark = base + "benchmark";
  const answers = {
    format: 1,
    form: "kpi-intake",
    catalogue_version: "dsbp-1.0",
    answers: {
      "4.1": "yes",
      "4.11": [analysis, "", benchmark],
      "4.13": ["Uses actual performance.", "Unpaired text from Excel.", "Compares performance."],
    },
  };
  await page.locator("#load-file").setInputFiles({
    name: "paired-positions.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(answers)),
  });
  const reasons = page.locator('[data-question="4.13"]');
  const roles = page.locator('[data-question="4.11"]');
  const orphan = reasons.getByText("Unpaired answer: Unpaired text from Excel.");
  await orphan.waitFor();
  await roles.locator(`input[value="${analysis}"]`).uncheck();
  assert.deepEqual(await reasons.locator("input").evaluateAll((inputs) => inputs.map((input) => input.value)),
    ["Compares performance."]);
  await roles.locator(`input[value="${benchmark}"]`).uncheck();
  assert.ok(await orphan.isVisible());
  await roles.locator(`input[value="${analysis}"]`).check();
  assert.equal(await reasons.locator("input").inputValue(), "");
  await reasons.getByRole("button", { name: "Remove unpaired answer" }).click();
  assert.equal(await orphan.count(), 0);
  await reasons.locator("input").fill("Uses verified results.");
  const download = page.waitForEvent("download");
  await page.locator("#save").click();
  const saved = JSON.parse(await readFile(await (await download).path(), "utf8"));
  const matched = saved.answers["4.11"].indexOf(analysis);
  assert.ok(matched >= 0);
  assert.equal(saved.answers["4.13"][matched], "Uses verified results.");
  assert.ok(!saved.answers["4.13"].includes("Unpaired text from Excel."));
  const examplePath = join(dirname(form), "examples", "crack-spreads-pricing.json");
  const example = JSON.parse(await readFile(examplePath, "utf8"));
  const load = (data, name = "browser-check.json") => page.locator("#load-file").setInputFiles({
    name, mimeType: "application/json", buffer: Buffer.from(JSON.stringify(data)),
  });
  await load(example);
  await page.waitForFunction((name) => document.querySelector('[data-question="2.1"] input')?.value === name,
    example.answers["2.1"]);
  assert.ok(await page.locator('[data-part="example-mark"]').isVisible());
  assert.equal(await page.locator('[data-part="request-details"]').evaluate((node) => node.open), false);
  assert.equal(await page.locator('[data-nav="signoff"] .nav-count').innerText(), "3 of 3 required signed");
  const exampleDownload = page.waitForEvent("download");
  await page.locator("#save").click();
  const exampleFile = await exampleDownload;
  assert.equal(exampleFile.suggestedFilename(), "crack-spread.kpi-intake.json");
  const roundTrip = JSON.parse(await readFile(await exampleFile.path(), "utf8"));
  assert.deepEqual(roundTrip, example);
  assert.match(await page.locator("#status").innerText(), /^Download requested: .*Check that the file appears/);
  const malformed = structuredClone(example);
  malformed.answers["2.1"] = ["First incorrect name", "Second incorrect name"];
  await load(malformed);
  await page.getByText(/question 2\.1 has more than one answer in a single-value field/).waitFor();
  assert.equal(await page.locator('[data-question="2.1"] input').inputValue(), example.answers["2.1"]);
  const sameMeasure = page.locator('[data-notice="same-measure"]');
  assert.equal(await sameMeasure.count(), 0);
  await page.locator('[data-question="2.2"] textarea').fill("Changed definition for independent review.");
  await sameMeasure.waitFor();
  const altered = structuredClone(example);
  altered.answers["4.11"] = [base + "typical-kpi"];
  altered.answers["4.13"] = ["Short"];
  altered.answers["4.8"] = "Short";
  altered.answers["1.2"] = altered.answers["4.12"];
  altered.answers["1.3"] = "";
  await load(altered);
  await page.getByText("A market measure cannot have the typical KPI role.", { exact: true }).waitFor();
  await page.getByText("Give a nature reason of at least 10 characters.", { exact: true }).waitFor();
  await page.getByText("Give a reason of at least 10 characters for role 1.", { exact: true }).waitFor();
  const overlap = page.getByText("The measured process cannot also be an explicit process the measure informs.", { exact: true });
  await overlap.waitFor();
  altered.answers["1.3"] = "@not-in-list";
  await load(altered);
  await overlap.waitFor({ state: "hidden" });
  await page.getByRole("tab", { name: "Term change", exact: true }).click();
  assert.equal(await page.locator('[data-question]:visible').count(), 8);
  const definitionInput = page.locator('[data-question="T3"] textarea');
  await definitionInput.fill("Revised definition wording for review.");
  await page.locator('[data-question="T9"] input').fill("https://example.com/public-source");
  await page.locator('[data-question="T10"] textarea').fill("Section 2, definitions.");
  await page.locator('[data-question="T11"] textarea').fill("https://example.com/superseded");
  await definitionInput.fill("");
  await page.locator('[data-question="T9"]').waitFor({ state: "hidden" });
  await page.locator('[data-question="T10"]').waitFor({ state: "hidden" });
  await page.locator('[data-question="T11"]').waitFor({ state: "hidden" });
  const signOff = page.locator('[data-nav="signoff"] .nav-count');
  const owner = page.locator('[data-signer="ontology-owner"] .signer-required');
  const compatibility = page.locator('[data-question="T8"]');
  assert.equal(await signOff.innerText(), "0 of 2 required signed");
  assert.equal(await owner.isVisible(), false);
  for (const [value, count] of [["no", 3], ["not-sure", 3], ["yes", 2]]) {
    await compatibility.locator(`input[value="${value}"]`).check();
    assert.equal(await signOff.innerText(), `0 of ${count} required signed`);
    assert.equal(await owner.isVisible(), count === 3);
  }
  await page.getByRole("tab", { name: "New module", exact: true }).click();
  assert.ok(await owner.isVisible());
  await page.getByRole("tab", { name: "Term change", exact: true }).click();
  assert.equal(await signOff.innerText(), "0 of 2 required signed");
  assert.ok(await compatibility.locator('input[value="yes"]').isChecked());
  const question = (id) => page.locator(`[data-question="${id}"]`);
  const choose = async (id, value) => {
    const card = question(id);
    const input = card.locator(`.picker-list input[value="${value}"]`);
    if (!await input.count()) await card.locator(".picker-search").fill(value.split("/").at(-1));
    await input.check();
  };
  const openForm = (name) => page.getByRole("tab", { name, exact: true }).click();
  const statusLine = page.locator("#status");

  await openForm("KPI intake");
  await load(example, "process-filter-example.json");
  await statusLine.getByText(/Loaded process-filter-example\.json/).waitFor();
  const processData = JSON.parse(await page.locator("#intake-data").textContent()).lists.processes;
  const byProcess = new Map(processData.map((row) => [row.id, row]));
  const offered = (id) => question(id).locator(".picker-list input").evaluateAll(
    (options) => options.map((input) => input.value).filter((value) => !value.startsWith("@")),
  );
  const steps = await offered("1.3");
  assert.ok(steps.includes(example.answers["1.3"]));
  for (const id of steps) {
    let ancestor = byProcess.get(id).parent;
    while (ancestor && ancestor !== example.answers["1.2"]) ancestor = byProcess.get(ancestor)?.parent;
    assert.equal(ancestor, example.answers["1.2"]);
    assert.equal(byProcess.get(id).area, example.answers["1.1"]);
  }
  const processes = await offered("1.2");
  assert.ok(processes.includes(example.answers["1.2"]));
  assert.ok(processes.every((id) => byProcess.get(id).areas.includes(example.answers["1.1"])));
  const hasSteps = new Set(processData.map((row) => row.parent));
  const otherArea = (await offered("1.1")).find((id) => id !== example.answers["1.1"]
    && processData.some((row) => row.areas?.includes(id) && hasSteps.has(row.id)));
  assert.ok(otherArea, "The pack must offer an area with a second process tree.");
  await choose("1.1", otherArea);
  const otherProcesses = await offered("1.2");
  assert.notDeepEqual(otherProcesses, processes);
  assert.ok(otherProcesses.every((id) => byProcess.get(id).areas.includes(otherArea)));
  const otherProcess = otherProcesses.find((id) => hasSteps.has(id) && id !== example.answers["1.2"]);
  assert.ok(otherProcess, "The second area must offer a process with steps.");
  await choose("1.2", otherProcess);
  const otherSteps = await offered("1.3");
  assert.ok(otherSteps.length);
  assert.notDeepEqual(otherSteps, steps);
  for (const id of otherSteps) {
    let ancestor = byProcess.get(id).parent;
    while (ancestor && ancestor !== otherProcess) ancestor = byProcess.get(ancestor)?.parent;
    assert.equal(ancestor, otherProcess);
  }
  await load(example, "restore-process-example.json");
  await statusLine.getByText(/Loaded restore-process-example\.json/).waitFor();
  await choose("4.1", "no");
  await question("4.10").waitFor({ state: "hidden" });
  await choose("4.1", "yes");
  await question("4.10").waitFor();
  for (const legacyQuestion of ["4.2", "4.3", "4.4", "4.5", "4.6", "4.7"]) {
    assert.equal(await question(legacyQuestion).count(), 0);
  }

  await choose("1.5", "customer");
  const domainRoute = question("1.5").locator('[data-notice="domain-activation"]');
  assert.match(await domainRoute.innerText(), /Domain activation required/);
  assert.match(await page.locator('[data-section="1"] .section-progress').innerText(), /^Routed: domain activation/);
  assert.match(await page.locator('[data-nav="1"] .nav-count').innerText(), /^Routed: domain activation/);
  assert.match(await domainRoute.locator(".notice-who").innerText(), /The Domain Owner answers and signs/);
  assert.doesNotMatch(await domainRoute.innerText(), /settings\.toml/);
  assert.equal(await domainRoute.locator(".notice-analyst").evaluate((node) => node.open), false);
  assert.match(await domainRoute.locator(".notice-analyst p").textContent(), /approved and reflected in the settings/);
  await domainRoute.getByRole("button", { name: "Open the domain activation form" }).press("Enter");
  await question("D1").waitFor();
  assert.equal(await page.getByRole("tab", { name: "Domain activation", exact: true }).getAttribute("aria-selected"), "true");
  await openForm("KPI intake");
  await choose("1.5", "market-price");
  await choose("1.3", "@not-in-list");
  const missingStep = question("1.3").locator(".q-detail input");
  assert.ok(await question("1.3").locator(".q-detail-need").isVisible());
  assert.match(await page.locator('[data-section="1"] .section-progress').innerText(),
    /1 required answer left/);
  await shot("process-routing");
  await missingStep.fill("Compare the proposed purchase.");
  assert.match(await page.locator('[data-section="1"] .section-progress').innerText(),
    /^Routed: process map request · 1 optional unanswered$/);
  await question("1.3").locator('[data-notice="process-map-request"] .notice-open').click();
  await question("P1").waitFor();
  assert.equal(await page.getByRole("tab", { name: "Process map request", exact: true }).getAttribute("aria-selected"), "true");

  await load({ format: 1, form: "domain-activation", answers: { D1: "Example domain", "2.1": "Wrong form" } });
  await statusLine.getByText(/Left out 1 answer.*2\.1/).waitFor();
  await question("D1").waitFor();
  assert.equal(await page.getByRole("tab", { name: "Domain activation", exact: true }).getAttribute("aria-selected"), "true");
  assert.equal(await question("D1").locator("input").inputValue(), "Example domain");
  await openForm("KPI intake");
  assert.equal(await question("2.1").locator("input").inputValue(), example.answers["2.1"]);

  await openForm("Reference item");
  await question("R1").locator("input").fill("Example scheduler");
  await choose("R2", "table");
  await question("R8").waitFor();
  await choose("R2", "system");
  await question("R3").waitFor();
  await choose("R2", "role");
  assert.ok(await question("R2").locator('[data-notice="needs-specialist"]').isVisible());
  assert.equal(await question("R3").isVisible(), false);
  await choose("R2", "system");
  await question("R3").locator("textarea").fill("Schedules the example work.");
  await choose("R5", "https://w3id.org/ds-bp/ontology/system-kind/application");
  assert.equal(await question("R8").isVisible(), false);
  await shot("reference-item");
  const referenceDownload = page.waitForEvent("download");
  await page.locator("#save").click();
  const itemFile = await referenceDownload;
  assert.equal(itemFile.suggestedFilename(), "example-scheduler.reference-item.json");
  const item = JSON.parse(await readFile(await itemFile.path(), "utf8"));
  assert.equal(item.form, "reference-item");
  assert.deepEqual(item.answers, {
    R1: "Example scheduler", R2: "system", R3: "Schedules the example work.",
    R5: "https://w3id.org/ds-bp/ontology/system-kind/application",
  });

  await openForm("Term change");
  await question("T1").locator(".picker-search").fill("Crude unit utilization rate");
  const measure = "https://w3id.org/ds-bp/ontology/measure/DSBP-M-000003";
  await choose("T1", measure);
  await question("T4").locator("textarea").fill("atmospheric crude unit utilization");
  await shot("term-change");
  const termDownload = page.waitForEvent("download");
  await page.locator("#save").click();
  const termFile = await termDownload;
  assert.equal(termFile.suggestedFilename(), "crude-unit-utilization-rate.term-change.json");
  const term = JSON.parse(await readFile(await termFile.path(), "utf8"));
  assert.equal(term.form, "term-change");
  assert.equal(term.kpi_name, "Crude unit utilization rate");
  assert.deepEqual(term.answers, { T1: measure, T4: ["atmospheric crude unit utilization"], T8: "yes" });

  await openForm("KPI intake");
  await page.locator("#clear").click();
  await page.locator("#clear-confirm").click();
  const sectionProgress = (section) => page.locator(`[data-section="${section}"] .section-progress`);
  assert.ok(await question("3.9").locator('input[value="draft"]').isChecked());
  assert.equal(await question("3.13").isVisible(), false);
  assert.equal(await sectionProgress(3).innerText(), "6 required answers left · 5 optional unanswered");
  await question("3.12").locator("textarea").fill("Low: under 5 days of cover");
  await question("3.13").waitFor();
  assert.equal(await sectionProgress(3).innerText(), "7 required answers left · 4 optional unanswered");
  await question("3.13").locator("input").fill("From 2026-01-01");
  await question("3.8").locator("input").fill("One value for each day and each terminal.");
  assert.equal(await sectionProgress(3).innerText(), "5 required answers left · 4 optional unanswered");
  assert.equal(await sectionProgress(6).innerText(), "3 required answers left · 3 optional unanswered");
  await question("6.8").locator("input").fill("Supply Operations Manager");
  await question("6.9").locator("input").fill("Inventory Representative");
  assert.equal(await sectionProgress(6).innerText(), "1 required answer left · 3 optional unanswered");
  await choose("3.7", "restricted");
  assert.deepEqual(await question("3.7").locator(".notice-reviewers li").allTextContents(),
    ["Privacy", "Security", "Compliance", "Risk"]);

  const draftName = page.locator('[data-question="2.1"] input');
  const domainOwner = page.locator('[data-signer="domain-owner"] .signer-status');
  const sign = async (id) => {
    const signer = page.locator('[data-signer="' + id + '"]');
    await signer.locator('[data-sign="name"]').fill("Form reviewer");
    await signer.locator('[data-sign="date"]').fill("2026-11-12");
  };
  await draftName.fill("Offline test measure");
  for (const id of ["data-owner", "domain-confirmation", "architect"]) await sign(id);
  assert.equal(await signOff.innerText(), "3 of 3 required signed");
  const sameName = question("2.1").locator('[data-notice="same-name"]');
  await draftName.fill("allocate crude and feedstock");
  assert.match(await sameName.innerText(), /Enterprise Data Governance/);
  assert.equal(await signOff.innerText(), "3 of 3 required signed");
  await question("2.2").locator("textarea").fill("Volume available for allocation in the next period.");
  assert.equal(await domainOwner.innerText(), "Needed if the check confirms: the name exists in the core module");
  assert.equal(await signOff.innerText(), "3 of 4 required signed");
  await sign("domain-owner");
  assert.equal(await signOff.innerText(), "4 of 4 required signed");
  await shot("domain-owner-sign-off");
  const conflictDownload = page.waitForEvent("download");
  await page.locator("#save").click();
  const conflict = JSON.parse(await readFile(await (await conflictDownload).path(), "utf8"));
  assert.deepEqual(conflict.sign_offs["domain-owner"], { name: "Form reviewer", date: "2026-11-12" });
  await page.locator('[data-signer="domain-owner"] [data-sign="name"]').fill("");
  await draftName.fill("Core ontology decision owner");
  assert.match(await sameName.innerText(), /Enterprise Data Governance/);
  assert.equal(await domainOwner.innerText(), "Only if the check finds a conflicting definition");
  assert.equal(await signOff.innerText(), "3 of 3 required signed");
  await draftName.fill("Offline draft measure");
  await page.reload();
  await page.getByText(/unsaved draft was restored/).waitFor();
  assert.equal(await draftName.inputValue(), "Offline draft measure");

  await page.locator("#clear").click();
  await page.locator("#clear-dialog").waitFor();
  await page.locator("#clear-cancel").click();
  assert.equal(await draftName.inputValue(), "Offline draft measure");
  await page.locator("#clear").click();
  await page.locator("#clear-confirm").click();
  assert.equal(await draftName.inputValue(), "");

  await checkDraftRecovery(page, draftName);
  await shot("draft-recovery");
  await checkFileRecovery(page, draftName);
  await shot("file-recovery");

  await page.locator("#theme").selectOption("dark");
  await page.reload();
  assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
  await page.emulateMedia({ colorScheme: "dark" });
  await page.locator("#theme").selectOption("system");
  assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
  await page.emulateMedia({ colorScheme: "light" });
  await page.waitForFunction(() => document.documentElement.dataset.theme === "light");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator("#tabs").waitFor({ state: "hidden" });
  for (const id of ["view-select", "sections-toggle", "save", "load", "clear"]) {
    const box = await page.locator("#" + id).boundingBox();
    assert.ok(box?.height >= 44, id + " is under 44 pixels high");
  }
  assert.ok(await page.evaluate(() =>
    parseFloat(getComputedStyle(document.body).paddingBottom) >= document.querySelector("#dock").offsetHeight - 1),
  "File controls obscure content on a narrow display");
  await page.locator("#contents").waitFor({ state: "hidden" });
  await page.locator("#sections-toggle").click();
  await page.locator("#contents").waitFor();
  assert.equal(await page.locator("#contents-list [data-nav]").count(), 8);
  await page.locator('#contents-list [data-nav="3"]').click();
  await page.locator("#contents").waitFor({ state: "hidden" });
  await shot("phone");
  for (const view of ["kpi-intake", "domain-activation", "process-map-request", "term-change",
    "reference-item", "new-module", "roles", "explainer"]) {
    await page.locator("#view-select").selectOption(view);
    assert.equal(await page.locator(`[data-view="${view}"]`).getAttribute("aria-selected"), "true");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      `${view} overflows at 390 px`);
  }
  const guideLink = page.locator("#guide-link");
  assert.equal(await guideLink.getAttribute("href"), "how-to-use-the-form.html");
  assert.equal(await guideLink.getAttribute("target"), "_blank");
  assert.ok((await guideLink.boundingBox())?.height >= 44);
  const guide = await context.newPage();
  await guide.goto(guideUrl);
  assert.ok(await guide.locator("h1").isVisible());
  await shot("guide", guide);
  await guide.locator('a[href="kpi-intake-form.html"]').click();
  await guide.waitForURL(formUrl);
  assert.ok(await guide.getByRole("tab", { name: "KPI intake", exact: true }).isVisible());
  await checkChoiceCompatibility(browser, form, network, errors);
  const addedRolePath = values["added-role-output"];
  const addedRoleAnswer = addedRolePath ? await exportAddedRole(browser, formUrl, network, errors) : null;
  assert.deepEqual(network, []);
  assert.deepEqual(errors, []);
  if (addedRolePath) await writeFile(addedRolePath, addedRoleAnswer, { flag: "wx" });
  console.log("Intake checks passed in " + browserName + " " + browser.version() + " in offline mode.");
} finally {
  await browser.close();
}


async function exportAddedRole(browser, formUrl, network, errors) {
  const context = await offlineContext(browser, [formUrl], network, errors);
  try {
    const page = await context.newPage();
    await page.goto(formUrl);
    await page.locator('[data-question="2.1"] input').fill("Sample review measure");
    const card = page.locator('[data-question="6.1"]');
    await card.locator(".picker-search").fill("Sample Review Coordinator");
    await card.locator('input[value="new:sample-review-coordinator"]').check();
    const notice = card.locator('[data-notice="to-add"]');
    assert.match(await notice.innerText(), /"Sample Review Coordinator" is available.*The Architect must add/);
    const progress = page.locator('[data-section="6"] .section-progress');
    assert.match(await progress.innerText(), /required answers? left|Required answers complete/);
    assert.doesNotMatch(await progress.innerText(), /Routed/);
    const request = page.waitForEvent("download");
    await page.locator("#save").click();
    const download = await request;
    assert.equal(download.suggestedFilename(), "sample-review-measure.kpi-intake.json");
    const bytes = await readFile(await download.path());
    assert.deepEqual(JSON.parse(bytes.toString("utf8")).answers["6.1"], ["new:sample-review-coordinator"]);
    return bytes;
  } finally {
    await context.close();
  }
}

async function checkDraftRecovery(page, draftName) {
  const key = "kpi-intake-draft-1";
  const seed = (text) => page.evaluate(({ key, text }) => localStorage.setItem(key, text), { key, text });
  await draftName.fill("Saved before repair");
  const good = await page.evaluate((key) => JSON.parse(localStorage.getItem(key)), key);
  assert.equal(good.state["kpi-intake"].answers["2.1"], "Saved before repair");
  good.view = "domain-activation";
  const wrongAnswer = structuredClone(good);
  wrongAnswer.state["domain-activation"].answers.D1 = { unexpected: true };
  const missingForm = structuredClone(good);
  delete missingForm.state["process-map-request"];
  const missingPart = structuredClone(good);
  delete missingPart.state["domain-activation"].comment;
  const wrongPart = structuredClone(good);
  wrongPart.state["domain-activation"].sign_offs = [];
  const invalid = ["{bad draft", ...[wrongAnswer, missingForm, missingPart, wrongPart].map((draft) => JSON.stringify(draft))];
  const problem = page.getByText("The browser draft could not be read and was not restored.", { exact: true });
  for (const text of invalid) {
    await seed(text);
    await page.reload();
    await problem.waitFor();
    assert.equal(await page.evaluate((key) => localStorage.getItem(key + "-unread"), key), text);
    assert.equal(await page.getByRole("tab", { name: "KPI intake", exact: true }).getAttribute("aria-selected"), "true");
    assert.equal(await draftName.inputValue(), "");
  }
  await draftName.fill("New draft after repair");
  await page.reload();
  await page.getByText(/unsaved draft was restored/).waitFor();
  assert.equal(await draftName.inputValue(), "New draft after repair");
  await seed(JSON.stringify(good));
  await page.reload();
  await page.getByText(/unsaved draft was restored/).waitFor();
  assert.equal(await page.getByRole("tab", { name: "Domain activation", exact: true }).getAttribute("aria-selected"), "true");
  await page.getByRole("tab", { name: "KPI intake", exact: true }).click();
  assert.equal(await draftName.inputValue(), "Saved before repair");
}

async function checkFileRecovery(page, draftName) {
  const offer = (text, name) => page.locator("#load-file").setInputFiles({
    name, mimeType: "application/json", buffer: Buffer.from(text),
  });
  const file = (fields) => JSON.stringify({ format: 1, form: "kpi-intake", answers: {}, ...fields });
  const malformed = [
    ["not JSON", "it is not JSON"],
    ["[]", "it is not a JSON object"],
    [file({ format: 2 }), 'its "format" is not 1'],
    [file({ form: "unknown" }), 'its "form" names none of the six forms'],
    [file({ answers: [] }), 'it has no "answers" object'],
    [file({ answers: { "2.1": { unexpected: true } } }), "the answer to 2.1 is neither a text nor a list of texts"],
    [file({ answers: { "2.1": "Must not replace draft", "5.1": ["valid text", 3] } }),
      "the answer to 5.1 is neither a text nor a list of texts"],
    [file({ comment: {} }), '"comment" is not a text'],
    [file({ request: { number: 7 } }), '"request" does not hold a text for each field'],
    [file({ sign_offs: { "data-owner": "Name only" } }), '"sign_offs" does not hold texts for each entry'],
  ];
  const locallyEdited = "Keep the current answer";
  await draftName.fill(locallyEdited);
  for (const [text, reason] of malformed) {
    await offer(text, "malformed-answer.json");
    await page.getByText("This file is not a KPI intake answers file: " + reason + ".", { exact: true }).waitFor();
    assert.equal(await draftName.inputValue(), locallyEdited);
  }
  const markup = "<b data-proof-marker>Example</b>";
  await offer(file({ answers: { "2.1": markup }, request: { number: markup } }), "literal-answer.json");
  await page.getByText(/Loaded literal-answer\.json/).waitFor();
  assert.equal(await draftName.inputValue(), markup);
  assert.ok((await page.locator('[data-part="request-summary"]').textContent()).includes(markup));
  assert.equal(await page.locator("[data-proof-marker]").count(), 0);
  await draftName.fill("Editable after import");
  assert.equal(await draftName.inputValue(), "Editable after import");
}

async function offlineContext(browser, allowedFiles, network, errors) {
  const context = await browser.newContext({ acceptDownloads: true, offline: true, serviceWorkers: "block" });
  const allowed = (url) => allowedFiles.includes(url) || /^(about|blob|data):/.test(url);
  await context.route((url) => !allowed(url.href), (route) => route.abort());
  await context.routeWebSocket(/.*/, (socket) => {
    network.push(socket.url());
    return socket.close();
  });
  context.on("request", (request) => {
    if (!allowed(request.url())) network.push(request.url());
  });
  context.on("page", (page) => {
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (message) => {
      if (message.type() === "error") errors.push(message.text());
    });
  });
  return context;
}

async function checkChoiceCompatibility(browser, form, network, errors) {
  const marker = '<script id="intake-data" type="application/json">';
  const [before, rest] = (await readFile(form, "utf8")).split(marker);
  const end = rest.indexOf("</script>");
  const data = JSON.parse(rest.slice(0, end));
  const gained = "urn:role:existing-reviewer";
  const hidden = "urn:role:hidden-reviewer";
  const added = "new:local-reviewer";
  assert.match(data.added_mark, /\S/);
  assert.match(data.hidden_mark, /\S/);
  const gainedName = "Existing reviewer </script> & <!--";
  assert.ok(data.added_modules.roles, "The intake catalogue must route a locally added role.");
  data.lists.roles.push(
    { id: gained, label: gainedName, aliases: ["new:former-reviewer"], was: ["Former reviewer"] },
    { id: hidden, label: "Hidden reviewer", hidden: true },
    { id: added, label: "Local reviewer" + data.added_mark, added: true },
  );
  const directory = await mkdtemp(join(tmpdir(), "intake-browser-choices-"));
  let fixtureContext;
  try {
    const fixture = join(directory, "intake.html");
    const fixtureUrl = pathToFileURL(fixture).href;
    fixtureContext = await offlineContext(browser, [fixtureUrl], network, errors);
    const page = await fixtureContext.newPage();
    const payload = JSON.stringify(data).replaceAll("<", "\\u003c");
    await writeFile(fixture, before + marker + payload + rest.slice(end), "utf8");
    await page.goto(fixtureUrl);
    const card = page.locator('[data-question="6.1"]');
    const search = card.locator(".picker-search");
    await search.fill("Existing reviewer");
    await card.locator('input[value="' + gained + '"]').waitFor();
    await search.fill("Hidden reviewer");
    await card.locator('input[value="' + gained + '"]').waitFor({ state: "detached" });
    assert.equal(await card.locator(`input[value="${hidden}"]`).count(), 0);
    const saved = {
      format: 1,
      form: "kpi-intake",
      answers: { "4.1": "yes", "6.1": ["new:former-reviewer", "Former reviewer", gained, hidden, added] },
    };
    await page.locator("#load-file").setInputFiles({
      name: "earlier-choices.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(saved)),
    });
    await page.getByText(/Existing reviewer.*is now in the ontology/).waitFor();
    assert.deepEqual(await card.locator(".picker-chosen .chosen-label").allTextContents(),
      [gainedName, "Hidden reviewer" + data.hidden_mark, "Local reviewer" + data.added_mark]);
    const additions = card.locator('[data-notice="to-add"]');
    assert.match(await additions.innerText(), /"Local reviewer" is available/);
    assert.doesNotMatch(await additions.innerText(), /Existing reviewer/);

    const request = page.waitForEvent("download");
    await page.locator("#save").click();
    const exported = JSON.parse(await readFile(await (await request).path(), "utf8"));
    assert.deepEqual(exported.answers, { "4.1": "yes", "6.1": [gained, hidden, added] });
    assert.equal(await page.locator('[data-question="3.9"] input:checked').count(), 0);

    await page.waitForFunction((expected) => {
      const draft = JSON.parse(localStorage.getItem("kpi-intake-draft-1"));
      return JSON.stringify(draft?.state["kpi-intake"].answers["6.1"]) === JSON.stringify(expected);
    }, [gained, hidden, added]);
    await page.evaluate(() => {
      const key = "kpi-intake-draft-1";
      const draft = JSON.parse(localStorage.getItem(key));
      draft.state["kpi-intake"].answers["6.1"] = ["new:former-reviewer"];
      localStorage.setItem(key, JSON.stringify(draft));
    });
    await page.reload();
    await page.getByText(/draft was restored.*Existing reviewer/).waitFor();
    assert.deepEqual(await card.locator(".picker-chosen .chosen-label").allTextContents(),
      [gainedName]);
  } finally {
    await fixtureContext?.close();
    await rm(directory, { recursive: true, force: true });
  }
}
