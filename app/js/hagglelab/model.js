/* HaggleLab model: the E2 rules (research/iteration2_design.md, sections 1 and 11) and the mapping between a
   user's price range and the game's 0-100 scale. Plain functions; works in the browser (window.HL.model) and in
   Node (require), so the same code can be checked against the Python engine.

   E2 in brief
   - Values: the seller's cost c and the buyer's value v are two distinct points of {0.5, 1.5, ..., 99.5};
     the buyer gets the higher one, so a deal is always possible.
   - Turns 0..9 are offer turns: the seller moves at even turns, the buyer at odd turns (5 rounds; a round is
     one price from each side). Turn 10 is the seller's final response to the buyer's fifth price.
   - At each turn the mover OFFERS an integer price in 0..100, ACCEPTS the standing offer (t >= 1) or WALKS
     (no deal; amendment A1). At turn 10 only ACCEPT or WALK. No breakdown risk, no cheap talk.
   - Payoffs: seller p - c, buyer v - p on a deal at price p; 0 for both otherwise.
   - Unit: share of the pie. For one game, 100 x own surplus / (v - c); the study's U is 100 x mean surplus over all
     games, no-deal games counting as 0, divided by the mean pie E[v - c] = 33.67 (research/iteration2_design.md).

   Strategy interface (mirrors negotiation.strategy_utils.ScalarObs without claims):
     fn(state, history) -> action
     state   = {t, T, role, value, finalResponse, standing, ownLast, priceMin, priceMax}
     history = [price at turn 0, price at turn 1, ...]  (seller's prices at even indices)
     action  = {kind: "offer", price} | {kind: "accept"} | {kind: "walk"}
*/
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else { root.HL = root.HL || {}; root.HL.model = factory(); }
})(this, function () {
  "use strict";

  var T = 10, ROUNDS = 5, PRICE_MIN = 0, PRICE_MAX = 100, NO_PRICE = -1;
  var SELLER = "seller", BUYER = "buyer";
  var GRID = [];
  for (var i = 0; i < 100; i++) GRID.push(i + 0.5);
  var EXPECTED_PIE = 101 / 3;            // E[v - c] under the ordered prior (src/negotiation/e2.py)

  function mover(t) { return t % 2 === 0 ? SELLER : BUYER; }
  function other(role) { return role === SELLER ? BUYER : SELLER; }
  function sign(role) { return role === SELLER ? 1 : -1; }
  function extreme(role) { return role === SELLER ? PRICE_MAX : PRICE_MIN; }
  /** Integer reservation price: ceil(c) for a seller, floor(v) for a buyer (strategy_utils.reservation_price). */
  function reservation(role, value) { return role === SELLER ? Math.ceil(value) : Math.floor(value); }
  /** a at least as good as b for this role. */
  function better(role, a, b) { return role === SELLER ? a >= b : a <= b; }
  function betterOf(role, a, b) { return role === SELLER ? Math.max(a, b) : Math.min(a, b); }
  function worseOf(role, a, b) { return role === SELLER ? Math.min(a, b) : Math.max(a, b); }
  /** Round a real price in the own favor: ceil (seller) or floor (buyer). */
  function roundSelf(role, x) { return role === SELLER ? Math.ceil(x) : Math.floor(x); }
  function clip(x, lo, hi) { return Math.min(hi, Math.max(lo, x)); }
  function clipPrice(x) { return clip(x, PRICE_MIN, PRICE_MAX); }
  /** Own offer number 0..4 at turn t (both roles), and the clock k / 4 used by the time-dependent tactics. */
  function ownIndex(t) { return Math.floor(t / 2); }
  function roundOf(t) { return Math.min(ROUNDS, Math.floor(t / 2) + 1); }
  function lastOfferTurn(role) { return role === SELLER ? T - 2 : T - 1; }

  function lastBy(role, history) {
    for (var s = history.length - 1; s >= 0; s--) if (mover(s) === role && history[s] !== NO_PRICE) return history[s];
    return NO_PRICE;
  }
  function offersBy(role, history) {
    var out = [];
    for (var s = 0; s < history.length; s++) if (mover(s) === role) out.push(history[s]);
    return out;
  }

  /** The observation of `role` at turn t = history.length. */
  function makeState(role, value, history) {
    var t = history.length;
    return { t: t, T: T, role: role, value: value, finalResponse: t === T,
      standing: lastBy(other(role), history), ownLast: lastBy(role, history),
      priceMin: PRICE_MIN, priceMax: PRICE_MAX };
  }

  /** Error text for an invalid action at this state, or null. */
  function invalid(action, state) {
    if (!action || ["offer", "accept", "walk"].indexOf(action.kind) < 0) return "unknown action";
    if (action.kind === "accept" && state.standing === NO_PRICE) return "nothing to accept yet";
    if (action.kind === "offer") {
      if (state.finalResponse) return "no more offers: accept or walk away";
      var p = action.price;
      if (typeof p !== "number" || Math.floor(p) !== p || p < PRICE_MIN || p > PRICE_MAX) return "price must be a whole number in 0-100";
    }
    return null;
  }

  /** A game in progress. cost, value: the seller's and the buyer's private values on the 0-100 scale. */
  function newGame(cost, value) {
    return { cost: cost, value: value, history: [], moves: [], ended: false, deal: false, price: NO_PRICE,
      endTurn: null, endReason: "running" };
  }
  function turn(game) { return game.history.length; }
  function stateFor(game, role) { return makeState(role, role === SELLER ? game.cost : game.value, game.history); }

  /** Apply the current mover's action. Invalid actions end the game with no deal (as the engine does). */
  function step(game, action) {
    if (game.ended) throw new Error("game over");
    var t = turn(game), who = mover(t), st = stateFor(game, who), err = invalid(action, st);
    game.moves.push({ t: t, role: who, kind: err ? "invalid" : action.kind, price: action && action.kind === "offer" ? action.price : (action && action.kind === "accept" ? st.standing : null) });
    if (err) return finish(game, t, false, NO_PRICE, "invalid");
    if (action.kind === "accept") return finish(game, t, true, st.standing, who === SELLER ? "seller_accepted" : "buyer_accepted");
    if (action.kind === "walk") return finish(game, t, false, NO_PRICE, t === T ? "deadline" : (who === SELLER ? "seller_walked" : "buyer_walked"));
    game.history.push(action.price);
    return game;
  }
  function finish(game, t, deal, price, reason) {
    game.ended = true; game.deal = deal; game.price = price; game.endTurn = t; game.endReason = reason;
    game.sellerPayoff = deal ? price - game.cost : 0;
    game.buyerPayoff = deal ? game.value - price : 0;
    return game;
  }

  /** Play a whole game between two strategy functions. */
  function playGame(sellerFn, buyerFn, cost, value) {
    var g = newGame(cost, value);
    while (!g.ended) {
      var who = mover(turn(g)), fn = who === SELLER ? sellerFn : buyerFn;
      step(g, fn(stateFor(g, who), g.history.slice()));
    }
    return g;
  }

  /** Own share of the pie (%) for one finished game. */
  function share(role, game) {
    var pie = game.value - game.cost;
    if (!game.deal || pie <= 0) return 0;
    return 100 * (role === SELLER ? game.price - game.cost : game.value - game.price) / pie;
  }

  /** Mean of the grid points strictly above x (or below), the expected opposing value under the ordered prior. */
  function gridMeanAbove(x) {
    var s = 0, n = 0; GRID.forEach(function (g) { if (g > x) { s += g; n++; } });
    return n ? s / n : x;
  }
  function gridMeanBelow(x) {
    var s = 0, n = 0; GRID.forEach(function (g) { if (g < x) { s += g; n++; } });
    return n ? s / n : x;
  }

  /** Small seeded generator (mulberry32) for the practice games. */
  function rng(seed) {
    var a = (seed >>> 0) || 1;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var r = Math.imul(a ^ (a >>> 15), 1 | a);
      r = (r + Math.imul(r ^ (r >>> 7), 61 | r)) ^ r;
      return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
    };
  }
  /** The other side's hidden value given yours, from the E2 prior: uniform over the grid points above a
      seller's cost (the buyer's value) or below a buyer's value (the seller's cost). */
  function drawOpponentValue(userRole, userValue, rand) {
    var pts = GRID.filter(function (g) { return userRole === SELLER ? g > userValue : g < userValue; });
    if (!pts.length) pts = [userRole === SELLER ? GRID[GRID.length - 1] : GRID[0]];
    return pts[Math.min(pts.length - 1, Math.floor(rand() * pts.length))];
  }

  /** Map a user's likely price range [low, high] to the 0-100 scale. */
  function makeScale(low, high) {
    var span = high - low;
    if (!(span > 0)) throw new Error("the high end must be above the low end");
    var step = span / 100, inc = Math.pow(10, Math.floor(Math.log10(step) + 1e-9));
    return {
      low: low, high: high, step: step, inc: inc,
      toScale: function (p) { return 100 * (p - low) / span; },
      toPrice: function (x) { return low + x * span / 100; },
      /** A user's walk-away price as a private value on the scale, kept on the grid's span. */
      valueOf: function (p) { return clip(100 * (p - low) / span, 0.5, 99.5); }
    };
  }

  return {
    T: T, ROUNDS: ROUNDS, PRICE_MIN: PRICE_MIN, PRICE_MAX: PRICE_MAX, NO_PRICE: NO_PRICE, SELLER: SELLER, BUYER: BUYER,
    GRID: GRID, EXPECTED_PIE: EXPECTED_PIE,
    mover: mover, other: other, sign: sign, extreme: extreme, reservation: reservation, better: better,
    betterOf: betterOf, worseOf: worseOf, roundSelf: roundSelf, clip: clip, clipPrice: clipPrice,
    ownIndex: ownIndex, roundOf: roundOf, lastOfferTurn: lastOfferTurn, lastBy: lastBy, offersBy: offersBy,
    makeState: makeState, invalid: invalid, newGame: newGame, turn: turn, stateFor: stateFor, step: step,
    playGame: playGame, share: share, gridMeanAbove: gridMeanAbove, gridMeanBelow: gridMeanBelow, rng: rng,
    drawOpponentValue: drawOpponentValue, makeScale: makeScale
  };
});
