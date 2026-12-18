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

// --- recommender: the 10% rule (on surplus and on the slider's mix), easiest-to-remember, maximum performance ---
const ref = (id, tier, U, A, coach) => ({ id, tier, coach, scores: { all: { U, S_adv: A, deal_rate: 1 } } });
const pool = [ref("cstar", 3, 70, 50, false), ref("sf", 2, 65, 48, true), ref("pocket", 1, 60, 49, true), ref("wild", 2, 68, 30, true)];
let r = R.recommend(pool, { group: "all", role: "seller", w: 0.5 });
check(r.best.strategy.id === "cstar" && r.pick.strategy.id === "sf" && !r.fallback, "rule: simplest within 10% on surplus and on the mix (pocket is >10% below on surplus, wild too exploitable)");
r = R.recommend(pool, { group: "all", role: "seller", w: 1 });
check(r.pick.strategy.id === "wild", "rule at w = 1: surplus only, higher score breaks the tier tie");
r = R.recommend(pool, { group: "all", role: "buyer", w: 0.5, mode: "simple" });
check(r.pick.strategy.id === "pocket" && r.pick.strategy.tier === 1, "easiest to remember: tier 1 only");
r = R.recommend(pool, { group: "all", role: "seller", w: 0.5, mode: "max" });
check(r.pick.strategy.id === "cstar" && r.yardstick && r.hand.strategy.id === "sf", "maximum performance: the top scorer as yardstick, the best playable plan to play by hand");
r = R.recommend([ref("cstar", 3, 70, 50, false), ref("sf", 2, 66, 49, true), ref("pocket", 1, 64, 49.5, true)], { group: "all", role: "seller", w: 0.5, mode: "max" });
check(r.yardstick && r.hand.strategy.id === "sf", "maximum performance plays the highest-scoring playable plan by hand, not the 10% rule's simpler pick");
check(R.recommend([ref("cstar", 3, 70, 50, false), ref("sf", 2, 66, 49, true), ref("pocket", 1, 64, 49.5, true)], { group: "all", role: "seller", w: 0.5 }).pick.strategy.id === "pocket",
  "the 10% rule picks the simpler plan in the same pool");
