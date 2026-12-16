// Replays the Python traces of scripts/site/hagglelab_equivalence.py with the JS ports of app/js/hagglelab/bots.js
// and checks that every decision is identical (action kind; price for offers).
//   node scripts/site/hagglelab_equivalence.mjs TRACES.json
// Prints "ok (...)" and exits 0, or lists the ports with differences (first examples) and exits 1.
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const M = require(path.join(root, "app/js/hagglelab/model.js"));
const B = require(path.join(root, "app/js/hagglelab/bots.js"));
const KIND = { offer: 0, accept: 1, walk: 2 };

const data = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const bad = [];
let decisions = 0, games = 0;
const perPort = {};
for (const p of data.ports) {
  const fn = B.make(p.js.family, p.js.params || {});
  let diff = 0, ex = null;
  for (const [cost, value, offers, acts] of p.games) {
    games++;
    const own = p.role === "seller" ? cost : value;
    for (const [t, kind, price] of acts) {
      decisions++;
      const hist = offers.slice(0, t);
      const a = fn(M.makeState(p.role, own, hist), hist.slice());
      const same = a && KIND[a.kind] === kind && (kind !== 0 || a.price === price);
      if (!same) { diff++; if (!ex) ex = { cost, value, t, history: hist, python: [kind, price], js: a }; }
    }
  }
  const key = `${p.id} (${p.role})`;
  perPort[key] = p.games.length;
  if (diff) bad.push(`${key}: ${diff} differing decisions; first: ${JSON.stringify(ex)}`);
}
const pp = data.posted_price;
if (pp) {
  pp.grid.forEach((x, i) => {
    if (B.postedPrice("seller", x, 0) !== pp.seller[i]) bad.push(`posted price, seller ${x}: js ${B.postedPrice("seller", x, 0)}, python ${pp.seller[i]}`);
    if (B.postedPrice("buyer", x, 0) !== pp.buyer[i]) bad.push(`posted price, buyer ${x}: js ${B.postedPrice("buyer", x, 0)}, python ${pp.buyer[i]}`);
  });
  if (pp.m_star !== 20) bad.push(`D_E2's margin m* is ${pp.m_star} in the Python; the ports use 20`);
}
const short = Object.values(perPort).filter((n) => n < data.n_per_role).length;
if (short) bad.push(`${short} port-roles have fewer than ${data.n_per_role} games`);
if (bad.length) { console.log(bad.join("\n")); process.exit(1); }
console.log(`ok (${data.ports.length} port-roles, ${games} games, ${decisions} decisions identical)`);
