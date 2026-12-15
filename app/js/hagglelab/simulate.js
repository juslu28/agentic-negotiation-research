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

  return { Session: Session, strategyFn: strategyFn };
});
