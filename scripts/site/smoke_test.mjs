// Playwright smoke test of the demo site (a script, not part of pytest).
//   node scripts/site/smoke_test.mjs [--shot PATH] [--dark] [--mobile]
// Serves app/ over `python -m http.server`, loads the page in Chromium, exercises the replay and the selectors,
// fails on any console error/warning or page error, and writes a full-page screenshot (deviceScaleFactor 1).
// (The Python playwright package was not installed in this environment, so the script uses the preinstalled
// Node playwright; the checks are the same.)
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require("playwright")); }
catch { ({ chromium } = createRequire("/opt/node-tools/package.json")("playwright")); }

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const shot = arg("--shot", path.join(root, "site_smoke.png"));
const port = +arg("--port", "8765");
const finalJson = arg("--final", null);   // serve this file as data/final.json (to test the formal panel on a copy)
const dark = process.argv.includes("--dark"), mobile = process.argv.includes("--mobile");

const srv = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1"], { cwd: path.join(root, "app"), stdio: "ignore" });
await new Promise(r => setTimeout(r, 1000));
const errors = [];
let code = 0;
try {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: mobile ? 390 : 1100, height: 900 }, deviceScaleFactor: 1, colorScheme: dark ? "dark" : "light" });
  const page = await ctx.newPage();
  page.on("console", m => { if (["error", "warning"].includes(m.type())) errors.push(`console.${m.type()}: ${m.text()}`); });
  page.on("pageerror", e => errors.push(`pageerror: ${e}`));
  if (finalJson) await page.route("**/data/final.json", r => r.fulfill({ path: finalJson, contentType: "application/json" }));
  await page.goto(`http://127.0.0.1:${port}/index.html`);
  await page.waitForFunction(() => document.getElementById("build-note").textContent.startsWith("Data:"), null, { timeout: 10000 });
  await page.click("#btn-all");
  if (!(await page.locator("#outcome").isVisible())) errors.push("outcome not shown after Play all");
  for (const [sel, idx] of [["#sel-seller", 3], ["#sel-buyer", 5], ["#sel-game", 1], ["#sel-lb", 1], ["#sel-lb", 5], ["#sel-hm", 1], ["#sel-lb", 4]])
    await page.selectOption(sel, { index: idx });
  await page.click("#btn-next");
  const nsvg = await page.locator("svg").count();
  if (nsvg < 4) errors.push(`expected charts, found ${nsvg} svg`);
  const ftxt = await page.innerText("#final-body");
  if (finalJson ? !ftxt.includes("Primary contrast") : !ftxt.includes("Pending")) errors.push("final panel not as expected: " + ftxt.slice(0, 80));
  await page.selectOption("#sel-seller", { index: 0 }); await page.selectOption("#sel-buyer", { index: 1 }); await page.selectOption("#sel-game", { index: 0 });
  await page.click("#btn-all");
  await page.screenshot({ path: shot, fullPage: true });
  await browser.close();
} catch (e) { errors.push(String(e)); }
finally { srv.kill(); }
if (errors.length) { console.log(errors.join("\n")); code = 1; } else console.log("ok; screenshot:", shot);
process.exit(code);
