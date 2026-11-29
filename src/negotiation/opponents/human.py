"""Human-calibrated opponent model for environment E0.

``HumanCalibrated`` replays, in E0's alternating-offers protocol, the haggling
dynamics fitted to CraigslistBargain DEV dialogues by
``negotiation.data.fit_human`` (see that module's docstring for every mapping
assumption, A1-A10). It plays both roles:

* Seller, turn 0: opens at ``omega * price_max`` (omega drawn from the
  profile's distribution of effective openings / listing), at least
  ``ceil(cost)``.
* Buyer, first response: accepts the opening, walks, or counters at
  ``rho1 * min(opening, floor(value))`` (rho1 drawn from the profile).
* Every later response: ACCEPT / OFFER / WALK with multinomial-logit
  probabilities in the gap relative to the opening, the round (own offers so
  far >= 2, >= 3) and whether the opponent's standing offer carried a claim.
  An OFFER concedes a fraction kappa of the current gap (drawn from the
  profile; 0 = insist), shifted by beta times the opponent's last concession
  fraction minus its mean (reciprocity). A counter that would reach the
  opponent's offer becomes an ACCEPT.
* Final response (turn T, seller): accept if and only if individually rational.
* Offers carry CLAIM_FINAL / CLAIM_LIMIT / CLAIM_OUTSIDE with the profile's
  (upper-bound keyword) rates; LIMIT and OUTSIDE state the offered price.
* Individual rationality always: the seller never offers or accepts below
  ``ceil(cost)``, the buyer never above ``floor(value)``; when the limit binds,
  the model holds at its limit (or walks with its fitted hazard).

Variant B (``variant="B"``; assumptions B1-B2 in ``negotiation.data.fit_human``)
changes two things and keeps every other fitted behavior:

* B1, the seller's opening is anchored to its own cost: it "lists" at
  ``cost / theta`` (at most ``price_max``) and opens at ``omega`` times that, where
  theta is the profile's 10th percentile of CB deal price / listing (a proxy
  for the seller's reservation as a share of its listing);
* B2, patient extrapolation: after its third offer, the model's walk
  probability never exceeds its round-3 level at the typical round-3 gap.

With claims disabled (``config.claims_enabled == False``) the model attaches no
claims and ignores the claim record entirely.

Everything is vectorized over the batch; all randomness comes from
``info.rng`` (three uniforms per match per call, so play is reproducible).
The model uses only its own value, the public offer and claim record, and
fitted constants; it keeps no memory across the games of a match (A9).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from negotiation.core import (ACCEPT, CLAIM_FINAL, CLAIM_LIMIT, CLAIM_NONE, CLAIM_OUTSIDE,
                              NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy, StrategySpec)

_ROOT = Path(__file__).resolve().parents[3]
DEV_PROFILES_PATH = _ROOT / "data" / "models" / "human_dev_profiles.json"
_LEVELS = np.linspace(0.0, 1.0, 21)
_CLAIM_CODES = (("final", CLAIM_FINAL), ("limit", CLAIM_LIMIT), ("outside", CLAIM_OUTSIDE))
VARIANTS = ("A", "B")   # value-mapping variants; see negotiation.data.fit_human (A1-A10, B1-B2)


class HumanCalibrated(Strategy):
    """A human-calibrated profile (both roles). ``params`` is a fitted parameter
    set: ``{"seller": {...}, "buyer": {...}}`` as written by fit_human."""

    family = "human-calibrated"

    def __init__(self, params: dict, name: str = "human", variant: str = "A"):
        if variant not in VARIANTS:
            raise ValueError(f"variant must be one of {VARIANTS}")
        self.params = params
        self.name = name
        self.variant = variant

    # -- lifecycle ---------------------------------------------------------
    def reset_match(self, info) -> None:
        super().reset_match(info)
        p = self.params[self.role]
        self._coef = np.array([p["coef"]["accept"], p["coef"]["walk"]], float)   # [2, 5]
        self._kappa_q = np.asarray(p["kappa_q"], float)
        self._beta = float(p["recip_beta"])
        self._kbar = float(p["recip_opp_mean"])
        self._claim_p = {pos: np.array([p[f"claim_{pos}"][c] for c, _ in _CLAIM_CODES], float)
                         for pos in ("first", "later")}
        if self.variant == "B":
            vb = p["variant_B"]
            self._walk_cap = float(vb["walk_cap"])
            self._cap_from = int(vb["cap_from_round"])
            if self.role == SELLER:
                self._theta = float(vb["reservation_ratio"])
        if self.role == SELLER:
            self._omega_q = np.minimum(np.asarray(p["omega_q"], float), 1.0)
        else:
            self._rho_q = np.asarray(p["rho1_q"], float)
            self._open_acc = float(p["open_accept"])
            self._open_walk = float(p["open_walk"])

    def start_game(self, start) -> None:
        super().start_game(start)
        v = np.asarray(start.value, float)
        if self.role == SELLER:
            self._lim = np.ceil(v - 1e-9).astype(np.int64)    # lowest IR price
        else:
            self._lim = np.floor(v + 1e-9).astype(np.int64)   # highest IR price

    # -- helpers -------------------------------------------------------------
    def _claims(self, price, first, u):
        n = len(price)
        claim = np.full(n, CLAIM_NONE, np.int64)
        cval = np.zeros(n, np.int64)
        if not self.config.claims_enabled:
            return claim, cval
        P = np.where(first[:, None], self._claim_p["first"], self._claim_p["later"])   # [n, 3]
        cum = np.cumsum(P, axis=1)
        idx = (u[:, None] >= cum).sum(axis=1)          # 0..2 -> claim, 3 -> none
        for j, (_, code) in enumerate(_CLAIM_CODES):
            claim[idx == j] = code
        has_val = (claim == CLAIM_LIMIT) | (claim == CLAIM_OUTSIDE)
        cval[has_val] = price[has_val]
        return claim, cval

    # -- policy --------------------------------------------------------------
    def act(self, obs) -> Actions:
        n, t, cfg = self.n, obs.t, self.config
        pmin, pmax = int(cfg.price_min), int(cfg.price_max)
        u = self.rng.random((n, 3))                     # decision, size, claim
        seller = self.role == SELLER
        lim = self._lim
        kind = np.full(n, OFFER, np.int64)
        price = np.zeros(n, np.int64)
        first = np.zeros(n, bool)
        s = np.asarray(obs.standing, np.int64)

        if t == 0:                                      # seller opening
            omega = np.interp(u[:, 1], _LEVELS, self._omega_q)
            if self.variant == "B":     # B1: "listing" = cost / reservation ratio, at most pmax
                listing = np.minimum(np.asarray(self.value, float) / self._theta, float(pmax))
            else:                       # A2: "listing" = top of the public price range
                listing = float(pmax)
            price = np.clip(np.rint(omega * listing).astype(np.int64), np.maximum(lim, pmin), pmax)
            kind[lim > pmax] = WALK
            first[:] = True
        elif obs.final_response:                        # turn T: accept iff IR
            kind = np.where(s >= lim, ACCEPT, WALK).astype(np.int64)
        elif not seller and t == 1:                     # buyer's first response
            R = s
            ir = R <= lim
            acc = (u[:, 0] < self._open_acc) & ir
            walk = (~acc) & (u[:, 0] >= self._open_acc) & (u[:, 0] < self._open_acc + self._open_walk)
            rho = np.interp(u[:, 1], _LEVELS, self._rho_q)
            ref = np.minimum(R, lim)
            b1 = np.rint(rho * ref).astype(np.int64)
            b1 = np.minimum(np.maximum(b1, pmin), np.minimum(lim, R - 1))
            kind[acc] = ACCEPT
            kind[walk] = WALK
            kind[(kind == OFFER) & (R <= pmin) & ir] = ACCEPT    # nothing lower to offer
            kind[(kind == OFFER) & (lim < pmin)] = WALK          # no IR price exists
            price = b1
            first[:] = True
        else:                                           # a response with own offer standing
            a = np.asarray(obs.own_last, np.int64)
            offers = np.asarray(obs.offers)
            R = offers[:, 0].astype(float)
            R = np.where(R > 0, R, float(pmax))
            gap = (a - s) if seller else (s - a)
            x = np.clip(gap / R, 0.0, 1.0)
            own_cols = offers[:, (t % 2)::2][:, : t // 2]         # own columns before t
            k_own = (own_cols != NO_PRICE).sum(axis=1)
            if cfg.claims_enabled:
                opp_claim = np.asarray(obs.claims)[:, t - 1] != CLAIM_NONE
            else:                       # claims off: ignore the claim record entirely
                opp_claim = np.zeros(n, bool)
            X = np.column_stack([np.ones(n), x, k_own >= 2, k_own >= 3, opp_claim]).astype(float)
            z = X @ self._coef.T                                      # [n, 2]
            zmax = np.maximum(z.max(axis=1), 0.0)
            e = np.exp(z - zmax[:, None])
            e0 = np.exp(-zmax)
            tot = e0 + e.sum(axis=1)
            p_acc, p_walk = e[:, 0] / tot, e[:, 1] / tot
            if self.variant == "B":     # B2: patient extrapolation of the walk hazard
                p_walk = np.where(k_own >= self._cap_from, np.minimum(p_walk, self._walk_cap), p_walk)
            ir = (s >= lim) if seller else (s <= lim)
            cross = gap <= 0
            want_acc = u[:, 0] < p_acc
            want_walk = (~want_acc) & (u[:, 0] < p_acc + p_walk)
            # opponent's last concession fraction (reciprocity), where defined
            kopp = np.full(n, np.nan)
            if t >= 3:
                o_last, o_prev, mine = offers[:, t - 1], offers[:, t - 3], offers[:, t - 2]
                ok = o_prev != NO_PRICE
                den = (mine - o_prev) if seller else (o_prev - mine)
                num = (o_last - o_prev) if seller else (o_prev - o_last)
                good = ok & (den > 0)
                kopp[good] = num[good] / den[good]
            shift = np.where(np.isnan(kopp), 0.0, self._beta * (np.clip(kopp, 0, 1) - self._kbar))
            kappa = np.clip(np.interp(u[:, 1], _LEVELS, self._kappa_q) + shift, 0.0, 1.0)
            if seller:
                new = np.rint(a - kappa * gap).astype(np.int64)
                new = np.maximum(np.minimum(new, a), lim)       # IR wins over no-retreat
                reach = new <= s
            else:
                new = np.rint(a + kappa * gap).astype(np.int64)
                new = np.minimum(np.maximum(new, a), lim)
                reach = new >= s
            acc = (want_acc | cross | reach) & ir
            walk = (~acc) & want_walk
            kind[acc] = ACCEPT
            kind[walk] = WALK
            price = np.clip(new, pmin, pmax)

        claim, cval = self._claims(price, first, u[:, 2])
        off = kind == OFFER
        claim[~off] = CLAIM_NONE
        cval[~off] = 0
        price[~off] = 0
        return Actions(kind, price, claim, cval)


# ---------------------------------------------------------------------------
# Loading fitted profiles
# ---------------------------------------------------------------------------
def load_profiles(path: Path = DEV_PROFILES_PATH) -> dict:
    """name -> fitted parameter set, from a profile file written by fit_human."""
    rec = json.loads(Path(path).read_text())
    return {name: p["params"] for name, p in rec["profiles"].items()}


def profile_specs(path: Path = DEV_PROFILES_PATH, prefix: str | None = None,
                  variant: str = "A") -> list:
    """One StrategySpec per fitted profile (family "human-calibrated").

    ``variant`` selects the value mapping: "A" (default; names ``human-<cell>``)
    or "B" (names ``human-B-<cell>``). Both come from the same profile file."""
    if variant not in VARIANTS:
        raise ValueError(f"variant must be one of {VARIANTS}")
    if prefix is None:
        prefix = "human-" if variant == "A" else f"human-{variant}-"
    rec = json.loads(Path(path).read_text())
    specs = []
    for name, p in rec["profiles"].items():
        params = p["params"]
        nm = prefix + name
        specs.append(StrategySpec(
            name=nm,
            factory=(lambda params=params, nm=nm, v=variant: HumanCalibrated(params, nm, v)),
            family="human-calibrated",
            meta={"description": p["description"] if variant == "A" else p[f"description_{variant}"],
                  "cell": p["cell"], "variant": variant, "profile": name,
                  "n_dialogues": p["n_dialogues"], "source": str(Path(path).resolve())}))
    return specs
