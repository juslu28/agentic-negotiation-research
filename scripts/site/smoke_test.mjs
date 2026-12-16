// Playwright smoke test of the site (a script, not part of pytest).
//   node scripts/site/smoke_test.mjs [--shots DIR] [--dark] [--only desktop|mobile] [--port N] [--final PATH] [--data PATH]
// --data PATH serves PATH as data/hagglelab.json (e.g. a mock-built file in a temp directory; nothing is copied).
// Serves app/ over `python -m http.server`, then, at desktop and mobile sizes:
//  - HaggleLab home: fills the tool, checks the "how this game works" note, submits "Get my plan";
//  - plan page: checks the strategy and the five rounds, plays a practice game by following the coach to the end
//    (debrief shown, user's share equals the plan's), then plays a second game and walks away;
//  - home with status "final" (data rewritten in flight): the headline numbers render;
//  - guide: every strategy and bot card, the tier filter;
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
  await page.click("#simple");
  await Promise.all([page.waitForURL(/plan\.html\?/), page.click("#go")]);
  const url = new URL(page.url());
  for (const [k, v] of [["role", "sell"], ["walk", "8000"], ["low", "7000"], ["high", "12000"], ["opp", "people"], ["prio", "30"], ["simple", "1"]])
    if (url.searchParams.get(k) !== v) errors.push(tag(`plan URL has ${k}=${url.searchParams.get(k)}, expected ${v}`));

  // --- plan page ---
  await ready();
  const name = (await page.innerText("#s-name")).trim();
  if (!name) errors.push(tag("no strategy name"));
  if ((await page.locator("#rounds li").count()) !== 5) errors.push(tag("plan does not show five rounds"));
  const tier = await page.innerText("#s-tier");
  if (/Needs a computer/.test(tier)) errors.push(tag("keep it simple returned a tier-3 strategy"));
  if ((await page.locator("#weak .card").count()) < 1) errors.push(tag("no weaknesses shown"));
  if ((await page.locator("#bots .bot-card").count()) < 6) errors.push(tag("fewer than 6 practice bots"));
  await shot(page, `plan-${size}`);
  // practice: follow the coach until the game ends
  await page.click("#bots .bot-card >> nth=1");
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
  await shot(page, `practice-${size}`);
  // a second game: walk away at once
  await page.click("#btn-again");
  await page.click("#btn-walk");
  const dtxt = await page.innerText("#debrief");
  if (!dtxt.includes("No deal") || !dtxt.includes("0%")) errors.push(tag("walking away should end with no deal and a 0% share"));

  // --- home with final results (data rewritten in flight; no file is changed) ---
  await page.route("**/data/hagglelab.json", async (route) => {
    const resp = await route.fetch(); const d = dataJson ? JSON.parse(fs.readFileSync(dataJson, "utf8")) : await resp.json();
    d.status = "final"; d.headline.items.forEach((it, i) => { it.value = 10 + i; it.detail = "fixture"; });
    await route.fulfill({ response: resp, json: d });
  });
  await page.goto(`${base}/index.html`);
  await ready();
  if ((await page.locator("#found-cards .value").count()) !== 4) errors.push(tag("final headline numbers did not render"));
  await page.unroute("**/data/hagglelab.json");
  if (dataJson) await page.route("**/data/hagglelab.json", r => r.fulfill({ path: dataJson, contentType: "application/json" }));

  // --- guide ---
  await page.goto(`${base}/guide.html`);
  await ready();
  const n = await page.locator("#guide .guide-card").count();
  if (n !== guideCards || n < 12) errors.push(tag(`guide shows ${n} cards, expected ${guideCards}`));
  await shot(page, `guide-${size}`);
  await page.click(".filter[data-f=t2]");
  const vis = await page.locator("#guide .guide-card:visible").count();
  if (!(vis > 0 && vis < n)) errors.push(tag("tier filter did not filter"));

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
