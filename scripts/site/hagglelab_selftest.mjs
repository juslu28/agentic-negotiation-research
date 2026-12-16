// Self-test of HaggleLab's game logic (app/js/hagglelab/*.js). Run: node scripts/site/hagglelab_selftest.mjs [DATA.json]
// (default data: app/data/hagglelab.json; tests/test_hagglelab_js.py also runs it on a mock-built real-format file)
// Prints "ok" and exits 0, or lists failures and exits 1. Called by tests/test_hagglelab_js.py.
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const lib = (f) => require(path.join(root, "app/js/hagglelab", f));
const M = lib("model.js"), B = lib("bots.js"), R = lib("recommend.js"), S = lib("simulate.js");
const data = JSON.parse(fs.readFileSync(process.argv[2] || path.join(root, "app/data/hagglelab.json"), "utf8"));
const fails = [];
const check = (cond, msg) => { if (!cond) fails.push(msg); };

// --- every implementation plays every other one, both roles: valid, individually rational, at most 11 moves ---
const impls = [];
for (const s of data.strategies) if (s.js_impl || s.plan_template) impls.push([s.id, S.strategyFn(s.js_impl, s.plan_template)]);
for (const b of data.bots) impls.push([b.id, S.strategyFn(b.js_impl)]);
const IR_EXEMPT = new Set();     // none: every tactic must be individually rational
const pairs = [[0.5, 99.5], [10.5, 20.5], [30.5, 80.5], [48.5, 51.5], [70.5, 99.5], [0.5, 3.5], [96.5, 99.5]];
let games = 0;
for (const [sn, sf] of impls) for (const [bn, bf] of impls) for (const [c, v] of pairs) {
  const g = M.playGame(sf, bf, c, v);
  games++;
  check(g.ended && g.endReason !== "invalid", `${sn} vs ${bn} (${c},${v}): ${g.endReason}`);
  check(g.moves.length <= M.T + 1, `${sn} vs ${bn}: too many moves`);
  if (g.deal && !IR_EXEMPT.has(sn)) check(g.sellerPayoff >= 0, `${sn} as seller lost money vs ${bn} (${c},${v}) at ${g.price}`);
  if (g.deal && !IR_EXEMPT.has(bn)) check(g.buyerPayoff >= 0, `${bn} as buyer lost money vs ${sn} (${c},${v}) at ${g.price}`);
}

// --- hand-checked moves ---
const hold = B.make("holdout", { delta: 4 }), push = B.make("pushover", { psi: 5 });
let g = M.playGame(hold, push, 20.5, 80.5);
check(g.history[0] === 100 && g.history[2] === 100 && g.history[4] === 100 && g.history[6] === 100, "holdout seller asks 100 until turn 8");
// pushover buyer accepts the first IR ask, so ask 100 is never IR for v = 80.5: it concedes; holdout asks bid + 4 at turn 8
check(g.deal, "holdout vs pushover should deal");
g = M.playGame(B.make("hardliner", { margin: 25 }), B.make("hardliner", { margin: 25 }), 40.5, 60.5);
check(!g.deal && g.endReason === "deadline", "two hardliners with a small pie never agree");
const st = M.makeState("seller", 30.5, [70, 40]);
check(st.standing === 40 && st.ownLast === 70 && st.t === 2, "makeState");
check(M.invalid({ kind: "accept" }, M.makeState("seller", 10.5, [])) !== null, "cannot accept at turn 0");
check(M.invalid({ kind: "offer", price: 50 }, M.makeState("seller", 10.5, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10])) !== null, "no offer at the final response");
const walked = M.step(M.newGame(10.5, 90.5), { kind: "walk" });
check(walked.ended && !walked.deal && walked.endReason === "seller_walked", "walking ends the game with no deal");
// split: midpoint rounded in own favour
const sp = B.make("split", { open_frac: 0.5, accept_gap: 0 });
check(sp(M.makeState("seller", 20.5, [60, 30]), [60, 30]).price === 45, "split seller offers the midpoint 45");
check(sp(M.makeState("buyer", 70.5, [60, 30, 50]), [60, 30, 50]).price === 40, "split buyer offers the midpoint 40");
// commit(0.5): seller cost 20.5 asks ceil(60.25) = 61 and accepts 61 or more only
const cm = B.make("commit", { f: 0.5 });
check(cm(M.makeState("seller", 20.5, []), []).price === 61, "commit seller price");
check(cm(M.makeState("seller", 20.5, [61, 60]), [61, 60]).kind === "offer", "commit rejects 60");
check(cm(M.makeState("seller", 20.5, [61, 60, 61, 61]), [61, 60, 61, 61]).kind === "accept", "commit accepts 61");

// --- hand-checked moves of the new ports ---
const af = B.make("open_floor", { floor_s: 0.37, plus: 30, bid: 0.75, floor_b: 0.4 });
// seller cost 20.5: floor = ceil(20.5 + .37 * 79.5) = ceil(49.915) = 50; ask 80; final answer: accept 50, walk at 49
check(af(M.makeState("seller", 20.5, []), []).price === 80, "A* seller asks floor + 30");
check(af(M.makeState("seller", 20.5, [80, 1, 80, 1, 80, 1, 80, 1, 80, 50]), [80, 1, 80, 1, 80, 1, 80, 1, 80, 50]).kind === "accept", "A* accepts its floor at the end");
check(af(M.makeState("seller", 20.5, [80, 1, 80, 1, 80, 1, 80, 1, 80, 49]), [80, 1, 80, 1, 80, 1, 80, 1, 80, 49]).kind === "walk", "A* walks below its floor");
check(af(M.makeState("buyer", 80.5, [99]), [99]).price === 20 && af(M.makeState("buyer", 80.5, [99, 20, 99, 20, 99, 20, 99, 20, 99]), []).price === 48, "A* buyer bids v/4 then .6 v");
check(B.postedPrice("seller", 0.5) === 50 && B.postedPrice("buyer", 99.5) === 50, "posted prices");
const de = B.make("last_offer", { margin: 20 });
check(de(M.makeState("buyer", 60.5, [80]), [80]).price === 0 && de(M.makeState("buyer", 60.5, [80, 0, 80, 0, 80, 0, 80, 0, 80]), []).price === 30, "D_E2 buyer: 0, then b*(v)");