r = R.recommend([ref("cstar", 3, 90, 50, false), ref("a", 2, 50, 40, true), ref("p", 1, 48, 45, true)], { group: "all", role: "seller", w: 0.5 });
check(r.pick.strategy.id === "p" && r.fallback, "fallback: the rule among the playable strategies when none is within 10% of the best");
r = R.recommend([ref("x", 1, 50, null, true), ref("y", 2, 40, 20, true)], { group: "all", role: "seller", w: 0.5 });
check(r.ranked.length === 1 && r.pick.strategy.id === "y", "no S_adv: ranked only at w = 1");
for (const grp of ["people", "pro", "ai", "all"]) for (const role of ["seller", "buyer"]) for (const w of [0, 0.3, 0.5, 0.8, 1]) for (const mode of ["rule", "simple", "max"]) {
  const rr = R.recommend(data.strategies, { group: grp, role, w, mode });
  const play = rr && (rr.hand ? rr.hand.strategy : rr.pick.strategy);
  check(play && play.coach !== false && (play.js_impl || play.plan_template), `a playable plan for ${grp}/${role}/${w}/${mode}`);
  if (mode === "simple") check(rr.pick.strategy.tier === 1, `easiest to remember gives a tier-1 plan (${grp}/${w})`);
}
// the recommender ranks on the chosen role's own numbers (by_role), and falls back to the group's numbers without them
{
  const rr = (id, tier, U, A, sU, sA, bU, bA) => ({ id, tier, coach: true, scores: { all: { U, S_adv: A, deal_rate: 1,
    by_role: { seller: { U: sU, S_adv: sA, deal_rate: 1 }, buyer: { U: bU, S_adv: bA, deal_rate: 1 } } } } });
  const two = [rr("s_good", 2, 50, 45, 60, 45, 40, 45), rr("b_good", 2, 50, 45, 40, 45, 60, 45)];
  let x = R.recommend(two, { group: "all", role: "seller", w: 1 });
  check(x.pick.strategy.id === "s_good" && x.pick.U === 60 && x.byRole, "by role: a seller gets the best seller");
  x = R.recommend(two, { group: "all", role: "buyer", w: 1 });
  check(x.pick.strategy.id === "b_good" && x.pick.U === 60 && x.ranked.every((r) => r.fromRole), "by role: a buyer gets the best buyer");
  x = R.recommend(two, { group: "all", role: "buyer", w: 1, pooled: true });
  check(x.pick.U === 50 && !x.byRole, "pooled: the both-roles numbers");
  // the 10% rule applies to the role's numbers: the simpler strategy qualifies for the seller only
  const ten = [rr("top", 2, 60, 50, 60, 50, 60, 50), rr("simple", 1, 52, 50, 57, 50, 50, 50)];
  check(R.recommend(ten, { group: "all", role: "seller", w: 0.5 }).pick.strategy.id === "simple", "10% rule on the seller's numbers");
  check(R.recommend(ten, { group: "all", role: "buyer", w: 0.5 }).pick.strategy.id === "top", "10% rule on the buyer's numbers");
  const nob = [ref("a", 1, 55, 50, true), rr("b", 1, 50, 50, 70, 50, 70, 50)];
  x = R.recommend(nob, { group: "all", role: "seller", w: 1 });
  check(x.pick.strategy.id === "b" && !x.byRole && x.ranked.find((r) => r.strategy.id === "a").U === 55, "missing by_role: the group's numbers");
  check(x.runnerUp && x.runnerUp.strategy.id === "a", "runner-up: the next playable strategy");
}
// the data's own 10%-rule finding (iter2/analysis, both roles averaged) and the recommender's pooled mode agree
const F = (data.research || {}).findings;
if (data.status === "final" && F && F.rule10) {
  for (const role of ["seller", "buyer"]) {
    const d0 = R.recommend(data.strategies, { group: "all", role, w: 0.5, mode: "rule", pooled: true });
    check(d0.pick.strategy.id === F.rule10.pick.id, `pooled default recommendation ${d0.pick.strategy.id} = the 10% rule's pick ${F.rule10.pick.id}`);
    const d1 = R.recommend(data.strategies, { group: "all", role, w: 0.5, mode: "simple", pooled: true });
    check(d1.pick.strategy.id === F.rule10.pocket.id, `easiest to remember ${d1.pick.strategy.id} = ${F.rule10.pocket.id}`);
    const d2 = R.recommend(data.strategies, { group: "all", role, w: 0.5, mode: "max", pooled: true });
    check(d2.pick.strategy.id === F.rule10.best.id && d2.yardstick && d2.hand === d2.ranked.filter((x) => x.strategy.coach !== false)[0],
      "maximum performance shows the best as the yardstick and the best playable plan to follow");
    const dr = R.recommend(data.strategies, { group: "all", role, w: 0.5, mode: "rule" });
    check(dr.byRole && dr.pick.U === dr.pick.strategy.scores.all.by_role[role].U, `the default ranks on the ${role}'s own numbers`);
  }
}

// --- hand-checked moves of Signal Floor and Ratchet ---
const sfp = B.make("signal_floor", { gcap: 0.4, ga: [0.5, 0.5, 0.5, 0.45] });
// seller cost 20.5: F = ceil(20.5 + .4 * 79.5) = ceil(52.3) = 53; High = ceil(20.5 + .9 * 79.5) = ceil(92.05) = 93; D = (93 - 53) div 4 = 10
const H0 = [93, 1, 93, 1, 93, 1];
check(sfp(M.makeState("seller", 20.5, []), []).price === 93 && sfp(M.makeState("seller", 20.5, H0), H0).price === 93, "Signal Floor seller: High, then F + 4D");
const H1 = [93, 1, 93, 1, 93, 1, 93, 1];
check(sfp(M.makeState("seller", 20.5, H1), H1).price === 83, "Signal Floor seller: F + 3D in round 5");
check(sfp(M.makeState("seller", 20.5, H1.concat([83, 53])), []).kind === "accept" && sfp(M.makeState("seller", 20.5, H1.concat([83, 52])), []).kind === "walk", "Signal Floor final answer at F");
const rt = B.make("ratchet", { k: 0, d: 0, open_s: 0.9, es: 2.0, open_b: 1.0, eb: 2.0, fs: 0.8, ft: 0.35, fb: 0.5, fa: 0.35 });
// buyer value 80.5: B = floor(40.25) = 40; bids 0, floor(40 * .4375) = 17, 30, 37; last bid min(40, ask)
check(rt(M.makeState("buyer", 80.5, [99]), [99]).price === 0 && rt(M.makeState("buyer", 80.5, [99, 0, 99]), [99, 0, 99]).price === 17, "Ratchet buyer ladder");
const H2 = [99, 0, 99, 17, 99, 30, 99, 37, 60];
check(rt(M.makeState("buyer", 80.5, H2), H2).price === 40, "Ratchet buyer last bid B");
const H3 = [99, 0, 99, 17, 99, 30, 99, 37, 52];
check(rt(M.makeState("buyer", 80.5, H3), H3).kind === "accept", "Ratchet buyer accepts an ask up to 65% of its value at the end");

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

