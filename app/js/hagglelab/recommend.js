/* HaggleLab recommender: the 10% rule, read from the data file (no strategy is named here).

   Each strategy has, per opponent group, U (share of the pie kept against the test opponents that neither side had
   seen) and S_adv (the worst-case share: what it keeps against an opponent built specifically to beat it). Both are
   averages over every game, and a game that ends without a deal counts as 0. The page asks whether the user is
   buying or selling, so by default the recommender ranks on that role's own numbers (scores[group].by_role[role].U
   and .S_adv), and falls back to the group's both-roles numbers only when by_role is missing. The role-specific
   numbers are a breakdown of the final test looked at after the results were in; the both-roles numbers
   (opts.pooled = true) are the study's headline. The slider sets w: score = w * U + (1 - w) * S_adv
   (w = 1 "best price", w = 0 "hard to take advantage of").

   The 10% rule (mode "rule", the default): a strategy qualifies when it is within 10% of the best on surplus
   (U >= best U / 1.10: the best earns at most 10% more) AND within 10% of the best on the slider's mix
   (score >= best score / 1.10), so a simpler strategy is only preferred when it gives up little and is not much
   easier to take advantage of. The pick is the SIMPLEST qualifying strategy (lowest tier) that a person can play
   (coach !== false); ties go to the higher score. Strategies outside the simulator (coach === false, e.g. the
   computer-tuned strategy or a published program) count as the yardstick for "the best" but are never picked. If
   no playable strategy qualifies, the same rule is applied among the playable strategies alone (fallback: true).
   Mode "simple" ("easiest to remember"): the same rule among tier-1 (memorize-it) strategies only.
   Mode "max" ("maximum performance"): no 10% rule; the top-scoring strategy, even one that needs a computer. When
   that one is not playable it is shown as the yardstick and `hand` holds the highest-scoring strategy a person can
   play (the first playable one in the ranking), not the 10% rule's pick.
   A strategy without a worst-case share (S_adv null) is ranked only when w = 1.
   `runnerUp` is the best-scoring other playable strategy in the pool. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else { root.HL = root.HL || {}; root.HL.recommend = factory(); }
})(this, function () {
  "use strict";
  var RULE = 0.10, MODES = ["rule", "simple", "max"];

  /** The numbers the recommender ranks on: the role's own (by_role) unless pooled, else the group's both-roles
      numbers. `fromRole` says which were used; `group` keeps the both-roles numbers for reference. */
  function scoresFor(strategy, group, role, pooled) {
    var g = (strategy.scores || {})[group];
    if (!g) return null;
    var r = g.by_role && g.by_role[role];
    var use = !pooled && r && r.U != null ? r : g;
    return { U: use.U, S_adv: use.S_adv == null ? (use === r ? g.S_adv : null) : use.S_adv,
      deal_rate: use.deal_rate, fromRole: use === r, byRole: r || null, group: g };
  }

  function playable(s) { return s.coach !== false; }

  function rank(strategies, group, role, w, pooled) {
    var out = [];
    strategies.forEach(function (s) {
      if (s.recommendable === false) return;
      var sc = scoresFor(s, group, role, pooled);
      if (!sc || sc.U == null) return;
      if (sc.S_adv == null && w < 1) return;
      out.push({ strategy: s, U: sc.U, S_adv: sc.S_adv, deal_rate: sc.deal_rate, byRole: sc.byRole, fromRole: sc.fromRole, groupScores: sc.group,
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
      playableBest: oBest, puMin: ouMin, psMin: osMin };
  }

  /** opts: {group, role, w (0..1), mode: "rule" | "simple" | "max", pooled (optional)}. Returns {pick, best, bestU,
      ranked, mode, w, fallback, playableBest, yardstick, hand, runnerUp, byRole} or null. `ranked` holds every scored
      strategy (r.within, r.inPool); byRole is true when every ranked strategy used its role's own numbers. */
  function recommend(strategies, opts) {
    var w = Math.min(1, Math.max(0, +opts.w)), mode = MODES.indexOf(opts.mode) >= 0 ? opts.mode : "rule";
    var ranked = rank(strategies, opts.group, opts.role, w, !!opts.pooled);
    if (!ranked.some(function (r) { return playable(r.strategy); })) return null;
    var pool = mode === "simple" ? ranked.filter(function (r) { return r.strategy.tier === 1; }) : ranked;
    if (!pool.some(function (r) { return playable(r.strategy); })) { pool = ranked; mode = "rule"; }
    ranked.forEach(function (r) { r.inPool = pool.indexOf(r) >= 0; r.within = false; });
    var res = rule(pool), out = { ranked: ranked, mode: mode, w: w, best: res.best, bestU: res.bestU,
      uMin: res.uMin, sMin: res.sMin, puMin: res.puMin, psMin: res.psMin, fallback: res.fallback, playableBest: res.playableBest || null,
      pick: res.pick, yardstick: false, hand: null, rule: RULE };
    if (mode === "max") {
      out.pick = ranked[0]; out.fallback = false;
      if (!playable(ranked[0].strategy)) { out.yardstick = true; out.hand = ranked.filter(function (r) { return playable(r.strategy); })[0]; }
    }
    var played = out.hand || out.pick;
    out.runnerUp = pool.filter(function (r) { return playable(r.strategy) && r !== played; })[0] || null;
    out.byRole = ranked.every(function (r) { return r.fromRole; });
    return out;
  }

  return { recommend: recommend, scoresFor: scoresFor, RULE: RULE, MODES: MODES };
});