// --- the plan family plays its template exactly ---
const pr = data.strategies.find((s) => s.id === "pocket_rule");
if (!pr) { console.log("no pocket_rule strategy in the data"); process.exit(1); }
const pf = S.strategyFn(null, pr.plan_template);
const cx = B.ctx(M.makeState("seller", 20.5, []));
const sched = [0, 1, 2, 3, 4].map((k) => B.planOffer(pr.plan_template.seller, cx, k));
const stub = () => ({ kind: "offer", price: 0 });           // a buyer who never moves
g = M.playGame(pf, stub, 20.5, 90.5);
check(JSON.stringify([0, 2, 4, 6, 8].map((t) => g.history[t])) === JSON.stringify(sched), "plan offers follow the template " + sched);
check(sched.every((p, i) => i === 0 || p <= sched[i - 1]), "seller schedule never rises");

// --- recommender: the 10% rule and keep-it-simple ---
const strat = (id, tier, U, A) => ({ id, tier, scores: { all: { U, S_adv: A, deal_rate: 1 } } });
const pool = [strat("big", 3, 60, 40), strat("mid", 2, 56, 30), strat("small", 1, 50, 50)];
let r = R.recommend(pool, { group: "all", role: "seller", w: 1, keepSimple: false });
check(r.best.strategy.id === "big" && r.pick.strategy.id === "mid", "10% rule picks the simplest within 10% (w = 1)");
r = R.recommend(pool, { group: "all", role: "seller", w: 0.5, keepSimple: false });
check(r.pick.strategy.id === "small", "w = 0.5 picks the simple, robust one");
r = R.recommend(pool, { group: "all", role: "seller", w: 1, keepSimple: true });
check(r.best.strategy.id === "mid" && r.pick.strategy.id === "mid", "keep it simple drops tier 3 before the 10% rule");
for (const grp of ["people", "pro", "ai", "all"]) for (const role of ["seller", "buyer"]) for (const w of [0, 0.5, 1]) {
  const rr = R.recommend(data.strategies, { group: grp, role, w });
  check(rr && rr.pick.strategy.coach !== false && (rr.pick.strategy.js_impl || rr.pick.strategy.plan_template), `recommends a playable plan for ${grp}/${role}/${w}`);
}
// strategies outside the simulator are the yardstick, never the pick; maximum performance skips the 10% rule
const ref = (id, tier, U, A, coach) => ({ id, tier, coach, scores: { all: { U, S_adv: A, deal_rate: 1 } } });
const pool2 = [ref("cstar", 3, 70, 30, false), ref("astar", 2, 64, 30, true), ref("pocket", 1, 63.5, 30, true)];
r = R.recommend(pool2, { group: "all", role: "seller", w: 1 });
check(r.best.strategy.id === "cstar" && r.pick.strategy.id === "pocket" && !r.fallback, "reference best, simplest playable within 10%");
r = R.recommend(pool2, { group: "all", role: "seller", w: 1, maxPerformance: true });
check(r.pick.strategy.id === "astar", "maximum performance picks the best playable plan");
r = R.recommend([ref("cstar", 3, 90, 30, false), ref("pocket", 1, 50, 30, true)], { group: "all", role: "seller", w: 1 });
check(r.pick.strategy.id === "pocket" && r.fallback, "fallback to the best playable plan when none is within 10%");
r = R.recommend([ref("x", 1, 50, null, true), ref("y", 2, 40, 20, true)], { group: "all", role: "seller", w: 0.5 });
check(r.ranked.length === 1 && r.pick.strategy.id === "y", "no S_adv: ranked only at w = 1");

// --- practice session: follow the coach to the end ---
const rand = M.rng(42);
const coach = S.strategyFn(pr.js_impl, pr.plan_template);
for (const b of data.bots) for (const role of ["seller", "buyer"]) {
  const sess = new S.Session({ userRole: role, userValue: role === "seller" ? 30.5 : 70.5, bot: S.strategyFn(b.js_impl), coach, rand });
  let guard = 0;
  while (sess.userTurn() && guard++ < 20) check(sess.act(sess.advice()) === null, `coach move rejected vs ${b.id}`);
  const d = sess.debrief();
  check(d && Math.abs(d.userShare - d.coachShare) < 1e-9, `following the coach equals the replay vs ${b.id} (${role})`);
}
const s2 = new S.Session({ userRole: "buyer", userValue: 70.5, bot: S.strategyFn(data.bots[0].js_impl), coach, rand });
check(s2.game.history.length === 1, "the bot seller opens when the user buys");
check(s2.act({ kind: "offer", price: 101 }) !== null, "out-of-range price is refused");
check(s2.act({ kind: "walk" }) === null && s2.game.endReason === "buyer_walked", "the user can walk away");

// --- scale ---
const sc = M.makeScale(7000, 12000);
check(sc.step === 50 && sc.toPrice(sc.toScale(9350)) === 9350 && sc.valueOf(5000) === 0.5, "scale mapping");

if (fails.length) { console.log(fails.slice(0, 40).join("\n")); console.log(`${fails.length} failures (${games} games)`); process.exit(1); }
console.log(`ok (${games} games)`);
