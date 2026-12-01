// Print a local HTML file to PDF with Chromium via Playwright (Node).
// Usage: node print_pdf.mjs in.html out.pdf   (NODE_PATH must contain playwright; build.sh sets it)
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import path from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const [, , input, output] = process.argv;
if (!input || !output) { console.error("usage: node print_pdf.mjs in.html out.pdf"); process.exit(2); }

const browser = await chromium.launch();
const page = await browser.newPage();
await page.goto(pathToFileURL(path.resolve(input)).href, { waitUntil: "load" });
await page.emulateMedia({ media: "print" });
await page.pdf({
  path: output, format: "A4", printBackground: true, preferCSSPageSize: true,
  displayHeaderFooter: true,
  headerTemplate: "<span></span>",
  footerTemplate: '<div style="font-size:8px;width:100%;text-align:center;color:#6b7280"><span class="pageNumber"></span> / <span class="totalPages"></span></div>',
  margin: { top: "14mm", bottom: "15mm", left: "16mm", right: "16mm" },
});
await browser.close();
