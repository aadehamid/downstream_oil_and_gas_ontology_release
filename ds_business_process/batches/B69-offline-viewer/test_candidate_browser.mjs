// Run with the candidate HTML path, playwright-core and a local Chrome installation.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { basename, dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

async function launchBrowser() {
  const { chromium } = createRequire(import.meta.url)("playwright-core");
  if (process.env.CHROME_PATH) {
    return chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
  }
  const errors = [];
  for (const channel of ["chrome", "msedge", undefined]) {
    try {
      return await chromium.launch({ channel, headless: true });
    } catch (error) {
      errors.push(error);
    }
  }
  throw new AggregateError(errors, "Install Chrome or Chromium, or set CHROME_PATH.");
}

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    preview: { type: "boolean" },
    "core-preview": { type: "string" },
    source: { type: "string" },
    index: { type: "string" },
    python: { type: "string" },
  },
});
const allowedPreview = values.preview === true;
for (const option of ["core-preview", "source", "index", "python"]) {
  if (values[option] !== undefined) assert.ok(values[option].trim(), `--${option} must be non-empty`);
}
assert.equal(Boolean(values.source), Boolean(values.index), "Pass --source and --index together");
assert.ok(positionals.length >= 1 && positionals.length <= 2, "Pass the full viewer path and optional reference path");
assert.ok(!values["core-preview"] || allowedPreview, "--core-preview requires --preview");
const fullUrl = pathToFileURL(resolve(positionals[0])).href;
const reference = positionals[1] && pathToFileURL(resolve(positionals[1])).href;
const corePreview = values["core-preview"] && pathToFileURL(resolve(values["core-preview"])).href;

if (!allowedPreview) {
  assert.ok(reference && values.source && values.index,
    "The release rehearsal requires both pages, --source and the reviewed --index.");
}
if (values.index) {
  const selected = JSON.parse(readFileSync(values.index, "utf8"));
  assert.ok(!Object.hasOwn(selected, "preview") || selected.preview === true,
    "The viewer index preview marker must be true when present");
  assert.ok((selected.preview === true) === allowedPreview, "Use --preview with a preview index only");
}
if (values.source) {
  const builders = [["build_candidate.py", fileURLToPath(fullUrl)]];
  if (reference) {
    const referencePath = fileURLToPath(reference);
    assert.equal(basename(referencePath), "index.html", "The reference page must be the assembled index.html");
    builders.push(["build_reference.py", dirname(referencePath)]);
  }
  for (const [script, output] of builders) {
    const result = spawnSync(values.python ?? "python", [
      fileURLToPath(new URL(script, import.meta.url)),
      "--source", values.source, "--index", values.index, "--out", output, "--check",
      ...(allowedPreview ? ["--preview"] : []),
    ], { stdio: "inherit" });
    if (result.error) throw result.error;
    assert.equal(result.status, 0, "The saved viewer must match a fresh build from the reviewed package index");
  }
}

if (reference) {
  for (const name of ["LICENSE.txt", "NOTICE.txt"]) {
    const actual = new URL(name, reference);
    const expected = new URL(`assets/horoi-${name}`, import.meta.url);
    assert.deepEqual(readFileSync(actual), readFileSync(expected), `${name} differs from the source`);
  }
}
const allowedFiles = new Set([fullUrl, reference, corePreview].filter(Boolean));
const browser = await launchBrowser();
const namespace = "https://w3id.org/ds-bp/ontology/";
const measure = namespace + "measure/DSBP-M-000061";
const releaseModules = [
  "core", "data-product", "integration", "kpi", "lane", "logical-model", "market-data",
  "organization", "party", "system", "technical-graph", "transport-mode", "value-stream",
];

async function checkNarrowViewport(page) {
  await page.setViewportSize({ width: 390, height: 844 });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    "The page fits a 390 px viewport without horizontal scrolling");
  await page.setViewportSize({ width: 1440, height: 900 });
}


