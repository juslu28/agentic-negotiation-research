// Playwright smoke test of the site (a script, not part of pytest).
//   node scripts/site/smoke_test.mjs [--shots DIR] [--dark] [--only desktop|mobile] [--port N] [--final PATH] [--data PATH]
// --data PATH serves PATH as data/hagglelab.json (e.g. a mock-built file in a temp directory; nothing is copied).
// Serves app/ over `python -m http.server`, then, at desktop and mobile sizes:
//  - HaggleLab home with the default settings: the plan page shows the 10% rule's pick on the buyer's own numbers
//    (recommend.js on the data), the round-by-round table for the buyer only, the reasoning, the weaknesses and the
//    rule behind the numbers; the switch to the seller's view; a full practice game against two different bots;
//  - "maximum performance": the plan to follow by hand, and why the top scorer is not it;
//  - HaggleLab home: fills the tool, checks the "how this game works" note, submits "Get my plan" (easiest to remember);
//  - plan page: checks the strategy and the five rounds, plays a practice game by following the coach to the end
//    (debrief shown, user's share equals the plan's), then plays a second game and walks away;
//  - home with status "final" (data rewritten in flight): the headline numbers render;
//  - guide: every strategy and bot card, the buyer/seller toggle (one role at a time), the effort filter;
//  - study.html (iteration 2): the numbers, the strategy table and the three figures render;
//  - paper.html and overview.html: title, web-version note, contents, every figure loads, no raw markdown, and no
//    horizontal page scroll (wide tables scroll inside their own box);
//  - research page (iteration 1, at /research/): data loads, replay plays, charts and the final panel render.
// Fails on any console error or warning, page error or failed request, and writes JPEG screenshots of every
// page to DIR (default report/hagglelab/screenshots).
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require("playwright")); }
catch { ({ chromium } = createRequire("/opt/node-tools/package.json")("playwright")); }

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const shots = arg("--shots", path.join(root, "report/hagglelab/screenshots"));
const port = +arg("--port", "8765");
const finalJson = arg("--final", null);   // serve this file as data/final.json (research page's formal panel)
const dataJson = arg("--data", null);     // serve this file as data/hagglelab.json
const hl = JSON.parse(fs.readFileSync(dataJson || path.join(root, "app/data/hagglelab.json"), "utf8"));
const R = require(path.join(root, "app/js/hagglelab/recommend.js"));
const expectPlan = (o) => { const r = R.recommend(hl.strategies, o); return (r.hand || r.pick).strategy; };
const SELLER_ONLY = ["Say yes if their offer is at least", "You ask"], BUYER_ONLY = ["Say yes if their price is at most", "Otherwise offer"];
// role words that must not leak into the other role's page (idea, origin, reasoning, practice bots)
const SELLER_WORDS = [/\byour cost\b/i, /\bLowballer\b/, /Lowballer \/ Highballer/], BUYER_WORDS = [/\byour value\b/i, /\bHighballer\b/, /Lowballer \/ Highballer/];
const mergedBots = hl.bots.filter((b) => hl.strategies.some((s) => s.code_name === b.code_name)).length;
const guideCards = hl.strategies.length + hl.bots.length - mergedBots;
const dark = process.argv.includes("--dark");
const only = arg("--only", null);
fs.mkdirSync(shots, { recursive: true });

const srv = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1"], { cwd: path.join(root, "app"), stdio: "ignore" });
await new Promise(r => setTimeout(r, 1000));
const base = `http://127.0.0.1:${port}`;
const errors = [];
const sizes = { desktop: { width: 1200, height: 900 }, mobile: { width: 390, height: 844 } };

async function shot(page, name) {
  await page.screenshot({ path: path.join(shots, `${name}${dark ? "-dark" : ""}.jpg`), fullPage: true, type: "jpeg", quality: 55 });
}

