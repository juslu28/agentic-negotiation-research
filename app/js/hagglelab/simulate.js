/* HaggleLab practice simulator: the user haggles for up to five rounds against a bot in E2, with a coach that
   shows what the recommended strategy would do, and a debrief that replays the same game (same bot, same hidden
   values) with the recommended strategy in the user's seat. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./model.js"), require("./bots.js"));
  else { root.HL = root.HL || {}; root.HL.simulate = factory(root.HL.model, root.HL.bots); }
})(this, function (M, B) {
  "use strict";

  /** Build a strategy function from a js_impl ({family, params}) or, without one, from a plan_template. */
  function strategyFn(impl, template) {
    if (impl && impl.family) return B.make(impl.family, impl.params || {});
    return B.make("plan", { template: template });
  }

  /** opts: {userRole, userValue (0-100 scale), bot: fn, coach: fn, rand: () => [0,1), botValue (optional)} */
  function Session(opts) {
    this.userRole = opts.userRole;
    this.botRole = M.other(opts.userRole);
    this.userValue = opts.userValue;
    this.botValue = opts.botValue != null ? opts.botValue : M.drawOpponentValue(opts.userRole, opts.userValue, opts.rand || Math.random);
    this.bot = opts.bot;
    this.coach = opts.coach;
    var seller = this.userRole === M.SELLER;
    this.game = M.newGame(seller ? this.userValue : this.botValue, seller ? this.botValue : this.userValue);
    this.botMoves();
  }
  Session.prototype.userTurn = function () { return !this.game.ended && M.mover(M.turn(this.game)) === this.userRole; };
  Session.prototype.state = function () { return M.stateFor(this.game, this.userRole); };
  Session.prototype.botMoves = function () {
    while (!this.game.ended && M.mover(M.turn(this.game)) === this.botRole)
      M.step(this.game, this.bot(M.stateFor(this.game, this.botRole), this.game.history.slice()));
  };
  /** The user's move; returns an error text (and changes nothing) if it is not allowed now. */
  Session.prototype.act = function (action) {
    if (!this.userTurn()) return "It is not your turn.";
    var err = M.invalid(action, this.state());
    if (err) return err;
    M.step(this.game, action);
    this.botMoves();
    return null;
  };
  /** What the coach's strategy would do now, in the user's seat. */
  Session.prototype.advice = function () {
    if (!this.userTurn() || !this.coach) return null;
    return this.coach(this.state(), this.game.history.slice());
  };
  /** The user's result and the coach strategy's result against the same bot and the same hidden values. */
  Session.prototype.debrief = function () {
    if (!this.game.ended) return null;
    var g = this.game, seller = this.userRole === M.SELLER, replay = null;
    if (this.coach) replay = M.playGame(seller ? this.coach : this.bot, seller ? this.bot : this.coach, g.cost, g.value);
    return { game: g, userShare: M.share(this.userRole, g), replay: replay,
      coachShare: replay ? M.share(this.userRole, replay) : null, botValue: this.botValue };
  };

  /** What the plan page shows for strategy s (with a js_impl) in a role and at a value (0-100 scale), all read off
      the coach's own code: sched[k], its price in round k (0..4) if the other side never moves from its end of the
      range; acc[k], the worst price of the other side's that it accepts in round k (k = 5: the seller's final
      answer), null if none, undefined if the accepted prices are not a simple threshold; walkAway, the worst price
      it ever names or accepts there. */
  function planOf(s, role, value) {
    var fn = strategyFn(s.js_impl, s.plan_template), seller = role === M.SELLER;
    var stub = seller ? M.PRICE_MIN : M.PRICE_MAX, hist = seller ? [] : [stub], sched = [];
    for (var k = 0; k < M.ROUNDS; k++) {
      var a = fn(M.makeState(role, value, hist), hist.slice());
      if (!a || a.kind !== "offer") break;
      sched.push(a.price); hist.push(a.price);
      if (hist.length >= M.T) break;
      hist.push(stub);
    }
    var acc = [];
    for (k = 0; k <= M.ROUNDS && k < sched.length + (seller ? 1 : 0); k++) {
      if (k === M.ROUNDS && !seller) break;
      if (seller && k === 0) { acc.push(null); continue; }
      var h0 = [];                      // the turns before the probe; the probe is the other side's latest price
      for (var j = 0; j < k; j++) { if (seller) h0.push(sched[j], stub); else h0.push(stub, sched[j]); }
      if (seller) h0.pop();
      var ok = [];
      for (var p = M.PRICE_MIN; p <= M.PRICE_MAX; p++) {
        var h = h0.concat([p]), b = fn(M.makeState(role, value, h), h.slice());
        if (b && b.kind === "accept") ok.push(p);
      }
      if (!ok.length) { acc.push(null); continue; }
      var edge = seller ? ok[0] : ok[ok.length - 1], n = seller ? M.PRICE_MAX - edge + 1 : edge - M.PRICE_MIN + 1;
      acc.push(ok.length === n ? edge : undefined);
    }
    var named = sched.concat(acc.filter(function (x) { return typeof x === "number"; }));
    var walkAway = named.length ? (seller ? Math.min.apply(null, named) : Math.max.apply(null, named)) : null;
    return { sched: sched, acc: acc, walkAway: walkAway };
  }

  /** The plan page's round-by-round table for ONE role, on the 0-100 scale (planOf in table form). Each row is
      {round: 1..5, offer, accept}: for a seller, the ask it names in that round and the lowest offer it then says yes
      to (round 5: its final answer); for a buyer, the highest price it says yes to when the seller names one in that
      round, and its own offer otherwise (round 5: its last offer). accept is null when it says yes to nothing and
      undefined when the prices it says yes to are not a simple threshold. */
  function planRows(s, role, value) {
    var pl = planOf(s, role, value), seller = role === M.SELLER, rows = [];
    for (var k = 0; k < M.ROUNDS; k++)
      rows.push({ round: k + 1, offer: pl.sched[k], accept: seller ? pl.acc[k + 1] : pl.acc[k] });
    return { role: role, rows: rows, walkAway: pl.walkAway };
  }

  return { Session: Session, strategyFn: strategyFn, planOf: planOf, planRows: planRows };
});
