"""a09 haggler: trickster.

Poker-style haggler. Role-symmetric (works in "own utility price" z = +p for the
seller, -p for the buyer). It opens with a randomised aspiration, concedes along
a randomised time curve toward its reservation, bluffs by occasionally freezing
its offer, reads the opponent's concession pattern (slows down against a
soft opponent, "pounces"), and uses a simple acceptance-probability model for
the buyer's last offer.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class Haggler(Strategy):
    name = "trickster"
    OPEN_JIT = 0.2      # opening shading range (fraction of price range)
    K_LO = 0.96              # concession exponent range (>1 = hold firm early)
    K_HI = 2.88
    END_SHARE = 0.03    # fraction of the open-reservation gap kept at the end
    BLUFF_P = 0.2        # prob. per turn of freezing the offer (bluff)
    WEAK_SLOW = 0.2    # how strongly opponent softness slows concession
    ACC_SLACK = 0.04    # accept standing offer within this share of range below target
    LAST_LO = 0.3        # buyer last offer: assumed seller-cost lower bound share
    LAST_G = 1.0          # buyer last offer: acceptance curve exponent
    HOLD_MULT = 30    # slow-down against a frozen opponent that opened extreme (boulware-like)
    SLOW_FRAC = 0.3    # 'slow' opponent: concession below this fraction of linear pace
    PROBE_MULT = 1.0  # slower concession while the opponent has made < 3 offers
    Q_EXP = 0.5            # concede faster when breakdown risk is high
    STUB_SPEED = 0.3  # speed-up against a frozen opponent

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        n = self.n
        v = np.asarray(start.value, dtype=np.float64)
        self.value_arr = v
        self.s = 1.0 if self.role == SELLER else -1.0
        if self.role == SELLER:
            r = np.ceil(v)
        else:
            r = np.floor(v)
        r = np.clip(r, cfg.price_min, cfg.price_max)
        self.r = r
        self.rz = self.s * r
        R = float(cfg.price_max - cfg.price_min)
        self.R = R
        self.zbest = self.s * (cfg.price_max if self.role == SELLER else cfg.price_min)
        u = self.rng.random(n)
        self.z_open = self.zbest - self.s * 0 - u * self.OPEN_JIT * R
        surv = (1.0 - cfg.q) ** (cfg.T - 1)        # chance the talks survive a full run
        self.k = (self.K_LO + (self.K_HI - self.K_LO) * self.rng.random(n)) * surv ** self.Q_EXP
        self.bluff_u = self.rng.random((n, cfg.T + 2))
        self.hold = np.zeros(n, dtype=bool)

    def _opp_stats(self, obs):
        T = self.config.T
        par = 1 if self.role == SELLER else 0
        opp = obs.offers[:, par::2].astype(np.float64)
        valid = opp != NO_PRICE
        has = valid.any(axis=1)
        idx_first = np.argmax(valid, axis=1)
        rows = np.arange(self.n)
        first = np.where(has, opp[rows, idx_first], 0.0)
        cnt = valid.sum(axis=1)
        # last valid
        rev = valid[:, ::-1]
        idx_last = opp.shape[1] - 1 - np.argmax(rev, axis=1)
        last = np.where(has, opp[rows, idx_last], 0.0)
        return has, cnt, self.s * first, self.s * last

    def act(self, obs):
        cfg = self.config
        n = self.n
        T = cfg.T
        t = obs.t
        s = self.s
        R = self.R
        rz = self.rz
        standing = obs.standing.astype(np.float64)
        has_st = obs.standing != NO_PRICE
        sz = np.where(has_st, s * standing, -1e18)

        if obs.final_response:
            ok = has_st & (sz >= rz)
            kind = np.where(ok, ACCEPT, WALK).astype(np.int64)
            return Actions(kind, np.zeros(n, dtype=np.int64))

        x = t / (T - 1)
        has, cnt, ofirst, olast = self._opp_stats(obs)
        conc = np.where(has, olast - ofirst, 0.0)          # opponent concession toward me
        weak = np.clip(conc / (0.5 * R), 0.0, 1.0)
        # opponent frozen: has made >=3 offers and conceded (almost) nothing
        frozen = has & (cnt >= 3) & (conc <= 0.02 * R)
        k_eff = self.k * (1.0 + self.WEAK_SLOW * weak)
        z_opp_ext = s * (cfg.price_min if self.role == SELLER else cfg.price_max)
        first_ext = np.abs(ofirst - z_opp_ext) <= 0.06 * R
        k_eff = np.where(frozen & ~first_ext, self.k * self.STUB_SPEED, k_eff)
        slow = has & (cnt >= 3) & (conc <= self.SLOW_FRAC * x * 0.5 * R)
        self.hold = self.hold | (slow & first_ext)
        k_eff = np.where(self.hold, self.k * self.HOLD_MULT, k_eff)
        k_eff = np.where(cnt < 3, self.k * self.PROBE_MULT, k_eff)
        xe = min(max(x, 0.0), 1.0)
        z_open = np.maximum(self.z_open, rz)
        z_end = rz + self.END_SHARE * (z_open - rz)
        tgt = z_open + (z_end - z_open) * (xe ** k_eff)

        # own last offer in z
        own = obs.own_last.astype(np.float64)
        has_own = obs.own_last != NO_PRICE
        oz = np.where(has_own, s * own, 1e18)
        # bluff: freeze the previous offer (do not concede this turn)
        bl = self.bluff_u[:, min(t, T + 1)] < self.BLUFF_P
        z_plain = np.maximum(np.minimum(tgt, oz), rz)
        z_off = np.where(bl & has_own, oz, z_plain)   # never retreat
        z_off = np.maximum(z_off, rz)
        z_off = np.ceil(z_off - 1e-9)
        p_off = np.clip(s * z_off, cfg.price_min, cfg.price_max)

        # buyer's last offer turn: choose price maximising surplus * P(accept)
        if self.role == BUYER and t == T - 1:
            A = np.where(has_st, standing, cfg.price_max).astype(np.float64)
            lo = cfg.price_min + self.LAST_LO * (A - cfg.price_min)
            grid = np.arange(cfg.price_min, cfg.price_max + 1, dtype=np.float64)  # [m]
            pa = np.clip((grid[None, :] - lo[:, None]) / np.maximum(A - lo, 1.0)[:, None], 0.0, 1.0) ** self.LAST_G
            pa = np.where(grid[None, :] >= A[:, None], 1.0, pa)
            gain = (self.value_arr[:, None] - grid[None, :]) * pa
            gain = np.where(grid[None, :] <= self.r[:, None], gain, -1e18)
            best = grid[np.argmax(gain, axis=1)]
            # never retreat below own previous offer
            best = np.maximum(best, np.where(has_own, own, cfg.price_min))
            best = np.minimum(best, self.r)
            p_off = np.clip(best, cfg.price_min, cfg.price_max)
            z_off = s * p_off

        # acceptance: standing at least as good as what we would now offer
        thresh = np.maximum(np.ceil(z_plain - 1e-9) - self.ACC_SLACK * R, rz)
        if self.role == BUYER and t == T - 1:
            acc = has_st & (sz >= rz) & (standing <= p_off)
        else:
            acc = has_st & (sz >= rz) & (sz >= thresh)
        if t == 0:
            acc = np.zeros(n, dtype=bool)
        kind = np.where(acc, ACCEPT, OFFER).astype(np.int64)
        return Actions(kind, p_off.astype(np.int64))