// --- the plan page (S.planOf) reads the coach's own code: its walk-away price holds in play, its round prices are the
// coach's offers against an unmoving opponent, and its accept thresholds are what the coach accepts ---
{
  const prng = M.rng(20261216);
  const randomFn = (pAcc) => (state) => {
    const c = B.ctx(state), u = prng();
    const ok = c.has && (c.seller ? c.st >= Math.ceil(c.value) : c.st <= Math.floor(c.value));
    if (c.fin) return ok && u < 0.5 ? { kind: "accept" } : { kind: "walk" };
    if (ok && u < pAcc) return { kind: "accept" };
    const lo = c.seller ? Math.ceil(c.value) : 0, hi = c.seller ? 100 : Math.floor(c.value);
    return { kind: "offer", price: lo + Math.floor(prng() * (hi - lo + 1)) };
  };
  let planGames = 0;
  for (const s of data.strategies) {
    if (!s.coach) continue;
    const fn = S.strategyFn(s.js_impl, s.plan_template);
    for (const role of [M.SELLER, M.BUYER]) for (let i = 0; i < 100; i += 3) {
      const v = i + 0.5, pl = S.planOf(s, role, v), seller = role === M.SELLER;
      check(pl.sched.length === M.ROUNDS && pl.walkAway != null, `${s.id} ${role} ${v}: plan has five prices`);
      for (const pAcc of [0.15, 0]) for (let n = 0; n < 20; n++) {
        const w = 0.5 + Math.floor(prng() * 100), other = randomFn(pAcc);
        if (seller ? w <= v : w >= v) continue;
        const g = seller ? M.playGame(fn, other, v, w) : M.playGame(other, fn, w, v);
        planGames++;
        if (g.deal) check(seller ? g.price >= pl.walkAway : g.price <= pl.walkAway,
          `${s.id} ${role} at ${v}: dealt at ${g.price}, past the plan page's walk-away ${pl.walkAway}`);
      }
    }
  }
  games += planGames;
}

// --- the plan table (S.planRows) is for one role only, and its prices respect the user's walk-away price:
// a seller never asks or says yes below ceil(cost), a buyer never offers or says yes above floor(value) ---
{
  let rowsChecked = 0;
  for (const s of data.strategies) {
    if (s.coach === false || !(s.js_impl || s.plan_template)) continue;
    for (const role of [M.SELLER, M.BUYER]) for (const v of [0.5, 0.6, 1.5, 7.25, 33.3, 50, 50.5, 66.7, 92.4, 98.5, 99.4, 99.5]) {
      const t = S.planRows(s, role, v), lim = M.reservation(role, v);
      check(t.role === role && t.rows.length === M.ROUNDS, `${s.id} ${role} ${v}: one role, five rows`);
      for (const row of t.rows) {
        rowsChecked++;
        check(Number.isInteger(row.offer) && row.offer >= M.PRICE_MIN && row.offer <= M.PRICE_MAX, `${s.id} ${role} ${v}: offer ${row.offer} on the scale`);
        check(role === M.SELLER ? row.offer >= lim : row.offer <= lim, `${s.id} ${role} ${v} round ${row.round}: offer ${row.offer} past the walk-away ${lim}`);
        if (typeof row.accept === "number") check(role === M.SELLER ? row.accept >= lim : row.accept <= lim,
          `${s.id} ${role} ${v} round ${row.round}: says yes at ${row.accept}, past the walk-away ${lim}`);
      }
      check(role === M.SELLER ? t.walkAway >= lim : t.walkAway <= lim, `${s.id} ${role} ${v}: walk-away rule ${t.walkAway} past ${lim}`);
      // the same rows as the strategy's own moves: the planned offers are what it plays against an unmoving opponent
      const pl = S.planOf(s, role, v);
      check(JSON.stringify(t.rows.map((r) => r.offer)) === JSON.stringify(pl.sched), `${s.id} ${role} ${v}: rows = planOf`);
    }
  }
  check(rowsChecked > 500, "plan rows checked");
}

// --- scale ---
const sc = M.makeScale(7000, 12000);
check(sc.step === 50 && sc.toPrice(sc.toScale(9350)) === 9350 && sc.valueOf(5000) === 0.5, "scale mapping");

if (fails.length) { console.log(fails.slice(0, 40).join("\n")); console.log(`${fails.length} failures (${games} games)`); process.exit(1); }
console.log(`ok (${games} games)`);
