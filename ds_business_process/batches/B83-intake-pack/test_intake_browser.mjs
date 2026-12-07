// Exercise the numbered answer slots in a built, offline intake form.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";

const [form, executablePath] = process.argv.slice(2);
assert.ok(form && executablePath, "Supply the built HTML form and the path to local Chrome.");
const { chromium } = createRequire(import.meta.url)("playwright-core");
const browser = await chromium.launch({ executablePath, headless: true });
try {
  const context = await browser.newContext({ acceptDownloads: true });
  const page = await context.newPage();
  const network = [], errors = [];
  await page.route(/^https?:/, (route) => {
    network.push(route.request().url());
    return route.abort();
  });
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(pathToFileURL(form).href);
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
  const load = (data) => page.locator("#load-file").setInputFiles({
    name: "browser-check.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(data)),
  });
  await load(example);
  await page.waitForFunction((name) => document.querySelector('[data-question="2.1"] input')?.value === name,
    example.answers["2.1"]);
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
  assert.equal(await page.locator('[data-question]').count(), 8);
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
  await page.getByRole("tab", { name: "KPI intake", exact: true }).click();
  const draftName = page.locator('[data-question="2.1"] input');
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

  await page.evaluate(() => {
    localStorage.setItem("kpi-intake-draft-1", "{bad draft");
  });
  await page.reload();
  await page.getByText(/browser draft could not be read/).waitFor();
  assert.equal(await page.evaluate(() => localStorage.getItem("kpi-intake-draft-1-unread")), "{bad draft");
  await draftName.fill("The form remains editable");
  assert.equal(await draftName.inputValue(), "The form remains editable");

  await page.locator("#theme").selectOption("dark");
  await page.reload();
  assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator("#tabs").waitFor({ state: "hidden" });
  await page.locator("#contents").waitFor({ state: "hidden" });
  await page.locator("#sections-toggle").click();
  await page.locator("#contents").waitFor();
  await page.locator('#contents-list [data-nav="3"]').click();
  await page.locator("#contents").waitFor({ state: "hidden" });
  for (const view of ["kpi-intake", "domain-activation", "process-map-request", "term-change",
    "reference-item", "new-module", "roles", "explainer"]) {
    await page.locator("#view-select").selectOption(view);
    assert.equal(await page.locator(`[data-view="${view}"]`).getAttribute("aria-selected"), "true");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      `${view} overflows at 390 px`);
  }
  const guideLink = page.locator("#guide-link");
  assert.equal(await guideLink.getAttribute("href"), "how-to-use-the-form.html");
  const guide = await page.context().newPage();
  await guide.route(/^https?:/, (route) => {
    network.push(route.request().url());
    return route.abort();
  });
  guide.on("pageerror", (error) => errors.push(error.message));
  await guide.goto(pathToFileURL(join(dirname(form), "how-to-use-the-form.html")).href);
  assert.ok(await guide.locator("h1").isVisible());
  await guide.locator('a[href="kpi-intake-form.html"]').click();
  await guide.waitForURL(pathToFileURL(join(dirname(form), "kpi-intake-form.html")).href);
  assert.ok(await guide.getByRole("tab", { name: "KPI intake", exact: true }).isVisible());
  assert.deepEqual(network, []);
  assert.deepEqual(errors, []);
  console.log("Intake forms, saved answers and sign-off checks passed in offline Chrome.");
} finally {
  await browser.close();
}