try {
  const exceptions = [];
  const network = [];
  const unexpectedFiles = [];
  async function offlinePage() {
    const visitor = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    visitor.on("pageerror", (error) => exceptions.push(error.stack || error.message));
    visitor.on("console", (message) => {
      if (message.type() === "error") exceptions.push(message.text());
    });
    visitor.on("requestfailed", (request) => exceptions.push(request.url() + " " + request.failure()?.errorText));
    visitor.on("websocket", (socket) => network.push(socket.url()));
    visitor.on("request", (request) => {
      const location = new URL(request.url());
      location.hash = "";
      if (location.protocol === "file:" && !allowedFiles.has(location.href)) unexpectedFiles.push(location.href);
    });
    await visitor.route(/^(?!file:|data:|blob:|about:)/, (route) => {
      network.push(route.request().url());
      return route.abort();
    });
    return visitor;
  }
  const page = await offlinePage();
  await page.goto(fullUrl);
  const embedded = JSON.parse(await page.locator("#ontology-data").textContent());
  assert.equal(embedded.preview, allowedPreview, "The page must match the rehearsal mode");
  const selectedModules = Object.keys(embedded.moduleHeaders).sort();
  if (!allowedPreview) assert.deepEqual(selectedModules, releaseModules);
  assert.equal(await page.locator("#overview").getAttribute("data-view"), "modules");
  assert.match(await page.locator("#sources").textContent(), /Source commit [a-f0-9]{40}/);
  const party = embedded.moduleInfo.find((info) => info.name === "party");
  const partyModule = page.locator('#module-catalogue button[data-module="party"]');
  assert.equal(await partyModule.textContent(), party.label);
  await partyModule.click();
  assert.match(await page.locator("#overview").innerText(), /The parties of downstream oil and gas business/);
  await page.getByRole("button", { name: "Module definition and source" }).click();
  assert.equal(await page.locator("#iri").textContent(), namespace + "modules/party");
  await page.locator("#view-model").click();
  assert.match(await page.locator("#overview").innerText(), /person\s+subclass of\s+party/);

  await page.locator("#view-browse").click();
  await page.locator("#module").selectOption("kpi");
  await page.locator("#query").fill("DSBP-M-000061");
  await page.locator(`#results button[data-term="${measure}"]`).click();
  assert.match(await page.locator("#title").textContent(), /Refiner acquisition cost of crude oil/i);
  assert.ok(page.url().includes(encodeURIComponent(measure)));
  await page.reload();
  assert.equal(await page.locator("#iri").textContent(), measure);
  const related = page.locator('#properties .field').filter({
    has: page.getByText(namespace + "isMeasureOf", { exact: true }),
  }).getByRole("button");
  await page.locator("#properties").locator("..").locator("summary").click();
  await related.click();
  assert.equal(await page.locator("#iri").textContent(), namespace + "process/DSBP-P-000151");
  const processUrl = page.url();
  await page.goBack();
  assert.equal(await page.locator("#iri").textContent(), measure);

  await page.goto(processUrl);
  assert.notEqual(await page.locator("#iri").textContent(), measure);
  await page.keyboard.press("Control+k");
  await page.waitForFunction(() => document.activeElement.id === "global-query");
  await page.locator("#global-query").fill(measure);
  assert.equal(await page.locator("#global-query").getAttribute("aria-activedescendant"), "global-result-0");
  assert.equal(await page.locator("#global-result-0").getAttribute("data-result"), measure);
  await page.keyboard.press("Enter");
  assert.equal(await page.locator("#iri").textContent(), measure);
  assert.equal(await page.locator("#global-search").getAttribute("open"), null);

  await page.goto(fullUrl);
  await page.keyboard.press("Meta+k");
  await page.waitForFunction(() => document.activeElement.id === "global-query");
  await page.locator("#global-query").fill("crude");
  const second = await page.locator("#global-result-1").getAttribute("data-result");
  await page.keyboard.press("ArrowDown");
  assert.equal(await page.locator("#global-query").getAttribute("aria-activedescendant"), "global-result-1");
  await page.keyboard.press("Enter");
  if (second.startsWith("http")) {
    assert.equal(await page.locator("#iri").textContent(), second);
  } else {
    assert.equal(await page.locator("#overview").getAttribute("data-view"), second);
  }

  await page.locator("#global-search-open").click();
  await page.locator("#global-query").fill("Finance");
  const financeDomain = namespace + "business-domain/finance";
  const financeProcess = namespace + "process/DSBP-P-000679";
  const domainResult = page.locator(`#global-results [data-result="${financeDomain}"]`);
  const processResult = page.locator(`#global-results [data-result="${financeProcess}"]`);
  assert.match(await domainResult.locator("small").textContent(), /Business domain/);
  assert.notEqual(await domainResult.locator("small").textContent(), await processResult.locator("small").textContent());
  await processResult.click();
  assert.equal(await page.locator("#iri").textContent(), financeProcess);

  const storageDeal = namespace + "process/DSBP-P-000257";
  const storageDealAlias = "Storage Capacity Deal Capture";
  await page.locator("#global-search-open").click();
  await page.locator("#global-query").fill(storageDealAlias);
  await page.locator(`#global-results [data-result="${storageDeal}"]`).click();
  assert.equal(await page.locator("#iri").textContent(), storageDeal);

  const commercialDeal = namespace + "transaction-kind/trade";
  const hasParty = await page.locator('#module option[value="party"]').count();
  if (hasParty) {
    await page.locator("#global-search-open").click();
    await page.locator("#global-query").fill("Trade");
    const result = page.locator(`#global-results [data-result="${commercialDeal}"]`);
    assert.match(await result.textContent(), /^Commercial Deal/);
    await result.click();
    assert.equal(await page.locator("#iri").textContent(), commercialDeal);
  }

  const hasValueStream = await page.locator('#module option[value="value-stream"]').count();
  assert.ok(hasValueStream || allowedPreview, "Release inputs include the Value Stream module");
  if (hasValueStream) {
    await page.locator("#view-browse").click();
    await page.locator("#module").selectOption("value-stream");
    await page.locator("#query").fill("");
    await page.locator("#stream-entry button").filter({ hasText: "Commercial Hydrocarbon Lifecycle" }).click();
    assert.ok(await page.locator("#stream-children button").count());
  }

  assert.ok(reference || allowedPreview, "Provide the offline reference page for the release checks");
  if (reference) {
    const referencePage = await offlinePage();
    await referencePage.goto(reference + "#measures?at=" + encodeURIComponent(measure));
    await referencePage.getByRole("heading", { name: "Refiner acquisition cost of crude oil" }).waitFor();
    const referenceData = JSON.parse(await referencePage.locator("#ontology-data").textContent());
    assert.equal(referenceData.preview, embedded.preview);
    assert.equal(referenceData.release, embedded.release);
    assert.equal(referenceData.sourceCommit, embedded.sourceCommit);
    assert.deepEqual(referenceData.inputs, embedded.inputs);
    assert.deepEqual(referenceData.moduleHeaders, embedded.moduleHeaders);
    assert.deepEqual(referenceData.moduleInfo, embedded.moduleInfo);
    assert.equal(referenceData.triples, embedded.triples);
    assert.equal(referenceData.terms, embedded.terms);
    assert.deepEqual([...referenceData.referenceModules].sort(), selectedModules);
    const record = JSON.parse(readFileSync(new URL("build.json", reference), "utf8"));
    assert.equal(record.page_sha256, createHash("sha256").update(readFileSync(new URL(reference))).digest("hex"));
    if (values.index) {
      assert.equal(record.index_sha256, createHash("sha256").update(readFileSync(values.index)).digest("hex"));
    }
    assert.equal(record.source_commit, embedded.sourceCommit);
    assert.deepEqual(record.inputs, embedded.inputs);
    assert.equal(record.release, embedded.release);
    assert.equal(record.preview, embedded.preview);
    assert.equal(record.reference_terms, referenceData.referenceTerms.length);
    assert.equal(record.triples_available, embedded.triples);
    assert.deepEqual(record.modules, referenceData.moduleInfo.map(({ name, version }) => ({ name, version })));
    assert.deepEqual(record.modules.map((row) => row.name).sort(), selectedModules);
    const versions = new Map(embedded.inputs.map(({ module, version }) => [module, version]));
    for (const row of record.modules) assert.equal(row.version, versions.get(row.name));
    assert.match(await referencePage.locator("#credits").innerText(), /Adapted from Horoi 0\.3\.2/);
    if (!allowedPreview || embedded.inputs.some(({ role }) => role === "shapes")) {
      const account = namespace + "CustomerAccount";
      const shape = embedded.nodes.find((node) => node.kind === "Constraint" && node.values.some(
        ({ p, v }) => p === "http://www.w3.org/ns/shacl#targetClass" && v === account));
      assert.ok(shape, "The actual Party shapes include a constraint for CustomerAccount");
      const fullLocation = page.url();
      const referenceLocation = referencePage.url();
      await page.goto(fullUrl + "#" + encodeURIComponent(shape.id));
      assert.equal(await page.locator("#iri").textContent(), shape.id);
      await referencePage.goto(reference + "#term=" + encodeURIComponent(account));
      const rules = referencePage.locator("details").filter({ has: referencePage.locator("summary").getByText(/Rules and evidence:/) });
      await rules.locator(":scope > summary").click();
      const constraint = rules.locator('a[href="#term=' + encodeURIComponent(shape.id) + '"]');
      await constraint.click();
      await referencePage.locator("#term-iri").getByText(shape.id, { exact: true }).waitFor();
      await page.goto(fullLocation);
      await referencePage.goto(referenceLocation);
      await referencePage.getByRole("heading", { name: "Refiner acquisition cost of crude oil" }).waitFor();
    }
    assert.match(await referencePage.locator(".explorer-selection .eyebrow").innerText(), /Measure definition/i);
    assert.ok(existsSync(new URL("LICENSE.txt", reference)));
    const measureContext = referencePage.locator(".measure-context");
    assert.match(await measureContext.innerText(), /Nature\s+Market/);
    assert.match(await measureContext.innerText(), /Roles\s+Benchmark/);
    assert.match(await measureContext.locator(".measure-evidence").first().innerText(),
      /total crude acquisition cost \/ total barrels acquired/);
    const population = measureContext.locator(".measure-evidence").last();
    assert.match(await population.innerText(), /Includes\s+In EIA's Refiner Acquisition Cost tables/);
    assert.match(await population.innerText(), /Excludes\s+.*Strategic Petroleum Reserve/);
    const scopeSource = population.getByRole("link", { name: "Table Definitions, Sources, and Explanatory Notes" });
    assert.equal(await scopeSource.getAttribute("title"),
      "https://www.eia.gov/dnav/pet/TblDefs/pet_pri_rac2_tbldef2.asp");
    assert.match(await measureContext.innerText(), /Each company designates its own KPIs/);
    assert.match(await measureContext.innerText(), /neither owns nor computes it/);
    assert.doesNotMatch(await measureContext.innerText(), /Anonymous constraint/);
    await scopeSource.click();
    await referencePage.locator(".explorer-selection").getByRole("heading", {
      name: "Table Definitions, Sources, and Explanatory Notes", exact: true,
    }).waitFor();
    const sourceRoute = new URLSearchParams(new URL(referencePage.url()).hash.split("?")[1]);
    const sourceTrail = JSON.parse(sourceRoute.get("trail"));
    assert.equal(sourceTrail.steps.length, 2);
    assert.equal(sourceTrail.steps[0].p, namespace + "measurePopulation");
    assert.equal(sourceTrail.steps[1].s, sourceTrail.steps[0].o);
    assert.equal(sourceTrail.steps[1].p, "http://purl.org/dc/terms/source");
    assert.equal(sourceTrail.steps[1].o, sourceRoute.get("at"));
    assert.doesNotMatch(await referencePage.locator("body").innerText(), /unavailable or unconnected statement/);
    await referencePage.goto(reference + "#measures?at=" + encodeURIComponent(namespace + "measure/DSBP-M-000094"));
    const incident = referencePage.locator(".measure-context .measure-evidence").filter({ hasText: "Significant Incident" });
    assert.match(await incident.innerText(), /hazardous liquid gravity lines/);
    assert.match(await incident.innerText(), /reporting-regulated-only hazardous liquid gathering lines/);
    assert.match(await incident.innerText(), /Type R gas gathering lines/);

    assert.match(await referencePage.locator("#measure-catalogue").innerText(), /Typical KPI/);
    await referencePage.goto(reference + "#process");
    await referencePage.locator(".process-branch").first().waitFor();
    for (const module of selectedModules) {
      await referencePage.goto(reference + "#module=" + module);
      await referencePage.getByRole("heading", { name: "Start here" }).waitFor();
      const tiles = referencePage.locator('#content a.tile[href^="#term="]');
      assert.ok(await tiles.count(), "The module has a featured entry: " + module);
      if (module === "data-product") {
        await tiles.filter({ hasText: "DeclaredDataProduct" }).click();
        await referencePage.getByRole("heading", {name: "DeclaredDataProduct"}).waitFor();
        assert.equal(await referencePage.locator(".term-head .badge").innerText(), "Constraint");
      }
    }
    await referencePage.goto(reference + "#about");
    const references = referencePage.locator('#content a[href="build.json"], #content a[href="NOTICE.txt"]');
    assert.equal(await references.count(), 2);
    for (const href of await references.evaluateAll((links) => links.map((link) => link.href))) {
      assert.ok(existsSync(new URL(href)), "The reference bundle includes " + href);
    }
    await referencePage.goto(reference + "#browse?module=core");
    await referencePage.locator("#search").fill(storageDealAlias);
    await referencePage.locator(`#results a[title="${storageDeal}"]`).click();
    await referencePage.getByRole("heading", { name: "Capture Storage Deals" }).waitFor();

    if (hasParty) {
      await referencePage.goto(reference + "#browse?module=party");
      await referencePage.locator("#search").fill("Trade");
      const deal = referencePage.locator(`#results a[title="${commercialDeal}"]`);
      assert.equal(await deal.textContent(), "Commercial Deal");
      await deal.click();
      await referencePage.getByRole("heading", { name: "Commercial Deal" }).waitFor();
    }

    await referencePage.goto(reference + "#guide");
    await checkNarrowViewport(referencePage);
    await referencePage.keyboard.press("/");
    await referencePage.waitForFunction(() => document.activeElement.id === "search");
    await referencePage.keyboard.press("/");
    assert.equal(await referencePage.locator("#search").inputValue(), "/");
    await referencePage.goto(reference + "#guide");
    await referencePage.getByRole("link", { name: "Explore the full ontology" }).click();
    await referencePage.locator("#overview").waitFor();
    assert.equal(referencePage.url().split("#", 1)[0], fullUrl);
    if (hasValueStream) {
      for (const stream of ["commercial", "order-to-cash"]) {
        await referencePage.goto(reference + "#" + stream);
        await referencePage.locator(".stream-map li").first().waitFor();
      }
    }
  }

  if (corePreview) {
    assert.ok(allowedPreview, "Pass --preview with the Core-only reference page");
    const page = await offlinePage();
    await page.goto(corePreview + "#measures");
    const data = JSON.parse(await page.locator("#ontology-data").textContent());
    assert.deepEqual(data.referenceModules, ["core"]);
    assert.ok(await page.locator('.masthead nav a[href="#measures"]').isHidden());
    assert.ok(await page.getByRole("link", { name: "Explore the process map" }).isVisible());
    assert.equal(await page.locator('#content a[href="#measures"]:visible').count(), 0);
    await page.goto(corePreview + "#guide");
    assert.ok(await page.getByRole("heading", { name: "Follow a process" }).isVisible());
    assert.ok(await page.getByRole("heading", { name: "Find a measure or KPI" }).isHidden());
    await page.goto(corePreview + "#process");
    await page.locator(".process-branch").first().waitFor();
  }

  assert.deepEqual(network, []);
  assert.deepEqual(unexpectedFiles, []);
  assert.deepEqual(exceptions, []);
  console.log(JSON.stringify({ offline: true, previewRehearsal: allowedPreview, network, unexpectedFiles, exceptions,
    checkedValueStream: Boolean(hasValueStream), checkedReference: Boolean(reference), checkedCorePreview: Boolean(corePreview) }));
} finally {
  await browser.close();
}
