/* HaggleLab recommender: the owner's 10% rule, read from the data file (no strategy is named here).

   Each strategy has, per opponent group, U (share of the pie kept against the held-out opponents, both roles
   averaged, as in the research) and S_adv (share kept against its toughest attacker: how hard it is to take
   advantage of). The slider sets w: score = w * U + (1 - w) * S_adv (w = 1 "best price", w = 0 "hard to take
   advantage of").

   The rule (mode "rule", the default): a strategy qualifies when it is within 10% of the best on surplus
   (U >= best U / 1.10: the best earns at most 10% more, as in the research's U ratio - 1) AND within 10% of the
   best on the slider's mix (score >= best score / 1.10), so a
   simpler strategy is only preferred when it gives up little surplus and is not much easier to exploit.
   The pick is the SIMPLEST qualifying strategy (lowest tier) that a person can play (coach !== false); ties go to
   the higher score. Strategies outside the simulator (coach === false, e.g. a 26-number search result or a
   published agent) count as the yardstick for "the best" but are never picked. If no playable strategy
   qualifies, the same rule is applied among the playable strategies alone (fallback: true).
   Mode "simple" ("easiest to remember"): the same rule among tier-1 (pocket rule) strategies only.
   Mode "max" ("maximum performance"): no 10% rule; the top-scoring strategy, even one that needs a computer. When
   that one is not playable it is shown as the yardstick and `hand` holds the rule's pick to play by hand.
   A strategy without an exploitability value (S_adv null) is ranked only when w = 1. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else { root.HL = root.HL || {}; root.HL.recommend = factory(); }
})(this, function () {
  "use strict";
  var RULE = 0.10, MODES = ["rule", "simple", "max"];

  /** Group-level scores (both roles averaged); byRole adds the role's own numbers for display. */
  function scoresFor(strategy, group, role) {
    var g = (strategy.scores || {})[group];
    if (!g) return null;
    var r = g.by_role && g.by_role[role];
    return { U: g.U, S_adv: g.S_adv, deal_rate: g.deal_rate, byRole: r || null };
  }

  function playable(s) { return s.coach !== false; }

  function rank(strategies, group, role, w) {
    var out = [];
    strategies.forEach(function (s) {
      if (s.recommendable === false) return;
      var sc = scoresFor(s, group, role);
      if (!sc || sc.U == null) return;
      if (sc.S_adv == null && w < 1) return;
      out.push({ strategy: s, U: sc.U, S_adv: sc.S_adv, deal_rate: sc.deal_rate, byRole: sc.byRole,
        score: w * sc.U + (1 - w) * (sc.S_adv == null ? 0 : sc.S_adv) });
    });
    out.sort(function (a, b) { return b.score - a.score; });
    return out;
  }

  /** The 10% rule on `pool` (sorted by score). Marks r.within and returns {pick, best, bestU, fallback}. */
  function rule(pool) {
    var best = pool[0], bestU = pool.reduce(function (m, r) { return r.U > m.U ? r : m; }, pool[0]);
    var uMin = bestU.U / (1 + RULE), sMin = best.score / (1 + RULE);
    pool.forEach(function (r) { r.within = r.U >= uMin - 1e-9 && r.score >= sMin - 1e-9; });
    var cands = pool.filter(function (r) { return r.within && playable(r.strategy); });
    cands.sort(function (a, b) { return a.strategy.tier - b.strategy.tier || b.score - a.score; });
    if (cands.length) return { pick: cands[0], best: best, bestU: bestU, uMin: uMin, sMin: sMin, fallback: false };
    // nothing playable comes within 10% of the best: apply the rule among the playable strategies alone
    var own = pool.filter(function (r) { return playable(r.strategy); });
    var oBest = own[0], oBestU = own.reduce(function (m, r) { return r.U > m.U ? r : m; }, own[0]);
    var ouMin = oBestU.U / (1 + RULE), osMin = oBest.score / (1 + RULE);
    var oc = own.filter(function (r) { return r.U >= ouMin - 1e-9 && r.score >= osMin - 1e-9; });
    oc.sort(function (a, b) { return a.strategy.tier - b.strategy.tier || b.score - a.score; });
    oc.forEach(function (r) { r.withinPlayable = true; });
    return { pick: oc[0] || oBest, best: best, bestU: bestU, uMin: uMin, sMin: sMin, fallback: true,
      playableBest: oBest };
  }

  /** opts: {group, role, w (0..1), mode: "rule" | "simple" | "max"}. Returns {pick, best, bestU, ranked, mode, w,
      fallback, playableBest, yardstick, hand} or null. `ranked` holds every scored strategy (r.within, r.inPool). */
  function recommend(strategies, opts) {
    var w = Math.min(1, Math.max(0, +opts.w)), mode = MODES.indexOf(opts.mode) >= 0 ? opts.mode : "rule";
    var ranked = rank(strategies, opts.group, opts.role, w);
    if (!ranked.some(function (r) { return playable(r.strategy); })) return null;
    var pool = mode === "simple" ? ranked.filter(function (r) { return r.strategy.tier === 1; }) : ranked;
    if (!pool.some(function (r) { return playable(r.strategy); })) { pool = ranked; mode = "rule"; }
    ranked.forEach(function (r) { r.inPool = pool.indexOf(r) >= 0; r.within = false; });
    var res = rule(pool), out = { ranked: ranked, mode: mode, w: w, best: res.best, bestU: res.bestU,
      uMin: res.uMin, sMin: res.sMin, fallback: res.fallback, playableBest: res.playableBest || null, pick: res.pick, yardstick: false, hand: null, rule: RULE };
    if (mode === "max") {
      out.pick = ranked[0]; out.fallback = false;
      if (!playable(ranked[0].strategy)) { out.yardstick = true; out.hand = res.pick; }
    }
    return out;
  }

  return { recommend: recommend, scoresFor: scoresFor, RULE: RULE, MODES: MODES };
});
