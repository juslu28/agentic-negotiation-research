/* HaggleLab recommender (research/iteration2_design.md section 8).
   score = w * U + (1 - w) * S_adv for the chosen opponent group, both as a share of the pie (%), where w = 1 is
   "best price" and w = 0 is "hard to take advantage of". The recommendation is the SIMPLEST strategy (lowest
   tier) whose score is within 10% of the best score (the owner's 10% rule); ties go to the higher score.
   "Keep it simple" limits the candidates to tiers 1 and 2 before the best score is taken. "Maximum performance"
   (opts.maxPerformance) skips the 10% rule and picks the top-scoring strategy the user can play.
   Strategies with coach === false (not in the simulator, e.g. the 26-parameter search champion or a published
   agent) count as the reference for "the best score" but are never picked: the pick is the simplest playable
   strategy within 10% of the best, or the best playable one if none is within 10% (fallback: true).
   A strategy without an exploitability value (S_adv null: not run) is ranked only when w = 1.
   Role-specific scores (scores[group].by_role[role]) are used when the data provide them. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else { root.HL = root.HL || {}; root.HL.recommend = factory(); }
})(this, function () {
  "use strict";
  var RULE = 0.10;

  function scoresFor(strategy, group, role) {
    var g = (strategy.scores || {})[group];
    if (!g) return null;
    var r = g.by_role && g.by_role[role];
    return { U: r && r.U != null ? r.U : g.U, S_adv: r && r.S_adv != null ? r.S_adv : g.S_adv,
      deal_rate: r && r.deal_rate != null ? r.deal_rate : g.deal_rate };
  }

  function playable(s) { return s.coach !== false; }

  /** opts: {group, role, w (0..1), keepSimple, maxPerformance}. Returns {pick, best, threshold, ranked, fallback}
      or null. */
  function recommend(strategies, opts) {
    var w = Math.min(1, Math.max(0, +opts.w));
    var ranked = [];
    strategies.forEach(function (s) {
      if (s.recommendable === false) return;
      if (opts.keepSimple && s.tier > 2) return;
      var sc = scoresFor(s, opts.group, opts.role);
      if (!sc || sc.U == null) return;
      if (sc.S_adv == null && w < 1) return;
      var score = w * sc.U + (1 - w) * (sc.S_adv == null ? 0 : sc.S_adv);
      ranked.push({ strategy: s, U: sc.U, S_adv: sc.S_adv, deal_rate: sc.deal_rate, score: score });
    });
    var cands = ranked.filter(function (r) { return playable(r.strategy); });
    if (!cands.length) return null;
    ranked.sort(function (a, b) { return b.score - a.score; });
    cands.sort(function (a, b) { return b.score - a.score; });
    var best = ranked[0].score, threshold = best - RULE * Math.abs(best);
    ranked.forEach(function (r) { r.within = r.score >= threshold - 1e-9; });
    var pick, fallback = false;
    if (opts.maxPerformance) pick = cands[0];
    else {
      var within = cands.filter(function (r) { return r.within; });
      within.sort(function (a, b) { return a.strategy.tier - b.strategy.tier || b.score - a.score; });
      if (within.length) pick = within[0];
      else { pick = cands[0]; fallback = true; }
    }
    return { pick: pick, best: ranked[0], threshold: threshold, ranked: ranked, w: w, fallback: fallback,
      maxPerformance: !!opts.maxPerformance };
  }

  return { recommend: recommend, scoresFor: scoresFor, RULE: RULE };
});
