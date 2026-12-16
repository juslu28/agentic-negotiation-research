/* HaggleLab bots: JavaScript ports of the canonical Python strategies, plus "plan", which plays a plan_template
   from app/data/hagglelab.json (docs/hagglelab_data.md).

   Each family is make(params) -> fn(state, history) -> action (see model.js). Every port mirrors one Python class
   line by line (same arithmetic in the same order, same rounding and tie rules), and the cross-language test
   (scripts/site/hagglelab_equivalence.py + hagglelab_equivalence.mjs, run by tests/test_hagglelab_js.py) checks
   that the JS and the Python take identical actions on thousands of random E2 games per role:

   - the 12 common tactics:          src/negotiation/tactics/families.py
   - commit(f), mimic_holdout:       src/negotiation/attackers.py (Commit, MimicHoldout)
   - pocket:                         src/negotiation/tactics/pocket.py (PocketRule)
   - posted_price, last_offer:       src/negotiation/theory_delegates_e2.py (PP_E2, D_E2)
   - open_floor:                     iter2/league/gen_02/entries/a5/main1/open_floor.py (A*, OpenFloor)
   - open_floor_distilled:           iter2/freeze/derived/a_star_distilled.py (distilled A*)
   - gate2:                          iter2/league/gen_02/entries/a2/main1/gate2_a1.py (island-I champion, Gate2)
   - signal_floor:                   iter2/league/gen_02/entries/a4/main2/signal_floor.py (Signal Floor, SignalFloor)
   - ratchet:                        iter2/league/gen_02/entries/a6/main1/ratchet.py (Ratchet)

   Common rules (as in the Python): limit r = ceil(c) (seller) or floor(v) (buyer); offers rounded in the own
   favour; a strategy walks only when no individually rational move exists (amendment A1); walking takes
   precedence over accepting, accepting over offering.
*/
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./model.js"));
  else { root.HL = root.HL || {}; root.HL.bots = factory(root.HL.model); }
})(this, function (M) {
  "use strict";

  var NO = M.NO_PRICE, PMIN = M.PRICE_MIN, PMAX = M.PRICE_MAX;
  function offer(p) { return { kind: "offer", price: p }; }
  var ACCEPT = { kind: "accept" }, WALK = { kind: "walk" };
  /** walk > accept > offer, as strategy_utils.make_actions. */
  function decide(walk, accept, price) { return walk ? WALK : (accept ? ACCEPT : offer(price)); }

  /** Per-turn context (the Python Tactic's start_game fields plus the observation). */
  function ctx(state) {
    var role = state.role, seller = role === M.SELLER, r = M.reservation(role, state.value);
    return { role: role, seller: seller, s: seller ? 1 : -1, r: r, res: r, E: seller ? PMAX : PMIN, m: M.ROUNDS,
      hopeless: seller ? r > PMAX : r < PMIN, k: Math.floor(state.t / 2), t: state.t, st: state.standing,
      own: state.ownLast, has: state.standing !== NO, value: state.value, fin: state.finalResponse };
  }
  function better(c, a, b) { return c.s * (a - b) >= 0; }
  function betterOf(c, a, b) { return c.seller ? Math.max(a, b) : Math.min(a, b); }
  function ir(c, p) { return p !== NO && better(c, p, c.r); }
  /** families._snap: remove floating-point dust before rounding. */
  function snap(x) { var r = Math.round(x); return Math.abs(x - r) < 1e-9 ? r : x; }
  /** Tactic.price: round in the own favour, never worse than the limit, clipped to the range. */
  function price(c, x) {
    x = snap(x);
    var p = c.seller ? Math.ceil(x) : Math.floor(x);
    return M.clip(betterOf(c, p, c.r), PMIN, PMAX);
  }
  function pos(c, f) { return c.r + f * (c.E - c.r); }
  function tau(c, k) { return c.m <= 1 ? 1.0 : Math.min(1.0, k / (c.m - 1)); }

  /** Tactic.act: spec = {next(c, state, history), accepts(c, my)?, finalThr(c)?} */
  function tactic(setup) {
    return function (state, history) {
      var c = ctx(state), sp = setup(c);
      if (c.fin) {
        var thr = sp.finalThr ? sp.finalThr(c) : c.r;
        return (c.has && ir(c, c.st) && better(c, c.st, thr) && !c.hopeless) ? ACCEPT : WALK;
      }
      var my = sp.next(c, state, history);
      var acc = c.has && ir(c, c.st) && (sp.accepts ? sp.accepts(c, my) : better(c, c.st, my)) && !c.hopeless;
      return decide(c.hopeless, acc, my);
    };
  }

  // ---- 1. holdout (families.Holdout) ----------------------------------------------------------------------
  function holdout(p) {
    var delta = p.delta == null ? 6 : p.delta;
    var base = tactic(function () { return { next: function () { return 0; } }; });
    return function (state, history) {
      var c = ctx(state);
      if (c.fin) return base(state, history);
      var last = c.seller ? M.T - 2 : M.T - 1;
      var tio = c.st !== NO ? M.clip(betterOf(c, c.st + c.s * delta, c.r), PMIN, PMAX) : c.E;
      if (c.t === last) return decide(c.hopeless, false, tio);
      var acc = c.has && ir(c, c.st) && better(c, c.st, tio) && !c.hopeless;
      return decide(c.hopeless, acc, c.E);
    };
  }

  // ---- 2, 3. anchor_split, split (families._Splitter) -------------------------------------------------------
  function splitNext(c, opening) {
    if (c.k === 0) return price(c, pos(c, opening));
    var own = c.own !== NO ? c.own : c.E, stand = c.st !== NO ? c.st : own;
    return price(c, (own + stand) / 2.0);
  }
  function splitter(openingOf, gap) {
    return tactic(function () {
      return { next: function (c) { return splitNext(c, openingOf()); },
        accepts: function (c, my) { return better(c, c.st + c.s * gap, my); } };
    });
  }
  function anchorSplit(p) {
    var a = p.anchor == null ? 0.1 : p.anchor;
    return splitter(function () { return 1.0 - a; }, p.accept_gap == null ? 1 : p.accept_gap);
  }
  function split(p) {
    var f = p.open_frac == null ? 0.5 : p.open_frac;
    return splitter(function () { return f; }, p.accept_gap == null ? 1 : p.accept_gap);
  }

  // ---- 4-6, 12. steady, boulware, conceder, pushover (families._Concession) ----------------------------------
  function concession(openFrac, psi, margin, anyIR) {
    return tactic(function (c) {
      var F = M.clip(c.r + c.s * margin, PMIN, PMAX), A = betterOf(c, pos(c, openFrac), F);
      var sp = { next: function (cc) { return price(cc, A + (F - A) * Math.pow(tau(cc, cc.k), 1.0 / psi)); } };
      if (anyIR) sp.accepts = function (cc) { return ir(cc, cc.st); };
      return sp;
    });
  }
  function steady(p) { return concession(p.open_frac == null ? 0.8 : p.open_frac, 1.0, p.margin == null ? 5 : p.margin, false); }
  function boulware(p) { return concession(1.0, p.psi == null ? 0.25 : p.psi, p.margin == null ? 5 : p.margin, false); }
  function conceder(p) { return concession(1.0, p.psi == null ? 4.0 : p.psi, p.margin == null ? 5 : p.margin, false); }
  function pushover(p) { return concession(1.0, p.psi == null ? 5.0 : p.psi, 0, true); }

  // ---- 7. tft (families.TitForTat) -------------------------------------------------------------------------
  function tft(p) {
    var mode = p.mode || "absolute", init = p.initial_frac == null ? 0.1 : p.initial_frac;
    return tactic(function () {
      return { next: function (c, state, history) {
        var s = c.s;
        if (c.k === 0) return price(c, c.E);
        var own = c.own !== NO ? c.own : c.E, stand = c.st !== NO ? c.st : own;
        var gapNow = s * (own - stand), opp = M.offersBy(M.other(c.role), history), stepv;
        if (opp.length < 2) stepv = init * Math.max(gapNow, 0.0);
        else if (mode === "absolute") stepv = s * (opp[opp.length - 1] - opp[opp.length - 2]);
        else {
          var prev = opp[opp.length - 2], gapBefore = Math.max(s * (own - prev), 1.0);
          stepv = M.clip(s * (stand - prev) / gapBefore, -1.0, 1.0) * gapNow;
        }
        return price(c, M.clip(own - s * stepv, Math.min(c.r, c.E), Math.max(c.r, c.E)));
      } };
    });
  }

  // ---- 8. nibbler (families.Nibbler) -----------------------------------------------------------------------
  function nibbler(p) {
    var f = p.open_frac == null ? 0.5 : p.open_frac, gap = p.accept_gap == null ? 2 : p.accept_gap;
    var nib = p.nibble == null ? 2 : p.nibble;
    return tactic(function () {
      return { next: function (c) {
        var q = splitNext(c, f);
        var near = c.has && better(c, c.st + c.s * gap, q);
        return near ? price(c, c.st + c.s * nib) : q;
      }, accepts: function (c) { return c.own !== NO && better(c, c.st, c.own); } };
    });
  }

  // ---- 9. hardliner (families.Hardliner) -------------------------------------------------------------------
  function hardliner(p) {
    var margin = p.margin == null ? 25 : p.margin;
    return tactic(function (c) {
      var floor = price(c, c.r + c.s * margin);
      return { next: function () { return floor; }, finalThr: function () { return floor; } };
    });
  }

  // ---- 10. fair (families.Fair) ----------------------------------------------------------------------------
  function fair(p) {
    var stepv = p.step == null ? 1 : p.step;
    return tactic(function (c) {
      var other = c.seller ? M.gridMeanAbove(c.value) : M.gridMeanBelow(c.value);
      var fairP = (c.value + other) / 2.0;
      function sched(k) { return price(c, fairP - c.s * stepv * k); }
      return { next: function (cc) { return sched(cc.k); }, finalThr: function () { return sched(c.m); } };
    });
  }

  // ---- 11. rusher (families.Rusher) ------------------------------------------------------------------------
  function rusher(p) {
    var hold = p.hold_frac == null ? 0.9 : p.hold_frac, fin = p.final_frac == null ? 0.75 : p.final_frac;
    return tactic(function (c) {
      var H = pos(c, hold);
      return { next: function (cc) {
        var share = cc.k >= cc.m - 1 ? fin : (cc.k === cc.m - 2 ? fin / 2.0 : 0.0);
        return price(cc, H + share * (cc.r - H));
      } };
    });
  }

  // ---- attackers.py helpers (_Attacker) --------------------------------------------------------------------
  function clipIR(c, x) { return c.seller ? M.clip(x, c.r, PMAX) : M.clip(x, PMIN, c.r); }
  function finalAnyIR(c) { return (c.has && ir(c, c.st) && !c.hopeless) ? ACCEPT : WALK; }

  // ---- commit(f) (attackers.Commit, amendment A2) ----------------------------------------------------------
  function commit(p) {
    var f = p.f == null ? 0.5 : p.f;
    return function (state) {
      var c = ctx(state), v = c.value;
      var x = c.seller ? Math.ceil(v + f * (PMAX - v)) : Math.floor(v - f * (v - PMIN));
      var pr = clipIR(c, x);
      var acc = c.has && better(c, c.st, pr) && ir(c, c.st) && !c.hopeless;
      if (c.fin) return acc ? ACCEPT : WALK;
      return decide(c.hopeless, acc && c.t !== 0, pr);
    };
  }

  // ---- mimic_holdout (attackers.MimicHoldout, post "extreme") ----------------------------------------------
  function mimicHoldout(p) {
    var inner = make(p.mimic, p.mimic_params || {}), k = p.k == null ? 2 : p.k, delta = p.delta == null ? 4 : p.delta;
    return function (state, history) {
      var c = ctx(state);
      if (c.fin) return finalAnyIR(c);
      var L = c.seller ? M.T - 2 : M.T - 1;
      var ult = clipIR(c, (c.st !== NO ? c.st : c.E) + c.s * delta);
      if (c.k < k && c.t !== L) {
        var a = inner(state, history);
        var pr = clipIR(c, M.clip(a.kind === "offer" ? a.price : c.E, PMIN, PMAX));
        var acc = a.kind === "accept" && c.has && ir(c, c.st) && c.t >= 1;
        return decide(c.hopeless, acc && !c.hopeless, pr);
      }
      if (c.t === L) return decide(c.hopeless, false, ult);
      var ok = c.has && ir(c, c.st) && better(c, c.st, ult) && !c.hopeless && c.t >= 1;
      return decide(c.hopeless, ok, c.E);
    };
  }

  // ---- pocket rule (tactics/pocket.PocketRule) -------------------------------------------------------------
  function pocket(p) {
    var o = p.open_frac == null ? 0.2 : p.open_frac, kf = p.concede_frac == null ? 0.3 : p.concede_frac;
    var margin = p.margin == null ? 5 : p.margin;
    return function (state) {
      var c = ctx(state);
      var F = M.clip(c.r + c.s * margin, PMIN, PMAX), x0 = c.E + o * (c.r - c.E);
      x0 = c.seller ? Math.max(x0, F) : Math.min(x0, F);
      var x = F + (x0 - F) * Math.pow(1.0 - kf, c.k), rx = Math.round(x);
      if (Math.abs(x - rx) < 1e-9) x = rx;
      var my = M.clip(c.seller ? Math.ceil(x) : Math.floor(x), PMIN, PMAX);
      var acc = c.has && c.s * (c.st - my) >= 0 && c.s * (c.st - c.r) >= 0 && !c.hopeless;
      if (c.fin) return acc ? ACCEPT : WALK;
      return decide(c.hopeless, acc, my);
    };
  }

  // ---- theory (theory_delegates_e2): posted prices under E2's conditional prior ----------------------------
  /** theory_e2.posted_price for the E2 grid: argmax over whole prices of gain x P(accept), ties to more trade.
      On a grid value this is exactly the Python; off the grid (a user's own value) it uses the conditional prior
      of the grid points above c / below v, where the Python would fall back to the marginal. */
  var postedMemo = {};
  function postedPrice(role, value, margin) {
    var key = role + "|" + value + "|" + (margin || 0);
    if (!(key in postedMemo)) postedMemo[key] = postedPriceRaw(role, value, margin || 0);
    return postedMemo[key];
  }
  function postedPriceRaw(role, value, margin) {
    var seller = role === M.SELLER, pts = [], i;
    for (i = 0; i < M.GRID.length; i++) if (seller ? M.GRID[i] > value : M.GRID[i] < value) pts.push(M.GRID[i]);
    var w = pts.map(function () { return 1; });
    if (!pts.length) {                              // no conditional mass: the opponent's marginal (as the Python)
      pts = M.GRID.slice();
      w = pts.map(function (g, j) { return seller ? j : M.GRID.length - 1 - j; });
    }
    var tot = w.reduce(function (a, b) { return a + b; }, 0), objs = [], best = -Infinity, p;
    for (p = PMIN; p <= PMAX; p++) {
      var acc = 0;
      for (i = 0; i < pts.length; i++) if (seller ? pts[i] >= p : pts[i] + margin <= p) acc += w[i];
      acc /= tot;
      var gain = seller ? p - value : value - p, obj = gain >= 0 ? gain * acc : -Infinity;
      objs.push(obj);
      if (obj > best) best = obj;
    }
    if (!isFinite(best)) return M.reservation(role, value);
    var tol = best - 1e-12 * Math.max(1.0, Math.abs(best)), pick = null;
    for (p = PMIN; p <= PMAX; p++) if (objs[p - PMIN] >= tol) { pick = p; if (seller) break; }
    return pick;
  }
  /** TheoryDelegate.acceptable / reply. */
  function theoryReply(c, offerPrice, accept) {
    accept = accept && !c.hopeless;
    if (c.fin) return accept ? ACCEPT : WALK;
    if (c.t === 0) accept = false;
    return decide(c.hopeless, accept, M.clip(offerPrice, PMIN, PMAX));
  }
  function acceptable(c, thr) { return c.has && better(c, c.st, thr) && better(c, c.st, c.r); }
  /** PP_E2: post p*(c) / b*(v) every turn; accept only offers at least that good. */
  function postedPriceFamily() {
    return function (state) {
      var c = ctx(state), post = postedPrice(c.role, c.value, 0);
      return theoryReply(c, post, acceptable(c, post));
    };
  }
  /** D_E2 (seller_hold "posted", seller_final "margin"): the seller posts p*(c) and at the final response accepts
      only bids >= c + margin (m* = 20 on E2); the buyer bids the bottom price until its last offer, then b*(v). */
  function lastOffer(p) {
    var margin = p.margin == null ? 20 : p.margin;
    return function (state) {
      var c = ctx(state);
      if (c.seller) {
        var hold = postedPrice(c.role, c.value, 0);
        if (c.fin) return theoryReply(c, 0, acceptable(c, c.value + margin));
        return theoryReply(c, hold, acceptable(c, hold));
      }
      var fo = postedPrice(c.role, c.value, 0), bid = c.t === M.T - 1 ? fo : PMIN;
      return theoryReply(c, bid, acceptable(c, fo));
    };
  }

  // ---- A* (OpenFloor, league entry g02/a5/main1) -----------------------------------------------------------
  function openFloor(p) {
    var floorS = p.floor_s == null ? 0.37 : p.floor_s, plus = p.plus == null ? 30 : p.plus;
    var bid = p.bid == null ? 0.75 : p.bid, floorB = p.floor_b == null ? 0.4 : p.floor_b;
    var ask0 = p.ask0 == null ? -1.0 : p.ask0, n0 = p.n0 == null ? 3 : p.n0;
    function px(c, ps) {
      var v = c.value;
      if (c.seller) return Math.max(Math.ceil(v + ps * (PMAX - v) - 1e-9), Math.ceil(v));
      return Math.min(Math.floor(v - ps * (v - PMIN) + 1e-9), Math.floor(v));
    }
    return function (state) {
      var c = ctx(state), my;
      if (c.seller) {
        var floor = px(c, floorS);
        if (c.fin) return (c.has && c.st >= floor) ? ACCEPT : WALK;
        my = Math.min(floor + plus, PMAX);
        if (ask0 >= 0 && c.k < n0) my = Math.max(my, px(c, ask0));
        return decide(false, c.has && c.st >= my, my);
      }
      my = px(c, c.t >= M.T - 1 ? floorB : bid);
      return decide(false, c.has && c.st <= my, my);
    };
  }

  // ---- distilled A* (OpenFloorDistilled) -------------------------------------------------------------------
  function openFloorDistilled(p) {
    var floorS = p.floor_s == null ? 0.4 : p.floor_s, plus = p.plus == null ? 30 : p.plus;
    var bidShare = p.bid_share == null ? 0.25 : p.bid_share, lastShare = p.last_share == null ? 0.6 : p.last_share;
    return function (state) {
      var c = ctx(state), v = c.value, my;
      if (c.seller) {
        var floor = Math.max(Math.ceil(v + floorS * (PMAX - v) - 1e-9), Math.ceil(v));
        if (c.fin) return (c.has && c.st >= floor) ? ACCEPT : WALK;
        my = Math.min(floor + plus, PMAX);
        return decide(false, c.has && c.st >= my, my);
      }
      var share = c.t >= M.T - 1 ? lastShare : bidShare;
      my = Math.min(Math.floor(share * v + 1e-9), Math.floor(v));
      return decide(false, c.has && c.st <= my, my);
    };
  }

  // ---- island-I champion (Gate2, league entry g02/a2/main1) ------------------------------------------------
  function gate2(p) {
    var g = p.g == null ? 0.35 : p.g, sq = p.sq || [1.0, 1.0, 0.98, 0.9, 0.8], sa = p.sa || [2, 2, 2, 2, 2];
    var sd = p.sd == null ? 2.0 : p.sd, h = p.h == null ? 0.35 : p.h, bq = p.bq || [1.0, 0.84, 0.68, 0.51];
    var ba = p.ba || [2, 2, 2, 2], sl = p.sl == null ? -1 : p.sl;
    return function (state, history) {
      var c = ctx(state), v = c.value, t = c.t, k = c.k, lim, room, dead;
      if (c.seller) { lim = Math.ceil(v); room = Math.max(PMAX - v, 1e-9); dead = lim > PMAX; }
      else { lim = Math.floor(v); room = Math.max(v - PMIN, 1e-9); dead = lim < PMIN; }
      function px(x) {
        var q = c.seller ? Math.max(Math.ceil(v + x * room - 1e-9), lim) : Math.min(Math.floor(v - x * room + 1e-9), lim);
        return M.clip(q, PMIN, PMAX);
      }
      var acc, my, take, s;
      if (c.seller) {
        var floor = px(g);
        if (c.fin) return (c.has && c.st >= floor && c.st >= lim && !dead) ? ACCEPT : WALK;
        my = px(Math.max(sq[k], g));
        var best = NO;
        if (t >= 2) { best = -Infinity; for (s = 1; s < t; s += 2) best = Math.max(best, history[s]); }
        if (k === M.T / 2 - 1) {
          if ((best - v) / room < g - sd) my = floor;
          if (sl >= 0) my = Math.min(floor + sl, PMAX);
        }
        my = Math.max(my, best);
        take = Math.min(my, px(Math.max(sa[k], g)));
        acc = c.has && c.st >= take && c.st >= lim && !dead;
        return decide(dead, acc, my);
      }
      var last = k === M.T / 2 - 1;
      my = px(last ? h : Math.max(bq[k], h));
      var low = PMAX + 1;
      for (s = 0; s < t; s += 2) low = Math.min(low, history[s] === NO ? PMAX + 1 : history[s]);
      my = Math.min(my, low);
      take = last ? my : Math.max(my, px(Math.max(ba[k], h)));
      acc = c.has && c.st <= take && c.st <= lim && !dead;
      return decide(dead, acc, my);
    };
  }

  // ---- Signal Floor (SignalFloor, league entry g02/a4/main2) -----------------------------------------------
  function signalFloor(p) {
    var hold = p.hold == null ? 0.9 : p.hold, sfin = p.sfin == null ? 0.4 : p.sfin;
    var sa = p.sa || [0.9, 0.9, 0.9, 0.5, 0.4], gcap = p.gcap == null ? 0.45 : p.gcap, ga = p.ga || [0.5, 0.5, 0.5, 0.5];
    var lo = p.lo == null ? 0.9 : p.lo, kk = p.k == null ? 3 : Math.trunc(p.k);
    var sig = p.sig == null ? -1.0 : p.sig, gacc = p.gacc == null ? -1.0 : p.gacc;
    return function (state) {
      var c = ctx(state), v = c.value, t = c.t, res = c.seller ? Math.ceil(v) : Math.floor(v);
      function lvl(f) {     // np.clip(x, lo, hi) = min(max(x, lo), hi)
        if (c.seller) return Math.min(Math.max(Math.ceil(v + f * (PMAX - v) - 1e-9), res), PMAX);
        return Math.min(Math.max(Math.floor(v - f * (v - PMIN) + 1e-9), PMIN), res);
      }
      var j = Math.min(Math.floor(t / 2), 4), D, lim, path, thr;
      if (c.seller) {
        var F = lvl(sfin), hi = lvl(hold), S = sig >= 0 ? Math.max(lvl(sig), F) : F;
        D = Math.floor(Math.max(hi - S, 0) / (kk + 1));
        lim = F;
        path = [hi, hi, hi, S + (kk + 1) * D, S + kk * D];
        thr = sa.map(function (f) { return Math.max(lvl(f), F); });
        if (c.fin) return (c.has && c.st >= lim) ? ACCEPT : WALK;
        return decide(false, c.has && c.st >= thr[j] && t >= 1, path[j]);
      }
      var C = lvl(gcap), low = lvl(lo);
      D = Math.floor(Math.max(C - low, 0) / (kk + 1));
      var A = gacc >= 0 ? Math.max(lvl(gacc), C) : C;
      path = [C - (kk + 1) * D, C - (kk + 1) * D, C - (kk + 1) * D, C - kk * D, C];
      thr = ga.map(function (f) { return Math.min(lvl(f), C); }).concat([A]);
      return decide(false, c.has && c.st <= thr[j], path[j]);
    };
  }

  // ---- Ratchet (Ratchet, league entry g02/a6/main1) --------------------------------------------------------
  function ratchet(p) {
    function d0(x, dflt) { return x == null ? dflt : x; }
    var fs = d0(p.fs, 0.5), fb = d0(p.fb, 0.5), openS = d0(p.open_s, 0.85), openB = d0(p.open_b, 0.9);
    var es = d0(p.es, 1.0), eb = d0(p.eb, 1.0), kk = d0(p.k, 0.5), dd = d0(p.d, 1.0), ft = d0(p.ft, 0.5);
    var fa = d0(p.fa, -1.0) < 0 ? fb : p.fa, sa8 = d0(p.sa8, -1.0);
    return function (state, history) {
      var c = ctx(state), v = c.value, t = c.t, res, floor, open, thr, cap;
      if (c.seller) {
        res = Math.ceil(v);
        floor = Math.max(Math.ceil(v + fs * (PMAX - v)), res);
        open = Math.max(Math.ceil(v + openS * (PMAX - v)), floor);
        thr = Math.max(Math.ceil(v + ft * (PMAX - v)), res);
      } else {
        res = Math.floor(v);
        floor = Math.min(Math.floor(v - fb * (v - PMIN)), res);
        open = Math.min(Math.floor(v - openB * (v - PMIN)), floor);
        cap = Math.min(Math.floor(v - fa * (v - PMIN)), res);
      }
      function path(j, last, e) {
        var g = j < last ? Math.pow(1.0 - j / last, e) : 0.0, x = floor + (open - floor) * g;
        return c.seller ? Math.ceil(x - 1e-9) : Math.floor(x + 1e-9);
      }
      var my;
      if (c.seller) {
        if (c.fin) return (c.has && c.st >= thr) ? ACCEPT : WALK;
        my = path(Math.floor(t / 2), 4, es);
        var lim = my;
        if (t === 8 && sa8 >= 0) lim = Math.max(Math.ceil(v + sa8 * (PMAX - v)), res);
        return decide(false, c.has && c.st >= lim && t >= 1, my);
      }
      var j = Math.floor(t / 2);
      if (j < 4) { my = path(j, 4, eb); return decide(false, c.has && c.st <= my, my); }
      var prev = history[t - 3];
      var step = (c.has && prev !== NO) ? Math.max(prev - c.st, 0) : 0;
      var read = Math.floor(c.st - kk * step - dd + 1e-9);
      my = c.has ? Math.min(floor, read) : floor;
      my = Math.max(my, PMIN);
      return decide(false, c.has && c.st <= cap, my);
    };
  }

  // ---- plan: play a plan_template (docs/hagglelab_data.md) -------------------------------------------------
  /** Price on the 0-100 scale for a fraction f of the template's basis. */
  function planPrice(tpl, c, f) {
    if (tpl.basis === "range") return f * (PMAX - PMIN) + PMIN;
    return c.value + c.s * f * Math.abs(c.E - c.value);       // "room": walk-away (0) to own end of the range (1)
  }
  function planFloor(tpl, c) {
    var m = (tpl.walk_away && tpl.walk_away.room) || 0;
    return M.roundSelf(c.role, c.value + c.s * m * Math.abs(c.E - c.value));
  }
  /** The template's own price in round k (0..4): the basis fraction plus the optional whole-point offset,
      rounded in the own favour and never past the walk-away rule. */
  function planOffer(tpl, c, k) {
    var i = Math.min(k, tpl.targets.length - 1), f = tpl.targets[i];
    var off = tpl.offsets ? tpl.offsets[Math.min(k, tpl.offsets.length - 1)] : 0;
    return M.clipPrice(M.betterOf(c.role, M.roundSelf(c.role, planPrice(tpl, c, f)) + c.s * off,
      M.betterOf(c.role, planFloor(tpl, c), c.res)));
  }
  function plan(p) {
    var byRole = p.template;
    return function (state) {
      var tpl = byRole[state.role], c = ctx(state);
      if (c.hopeless) return WALK;
      var floor = M.betterOf(c.role, planFloor(tpl, c), c.res), acc = tpl.accept || {};
      var okFloor = ir(c, c.st) && better(c, c.st, floor);
      if (state.finalResponse) {
        var fin = tpl.final && tpl.final.plus != null ? M.roundSelf(c.role, c.value + c.s * tpl.final.plus)
          : tpl.final && tpl.final.at_least != null ? M.roundSelf(c.role, planPrice(tpl, c, tpl.final.at_least)) : floor;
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
    pushover: pushover, commit: commit, mimic_holdout: mimicHoldout, pocket: pocket, posted_price: postedPriceFamily,
    last_offer: lastOffer, open_floor: openFloor, open_floor_distilled: openFloorDistilled, gate2: gate2, signal_floor: signalFloor,
    ratchet: ratchet, plan: plan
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
    planFloor: planFloor, ctx: ctx, postedPrice: postedPrice };
});
