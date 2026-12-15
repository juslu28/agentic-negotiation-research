/* HaggleLab bots: JavaScript ports of the 12 common tactics of research/iteration2_design.md section 2.1, plus
   the commitment strategy commit(f) (amendment A2), the attacker composite "mimic X, then holdout" (section 5)
   and "plan", which plays a plan_template from app/data/hagglelab.json (docs/hagglelab_data.md).

   Each family is make(params) -> fn(state, history) -> action (see model.js). Every tactic is deterministic and
   individually rational: it never offers or accepts a price that loses money, and it walks only when no
   individually rational move exists (amendment A1).

   The Python versions in src/negotiation/tactics/ are canonical; these ports follow the written spec and the
   conventions of src/negotiation/baselines.py. Interpretations the spec leaves open are listed in
   docs/hagglelab_data.md ("Bot port notes") so that a cross-language test can pin them down:
   - reservation r = ceil(c) (seller) or floor(v) (buyer); offers are rounded in the own favour;
   - the clock of the time-dependent tactics is the own offer number k / 4 (k = 0..4), so the last offer
     (seller turn 8, buyer turn 9) reaches the target;
   - "room" fractions run from the reservation (0) to the own extreme price (1): r + s * f * |E - r|;
   - AC_next: accept a standing offer at least as good as the counter-offer the tactic would make now;
   - the seller's final response (turn 10) accepts any individually rational offer unless stated otherwise.
*/
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./model.js"));
  else { root.HL = root.HL || {}; root.HL.bots = factory(root.HL.model); }
})(this, function (M) {
  "use strict";

  var NO = M.NO_PRICE;
  function offer(p) { return { kind: "offer", price: p }; }
  var ACCEPT = { kind: "accept" }, WALK = { kind: "walk" };

  /** Per-turn context shared by the tactics. */
  function ctx(state) {
    var role = state.role, res = M.reservation(role, state.value), E = M.extreme(role);
    var hopeless = role === M.SELLER ? res > state.priceMax : res < state.priceMin;
    var k = M.ownIndex(state.t);
    return { role: role, res: res, E: E, s: M.sign(role), k: k, tau: Math.min(1, k / (M.ROUNDS - 1)),
      st: state.standing, own: state.ownLast, t: state.t, hopeless: hopeless, value: state.value };
  }
  function better(c, a, b) { return M.better(c.role, a, b); }
  function ir(c, p) { return p !== NO && better(c, p, c.res); }
  /** Keep a price individually rational and inside 0..100. */
  function irClamp(c, p) { return M.clipPrice(M.betterOf(c.role, p, c.res)); }
  /** The point a fraction f of the way from the reservation to the own extreme price. */
  function room(c, f) { return c.res + c.s * f * Math.abs(c.E - c.res); }
  function finalIR(c) { return ir(c, c.st) ? ACCEPT : WALK; }
  /** Offer `my` unless AC_next says accept. */
  function acNext(c, my) { return (c.t >= 1 && ir(c, c.st) && better(c, c.st, my)) ? ACCEPT : offer(my); }

  // ---- 1. holdout: Last-Minute Ultimatum (iteration 1's X_200 arm with a fixed delta) -------------------
  function holdout(p) {
    var delta = p.delta == null ? 0 : p.delta;
    return function (state) {
      var c = ctx(state);
      if (c.hopeless) return WALK;
      if (state.finalResponse) return finalIR(c);
      if (c.t !== M.lastOfferTurn(c.role)) return offer(c.E);
      var base = c.st !== NO ? c.st : c.E;
      return offer(c.role === M.SELLER ? M.clip(base + delta, c.res, M.PRICE_MAX) : M.clip(base - delta, M.PRICE_MIN, c.res));
    };
  }

  // ---- 2, 3. anchor_split (Lowballer / Highballer) and split (Split the Difference) ----------------------
  function splitter(opening, gap) {
    return function (state) {
      var c = ctx(state);
      if (c.hopeless) return WALK;
      if (state.finalResponse) return finalIR(c);
      var my = c.k === 0 ? opening(c) : M.roundSelf(c.role, (c.own + c.st) / 2);
      my = irClamp(c, my);
      if (c.t >= 1 && ir(c, c.st) && better(c, c.st + c.s * gap, my)) return ACCEPT;
      return offer(my);
    };
  }
  function anchorSplit(p) {
    return splitter(function (c) { return M.roundSelf(c.role, c.E - c.s * p.anchor * (M.PRICE_MAX - M.PRICE_MIN)); }, p.accept_gap || 0);
  }
  function split(p) {
    return splitter(function (c) { return M.roundSelf(c.role, room(c, p.open_frac)); }, p.accept_gap || 0);
  }

  // ---- 4-6, 12. time-dependent tactics: steady, boulware, conceder, pushover ---------------------------
  function timeDependent(opening, psi, margin, acceptAnyIR) {
    return function (state) {
      var c = ctx(state);
      if (c.hopeless) return WALK;
      if (state.finalResponse) return finalIR(c);
      var target = M.clipPrice(c.res + c.s * margin);
      var a0 = M.betterOf(c.role, opening(c), target);
      var my = irClamp(c, M.roundSelf(c.role, a0 + (target - a0) * Math.pow(c.tau, 1 / psi)));
      if (acceptAnyIR && c.t >= 1 && ir(c, c.st)) return ACCEPT;
      return acNext(c, my);
    };
  }
  function steady(p) { return timeDependent(function (c) { return room(c, p.open_frac); }, 1, p.margin || 0, false); }
  function boulware(p) { return timeDependent(function (c) { return c.E; }, p.psi, p.margin || 0, false); }
  function conceder(p) { return timeDependent(function (c) { return c.E; }, p.psi, p.margin || 0, false); }
  function pushover(p) { return timeDependent(function (c) { return c.E; }, p.psi, 0, true); }

  // ---- 7. tft: Tit-for-Tat (Faratin imitative tactic, as baselines.TitForTat) -------------------------
  function tft(p) {
    var mode = p.mode || "absolute", init = p.initial_frac == null ? 0.1 : p.initial_frac;
    return function (state, history) {
      var c = ctx(state);
      if (c.hopeless) return WALK;
      if (state.finalResponse) return finalIR(c);
      var my;
      if (c.k === 0) my = c.E;
      else {
        var gapNow = c.s * (c.own - c.st), opp = M.offersBy(M.other(c.role), history), stepv;
        if (opp.length < 2) stepv = init * gapNow;
        else if (mode === "absolute") stepv = c.s * (opp[opp.length - 1] - opp[opp.length - 2]);
        else {
          var prev = opp[opp.length - 2], gapBefore = Math.max(c.s * (c.own - prev), 1);
          stepv = M.clip(c.s * (c.st - prev) / gapBefore, -1, 1) * gapNow;
        }
        my = c.own - c.s * stepv;
      }
      var lo = c.role === M.SELLER ? c.res : M.PRICE_MIN, hi = c.role === M.SELLER ? M.PRICE_MAX : c.res;
      return acNext(c, M.roundSelf(c.role, M.clip(my, lo, hi)));
    };
  }

  // ---- 8. nibbler: split-the-difference offers; when nearly agreed, asks for a little more ----------------
  function nibbler(p) {
    var gap = p.accept_gap || 0, nib = p.nibble || 1;
    return function (state) {
      var c = ctx(state);
      if (c.hopeless) return WALK;
      if (state.finalResponse) return finalIR(c);
      var my = irClamp(c, c.k === 0 ? M.roundSelf(c.role, room(c, p.open_frac)) : M.roundSelf(c.role, (c.own + c.st) / 2));
      if (c.t >= 1 && ir(c, c.st)) {
        if (better(c, c.st, my)) return ACCEPT;
        if (better(c, c.st + c.s * gap, my)) {
          var ask = c.st + c.s * nib;
          if (c.own !== NO) ask = M.worseOf(c.role, ask, c.own);
          return offer(irClamp(c, ask));
        }
      }
      return offer(my);
    };
  }

  // ---- 9. hardliner: one fixed demand (as baselines.Hardliner) -----------------------------------------
  function hardliner(p) {
    return function (state) {
      var c = ctx(state);
      if (c.hopeless) return WALK;
      var demand = M.clipPrice(c.res + c.s * p.margin);
      var ok = c.t >= 1 && ir(c, c.st) && better(c, c.st, demand);
      if (state.finalResponse) return ok ? ACCEPT : WALK;
      return ok ? ACCEPT : offer(demand);
    };
  }

  // ---- 10. fair: Straight Shooter --------------------------------------------------------------------
  function fair(p) {
    var stepv = p.step || 0;
    return function (state) {
      var c = ctx(state);
      if (c.hopeless) return WALK;
      if (state.finalResponse) return finalIR(c);
      var opp = c.role === M.SELLER ? M.gridMeanAbove(c.value) : M.gridMeanBelow(c.value);
      var fairP = (c.value + opp) / 2;
      return acNext(c, irClamp(c, M.roundSelf(c.role, fairP - c.s * stepv * c.k)));
    };
  }

  // ---- 11. rusher: Deadline Rusher -------------------------------------------------------------------
  function rusher(p) {
    return function (state) {
      var c = ctx(state);
      if (c.hopeless) return WALK;
      if (state.finalResponse) return finalIR(c);
      var h0 = room(c, p.hold_frac), drop = Math.abs(h0 - c.res);
      var x = c.k <= 2 ? h0 : (c.k === 3 ? h0 - c.s * 0.5 * p.final_frac * drop : h0 - c.s * p.final_frac * drop);
      return acNext(c, irClamp(c, M.roundSelf(c.role, x)));
    };
  }

  // ---- commit(f) (amendment A2): one price, every turn; accepts only offers at least that good ---------------
  function commit(p) {
    return function (state) {
      var c = ctx(state);
      if (c.hopeless) return WALK;
      var price = c.role === M.SELLER ? c.value + p.f * (M.PRICE_MAX - c.value) : c.value - p.f * (c.value - M.PRICE_MIN);
      price = irClamp(c, M.roundSelf(c.role, price));
      var ok = c.t >= 1 && ir(c, c.st) && better(c, c.st, price);
      if (state.finalResponse) return ok ? ACCEPT : WALK;
      return ok ? ACCEPT : offer(price);
    };
  }

  // ---- mimic_holdout: play a common tactic for the first k own turns, then the holdout ------------------------
  function mimicHoldout(p) {
    var first = make(p.mimic, p.mimic_params || {}), last = holdout({ delta: p.delta || 0 });
    return function (state, history) {
      return (M.ownIndex(state.t) < p.k && !state.finalResponse) ? first(state, history) : last(state, history);
    };
  }

  // ---- plan: play a plan_template (docs/hagglelab_data.md) -------------------------------------------------
  /** Price on the 0-100 scale for a fraction f of the template's basis. */
  function planPrice(tpl, c, f) {
    if (tpl.basis === "range") return f * (M.PRICE_MAX - M.PRICE_MIN) + M.PRICE_MIN;
    return c.value + c.s * f * Math.abs(c.E - c.value);       // "room": walk-away (0) to own end of the range (1)
  }
  function planFloor(tpl, c) {
    var m = (tpl.walk_away && tpl.walk_away.room) || 0;
    return M.roundSelf(c.role, c.value + c.s * m * Math.abs(c.E - c.value));
  }
  /** The template's own price in round k (0..4), rounded in the own favour and never past the walk-away rule. */
  function planOffer(tpl, c, k) {
    var f = tpl.targets[Math.min(k, tpl.targets.length - 1)];
    return M.clipPrice(M.betterOf(c.role, M.roundSelf(c.role, planPrice(tpl, c, f)), M.betterOf(c.role, planFloor(tpl, c), c.res)));
  }
  function plan(p) {
    var byRole = p.template;
    return function (state) {
      var tpl = byRole[state.role], c = ctx(state);
      if (c.hopeless) return WALK;
      var floor = M.betterOf(c.role, planFloor(tpl, c), c.res), acc = tpl.accept || {};
      var okFloor = ir(c, c.st) && better(c, c.st, floor);
      if (state.finalResponse) {
        var fin = tpl.final && tpl.final.at_least != null ? M.roundSelf(c.role, planPrice(tpl, c, tpl.final.at_least)) : floor;
        return okFloor && better(c, c.st, fin) ? ACCEPT : WALK;
      }
      var my = planOffer(tpl, c, c.k);
      if (c.t >= 1 && okFloor) {
        if (acc.next !== false && better(c, c.st, my)) return ACCEPT;
        if (acc.at_least != null && better(c, c.st, M.roundSelf(c.role, planPrice(tpl, c, acc.at_least)))) return ACCEPT;
      }
      return offer(my);
    };
  }

  var FAMILIES = {
    holdout: holdout, anchor_split: anchorSplit, split: split, steady: steady, boulware: boulware,
    conceder: conceder, tft: tft, nibbler: nibbler, hardliner: hardliner, fair: fair, rusher: rusher,
    pushover: pushover, commit: commit, mimic_holdout: mimicHoldout, plan: plan
  };
  /** The 12 common tactics of design section 2.1, in table order. */
  var COMMON = ["holdout", "anchor_split", "split", "steady", "boulware", "conceder", "tft", "nibbler",
    "hardliner", "fair", "rusher", "pushover"];

  function make(family, params) {
    var f = FAMILIES[family];
    if (!f) throw new Error("unknown bot family: " + family);
    return f(params || {});
  }

  return { make: make, FAMILIES: FAMILIES, COMMON: COMMON, planOffer: planOffer, planPrice: planPrice,
    planFloor: planFloor, ctx: ctx };
});