async function run(browser, size) {
  const ctx = await browser.newContext({ viewport: sizes[size], deviceScaleFactor: 1, colorScheme: dark ? "dark" : "light" });
  const page = await ctx.newPage();
  const tag = (m) => `[${size}] ${m}`;
  page.on("console", m => { if (["error", "warning"].includes(m.type())) errors.push(tag(`console.${m.type()}: ${m.text()}`)); });
  page.on("pageerror", e => errors.push(tag(`pageerror: ${e}`)));
  page.on("requestfailed", r => errors.push(tag(`request failed: ${r.url()}`)));
  page.on("response", r => { if (r.status() >= 400) errors.push(tag(`HTTP ${r.status()}: ${r.url()}`)); });
  const ready = () => page.waitForSelector("body[data-ready='1']", { timeout: 10000 });
  if (dataJson) await page.route("**/data/hagglelab.json", r => r.fulfill({ path: dataJson, contentType: "application/json" }));

  const F = (hl.research || {}).findings;
  const playCoach = async () => {          // follow the coach until the game ends
    for (let i = 0; i < 8 && await page.isHidden("#debrief"); i++) {
      const say = (await page.innerText("#coach-body .say")).trim();
      if (await page.locator("#coach-use").count()) { await page.click("#coach-use"); await page.click("#btn-offer"); }
      else if (say.startsWith("Accept")) await page.click("#btn-accept");
      else await page.click("#btn-walk");
    }
    if (await page.isHidden("#debrief")) errors.push(tag("practice game did not finish"));
    else {
      const vals = await page.locator("#debrief .score b").allInnerTexts();
      if (vals.length !== 3 || vals[0] !== vals[1]) errors.push(tag(`following the coach should match the plan's result: ${vals}`));
    }
  };

  // --- home with the default settings -> the recommendation -> plan page -> two practice games ---
  await page.goto(`${base}/index.html`);
  await ready();
  if (hl.status === "final" && F) {
    if ((await page.locator("#found-cards .result-card .value").count()) !== 4) errors.push(tag("the four 'what we found' cards did not render"));
    const found = await page.innerText("#found");
    for (const x of [F.primary.U_A, F.primary.U_C, F.rule10.ratio].map((v) => v.toFixed(1) + "%"))
      if (!found.includes(x)) errors.push(tag(`'what we found' lacks ${x}`));
  }
  await page.fill("#walk", "9500"); await page.fill("#low", "8000"); await page.fill("#high", "11000");
  await Promise.all([page.waitForURL(/plan\.html\?/), page.click("#go")]);
  await ready();
  const defName = (await page.innerText("#s-name")).trim(), defExp = expectPlan({ group: "all", role: "buyer", w: 0.5, mode: "rule" }).name;
  if (defName !== defExp) errors.push(tag(`default recommendation is ${defName}, expected ${defExp} (buyer's numbers)`));
  for (const sel of ["#s-reason p", "#s-groups table", "#s-exploit", "#weak .card", "#cheat-list li", "#why-box", "#pie-note"])
    if (!(await page.locator(sel).count())) errors.push(tag(`plan page lacks ${sel}`));
  if ((await page.locator("#plan-table tbody tr").count()) !== 5 || (await page.getAttribute("#plan-table", "data-role")) !== "buyer")
    errors.push(tag("the plan table should have five rows for the buyer"));
  const ptxt = await page.innerText("#plan");
  for (const w of SELLER_ONLY) if (ptxt.includes(w)) errors.push(tag(`buyer's plan shows seller instructions: ${w}`));
  {
    const body = await page.evaluate(() => document.body.textContent);
    for (const re of SELLER_WORDS) if (re.test(body)) errors.push(tag(`buyer's page shows seller wording: ${re}`));
  }
  if (!ptxt.includes("after the results were in")) errors.push(tag("the role breakdown is not labeled as looked at after the results"));
  const order = await page.evaluate(() => ["s-name", "todo", "why", "rec", "weak-h", "practice"].map((id) => document.getElementById(id).getBoundingClientRect().top + window.scrollY));
  if (order.some((y, i) => i && y < order[i - 1])) errors.push(tag(`plan sections out of order: ${order}`));
  await page.click("#why-box summary");
  if (!(await page.locator("#s-why p").first().isVisible())) errors.push(tag("'why this works' does not open"));
  await shot(page, `plan-default-${size}`);
  await page.click("#bots .bot-card >> nth=0");
  await playCoach();
  await shot(page, `practice1-${size}`);
  await page.click("#bots .bot-card >> nth=7");
  await playCoach();
  await shot(page, `practice2-${size}`);

  // --- the switch to the seller's view: the same numbers, seller instructions only ---
  await Promise.all([page.waitForURL(/role=sell/), page.click("#role-switch")]);
  await ready();
  const stxt = await page.innerText("#plan");
  if ((await page.getAttribute("#plan-table", "data-role")) !== "seller") errors.push(tag("role switch did not show the seller's table"));
  for (const w of BUYER_ONLY) if (stxt.includes(w)) errors.push(tag(`seller's plan shows buyer instructions: ${w}`));
  {
    const body = await page.evaluate(() => document.body.textContent);
    for (const re of BUYER_WORDS) if (re.test(body)) errors.push(tag(`seller's page shows buyer wording: ${re}`));
  }
  await page.goBack(); await ready();

  // --- maximum performance: the plan to follow by hand, and why the top scorer is not it ---
  await page.goto(`${base}/plan.html?role=sell&walk=150&low=140&high=260&opp=all&prio=50&pick=max`);
  await ready();
  {
    const r = R.recommend(hl.strategies, { group: "all", role: "seller", w: 0.5, mode: "max" });
    if ((await page.innerText("#s-name")).trim() !== (r.hand || r.pick).strategy.name) errors.push(tag("maximum performance does not show the plan to follow"));
    if (r.hand && (await page.isHidden("#exec-note") || !(await page.innerText("#exec-note")).includes(r.pick.strategy.name))) errors.push(tag("maximum performance does not explain the top scorer"));
  }
  await shot(page, `plan-max-${size}`);

  // --- a walk-away price outside the range on the wrong side: no plan, an error card ---
  for (const q of ["role=buy&walk=100&low=8000&high=11000", "role=sell&walk=300&low=140&high=260"]) {
    await page.goto(`${base}/plan.html?${q}&opp=all&prio=50&pick=rule`);
    await ready();
    if (await page.isHidden("#plan-error") || !(await page.isHidden("#plan"))) errors.push(tag(`${q}: expected the error card and no plan`));
  }

  // --- home: the tool ---
  await page.goto(`${base}/index.html`);
  await ready();
  const note = await page.innerText(".howgame");
  for (const w of ["5 rounds", "walk away", "waiting costs nothing", "time pressure"])
    if (!note.toLowerCase().includes(w.toLowerCase())) errors.push(tag(`game note lacks "${w}"`));
  await shot(page, `home-${size}`);
  await page.click("label[for=role-sell]");
  if (!(await page.innerText("#walk-label")).includes("least")) errors.push(tag("walk-away label did not switch to selling"));
  await page.click("#go");                                         // empty form: errors, no navigation
  if (await page.isHidden("#walk-err")) errors.push(tag("empty form was not flagged"));
  await page.fill("#walk", "8000"); await page.fill("#low", "7000"); await page.fill("#high", "12000");
  await page.click("label[for=opp-people]");
  await page.locator("#prio").fill("30");
  await page.click("label[for=pick-simple]");
  await Promise.all([page.waitForURL(/plan\.html\?/), page.click("#go")]);
  const url = new URL(page.url());
  for (const [k, v] of [["role", "sell"], ["walk", "8000"], ["low", "7000"], ["high", "12000"], ["opp", "people"], ["prio", "30"], ["pick", "simple"]])
    if (url.searchParams.get(k) !== v) errors.push(tag(`plan URL has ${k}=${url.searchParams.get(k)}, expected ${v}`));

  // --- plan page ---
  await ready();
  const name = (await page.innerText("#s-name")).trim();
  if (!name) errors.push(tag("no strategy name"));
  if ((await page.locator("#plan-table tbody tr").count()) !== 5) errors.push(tag("plan does not show five rounds"));
  const tier = await page.innerText("#s-tier");
  if (!tier.includes("Memorize it")) errors.push(tag("easiest to remember did not return a memorize-it strategy"));
  if ((await page.locator("#weak .card").count()) < 1) errors.push(tag("no weaknesses shown"));
  if ((await page.locator("#bots .bot-card").count()) < 6) errors.push(tag("fewer than 6 practice bots"));
  await shot(page, `plan-${size}`);
  // practice: follow the coach until the game ends
  await page.click("#bots .bot-card >> nth=1");
  await playCoach();
  await shot(page, `practice-${size}`);
  // a second game: walk away at once
  await page.click("#btn-again");
  await page.click("#btn-walk");
  const dtxt = await page.innerText("#debrief");
  if (!dtxt.includes("No deal") || !dtxt.includes("0%")) errors.push(tag("walking away should end with no deal and a 0% share"));

  // --- home with final results (data rewritten in flight; no file is changed) ---
  await page.route("**/data/hagglelab.json", async (route) => {
    const resp = await route.fetch(); const d = dataJson ? JSON.parse(fs.readFileSync(dataJson, "utf8")) : await resp.json();
    d.status = "final";
    await route.fulfill({ response: resp, json: d });
  });
  await page.goto(`${base}/index.html`);
  await ready();
  if ((await page.locator("#found-cards .value").count()) !== (d0 => d0 && d0.findings ? 4 : 0)(hl.research)) errors.push(tag("final 'what we found' numbers did not render"));
  await page.unroute("**/data/hagglelab.json");
  if (dataJson) await page.route("**/data/hagglelab.json", r => r.fulfill({ path: dataJson, contentType: "application/json" }));

  // --- guide ---
  await page.goto(`${base}/guide.html`);
  await ready();
  const n = await page.locator("#guide .guide-card").count();
  if (n !== guideCards || n < 12) errors.push(tag(`guide shows ${n} cards, expected ${guideCards}`));
  await shot(page, `guide-${size}`);
  await page.goto(`${base}/guide.html?role=buy`);
  await ready();
  const gb = (await page.innerText("#guide")).toLowerCase();
  if (!gb.includes("as the buyer") || gb.includes("as the seller")) errors.push(tag("guide should show the buyer's view only"));
  await page.click(".role-toggle [data-role=seller]");
  const gs = (await page.innerText("#guide")).toLowerCase();
  if (!gs.includes("as the seller") || gs.includes("as the buyer")) errors.push(tag("guide toggle did not switch to the seller's view only"));
  await page.click(".filter[data-f=t2]");
  const vis = await page.locator("#guide .guide-card:visible").count();
  if (!(vis > 0 && vis < n)) errors.push(tag("effort filter did not filter"));
  // phone width: no horizontal scroll on any page
  if (size === "mobile") for (const u of ["index.html", "plan.html?role=buy&walk=9500&low=8000&high=11000&opp=all&prio=50&pick=rule", "guide.html", "study.html", "paper.html", "overview.html"]) {
    await page.setViewportSize({ width: 360, height: 800 });
    await page.goto(`${base}/${u}`);
    if (/^(paper|overview)\./.test(u)) await page.waitForLoadState("load"); else await ready();
    const sw = await page.evaluate(() => document.documentElement.scrollWidth);
    if (sw > 360) errors.push(tag(`${u}: horizontal scroll at 360 px (${sw})`));
    await page.setViewportSize(sizes[size]);
  }

  // --- study.html (iteration 2) ---
  await page.goto(`${base}/study.html`);
  await ready();
  if (hl.status === "final" && F) {
    if ((await page.locator("#r-table tbody tr").count()) !== hl.strategies.length) errors.push(tag("research: strategy table incomplete"));
    const rt = await page.innerText("main");
    for (const x of [F.primary.U_A, F.primary.U_C, F.rule10.ratio].map((v) => v.toFixed(1) + "%")) if (!rt.includes(x)) errors.push(tag(`research lacks ${x}`));
  }
  for (const img of await page.locator("main img").all()) {
    await img.scrollIntoViewIfNeeded();
    await page.waitForFunction((e) => e.complete, await img.elementHandle());
    if (!(await img.evaluate((e) => e.naturalWidth > 0))) errors.push(tag(`research: figure did not load: ${await img.getAttribute("src")}`));
  }
  await shot(page, `research2-${size}`);

  // --- the paper and the overview (web versions; generated by scripts/site/build_paper_pages.py) ---
  for (const doc of ["paper", "overview"]) {
    await page.goto(`${base}/${doc}.html`);
    await page.waitForLoadState("load");
    if (!(await page.locator("h1.paper-title").count())) errors.push(tag(`${doc}: no title`));
    if (!(await page.innerText(".paper-note")).includes("This is the web version of the")) errors.push(tag(`${doc}: no web-version note`));
    if (doc === "paper" && (await page.locator(".paper-toc li").count()) < 10) errors.push(tag("paper: table of contents missing"));
    for (const img of await page.locator("main img").all()) {
      await img.scrollIntoViewIfNeeded();
      await page.waitForFunction((e) => e.complete, await img.elementHandle());
      if (!(await img.evaluate((e) => e.naturalWidth > 0))) errors.push(tag(`${doc}: figure did not load: ${await img.getAttribute("src")}`));
    }
    const body = await page.innerText("main");
    if (/\[@|\$[a-z-]+\$|!\[/.test(body)) errors.push(tag(`${doc}: raw markdown or a template variable is showing`));
    const sw = await page.evaluate(() => document.documentElement.scrollWidth), vw = page.viewportSize().width;
    if (sw > vw) errors.push(tag(`${doc}: horizontal scroll (${sw} > ${vw}); wide tables must scroll in their own box`));
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));      // too tall for a full-page shot
    await page.screenshot({ path: path.join(shots, `${doc}-${size}${dark ? "-dark" : ""}.jpg`), type: "jpeg", quality: 55 });
  }

  // --- research page (iteration 1) ---
  if (finalJson) await page.route("**/data/final.json", r => r.fulfill({ path: finalJson, contentType: "application/json" }));
  await page.goto(`${base}/research/`);
  await page.waitForFunction(() => document.getElementById("build-note").textContent.startsWith("Data:"), null, { timeout: 15000 });
  await page.click("#btn-all");
  if (!(await page.locator("#outcome").isVisible())) errors.push(tag("research: outcome not shown after Play all"));
  for (const [sel, idx] of [["#sel-seller", 3], ["#sel-buyer", 5], ["#sel-lb", 1], ["#sel-hm", 1]]) await page.selectOption(sel, { index: idx });
  const nsvg = await page.locator("main svg").count();
  if (nsvg < 4) errors.push(tag(`research: expected charts, found ${nsvg} svg`));
  const ftxt = await page.innerText("#final-body");
  if (!(ftxt.includes("Primary contrast") || ftxt.includes("Pending"))) errors.push(tag("research: final panel not as expected"));
  await shot(page, `research-${size}`);
  await ctx.close();
}

let code = 0;
try {
  const browser = await chromium.launch();
  for (const size of Object.keys(sizes)) if (!only || only === size) await run(browser, size);
  await browser.close();
} catch (e) { errors.push(String(e)); }
finally { srv.kill(); }
if (errors.length) { console.log(errors.join("\n")); code = 1; } else console.log("ok; screenshots in", shots);
process.exit(code);
