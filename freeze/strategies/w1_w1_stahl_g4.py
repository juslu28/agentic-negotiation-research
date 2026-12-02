"""Stahl: model-bank inversion + breakdown-aware end-game planner (worker w1).

Ideas (records.md 1-4, 8, 10, 13, 14, 20):
* Early play is non-serious (the own extreme price). That keeps adaptive
  opponents in their softest modes and makes many opponents' offers a
  deterministic, invertible function of (turn, their reservation).
* A bank of opponent models (time-dependent tactics, posted price, obstinate
  demands, aspiration / win-stay-lose-shift / optimal-stopping / Gahboninho
  concession, Zeuthen / Nash / focal / split / TFT reactions, a belief trader)
  predicts the opponent's offer and acceptance threshold at every turn for
  every possible opponent value on the public grid. Each game keeps, per
  model, the interval of opponent values consistent with everything observed
  (offers and rejections).
* A planner compares, under the posterior over (model, value): accepting now,
  locking in a price the opponent accepts at its next turn, and waiting for a
  later lock-in or the last-offer take-it-or-leave-it, all discounted by the
  breakdown survival (1 - q) per rejection.
* If no model explains the opponent (likelihood ratio against a human-like
  model), it plays a one-step lookahead against a logistic accept/walk model
  with gap-fraction concessions (constants from the pooled development fit),
  closing quickly because such opponents walk.

Only public parameters, own value and the public offer record are used.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import BUYER, NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price

# ---------------------------------------------------------------------------
# Development knowledge: pooled human-calibrated model (DEV fit). Immutable.
# ---------------------------------------------------------------------------
H_SELLER_ACC = (0.77008, -6.63495, 0.40999, -0.47124)
H_SELLER_WALK = (-4.77699, 1.29172, 2.45919, 1.59647)
H_SELLER_KAPPA = (0.0, 0.0, 0.0, 0.0, 0.1667, 0.2148, 0.2784, 0.3333, 0.3632, 0.4, 0.4444, 0.5, 0.5, 0.5,
                  0.5714, 0.6197, 0.6667, 0.7, 0.75, 0.8333, 0.8682)
H_BUYER_ACC = (1.35114, -7.87575, 0.23973, -0.62962)
H_BUYER_WALK = (-3.04351, -0.31767, 1.82175, 0.91167)
H_BUYER_KAPPA = (0.0, 0.0, 0.0074, 0.1429, 0.2, 0.2515, 0.3162, 0.3333, 0.3862, 0.407, 0.5, 0.5, 0.5, 0.5333,
                 0.5833, 0.6266, 0.6667, 0.7143, 0.75, 0.8312, 0.8545)
H_RHO1 = (0.4, 0.4527, 0.5, 0.5, 0.5455, 0.6, 0.6161, 0.6629, 0.6826, 0.7, 0.7143, 0.75, 0.7692, 0.8, 0.8333,
          0.8571, 0.8823, 0.9, 0.9, 0.9205, 0.9434)

MODEL_NAMES = ("boulware", "linear", "conceder", "bluffer", "naive", "csb", "agd", "pp", "hardliner", "aa",
               "wsls", "os", "gahboninho", "zeuthen", "nash", "schelling", "split", "tft_abs", "tft_rel", "d",
               "gd")
# models whose play depends on my offers (valid only while my offers are non-serious)
ADAPTIVE = ("wsls", "os", "gahboninho", "zeuthen", "nash", "schelling", "split", "gd")
DYNAMIC = ("tft_abs", "tft_rel")     # consistency computed from the actual offer history
# models whose offers do not pin down their value over time
NON_REVEALING = ("schelling", "tft_abs", "tft_rel", "d")


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


def _cdf_from_quantiles(qs):
    """(xp, fp) of a right-continuous CDF from equally spaced quantiles."""
    q = np.asarray(qs, dtype=np.float64)
    lev = np.linspace(0.0, 1.0, q.size)
    xs, fs = [], []
    for v in np.unique(q):
        xs.append(v)
        fs.append(lev[q <= v + 1e-12].max())
    return np.asarray(xs), np.asarray(fs)


def _cdf_eval(x, xp, fp):
    x = np.asarray(x, dtype=np.float64)
    out = np.interp(x, xp, fp)
    return np.where(x < xp[0], 0.0, np.where(x >= xp[-1], 1.0, out))


def _posted_price(sign, value, cfg):
    """Exact grid optimum of a take-it-or-leave-it price against the public prior."""
    value = np.asarray(value, dtype=np.float64)
    prices = np.arange(cfg.price_min, cfg.price_max + 1, dtype=np.float64)
    uniq, inv = np.unique(value, return_inverse=True)
    if sign > 0:
        pts, cnt = np.unique(np.asarray(cfg.value_grid, dtype=np.float64), return_counts=True)
        prob = cnt / cnt.sum()
        accept = (prob[None, :] * (pts[None, :] >= prices[:, None])).sum(axis=1)
        surplus = prices[None, :] - uniq[:, None]
    else:
        pts, cnt = np.unique(np.asarray(cfg.cost_grid, dtype=np.float64), return_counts=True)
        prob = cnt / cnt.sum()
        accept = (prob[None, :] * (pts[None, :] <= prices[:, None])).sum(axis=1)
        surplus = uniq[:, None] - prices[None, :]
    obj = np.where(surplus >= 0, surplus * accept[None, :], -np.inf)
    best = obj.max(axis=1)
    tie = obj >= (best - 1e-12 * np.maximum(1.0, np.abs(best)))[:, None]
    if sign > 0:
        idx = np.argmax(tie, axis=1)
    else:
        idx = prices.size - 1 - np.argmax(tie[:, ::-1], axis=1)
    out = prices[idx].astype(np.int64)
    hopeless = ~np.isfinite(best)
    res = np.ceil(uniq) if sign > 0 else np.floor(uniq)
    out[hopeless] = res[hopeless].astype(np.int64)
    return out[inv.reshape(value.shape)]


class Stahl(Strategy):
    """Model-bank inversion with a breakdown-aware end-game planner (see module docstring)."""

    name = "w1_stahl"

    def __init__(self, human_cut: float = 0.5, commit: float = 0.0, h_cont: float = 0.8, lam: float = 0.85,
                 ncand: int = 4, lam_ad: float = 0.85, stub: bool = True, rec_f: float = 0.4,
                 rec_cut: float = 0.6, clamp: bool = False, blend: bool = True, h_cont_s: float = 1.0,
                 top3: bool = True, bmix: float = 0.0, human_cut_s: float = -1.0, hcap: bool = True,
                 hwalk: float = 1.0, minmove: float = 0.1):
        self.human_cut_s = float(human_cut_s)
        self.hcap = bool(hcap)
        self.minmove = float(minmove)
        self.hwalk = float(hwalk)
        self.blend = bool(blend)
        self.h_cont_s = float(h_cont_s)
        self.wsls_on = True
        self.top3 = bool(top3)
        self.aa_dynamic = True
        self.bmix = float(bmix)
        self.gd_exact = True
        self.clamp = bool(clamp)
        self.wmin = 5e-4
        self.topm = 6
        self.stub = bool(stub)
        self.rec_f = float(rec_f)
        self.rec_cut = float(rec_cut)
        self.lam_ad = float(lam_ad)
        self.human_cut = float(human_cut)
        self.commit = float(commit)
        self.h_cont = float(h_cont)
        self.lam = float(lam)
        self.cand_q = tuple(float(x) for x in np.linspace(0.0, 1.0, int(ncand) + 2)[1:-1])

    # ------------------------------------------------------------------
    # Batch setup: opponent model tables
    # ------------------------------------------------------------------
    def reset_match(self, info) -> None:
        super().reset_match(info)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        self.so = -self.s                       # opponent's sign
        self.lo, self.hi = int(cfg.price_min), int(cfg.price_max)
        self.T = int(cfg.T)
        self.d = 1.0 - float(cfg.q)
        self.prices = np.arange(self.lo, self.hi + 1)
        self.P = self.prices.size
        ogrid = cfg.value_grid if self.seller else cfg.cost_grid
        V, cnt = np.unique(np.asarray(ogrid, dtype=np.float64), return_counts=True)
        self.oV = V
        self.oprior = cnt / cnt.sum()
        self.NV = V.size
        self.CUM = np.concatenate([[0.0], np.cumsum(self.oprior)])
        opp_role = BUYER if self.seller else SELLER
        self.orr = reservation_price(opp_role, V)
        self.e_me = self.hi if self.seller else self.lo
        self.e_op = self.hi if self.so > 0 else self.lo
        self._build_models()
        self.hk_x, self.hk_f = _cdf_from_quantiles(H_SELLER_KAPPA if self.so > 0 else H_BUYER_KAPPA)
        self.hr_x, self.hr_f = _cdf_from_quantiles(H_RHO1)
        self.h_acc = np.asarray(H_SELLER_ACC if self.so > 0 else H_BUYER_ACC)
        self.h_walk = np.asarray(H_SELLER_WALK if self.so > 0 else H_BUYER_WALK)
        self.h_kmean = float(np.mean(H_SELLER_KAPPA if self.so > 0 else H_BUYER_KAPPA))

    # -- opponent primitives over its value grid --------------------------
    def _opp_turns(self):
        if self.so > 0:
            return list(range(0, self.T - 1, 2))
        return list(range(1, self.T, 2))

    def _round_o(self, x):
        return (np.ceil(x) if self.so > 0 else np.floor(x)).astype(np.int64)

    def _price_util(self, x):
        """P(x) of the utility-based agents for every opponent value (x scalar)."""
        r = self.orr
        R = self.so * (self.e_op - r)
        raw = _snap(r + self.so * np.asarray(x, dtype=np.float64) * np.maximum(R, 0))
        p = np.ceil(raw) if self.so > 0 else np.floor(raw)
        lo_r = np.clip(np.minimum(r, self.e_op), self.lo, self.hi)
        hi_r = np.clip(np.maximum(r, self.e_op), self.lo, self.hi)
        return np.clip(p, lo_r, hi_r).astype(np.int64)

    def _util_matrix(self):
        """[P, NV]: the opponent's clipped utility of each price."""
        r = self.orr[None, :]
        R = (self.so * (self.e_op - self.orr))[None, :].astype(np.float64)
        p = self.prices[:, None].astype(np.float64)
        num = self.so * (p - r)
        x = np.where(R > 0, num / np.where(R > 0, R, 1.0), (num >= 0) * 1.0)
        return np.clip(x, 0.0, 1.0)

    def _ir_matrix(self):
        return (self.so * (self.prices[:, None] - self.orr[None, :])) >= 0

    def _thr_from_accept(self, A):
        """Acceptance matrix [P, NV] -> threshold per value (seller opp: min price, buyer opp: max)."""
        has = A.any(axis=0)
        if self.so > 0:
            idx = np.argmax(A, axis=0)
            return np.where(has, self.prices[idx], self.hi + 1).astype(np.int64)
        idx = self.P - 1 - np.argmax(A[::-1, :], axis=0)
        return np.where(has, self.prices[idx], self.lo - 1).astype(np.int64)

    def _td(self, target, psi):
        T = self.T
        a0 = np.full(self.NV, self.e_op, np.int64)
        a0 = np.maximum(a0, target) if self.so > 0 else np.minimum(a0, target)
        out = np.zeros((T + 1, self.NV), np.int64)
        for t in range(T):
            frac = (t / (T - 1)) ** (1.0 / psi)
            x = a0 + (target - a0) * frac
            out[t] = self._round_o(x)
        out[T] = out[T - 1]
        return out

    def _csb_curve(self, target, a0, psi=0.2):
        T = self.T
        out = np.zeros((T + 1, self.NV), np.int64)
        for t in range(T):
            frac = (t / (T - 1)) ** (1.0 / psi)
            x = a0 + (target - a0) * frac
            x = np.maximum(x, target) if self.so > 0 else np.minimum(x, target)
            out[t] = self._round_o(np.clip(x, self.lo, self.hi))
        out[T] = out[T - 1]
        return out

    def _c7(self, bound_extra):
        """Convention-C7 estimate of MY value as the opponent sees it; bound_extra = my best offer."""
        cfg = self.config
        g = np.sort(np.asarray(cfg.value_grid if self.so > 0 else cfg.cost_grid, np.float64))
        cum = np.concatenate([[0.0], np.cumsum(g)])
        r = np.asarray(self.orr, np.float64)
        bx = np.asarray(bound_extra, np.float64)
        if self.so > 0:
            bound = np.maximum(r, bx)
            idx = np.searchsorted(g, bound - 1e-9, side="left")
            cnt = g.size - idx
            est = (cum[-1] - cum[idx]) / np.maximum(cnt, 1)
        else:
            bound = np.minimum(r, bx)
            cnt = np.searchsorted(g, bound + 1e-9, side="right")
            est = cum[cnt] / np.maximum(cnt, 1)
        return np.where(cnt > 0, est, bound)

    def _build_models(self):
        cfg, T, NV, so = self.config, self.T, self.NV, self.so
        r = self.orr
        rf = r.astype(np.float64)
        lo, hi = self.lo, self.hi
        e_op, e_me = self.e_op, self.e_me
        turns = self._opp_turns()
        U = self._util_matrix()
        IRm = self._ir_matrix()
        M = len(MODEL_NAMES)
        never = hi + 1 if so > 0 else lo - 1
        OFF = np.full((M, T + 1, NV), NO_PRICE, np.int64)
        THR = np.full((M, T + 1, NV), never, np.int64)
        lo_r = np.clip(np.minimum(r, e_op), lo, hi)
        hi_r = np.clip(np.maximum(r, e_op), lo, hi)
        bb = self.prices[:, None]

        def clipr(x):
            return np.clip(x, lo, hi).astype(np.int64)

        def setm(name, off, thr, final=None):
            m = MODEL_NAMES.index(name)
            for t in turns:
                OFF[m, t] = off[t]
                THR[m, t] = thr[t]
            if so > 0:
                THR[m, T] = r if final is None else final

        # Faratin tactics (boulware, linear, conceder, bluffer = boulware shaded 15)
        for name, psi, shade in (("boulware", 0.2, 0), ("linear", 1.0, 0), ("conceder", 5.0, 0),
                                 ("bluffer", 0.2, 15)):
            target = clipr(r + so * shade)
            off = self._td(target, psi)
            setm(name, off, off)
        off = self._td(clipr(r), 1.0)
        setm("naive", off, np.broadcast_to(r, (T + 1, NV)))
        # CSB and AGD
        slope, offset = 1.0 / 3.0, -(hi - lo) / 12.0
        val = self.oV
        room = (hi - val) if so > 0 else (val - lo)
        aff = self._round_o(_snap(val + so * (slope * room + offset)))
        target = clipr(np.maximum(r, aff) if so > 0 else np.minimum(r, aff))
        off = self._csb_curve(target, np.full(NV, e_op, np.int64))
        setm("csb", off, off, final=target)
        post = _posted_price(so, val, cfg).astype(np.int64)
        off = self._csb_curve(target, post)
        setm("agd", off, off, final=target)
        # posted price, hardliner (margin 25)
        pp = np.broadcast_to(post, (T + 1, NV))
        setm("pp", pp, pp, final=post)
        dem = clipr(r + so * 25)
        dm = np.broadcast_to(dem, (T + 1, NV))
        setm("hardliner", dm, dm, final=dem)
        # Aspiration adaptation: my non-serious offers are failures (A -= 0.1); a serious
        # lock-in offer is a success (A_prev + 0.02), accepted iff its utility >= that.
        off = np.zeros((T + 1, NV), np.int64)
        thr = np.full((T + 1, NV), never, np.int64)
        A = np.ones(1)
        self.aa_prev = np.ones(T + 1)          # table aspiration after the AA's previous turn
        a_before = 1.0
        for t in turns:
            self.aa_prev[t] = a_before
            if t > 0:
                a_up = min(1.0, float(A[0]) + 0.02)
                thr[t] = self._thr_from_accept((U >= a_up) & (U >= 0.01) & IRm)
                A = np.maximum(np.zeros(1), A - 0.10)
            off[t] = self._price_util(A[0])
            a_before = float(A[0])
        setm("aa", off, thr)
        # Win-stay lose-shift: non-serious me = loss each turn; a lock-in offer is a win.
        off = np.zeros((T + 1, NV), np.int64)
        thr = np.full((T + 1, NV), never, np.int64)
        y = np.ones(1)
        move = 1
        for i, t in enumerate(turns):
            if i == 0:
                off[t] = self._price_util(y[0])
                thr[t] = off[t] if t > 0 else never
                continue
            if i == 1:
                move_l = move_w = 1
            else:
                move_l, move_w = 1 - move, move
            y_l = np.maximum(0.0, y - 0.1) if move_l == 1 else y
            y_w = np.maximum(0.0, y - 0.1) if move_w == 1 else y
            off[t] = self._price_util(y_l[0])
            thr[t] = self._price_util(y_w[0])
            move, y = move_l, y_l
        setm("wsls", off, thr)
        # Optimal stopping (normal; sd 0.2 after one offer, else max(0.05, sd) = 0.05)
        grid = np.linspace(0.0, 1.0, 101)
        disc = (1.0 - float(cfg.q)) ** 2
        off = np.zeros((T + 1, NV), np.int64)
        thr = np.full((T + 1, NV), never, np.int64)
        seen = 1 if so < 0 else 0
        for t in turns:
            if t == 0:
                off[t] = self._price_util(1.0)
                seen += 1
                continue
            sd = 0.2 if seen < 2 else 0.05
            w = np.exp(-0.5 * ((grid[None, :] - np.zeros(1)[:, None]) / np.full(1, sd)[:, None]) ** 2)
            w = w / w.sum(axis=1, keepdims=True)
            k = (T - t) // 2 if so > 0 else (T - 1 - t) // 2
            a = np.zeros(1)
            for _ in range(k):
                a = disc * (w * np.maximum(grid[None, :], a[:, None])).sum(axis=1)
            x = max(float(a[0]), 1.0 - t / (T - 1))
            off[t] = self._price_util(x)
            thr[t] = self._thr_from_accept((U >= float(a[0]) + 0.015) & IRm)
            seen += 1
        setm("os", off, thr)
        # Gahboninho: probe phase, then compromise mode (u_best = 0). It accepts my offer only
        # at tau = 1 (my offer is my best one, so the compromise target exceeds it before).
        off = np.zeros((T + 1, NV), np.int64)
        thr = np.full((T + 1, NV), never, np.int64)
        for t in turns:
            tau = min(t / (T - 1), 1.0)
            if tau < 0.2:
                x = 1.0
            else:
                z = min(max((tau - 0.2) / 0.8, 0.0), 1.0)
                x = (1.0 - z) ** 2
            off[t] = self._price_util(x)
            if tau >= 1.0:
                thr[t] = r
        setm("gahboninho", off, thr)
        # Zeuthen (my offers at my extreme): concedes once to just inside its estimate, then holds
        est = self._c7(np.full(NV, float(e_me)))
        off = np.zeros((T + 1, NV), np.int64)
        thr = np.full((T + 1, NV), never, np.int64)
        x = np.full(NV, e_op, np.int64)
        pr = self.prices[None, :].astype(np.float64)
        for t in turns:
            if t == 0:
                off[t] = x
                continue
            thr[t] = np.clip(x, lo_r, hi_r)
            b = np.full(NV, float(e_me))
            xf = x.astype(np.float64)
            s = so
            gx, gb = s * (xf - rf), s * (b - rf)
            gox, gob = -s * (xf - est), -s * (b - est)
            risk_me = np.where(gx > 0, (gx - np.maximum(gb, 0.0)) / np.where(gx > 0, gx, 1.0), 0.0)
            risk_opp = np.where(gob > 0, (gob - np.maximum(gox, 0.0)) / np.where(gob > 0, gob, 1.0), 0.0)
            cross = s * (b - xf) >= 0
            hold = ~cross & (risk_me > risk_opp)
            gp, gop = s * (pr - rf[:, None]), -s * (pr - est[:, None])
            rm = np.where(gp > 0, (gp - np.maximum(gb, 0.0)[:, None]) / np.where(gp > 0, gp, 1.0), 0.0)
            gobc = gob[:, None]
            ro = np.where(gobc > 0, (gobc - np.maximum(gop, 0.0)) / np.where(gobc > 0, gobc, 1.0), 0.0)
            if s > 0:
                ok = (rm > ro) & (pr > b[:, None]) & (pr <= xf[:, None])
                idx = self.P - 1 - np.argmax(ok[:, ::-1], axis=1)
            else:
                ok = (rm > ro) & (pr >= xf[:, None]) & (pr < b[:, None])
                idx = np.argmax(ok, axis=1)
            found = ok.any(axis=1)
            concede = ~cross & ~hold
            offer = np.where(concede & found, self.prices[idx], x)
            accept = cross | (concede & ~found)
            off[t] = np.clip(offer, lo_r, hi_r)
            x = np.where(accept, x, offer).astype(np.int64)
        setm("zeuthen", off, thr)
        # Nash seeker (alpha 0.5); a serious offer raises its estimate of my value
        def nash_target(est_):
            surplus = np.maximum(0.0, so * (est_ - rf[None, :] if np.ndim(est_) == 2 else est_ - rf))
            rr = rf[None, :] if np.ndim(est_) == 2 else rf
            raw = _snap(rr + so * 0.5 * surplus)
            tg = (np.ceil(raw) if so > 0 else np.floor(raw)).astype(np.int64)
            return np.clip(tg, lo_r, hi_r)
        tgt = nash_target(est)
        est_b = np.stack([self._c7(np.full(NV, float(p))) for p in self.prices])     # [P, NV]
        tgt_b = nash_target(est_b)
        A = IRm & (so * (bb - tgt_b) >= 0)
        tnb = self._thr_from_accept(A)
        tm = np.broadcast_to(tgt, (T + 1, NV))
        setm("nash", tm, np.broadcast_to(tnb, (T + 1, NV)))
        # Schelling focal point (G = 10); my opening / first offer at my extreme
        G = 10
        mid = (float(hi) + float(lo)) / 2.0
        F = G * np.floor(_snap(np.full(NV, mid) / G + 0.5))
        F = np.clip(F, lo, hi)
        if so > 0:
            alt = G * np.ceil(_snap(rf / G))
            alt = np.where(alt > hi, rf, alt)
            F = np.where(F < rf, alt, F)
        else:
            alt = G * np.floor(_snap(rf / G))
            alt = np.where(alt < lo, rf, alt)
            F = np.where(F > rf, alt, F)
        F = np.clip(F.astype(np.int64), lo_r, hi_r)
        off = np.zeros((T + 1, NV), np.int64)
        thr = np.full((T + 1, NV), never, np.int64)
        for i, t in enumerate(turns):
            off[t] = e_op if i == 0 else F
            thr[t] = never if t == 0 else F
        setm("schelling", off, thr, final=F)
        # Split the difference (margin 0, tolerance 1)
        off = np.zeros((T + 1, NV), np.int64)
        thr = np.full((T + 1, NV), never, np.int64)
        own = np.full(NV, e_op, np.int64)
        for i, t in enumerate(turns):
            if i == 0:
                off[t] = e_op
                own = off[t].copy()
                continue
            mine = self._round_o((own + e_me) / 2.0)
            mine = np.maximum(mine, r) if so > 0 else np.minimum(mine, r)
            off[t] = mine
            cnt = self._round_o((own[None, :] + bb) / 2.0)
            cnt = np.maximum(cnt, r[None, :]) if so > 0 else np.minimum(cnt, r[None, :])
            A = IRm & ((bb + 1 >= cnt) if so > 0 else (bb - 1 <= cnt))
            thr[t] = self._thr_from_accept(A)
            own = mine
        setm("split", off, thr)
        # TFT absolute / relative (my offers constant at my extreme)
        lo_b = r if so > 0 else np.full(NV, lo)
        hi_b = np.full(NV, hi) if so > 0 else r
        for name in ("tft_abs", "tft_rel"):
            off = np.zeros((T + 1, NV), np.int64)
            thr = np.full((T + 1, NV), never, np.int64)
            own = np.full(NV, e_op, np.int64)
            for t in turns:
                if t <= 1:
                    off[t] = e_op
                    if t == 1:
                        thr[t] = self._thr_from_accept(IRm & (so * (bb - e_op) >= 0))
                    own = off[t].copy()
                    continue
                seen = t // 2 if so > 0 else (t + 1) // 2
                ownf = own[None, :].astype(np.float64)
                if seen < 2:
                    if name == "tft_abs":
                        step = np.full((self.P, NV), 5.0)
                    else:
                        step = 0.1 * (so * (ownf - bb))
                else:
                    if name == "tft_abs":
                        step = (so * (bb - e_me)).astype(np.float64) * np.ones((1, NV))
                    else:
                        gap_before = np.maximum(so * (ownf - e_me), 1.0)
                        frac = np.clip((so * (bb - e_me)) / gap_before, -1.0, 1.0)
                        step = frac * (so * (ownf - bb))
                mine = ownf - so * step
                mine = self._round_o(np.clip(mine, lo_b[None, :], hi_b[None, :]))
                A = IRm & (so * (bb - mine) >= 0)
                thr[t] = self._thr_from_accept(A)
                off[t] = mine[e_me - lo]
                own = off[t].copy()
            setm(name, off, thr)
        # D: seller asks hi and accepts only hi before the deadline; buyer bids lo, then p_B(v)
        if so > 0:
            dm = np.full((T + 1, NV), hi, np.int64)
            setm("d", dm, dm)
        else:
            off = np.full((T + 1, NV), lo, np.int64)
            off[T - 1] = post
            setm("d", off, np.broadcast_to(post, (T + 1, NV)))
        # Gjerstad-Dickhaut belief trader (kappa 2), my offers at my extreme
        kap = 2.0
        prc = self.prices
        if so > 0:
            p0 = (np.asarray(cfg.value_grid)[None, :] >= prc[:, None] - 1e-9).mean(axis=1)
        else:
            p0 = (np.asarray(cfg.cost_grid)[None, :] <= prc[:, None] + 1e-9).mean(axis=1)
        gain = (so * (prc[None, :] - r[:, None])).astype(np.float64)
        own_hist = np.zeros((NV, self.P))
        n_mine = 0 if so > 0 else 1
        off = np.zeros((T + 1, NV), np.int64)
        thr = np.full((T + 1, NV), never, np.int64)
        qq = float(cfg.q)
        for t in turns:
            if t > 0 and n_mine >= 1:
                # exact threshold: my latest offer x is serious, the earlier ones at my extreme;
                # it accepts iff gain(x) >= (1-q) * max_p gain(p) qh(p), qh recomputed with x
                if so > 0:
                    base = (prc[None, :] <= e_me) * float(n_mine - 1) + kap * p0[None, :]
                    mmr = np.cumsum(own_hist, axis=1) + kap * (1.0 - p0[None, :])
                else:
                    base = (prc[None, :] >= e_me) * float(n_mine - 1) + kap * p0[None, :]
                    mmr = np.cumsum(own_hist[:, ::-1], axis=1)[:, ::-1] + kap * (1.0 - p0[None, :])
                evB = np.where(gain >= 0, gain * base / (base + mmr), -np.inf)
                evA = np.where(gain >= 0, gain * (base + 1.0) / (base + 1.0 + mmr), -np.inf)
                ninf = np.full((NV, 1), -np.inf)
                if so > 0:      # my bid x counts for prices p <= x
                    pre = np.maximum.accumulate(evA, axis=1)
                    suf = np.maximum.accumulate(evB[:, ::-1], axis=1)[:, ::-1]
                    bestx = np.maximum(pre, np.concatenate([suf[:, 1:], ninf], axis=1))
                else:           # my ask x counts for prices p >= x
                    suf = np.maximum.accumulate(evA[:, ::-1], axis=1)[:, ::-1]
                    pre = np.maximum.accumulate(evB, axis=1)
                    bestx = np.maximum(suf, np.concatenate([ninf, pre[:, :-1]], axis=1))
                accx = (gain >= 0) & np.isfinite(bestx) & (gain >= (1.0 - qq) * bestx)
                thr[t] = self._thr_from_accept(accx.T)
            if so > 0:
                nn = (prc[None, :] <= e_me) * float(n_mine) + kap * p0[None, :]
                mm = np.cumsum(own_hist, axis=1) + kap * (1.0 - p0[None, :])
            else:
                nn = (prc[None, :] >= e_me) * float(n_mine) + kap * p0[None, :]
                mm = np.cumsum(own_hist[:, ::-1], axis=1)[:, ::-1] + kap * (1.0 - p0[None, :])
            qh = nn / (nn + mm)
            ev = np.where(gain >= 0, gain * qh, -np.inf)
            best = ev.max(axis=1)
            tie = ev >= (best - 1e-12 * np.maximum(1.0, np.abs(best)))[:, None]
            key = np.where(tie, qh, -1.0)
            cand = tie & (key >= key.max(axis=1)[:, None] - 1e-12)
            if so > 0:
                idx = np.argmax(cand, axis=1)
            else:
                idx = self.P - 1 - np.argmax(cand[:, ::-1], axis=1)
            o = np.clip(prc[idx], lo_r, hi_r)
            off[t] = o
            own_hist[np.arange(NV), o - lo] += 1.0
            n_mine += 1
        setm("gd", off, thr if self.gd_exact else off)

        # monotone threshold envelopes and lookup tables
        THR = np.maximum.accumulate(THR, axis=2)
        self.OFF, self.THR, self.M = OFF, THR, M
        self.adaptive = np.array([nm in ADAPTIVE for nm in MODEL_NAMES])
        self.reveal = np.array([nm not in NON_REVEALING for nm in MODEL_NAMES])
        Pn = self.P
        IA = np.zeros((M, T + 1, Pn), np.int64)
        IB = np.full((M, T + 1, Pn), -1, np.int64)
        for m in range(M):
            for t in turns:
                row = OFF[m, t]
                if np.all(np.diff(row) >= 0):
                    IA[m, t] = np.searchsorted(row, self.prices, side="left")
                    IB[m, t] = np.searchsorted(row, self.prices, side="right") - 1
                else:
                    eq = row[None, :] == self.prices[:, None]
                    has = eq.any(axis=1)
                    first = np.argmax(eq, axis=1)
                    last = NV - 1 - np.argmax(eq[:, ::-1], axis=1)
                    IA[m, t] = np.where(has, first, NV)
                    IB[m, t] = np.where(has, last, -1)
        self.IA, self.IB = IA, IB
        pext = np.arange(lo - 1, hi + 2)
        SR = np.zeros((M, T + 1, Pn + 2), np.int64)
        SL = np.zeros((M, T + 1, Pn + 2), np.int64)
        for m in range(M):
            for t in range(T + 1):
                SR[m, t] = np.searchsorted(THR[m, t], pext, side="right")
                SL[m, t] = np.searchsorted(THR[m, t], pext, side="left")
        self.SR, self.SL = SR, SL
        self.CTH = np.concatenate([np.zeros((M, T + 1, 1)),
                                   np.cumsum(THR * self.oprior[None, None, :], axis=2)], axis=2)
        # contiguous per-turn layouts for fast gathers
        self.IAk = np.ascontiguousarray(IA.transpose(1, 2, 0))      # [T+1, P, M]
        self.IBk = np.ascontiguousarray(IB.transpose(1, 2, 0))
        self.SRk = np.ascontiguousarray(SR.transpose(1, 2, 0))      # [T+1, P+2, M]
        self.SLk = np.ascontiguousarray(SL.transpose(1, 2, 0))
        self.SRf = np.ascontiguousarray(SR.transpose(1, 0, 2))      # [T+1, M, P+2]
        self.SLf = np.ascontiguousarray(SL.transpose(1, 0, 2))
        self.CTHf = np.ascontiguousarray(self.CTH.transpose(1, 0, 2))   # [T+1, M, NV+1]
        self.THRf = np.ascontiguousarray(THR.transpose(1, 0, 2))        # [T+1, M, NV]
        if so < 0:
            last = np.where(OFF[:, T - 1, :] == NO_PRICE, lo - 1, OFF[:, T - 1, :])
            lastm = np.maximum.accumulate(last, axis=1)
            self.SLO = np.stack([np.searchsorted(lastm[m], pext, side="left") for m in range(M)])
            self.CTO = np.concatenate([np.zeros((M, 1)), np.cumsum(last * self.oprior[None, :], axis=1)], axis=1)
        self.prior_m = np.full(M, (2.0 / 3.0) / 22.0)

    # ------------------------------------------------------------------
    # Per game
    # ------------------------------------------------------------------
    def start_game(self, start) -> None:
        super().start_game(start)
        n, M = self.n, self.M
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > self.hi) if self.seller else (self.res < self.lo)
        self.ilo = np.zeros((n, M), np.int64)
        self.ihi = np.full((n, M), self.NV - 1, np.int64)
        self.llh = np.zeros(n)
        self.human = np.zeros(n, bool)
        self.hpi = np.full(n, 0.9)          # P(responsive human | human mode) vs a stubborn holder
        self.recip = np.zeros(n, bool)       # reciprocal mode (relative TFT detected)
        self.aaA = np.zeros((n, self.NV))     # dynamic aspiration of the AA model per value
        self.aa_dyn = np.zeros(n, bool)
        self.wsls = np.zeros(n, bool)        # win-stay-lose-shift buyer mode (me seller)
        self.ws_lo = np.zeros(n)
        self.ws_hi = np.zeros(n)
        self.hp_prev = np.full(n, -1.0)      # predicted acceptance prob of my previous human-mode offer

    def _xidx(self, p):
        """Index into the extended price axis lo-1 .. hi+1."""
        return np.clip(np.asarray(p, np.int64) - (self.lo - 1), 0, self.P + 1)

    def _update_offer(self, t, o, rows):
        oi = np.clip(o[rows] - self.lo, 0, self.P - 1)
        ia = self.IAk[t][oi]
        ib = self.IBk[t][oi]
        bad = (o[rows] < self.lo) | (o[rows] > self.hi)
        ia = np.where(bad[:, None], self.NV, ia)
        self.ilo[rows] = np.maximum(self.ilo[rows], ia)
        self.ihi[rows] = np.minimum(self.ihi[rows], ib)

    def _tft_dynamic(self, t, rows, offers, saved):
        """Replace the table-based intervals of the TFT models by checks against the actual history."""
        so, lo, hi, NV = self.so, self.lo, self.hi, self.NV
        for j, name in enumerate(DYNAMIC):
            m = MODEL_NAMES.index(name)
            ilo, ihi = saved[0][:, j], saved[1][:, j]
            o = offers[rows, t]
            if t <= 1:
                jlo = np.where(o == self.e_op, 0, NV)
                jhi = np.full(rows.size, NV - 1)
            else:
                own = offers[rows, t - 2].astype(np.float64)
                m1 = offers[rows, t - 1].astype(np.float64)
                m0 = offers[rows, t - 3].astype(np.float64) if t >= 3 else m1
                seen = t // 2 if so > 0 else (t + 1) // 2
                if seen < 2:
                    step = np.full(rows.size, 5.0) if name == "tft_abs" else 0.1 * (so * (own - m1))
                elif name == "tft_abs":
                    step = so * (m1 - m0)
                else:
                    gb = np.maximum(so * (own - m0), 1.0)
                    frac = np.clip(so * (m1 - m0) / gb, -1.0, 1.0)
                    step = frac * (so * (own - m1))
                z = self._round_o(np.clip(own - so * step, lo, hi))
                a_l = np.searchsorted(self.orr, o, "left")
                a_r = np.searchsorted(self.orr, o, "right") - 1
                eq = o == z
                if so > 0:      # predicted max(r, z): o == z -> r <= o ; o > z -> r == o
                    bind = o > z
                    jlo = np.where(bind, a_l, np.where(eq, 0, NV))
                    jhi = np.where(bind | eq, a_r, -1)
                else:           # predicted min(r, z): o == z -> r >= o ; o < z -> r == o
                    bind = o < z
                    jlo = np.where(bind | eq, a_l, NV)
                    jhi = np.where(bind, a_r, np.where(eq, NV - 1, -1))
            self.ilo[rows, m] = np.maximum(ilo, jlo)
            self.ihi[rows, m] = np.minimum(ihi, jhi)

    def _aa_dynamic(self, tau, rows, offers, lo0, hi0):
        """Aspiration adaptation tracked on the actual history (window of values around its
        interval); returns the new (lo, hi) of the AA model for `rows`."""
        so, NV, W = self.so, self.NV, 24
        m_aa = MODEL_NAMES.index("aa")
        out_lo, out_hi = self.ilo[rows, m_aa].copy(), self.ihi[rows, m_aa].copy()
        narrow = (lo0 <= hi0) & (hi0 - lo0 < W)
        if tau == 0 or not narrow.any():
            return out_lo, out_hi
        sel = np.flatnonzero(narrow)
        rr = rows[sel]
        base = lo0[sel]
        raw_idx = base[:, None] + np.arange(W)[None, :]
        idx = np.clip(raw_idx, 0, NV - 1)
        valid = raw_idx <= hi0[sel][:, None]
        r = self.orr[idx].astype(np.float64)
        e = float(self.e_op)
        R = so * (e - r)
        A = np.where(self.aa_dyn[rr][:, None], self.aaA[rr[:, None], idx], self.aa_prev[tau])

        def util(p):
            num = so * (p[:, None].astype(np.float64) - r)
            x = np.where(R > 0, num / np.where(R > 0, R, 1.0), (num >= 0) * 1.0)
            return np.clip(x, 0.0, 1.0)
        ub = util(offers[rr, tau - 1])
        n_my = tau // 2 if so > 0 else (tau + 1) // 2
        if n_my >= 2:
            succ = (ub - util(offers[rr, tau - 3])) >= 0.01
        else:
            succ = np.zeros(ub.shape, bool)
        A = np.where(succ, np.minimum(1.0, A + 0.02), np.maximum(ub, A - 0.10))
        raw = _snap(r + so * A * np.maximum(R, 0))
        p = np.ceil(raw) if so > 0 else np.floor(raw)
        lo_r = np.clip(np.minimum(r, e), self.lo, self.hi)
        hi_r = np.clip(np.maximum(r, e), self.lo, self.hi)
        pred = np.clip(p, lo_r, hi_r)
        cons = valid & (pred == offers[rr, tau].astype(np.float64)[:, None])
        self.aaA[rr[:, None], idx] = A
        self.aa_dyn[rr] = True
        has = cons.any(axis=1)
        first = np.argmax(cons, axis=1)
        last = W - 1 - np.argmax(cons[:, ::-1], axis=1)
        out_lo[sel] = np.where(has, base + first, NV)
        out_hi[sel] = np.where(has, base + last, -1)
        return out_lo, out_hi

    def _recip_policy(self, t, obs, rows):
        """Against relative TFT: concede a fixed fraction of the gap; it mirrors the fraction."""
        so = self.so
        a = obs.standing[rows].astype(np.int64)
        own = obs.own_last[rows].astype(np.int64)
        own = np.where(own == NO_PRICE, self.e_me, own)
        res = self.res[rows]
        x = own + self.rec_f * (a - own)
        b = (np.floor(x) if so > 0 else np.ceil(x)).astype(np.int64)
        b = np.minimum(b, res) if so > 0 else np.maximum(b, res)
        ir = (a <= res) if so > 0 else (a >= res)
        # its offer did not move although I conceded: its reservation binds -> take it
        stuck = np.zeros(rows.size, bool)
        if t >= 3:
            prev_o = obs.offers[rows, t - 3]
            stuck = (prev_o == a) & (own != self.e_me)
        close = (so * (a - b) <= 1) | stuck | (t >= self.T - 1)
        kind = np.where(ir & close, 1, 0)
        return kind, b

    def _wsls_policy(self, t, obs, rows):
        """Against a WSLS buyer: asks just below its reservation, lowered by >= 1% of it each turn,
        so every turn is a 'win' and it concedes 10% of its room per turn; the last ask is at 0.9 r."""
        rlo, rhi = self.ws_lo[rows], self.ws_hi[rows]
        k = (t - 4) // 2
        step = np.ceil(0.0105 * rhi + 1e-9)
        a = np.floor(0.99 * rlo) - k * step
        if t >= self.T - 2:
            a = np.minimum(a, np.floor(0.9 * rlo))
        a = np.maximum(a, self.res[rows]).astype(np.int64)
        stand = obs.standing[rows]
        acc = (stand != NO_PRICE) & (stand >= self.res[rows]) & (stand >= a - 1)
        return acc.astype(np.int64), a

    def _update_reject(self, tau, p, rows):
        xi = self._xidx(p[rows])
        if self.so > 0:     # a seller opponent rejected my bid p: its threshold exceeds p
            self.ilo[rows] = np.maximum(self.ilo[rows], self.SRk[tau][xi])
        else:               # a buyer opponent rejected my ask p: its threshold is below p
            self.ihi[rows] = np.minimum(self.ihi[rows], self.SLk[tau][xi] - 1)

    def _human_loglik(self, t, obs, rows):
        offers = obs.offers
        o = offers[rows, t - 1].astype(np.float64)
        span = float(self.hi - self.lo)
        if t - 1 <= 1:
            if self.so > 0:
                p = np.where(o >= self.hi, 0.6, 0.8 / span)
            else:
                p = np.where(o <= self.lo, 0.01, np.where(o <= self.lo + 0.45 * span, 1.4 / span, 0.6 / span))
            return np.log(p)
        prev = offers[rows, t - 3].astype(np.float64)
        mine = offers[rows, t - 2].astype(np.float64)
        gap = self.so * (prev - mine)
        g = np.maximum(gap, 1.0)
        mv = self.so * (prev - o)
        pr = _cdf_eval((mv + 0.5) / g, self.hk_x, self.hk_f) - _cdf_eval((mv - 0.5) / g, self.hk_x, self.hk_f)
        pr = np.where(gap <= 0, 0.05, pr)
        return np.log(np.maximum(0.9 * pr, 1e-4))

    def _weights(self, rows):
        ilo, ihi = self.ilo[rows], self.ihi[rows]
        alive = ilo <= ihi
        mass = np.where(alive, self.CUM[np.clip(ihi + 1, 0, self.NV)] - self.CUM[np.clip(ilo, 0, self.NV)], 0.0)
        wm = self.prior_m[None, :] * mass
        tot_m = wm.sum(axis=1)
        wh = (1.0 / 3.0) * np.exp(np.clip(self.llh[rows], -700.0, 0.0))
        ph = wh / np.maximum(wh + tot_m, 1e-300)
        wn = wm / np.maximum(tot_m, 1e-300)[:, None]
        return wn, mass, ph, tot_m

    # -- planner (model mode) -----------------------------------------------
    def _plan(self, t, obs, rows, wn, mass):
        """Planner over flat (game, alive model) pairs; returns (kind, price) for `rows`."""
        k = rows.size
        T, d, so, NV = self.T, self.d, self.so, self.NV
        ilo, ihi = self.ilo[rows], self.ihi[rows]
        alive = (ilo <= ihi) & (wn > self.wmin)
        if wn.shape[1] > self.topm:      # keep only the heaviest models of each game
            kth = -np.partition(-wn, self.topm - 1, axis=1)[:, self.topm - 1]
            alive &= wn >= kth[:, None]
        alive[np.arange(k), np.argmax(wn, axis=1)] = True
        pr, pm = np.nonzero(alive)
        val = self.value[rows]
        res = self.res[rows]
        lo_p, hi_p = ilo[pr, pm], ihi[pr, pm]
        w_p = wn[pr, pm]
        sm_p = np.maximum(mass[pr, pm], 1e-300)
        v_p, res_p = val[pr], res[pr]
        cum = self.CUM
        b_hi = hi_p + 1
        xr_p = self._xidx(res_p)
        rev_p = self.reveal[pm]
        if so > 0:
            fut = list(range(t + 1, T - 1, 2)) + [T]
        else:
            fut = list(range(t + 1, T, 2))
        now_tau = fut[0]
        later = fut[1:]
        if len(later) > 4:      # cap the work early in the game: the two nearest and the two last turns
            later = later[:2] + later[-2:]
        best = np.zeros(pr.size)
        PX = self.P + 2
        NC = NV + 1
        sx = pm * PX + xr_p
        c_lo = pm * NC + lo_p
        c_bh = pm * NC + b_hi
        t_lo = pm * NV + lo_p
        t_hi = pm * NV + hi_p
        cum_lo = cum[lo_p]
        cum_bh = cum[b_hi]
        inv_sm = 1.0 / sm_p
        nr = np.flatnonzero(~rev_p)          # non-revealing pairs (few)
        pm_n, v_n, res_n = pm[nr], v_p[nr], res_p[nr]
        for tau in later:
            dd = d ** (tau - t)
            cth = self.CTHf[tau].ravel()
            th = self.THRf[tau].ravel()
            if so > 0:     # me buyer: E[(v - thr)+]
                b = np.minimum(hi_p, np.take(self.SRf[tau].ravel(), sx) - 1)
                okb = b >= lo_p
                b1 = np.clip(b + 1, 0, NV)
                ssum = v_p * (cum[b1] - cum_lo) - (np.take(cth, pm * NC + b1) - np.take(cth, c_lo))
                e = (ssum * okb) * (inv_sm * dd)
                if nr.size:
                    sure = np.take(th, pm_n * NV + hi_p[nr])
                    e[nr] = np.maximum(v_n - sure, 0.0) * (sure <= res_n) * dd
            else:          # me seller: E[(thr - c)+]
                a = np.maximum(lo_p, np.take(self.SLf[tau].ravel(), sx))
                oka = a <= hi_p
                a0 = np.clip(a, 0, NV)
                ssum = (np.take(cth, c_bh) - np.take(cth, pm * NC + a0)) - v_p * (cum_bh - cum[a0])
                e = (ssum * oka) * (inv_sm * dd)
                if nr.size:
                    sure = np.take(th, pm_n * NV + lo_p[nr])
                    e[nr] = np.maximum(sure - v_n, 0.0) * (sure >= res_n) * dd
            np.maximum(best, e, out=best)
        if so < 0 and T - 1 > t:
            # me seller: accept the buyer's last bid (turn T-1) at the final response
            dd = d ** (T - t)
            a = np.maximum(lo_p, np.take(self.SLO.ravel(), sx))
            oka = a <= hi_p
            a0 = np.clip(a, 0, NV)
            cto = self.CTO.ravel()
            ssum = (np.take(cto, c_bh) - np.take(cto, pm * NC + a0)) - v_p * (cum_bh - cum[a0])
            e = (ssum * oka) * (inv_sm * dd)
            np.maximum(best, e, out=best)
        v_wait = np.bincount(pr, weights=w_p * best, minlength=k)
        # offer now: candidates = the sure price of the two heaviest models
        th = self.THR[:, now_tau, :]
        kk = np.arange(k)
        m1 = np.argmax(wn, axis=1)
        w2 = wn.copy()
        w2[kk, m1] = -1.0
        m2 = np.argmax(w2, axis=1)
        w2[kk, m2] = -1.0
        m3 = np.argmax(w2, axis=1)
        ilo_c = np.clip(ilo, 0, NV - 1)
        ihi_c = np.clip(ihi, 0, NV - 1)
        v_now = np.full(k, -1.0)
        p_now = np.full(k, self.e_me, np.int64)
        # candidates: the sure price of the heaviest models, plus thresholds at quantiles of the
        # consistent intervals of the heaviest ones (posted-price style screening)
        cands = []
        for mj in ((m1, m2, m3) if self.top3 else (m1, m2)):
            cands.append(th[mj, ihi_c[kk, mj]] if so > 0 else th[mj, ilo_c[kk, mj]])
        lo1, hi1 = ilo_c[kk, m1], ihi_c[kk, m1]
        for qq in self.cand_q:
            jpos = np.rint(lo1 + (hi1 - lo1) * qq).astype(np.int64)
            cands.append(th[m1, jpos])
        if self.top3:
            lo2, hi2 = ilo_c[kk, m2], ihi_c[kk, m2]
            for qq in (0.3, 0.7):
                jpos = np.rint(lo2 + (hi2 - lo2) * qq).astype(np.int64)
                cands.append(th[m2, jpos])
        # Offering now can beat waiting only if d * (best possible gain) > V_wait; the best gain
        # comes from the most favourable threshold among the alive (model, value) pairs.
        thr_now = self.THRf[now_tau].ravel()
        starts = np.flatnonzero(np.r_[True, pr[1:] != pr[:-1]]) if pr.size else np.zeros(0, np.int64)
        if so > 0:
            bp = np.full(k, self.hi + 1, np.int64)
            if pr.size:
                bp[pr[starts]] = np.minimum.reduceat(np.take(thr_now, pm * NV + lo_p), starts)
            gmax = val - np.maximum(bp, self.lo)
        else:
            bp = np.full(k, self.lo - 1, np.int64)
            if pr.size:
                bp[pr[starts]] = np.maximum.reduceat(np.take(thr_now, pm * NV + hi_p), starts)
            gmax = np.minimum(bp, self.hi) - val
        need = (d * gmax > v_wait) & (gmax > 0)
        sel = need[pr]
        pr_s, pm_s, lo_s, hi_s = pr[sel], pm[sel], lo_p[sel], hi_p[sel]
        w_s, sm_s, best_s = w_p[sel], sm_p[sel], best[sel]
        cumlo_s, cumbh_s = cum_lo[sel], cum_bh[sel]
        lam_s = np.where(self.adaptive[pm_s], self.lam - self.lam_ad, 0.0)
        for pc in (cands if pr_s.size else ()):
            pc = np.minimum(pc, res) if so > 0 else np.maximum(pc, res)
            pc = np.clip(pc, self.lo, self.hi)
            xi_p = self._xidx(pc)[pr_s]
            if so > 0:
                hi_ok = np.minimum(hi_s, np.take(self.SRf[now_tau].ravel(), pm_s * PX + xi_p) - 1)
                pacc = np.where(hi_ok >= lo_s, cum[np.clip(hi_ok + 1, 0, NV)] - cumlo_s, 0.0) / sm_s
                gain = val - pc
            else:
                lo_ok = np.maximum(lo_s, np.take(self.SLf[now_tau].ravel(), pm_s * PX + xi_p))
                pacc = np.where(lo_ok <= hi_s, cumbh_s - cum[np.clip(lo_ok, 0, NV)], 0.0) / sm_s
                gain = pc - val
            P = np.bincount(pr_s, weights=w_s * pacc, minlength=k)
            # if rejected, play continues roughly as if I had waited; a rejected serious offer
            # disturbs adaptive opponents, so their continuation is discounted much more
            dist = np.bincount(pr_s, weights=w_s * (1.0 - pacc) * lam_s * best_s, minlength=k)
            ev = d * gain * P + (1.0 - P) * self.lam * v_wait - dist
            ev = np.where(need, ev, -1.0)
            ev = np.where(gain >= 0, ev, -1.0)
            better = ev > v_now
            v_now = np.where(better, ev, v_now)
            p_now = np.where(better, pc, p_now)
        stand = obs.standing[rows]
        has = stand != NO_PRICE
        if so > 0:
            v_acc = np.where(has & (stand <= res), val - stand, -1.0)
        else:
            v_acc = np.where(has & (stand >= res), stand - val, -1.0)
        kind = np.zeros(k, np.int64)
        price = np.full(k, self.e_me, np.int64)
        acc = (v_acc >= v_now) & (v_acc >= v_wait) & (v_acc >= 0)
        use_now = ~acc & (v_now > v_wait) & (v_now > 0)
        kind[acc] = 1
        price[use_now] = p_now[use_now]
        self._last_plan_vals = (v_acc, np.maximum(v_now, v_wait))
        return kind, price

    # -- human-like / unexplained opponents ------------------------------------
    def _logit(self, x, k_own):
        ca, cw = self.h_acc, self.h_walk
        r2 = (k_own >= 2).astype(np.float64)[:, None]
        r3 = (k_own >= 3).astype(np.float64)[:, None]
        za = ca[0] + ca[1] * x + ca[2] * r2 + ca[3] * r3
        zw = cw[0] + cw[1] * x + cw[2] * r2 + cw[3] * r3
        zmax = np.maximum(np.maximum(za, zw), 0.0)
        ea, ew, e0 = np.exp(za - zmax), np.exp(zw - zmax), np.exp(-zmax)
        tot = ea + ew + e0
        return ea / tot, ew / tot

    def _human(self, t, obs, rows, dry: bool = False):
        k = rows.size
        T, d, so = self.T, self.d, self.so
        offers = obs.offers[rows]
        val = self.value[rows]
        res = self.res[rows]
        stand = obs.standing[rows].astype(np.int64)
        own_last = obs.own_last[rows].astype(np.int64)
        own_last = np.where(own_last == NO_PRICE, self.e_me, own_last)
        R = offers[:, 0].astype(np.float64)
        R = np.where(R > 0, R, float(self.hi))
        opp_cols = offers[:, (0 if so > 0 else 1):t:2]
        k_opp = (opp_cols != NO_PRICE).sum(axis=1)
        K = 16
        jj = (np.arange(1, K + 1) / K)[None, :]
        if so > 0:      # me buyer vs a human-like seller
            top = np.minimum(stand - 1, res)
            base = np.minimum(own_last, top)
            cand = np.floor(base[:, None] + (top - base)[:, None] * jj).astype(np.int64)
            gapc = (stand[:, None] - cand).astype(np.float64)
            minask = np.where(opp_cols == NO_PRICE, self.hi + 1, opp_cols).min(axis=1)
            rc = np.ceil(np.asarray(self.config.cost_grid, np.float64))
            post = (rc[None, :] <= minask[:, None]).astype(np.float64)
            if self.bmix > 0:
                # an opening below the top of the range usually lists at cost / theta with
                # theta in ~[0.55, 0.78] (cost-anchored listing): concentrate the belief there
                a0 = offers[:, 0].astype(np.float64)
                low_open = (a0 < self.hi)[:, None]
                band = (rc[None, :] >= 0.5 * a0[:, None]) & (rc[None, :] <= 0.8 * a0[:, None] + 1.0)
                nb = np.maximum(band.sum(axis=1, keepdims=True), 1)
                na = np.maximum((rc[None, :] <= a0[:, None]).sum(axis=1, keepdims=True), 1)
                mixw = self.bmix * band / nb + (1.0 - self.bmix) * (rc[None, :] <= a0[:, None]) / na
                post = np.where(low_open, post * mixw, post)
            if self.clamp and t >= 3:
                # its latest counter may sit at its cost floor (IR clamp): point mass there
                a_prev = offers[:, t - 3].astype(np.float64)
                m_b = offers[:, t - 2].astype(np.float64)
                gap = a_prev - m_b
                g = np.maximum(gap, 1.0)
                mv = a_prev - stand
                valid = (offers[:, t - 3] != NO_PRICE) & (gap > 0)
                f_lo = _cdf_eval((mv - 0.5) / g, self.hk_x, self.hk_f)
                f_hi = _cdf_eval((mv + 0.5) / g, self.hk_x, self.hk_f)
                dens = np.maximum(f_hi - f_lo, 1e-4)[:, None]
                clampl = np.maximum(1.0 - f_lo, 1e-4)[:, None]
                L = np.where(rc[None, :] < stand[:, None], dens, np.where(rc[None, :] == stand[:, None], clampl, 0.0))
                post = np.where(valid[:, None], post * L, post)
            post = post / np.maximum(post.sum(axis=1, keepdims=True), 1e-300)
            pir = (post[:, None, :] * (rc[None, None, :] <= cand[:, :, None])).sum(axis=2)
            cap_w, cap_v = post, rc
            gain = val[:, None] - cand
        else:           # me seller vs a human-like buyer
            bot = np.maximum(stand + 1, res)
            base = np.maximum(own_last, bot)
            cand = np.ceil(base[:, None] - (base - bot)[:, None] * jj).astype(np.int64)
            gapc = (cand - stand[:, None]).astype(np.float64)
            b1 = offers[:, 1].astype(np.float64)
            maxbid = np.where(opp_cols == NO_PRICE, self.lo - 1, opp_cols).max(axis=1).astype(np.float64)
            W = np.floor(np.asarray(self.config.value_grid, np.float64))
            mwp = np.maximum(np.minimum(R[:, None], W[None, :]), 1.0)
            lik = _cdf_eval((b1[:, None] + 0.5) / mwp, self.hr_x, self.hr_f) - \
                _cdf_eval((b1[:, None] - 0.5) / mwp, self.hr_x, self.hr_f)
            lik = np.where(W[None, :] >= maxbid[:, None], np.maximum(lik, 1e-6), 0.0)
            tot = np.maximum(lik.sum(axis=1), 1e-12)
            ge = W[None, None, :] >= cand[:, :, None]
            pir = (lik[:, None, :] * ge).sum(axis=2) / tot[:, None]
            cap_w, cap_v = lik / tot[:, None], W
            gain = cand - val[:, None]
        pi = self.hpi[rows]
        if self.stub and t >= 3:
            # my previous offer was rejected: Bayes update of responsive (pi) vs stubborn
            pp = self.hp_prev[rows]
            okp = pp >= 0
            num = pi * (1.0 - np.clip(pp, 0.0, 1.0))
            pi = np.where(okp, num / np.maximum(num + (1.0 - pi), 1e-12), pi)
            # the opponent's latest offer: a concession is evidence of responsiveness
            prev_o = offers[:, t - 3] if t - 3 >= 0 else stand
            conc = so * (prev_o - stand)
            if self.minmove > 0:
                gap_prev = np.abs(prev_o - offers[:, t - 2]).astype(np.float64) if t - 2 >= 0 else np.ones(k)
                moved = (conc >= np.maximum(2.0, self.minmove * gap_prev)) & (prev_o != NO_PRICE)
            else:
                moved = (conc > 0) & (prev_o != NO_PRICE)
            l_h = np.where(moved, 0.83, 0.17)
            l_s = np.where(moved, 0.05, 0.95)
            pi = pi * l_h / np.maximum(pi * l_h + (1.0 - pi) * l_s, 1e-12)
            pi = np.clip(pi, 0.02, 0.98)
            if not dry:
                self.hpi[rows] = pi
        x = np.clip(gapc / R[:, None], 0.0, 1.0)
        pa, pw = self._logit(x, k_opp)
        pc = np.clip(1.0 - pa - pw, 0.0, 1.0)
        if self.stub:
            pa = pa * pi[:, None]
            pc = np.clip(1.0 - pa - pw, 0.0, 1.0)
        km = self.h_kmean * (pi if self.stub else 1.0)
        nxt = stand[:, None] + (km[:, None] if self.stub else km) * (cand - stand[:, None])
        if self.hcap:
            # its counter never crosses its own reservation: expected counter under my belief
            if so > 0:      # human seller: counter >= its cost
                nxt = (cap_w[:, None, :] * np.maximum(cap_v[None, None, :], nxt[:, :, None])).sum(axis=2)
            else:           # human buyer: counter <= its value
                nxt = (cap_w[:, None, :] * np.minimum(cap_v[None, None, :], nxt[:, :, None])).sum(axis=2)
        cont = np.maximum(val[:, None] - nxt, 0.0) if so > 0 else np.maximum(nxt - val[:, None], 0.0)
        if self.hcap:
            cont = cont * self.hwalk
        if so > 0 and t == T - 1:     # last offer: the seller's final response accepts iff IR
            ev = d * gain * pir
        else:
            hc = self.h_cont_s if (self.seller and self.h_cont_s >= 0) else self.h_cont
            ev = d * (pa * pir * gain + hc * d * pc * cont)
        ev = np.where(gain >= 0, ev, -1.0)
        j = np.argmax(ev, axis=1)
        kk = np.arange(k)
        best_ev = ev[kk, j]
        best_p = cand[kk, j]
        has = stand != NO_PRICE
        if so > 0:
            v_acc = np.where(has & (stand <= res), val - stand, -1.0)
        else:
            v_acc = np.where(has & (stand >= res), stand - val, -1.0)
        kind = np.zeros(k, np.int64)
        kind[(v_acc >= best_ev) & (v_acc >= 0)] = 1
        price = np.where(best_ev > 0, best_p, self.e_me)
        if not dry:
            self.hp_prev[rows] = np.where(kind == 0, pa[kk, j], -1.0)
        self._last_human_best = np.maximum(best_ev, 0.0)
        return kind, price

    # ------------------------------------------------------------------
    def act(self, obs):
        n, t = self.n, obs.t
        res = self.res
        if obs.final_response:
            thr = res.astype(np.float64)
            if self.commit > 0:
                thr = np.maximum(thr, np.ceil(self.value + self.commit * (self.hi - self.value) - 1e-9))
            acc = (obs.standing != NO_PRICE) & (obs.standing >= thr) & (obs.standing >= res) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        if t == 0:
            return make_actions(np.full(n, self.hi, np.int64), walk=self.hopeless)
        kind = np.zeros(n, np.int64)
        price = np.full(n, self.e_me, np.int64)
        rows = np.flatnonzero(obs.active & ~self.hopeless)
        if rows.size:
            dcols = [MODEL_NAMES.index(nm) for nm in DYNAMIC]
            saved = (self.ilo[np.ix_(rows, dcols)].copy(), self.ihi[np.ix_(rows, dcols)].copy())
            m_aa = MODEL_NAMES.index("aa")
            aa_lo0, aa_hi0 = self.ilo[rows, m_aa].copy(), self.ihi[rows, m_aa].copy()
            if t >= 2:
                myprev = obs.offers[:, t - 2]
                rj = rows[myprev[rows] != NO_PRICE]
                if rj.size:
                    self._update_reject(t - 1, myprev, rj)
                    ser = rj[myprev[rj] != self.e_me]
                    if ser.size:
                        self.ilo[np.ix_(ser, np.flatnonzero(self.adaptive))] = self.NV
            self._update_offer(t - 1, obs.standing, rows)
            self._tft_dynamic(t - 1, rows, obs.offers, saved)
            if self.aa_dynamic:
                lo_n, hi_n = self._aa_dynamic(t - 1, rows, obs.offers, aa_lo0, aa_hi0)
                self.ilo[rows, m_aa] = lo_n
                self.ihi[rows, m_aa] = hi_n
            self.llh[rows] += self._human_loglik(t, obs, rows)
            wn, mass, ph, tot_m = self._weights(rows)
            hcut = self.human_cut_s if (self.seller and self.human_cut_s >= 0) else self.human_cut
            self.human[rows] |= ((ph > hcut) | (tot_m <= 0)) & ~self.recip[rows]
            m_rel = MODEL_NAMES.index("tft_rel")
            new_rec = (wn[:, m_rel] >= self.rec_cut) & (ph < 0.5) & ~self.human[rows]
            self.recip[rows] |= new_rec
            rec_alive = self.ilo[rows, m_rel] <= self.ihi[rows, m_rel]
            self.recip[rows] &= rec_alive
            if self.seller and self.wsls_on and t == 4:
                m_w = MODEL_NAMES.index("wsls")
                ok = (wn[:, m_w] >= 0.6) & (ph < 0.5) & ~self.human[rows] & ~self.recip[rows]
                lo_i, hi_i = self.ilo[rows, m_w], self.ihi[rows, m_w]
                ok &= lo_i <= hi_i
                rlo = self.orr[np.clip(lo_i, 0, self.NV - 1)].astype(np.float64)
                rhi = self.orr[np.clip(hi_i, 0, self.NV - 1)].astype(np.float64)
                ok &= (rlo >= 10) & (np.floor(0.9 * rlo) >= self.res[rows] + 1)
                self.wsls[rows] |= ok
                self.ws_lo[rows] = np.where(ok, rlo, self.ws_lo[rows])
                self.ws_hi[rows] = np.where(ok, rhi, self.ws_hi[rows])
            wmask = self.wsls[rows]
            if wmask.any():
                ww = rows[wmask]
                kk, pp = self._wsls_policy(t, obs, ww)
                kind[ww] = kk
                price[ww] = pp
            rmask = self.recip[rows] | wmask
            if (self.recip[rows]).any():
                rr = rows[self.recip[rows]]
                kk, pp = self._recip_policy(t, obs, rr)
                kind[rr] = kk
                price[rr] = pp
            hmask = self.human[rows] | rmask
            if t == 1 and self.so > 0:
                # buyer's first turn: an opening at the extreme price reveals nothing yet
                skip = ~hmask & (obs.standing[rows] >= self.hi)
                hmask_eff = hmask | skip
            else:
                skip = np.zeros(rows.size, bool)
                hmask_eff = hmask
            hm = rows[self.human[rows] & ~rmask]
            mm = rows[~hmask_eff]
            wn, mass = wn[~hmask_eff], mass[~hmask_eff]
            if mm.size:
                kk, pp = self._plan(t, obs, mm, wn, mass)
                if self.blend:
                    v_acc, v_alt = self._last_plan_vals
                    ph_m = ph[~hmask_eff]
                    mix = (ph_m > 0.02) & (kk == 1)
                    if mix.any():
                        sub = mm[mix]
                        self._human(t, obs, sub, dry=True)
                        hb = self._last_human_best
                        pm_ = ph_m[mix]
                        alt = (1.0 - pm_) * v_alt[mix] + pm_ * hb
                        keep = v_acc[mix] >= alt
                        kk_sub = kk[mix]
                        kk_sub[~keep] = 0
                        kk[mix] = kk_sub
                kind[mm] = kk
                price[mm] = pp
            if hm.size:
                kk, pp = self._human(t, obs, hm)
                kind[hm] = kk
                price[hm] = pp
        if self.seller:
            price = np.maximum(price, res)
        else:
            price = np.minimum(price, res)
        price = np.clip(price, self.lo, self.hi)
        acc = (kind == 1) & (obs.standing != NO_PRICE)
        acc &= (obs.standing >= res) if self.seller else (obs.standing <= res)
        return make_actions(price, accept=acc, walk=self.hopeless)
