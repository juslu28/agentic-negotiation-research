/* HaggleLab recommender (research/iteration2_design.md section 8).
   score = w * U + (1 - w) * S_adv for the chosen opponent group, both as a share of the pie (%), where w = 1 is
   "best price" and w = 0 is "hard to take advantage of". The recommendation is the SIMPLEST strategy (lowest
   tier) whose score is within 10% of the best score (the owner's 10% rule); ties go to the higher score.
   "Keep it simple" limits the candidates to tiers 1 and 2 before the best score is taken. Role-specific scores
   (scores[group].by_role[role]) are used when the data provide them. */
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

  /** opts: {group, role, w (0..1), keepSimple}. Returns {pick, best, threshold, ranked} or null. */
  function recommend(strategies, opts) {
    var w = Math.min(1, Math.max(0, +opts.w));
    var ranked = [];
    strategies.forEach(function (s) {
      if (s.recommendable === false) return;
      if (opts.keepSimple && s.tier > 2) return;
      var sc = scoresFor(s, opts.group, opts.role);
      if (!sc || sc.U == null || sc.S_adv == null) return;
      ranked.push({ strategy: s, U: sc.U, S_adv: sc.S_adv, deal_rate: sc.deal_rate, score: w * sc.U + (1 - w) * sc.S_adv });
    });
    if (!ranked.length) return null;
    ranked.sort(function (a, b) { return b.score - a.score; });
    var best = ranked[0].score, threshold = best - RULE * Math.abs(best);
    var within = ranked.filter(function (r) { return r.score >= threshold - 1e-9; });
    within.sort(function (a, b) { return a.strategy.tier - b.strategy.tier || b.score - a.score; });
    ranked.forEach(function (r) { r.within = r.score >= threshold - 1e-9; });
    return { pick: within[0], best: ranked[0], threshold: threshold, ranked: ranked, w: w };
  }

  return { recommend: recommend, scoresFor: scoresFor, RULE: RULE };
});
