"""Fit human-calibrated opponent profiles to CraigslistBargain (DEV posts only).

Run ``python -m negotiation.data.fit_human`` to write
``data/models/human_dev_profiles.json`` and ``--cv`` for the grouped K-fold
validation report (``data/aggregates/human_model_cv.json``). After the freeze,
``fit_heldout_profiles()`` fits the same profiles on HELDOUT posts with one call
(guarded by the freeze manifest). Every fitted quantity is a ratio or a
probability; no text and no per-dialogue record leaves this module.

Mapping CraigslistBargain to environment E0 (assumptions)
---------------------------------------------------------
CraigslistBargain (CB) has no reservation prices and a free-form chat; E0 has
binding private values and strict alternating offers. The mapping keeps the
human model's behavior a function of OBSERVABLE dynamics (ratios to the
seller's opening, fractions of the current gap, round counts, the opponent's
claims) and uses the model's own private value only as a hard limit.

A1  Anchor. CB's listing price is the seller's public ask before the chat; in
    E0 the seller's opening offer (turn 0) plays that role. Every CB price is
    a ratio to the seller's *effective* opening (the seller's standing price
    when the buyer first moves: the listing, or a lower price the seller named
    before the buyer's first counter), and the model applies the same ratios
    to the opening offer in E0.
A2  Human seller's opening. CB has no seller cost, so the opening level is not
    identified. The human seller opens at omega * price_max, with omega drawn
    from the profile's distribution of effective openings / listing (mostly
    1.0): price_max is the E0 analogue of a posted listing price that does not
    reveal the cost. The opening is raised to ceil(cost) if needed (IR).
A3  Human buyer's opening. The buyer counters at rho1 * min(R, floor(v)), R =
    the seller's opening and rho1 drawn from the profile's distribution of CB
    first counters / effective opening. When its value is below the seller's
    ask, the buyer anchors on its value instead of the ask (as CB buyers
    anchor on their private target), so it never opens at its own limit.
A4  Private values bind only as limits. CB targets do not bind (20% of CB
    deals beat the buyer's target and buyers pay above it freely), so they are
    not mapped to E0 values. The E0 value enters only through individual
    rationality: the model never offers or accepts a price that gives it a
    negative payoff. When the limit binds, the model holds at its limit.
A5  Alternation. CB chat is not strictly alternating. Consecutive price
    proposals by the same side are merged (the latest stands); a proposal or
    a structured offer at (or beyond) the opponent's standing price is an
    ACCEPT of that price; a structured offer at another price is an OFFER and
    the reply to it (accept, reject) is the next move; quit and reject are
    WALK. "Agree" messages are ignored (the structured offer that follows
    fixes the price). A chat that stops without a formal ending is censored.
A6  Concessions are fractions of the current gap: kappa = (own previous
    price - own new price) / (own previous price - opponent's standing price)
    for the seller (mirrored for the buyer), drawn from the profile's
    empirical distribution on [0, 1) (0 = insist). Reciprocity: kappa is
    shifted by beta * (opponent's last kappa - its mean), beta fitted per role
    on all DEV decisions (it is weak in the data).
A7  Respond, then act. At each response the model ACCEPTS, OFFERS or WALKS
    with multinomial-logit probabilities in the relative gap (gap / opening),
    the round (own offers so far >= 2, >= 3) and whether the opponent's
    standing offer carried a claim. The buyer's first response (accept the
    opening, counter, walk) has its own probabilities. At the final response
    (turn T) the seller accepts if and only if the price is individually
    rational (CB has no analogue: humans never reach 20 offers).
A8  Claims. CB keyword rates (upper bounds; see ``claim_rates``) set the
    probability that an offer carries CLAIM_FINAL ("final", "firm"),
    CLAIM_LIMIT ("lowest/highest/bottom/best I can", "budget/afford") or
    CLAIM_OUTSIDE (strict outside-option pattern), separately for the first
    own offer and later offers. A message's claim attaches to the speaker's
    offer in the same message, else to its standing offer if the opponent has
    not answered yet, else to its next offer. LIMIT and OUTSIDE carry the
    offered price as their value.
A9  One game at a time. CB dialogues are single games, so the model keeps no
    memory across the games of a match.
A10 Data used. Dynamics come from DEV dialogues that have parser metadata
    (original train and dev splits) and at least one parsed price proposal;
    parsed prices outside [0.2, 1.5] of the listing are parser noise and are
    dropped. Dialogues without a parsed proposal (25% of those with metadata;
    their structured offers sit near the final price, so the parser missed
    the haggling) are left out of the dynamics.

Variant B (an alternative mapping for the same fitted dynamics)
---------------------------------------------------------------
Variant A (above) makes human sellers open at the top of the price range (A2),
which hands them most of the surplus, and applies the fitted round-3 walk
hazard to every later round at whatever gap the game has, which makes humans
leave patient opponents early. Variant B replaces exactly these two pieces and
keeps everything else (openings as ratios, concession fractions, reciprocity,
acceptance, claims):

B1  Cost-anchored seller opening. A seller never sells below its reservation,
    so the low tail of accepted prices bounds the reservation from above. We
    take theta = the 10th percentile of CB deal price / listing (pooled DEV
    0.63; per profile, shrunk toward the pooled value) as the reservation's
    share of the listing, so a seller with cost c "lists" at c / theta (at most
    price_max) and opens at omega times that listing. The 10th percentile, not
    the minimum, because the extreme low tail is parser and role-play noise.
    The ratio is multiplicative, like every CB price ratio, so it carries over
    across price scales. Consequence: the opening reveals the cost, and human
    buyers, who counter at a fraction of the ask, capture most of the surplus
    in human-vs-human play (the mirror image of A).
B2  Patient extrapolation of walking. CB shows walking rising with rounds
    (per-decision walk share about 1-2% at round 1, 6-9% at round 2, 25% at
    round 3+, where round = own offers made so far), but round-3+ decisions are
    few (99 seller, 38 buyer) and happen at small gaps (median 0.07-0.09 of the
    opening). Variant A extrapolates the round-3 hazard to every later round
    and to large gaps (up to about 60% per decision against a stubborn
    opponent). Variant B caps the walk probability after the side's third
    offer (k_own >= 3) at its round-3 level: the profile's fitted walk
    probability at round 3 evaluated at the median relative gap of pooled DEV
    round-3 decisions (pooled 0.19 seller, 0.24 buyer). Freed probability
    moves to continuing (an offer), not to accepting.

Profiles
--------
Twelve profiles, one per (item category x buyer-target band) cell of DEV
dialogues: categories bike, car, electronics, furniture, housing, phone; band
"lo" (buyer target <= 0.7 of listing) or "hi" (> 0.7). Each cell is fitted
with a penalized fit shrunk toward the pooled DEV fit (strength below); the
buyer-target band is a scenario feature, not a behavior, so the cells are
defined before looking at outcomes and can be re-used on HELDOUT.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from negotiation.data import craigslist as cl
from negotiation.data import split as _split
from negotiation.data.raw import ROOT

MODELS_DIR = ROOT / "data" / "models"
AGG_DIR = ROOT / "data" / "aggregates"
DEV_PROFILES = MODELS_DIR / "human_dev_profiles.json"
HELDOUT_PROFILES = MODELS_DIR / "human_heldout_profiles.json"

VALID_RATIO = (0.2, 1.5)      # parsed prices outside this range (x listing) = parser noise
TOL = 0.005                   # ratio tolerance for "same price"
LEVELS = np.linspace(0.0, 1.0, 21)   # quantile levels of the stored distributions
TRIM = 0.025                         # end points of stored distributions = 2.5% / 97.5% quantiles
FEATURES = ("const", "gap", "round2", "round3", "opp_claim")
OUTCOMES = ("offer", "accept", "walk")   # "offer" is the logit base category
CLAIM_MAP = {"outside": ("outside_strict",), "final": ("final", "firm"),
             "limit": ("lowest", "budget")}   # E0 claim <- CB keyword tags (priority order)
CATEGORIES = ("bike", "car", "electronics", "furniture", "housing", "phone")
BANDS = ("lo", "hi")
BAND_CUT = 0.705              # buyer target / listing <= 0.7 -> "lo"
THETA_QUANTILE = 0.10        # B1: reservation proxy = this quantile of accepted price / listing
CAP_FROM_ROUND = 3           # B2: walk cap applies after the side's 3rd offer (k_own >= 3)
# shrinkage strengths toward the pooled fit
LAMBDA_LOGIT = 5.0            # L2 penalty on (coef - pooled coef)
N0_QUANTILE = 50              # pseudo-observations for quantile functions
N0_PROB = 50                  # ... for the opening-response probabilities
N0_CLAIM = 200                # ... for the (rare) claim rates
OPP = {"buyer": "seller", "seller": "buyer"}


# ---------------------------------------------------------------------------
# CB dialogue -> E0-analog alternating moves (assumption A5)
# ---------------------------------------------------------------------------
@dataclass
class Move:
    role: str
    kind: str                 # "offer" | "accept" | "walk"
    ratio: float | None       # price / listing (offers, accepts)
    claim: str | None = None  # "final" | "limit" | "outside" | None (offers)


def _valid(r) -> bool:
    return r is not None and VALID_RATIO[0] <= r <= VALID_RATIO[1]


def _e0_claim(tags) -> str | None:
    for claim, keys in CLAIM_MAP.items():
        if any(k in tags for k in keys):
            return claim
    return None


def e0_moves(d: cl.Dialogue) -> list:
    """The dialogue as E0-analog moves; moves[0] is the seller's listing (1.0)."""
    mv = [Move("seller", "offer", 1.0)]
    pending = {"buyer": None, "seller": None}   # claim waiting for the speaker's next offer
    for e in d.events:
        if mv[-1].kind != "offer":
            break
        r = e.role
        claim = _e0_claim(e.claims) if e.action == "message" else None
        proposal = e.is_price_proposal or e.action == "offer"
        if proposal and not _valid(e.price_ratio):
            if e.action == "offer":
                break        # unusable structured offer: censor here
            proposal = False
        if not proposal:
            if e.action == "accept":
                if mv[-1].role == OPP[r]:
                    mv.append(Move(r, "accept", mv[-1].ratio))
            elif e.action in ("reject", "quit"):
                mv.append(Move(r, "walk", None))
            elif claim is not None:
                if mv[-1].role == r and mv[-1].claim is None:
                    mv[-1].claim = claim          # claim about its standing offer
                elif mv[-1].role != r:
                    pending[r] = pending[r] or claim
            continue
        p = e.price_ratio
        opp = next((m for m in reversed(mv) if m.role == OPP[r] and m.kind == "offer"), None)
        if opp is not None and ((r == "seller" and p <= opp.ratio + TOL)
                                or (r == "buyer" and p >= opp.ratio - TOL)):
            mv.append(Move(r, "accept", opp.ratio))
            continue
        claim = claim or pending[r]
        pending[r] = None
        if mv[-1].role == r:                       # same side again: latest proposal stands
            mv[-1].ratio = p
            mv[-1].claim = claim or mv[-1].claim
        else:
            mv.append(Move(r, "offer", p, claim))
    return mv


def haggling_dialogues(dialogues) -> list:
    """Dialogues usable for the dynamics (assumption A10)."""
    return [d for d in dialogues if d.has_parser_metadata and d.listing_price > 0
            and any(_valid(p) for _, p in d.proposals())]


# ---------------------------------------------------------------------------
# Moves -> decision records
# ---------------------------------------------------------------------------
def records(move_lists) -> dict:
    """Opening, decision, concession and claim records from E0-analog moves."""
    rec = {r: {"X": [], "y": [], "kappa": [], "kpair": [], "claims_first": Counter(),
               "claims_later": Counter(), "n_first": 0, "n_later": 0}
           for r in ("buyer", "seller")}
    rec["omega"], rec["rho1"], rec["open"] = [], [], Counter()
    for mv in move_lists:
        if len(mv) < 2:
            continue
        R = mv[0].ratio
        last = {"seller": R, "buyer": None}
        nown = {"seller": 1, "buyer": 0}
        lastk = {"seller": None, "buyer": None}
        lastclaim = {"seller": mv[0].claim is not None, "buyer": False}
        rec["omega"].append(R)
        s0 = rec["seller"]
        s0["n_first"] += 1
        if mv[0].claim:
            s0["claims_first"][mv[0].claim] += 1
        for m in mv[1:]:
            r, o = m.role, OPP[m.role]
            rr = rec[r]
            if r == "buyer" and last["buyer"] is None:       # buyer's first response
                rec["open"][m.kind] += 1
                if m.kind == "offer":
                    rec["rho1"].append(m.ratio / R)
            elif last[o] is not None:      # a response to the opponent's standing offer
                a, s = last[r], last[o]
                gap = (a - s) if r == "seller" else (s - a)
                x = min(max(gap / R, 0.0), 1.0)
                k = nown[r]
                rr["X"].append([1.0, x, float(k >= 2), float(k >= 3), float(lastclaim[o])])
                rr["y"].append(OUTCOMES.index(m.kind))
                if m.kind == "offer" and gap > 1e-9:
                    kap = ((a - m.ratio) if r == "seller" else (m.ratio - a)) / gap
                    kap = min(max(kap, 0.0), 1.0)
                    rr["kappa"].append(kap)
                    if lastk[o] is not None:
                        rr["kpair"].append((kap, lastk[o]))
                    lastk[r] = kap
            if m.kind == "offer":
                first = nown[r] == 0
                rr["n_first" if first else "n_later"] += 1
                if m.claim:
                    rr["claims_first" if first else "claims_later"][m.claim] += 1
                last[r] = m.ratio
                nown[r] += 1
                lastclaim[r] = m.claim is not None
    return rec


# ---------------------------------------------------------------------------
# Estimation
# ---------------------------------------------------------------------------
def _fit_logit(X, y, prior=None, lam=LAMBDA_LOGIT):
    """Multinomial logit (base = offer) with an L2 pull toward ``prior``."""
    X = np.asarray(X, float).reshape(-1, len(FEATURES))
    y = np.asarray(y, int)
    th0 = np.zeros(2 * len(FEATURES)) if prior is None else np.asarray(prior, float).ravel()
    lam = 1e-2 if prior is None else lam
    Y = np.eye(3)[y] if len(y) else np.zeros((0, 3))

    def f(th):
        Th = th.reshape(2, -1)
        z = np.column_stack([np.zeros(len(X)), X @ Th.T])
        z -= z.max(1, keepdims=True)
        P = np.exp(z)
        P /= P.sum(1, keepdims=True)
        nll = -np.sum(Y * np.log(P + 1e-300))
        g = ((P - Y)[:, 1:].T @ X).ravel()
        d = th - th0
        return nll + lam * d @ d, g + 2 * lam * d

    res = minimize(f, th0.copy(), jac=True, method="L-BFGS-B")
    return res.x.reshape(2, -1)


def _q(x):
    """Quantiles at LEVELS, with the end points winsorized at 2.5% / 97.5% (the
    extreme tails of parsed prices are mostly parser noise)."""
    return np.quantile(np.asarray(x, float), np.clip(LEVELS, TRIM, 1 - TRIM))


def _quantiles(x, prior_q=None, n0=N0_QUANTILE):
    x = np.asarray(x, float)
    if prior_q is None:
        return _q(x) if len(x) else np.zeros_like(LEVELS)
    if len(x) == 0:
        return np.asarray(prior_q, float)
    w = len(x) / (len(x) + n0)
    return w * _q(x) + (1 - w) * np.asarray(prior_q, float)


def _shrunk(count, n, prior, n0):
    return (count + n0 * prior) / (n + n0) if prior is not None else (count / n if n else 0.0)


def _beta_recip(pairs):
    if len(pairs) < 10:
        return 0.0, 0.5
    a = np.asarray(pairs, float)
    k, ko = a[:, 0], a[:, 1]
    beta = float(np.cov(k, ko)[0, 1] / np.var(ko, ddof=1)) if np.var(ko) > 0 else 0.0
    return beta, float(ko.mean())


def fit_params(move_lists, prior: dict | None = None) -> dict:
    """Fit one parameter set (both roles) to a list of E0-analog move lists.

    ``prior`` (a pooled parameter set) turns on shrinkage toward it."""
    rec = records(move_lists)
    out = {"n_games": len([m for m in move_lists if len(m) >= 2])}
    pr = prior or {}
    for role in ("seller", "buyer"):
        rr, p0 = rec[role], pr.get(role, {})
        coef = _fit_logit(rr["X"], rr["y"],
                          None if not p0 else np.array([p0["coef"]["accept"], p0["coef"]["walk"]]))
        if prior is None:
            beta, kbar = _beta_recip(rec[role]["kpair"])
        else:
            beta, kbar = p0["recip_beta"], p0["recip_opp_mean"]
        par = {
            "coef": {"accept": coef[0].tolist(), "walk": coef[1].tolist(),
                     "features": list(FEATURES)},
            "kappa_q": _quantiles(rr["kappa"], p0.get("kappa_q")).tolist(),
            "recip_beta": beta,
            "recip_opp_mean": kbar,
            "n_decisions": len(rr["y"]),
            "n_kappa": len(rr["kappa"]),
        }
        for pos in ("first", "later"):
            n = rr[f"n_{pos}"]
            par[f"claim_{pos}"] = {
                c: _shrunk(rr[f"claims_{pos}"][c], n, p0.get(f"claim_{pos}", {}).get(c), N0_CLAIM)
                for c in CLAIM_MAP}
            par[f"n_offers_{pos}"] = n
        out[role] = par
    sp, bp = out["seller"], out["buyer"]
    sp["omega_q"] = np.minimum(_quantiles(rec["omega"], pr.get("seller", {}).get("omega_q")),
                               1.0).tolist()
    bp["rho1_q"] = _quantiles(rec["rho1"], pr.get("buyer", {}).get("rho1_q")).tolist()
    n_open = sum(rec["open"].values())
    for kind in ("accept", "walk"):
        bp[f"open_{kind}"] = _shrunk(rec["open"][kind], n_open,
                                     pr.get("buyer", {}).get(f"open_{kind}"), N0_PROB)
    bp["n_open"] = n_open
    _fit_variant_b(out, rec, move_lists, prior)
    return out


# ---------------------------------------------------------------------------
# Variant B (alternative value mapping; see the module docstring, B1-B2)
# ---------------------------------------------------------------------------
def walk_prob(coef: dict, gap: float, k: int, opp_claim: float = 0.0) -> float:
    """Fitted probability of WALK at relative gap ``gap`` and round ``k``."""
    f = np.array([1.0, gap, float(k >= 2), float(k >= 3), opp_claim])
    za, zw = float(np.dot(coef["accept"], f)), float(np.dot(coef["walk"], f))
    m = max(za, zw, 0.0)
    return float(np.exp(zw - m) / (np.exp(-m) + np.exp(za - m) + np.exp(zw - m)))


def _fit_variant_b(out: dict, rec: dict, move_lists, prior) -> None:
    """B1: reservation ratio theta = 10th percentile of accepted price / listing
    (shrunk toward the prior); B2: walk cap from round CAP_FROM_ROUND on = the
    fitted walk probability at that round, evaluated at the median relative gap
    of the pooled DEV decisions at that round (no opponent claim)."""
    acc = [m[-1].ratio for m in move_lists if len(m) >= 2 and m[-1].kind == "accept"]
    th = float(np.quantile(acc, THETA_QUANTILE)) if acc else None
    if prior is not None:
        th0 = prior["seller"]["variant_B"]["reservation_ratio"]
        th = th0 if th is None else (len(acc) * th + N0_QUANTILE * th0) / (len(acc) + N0_QUANTILE)
    for role in ("seller", "buyer"):
        if prior is not None:
            gap = prior[role]["variant_B"]["cap_gap"]
        else:
            X = np.asarray(rec[role]["X"], float).reshape(-1, len(FEATURES))
            late = X[:, 3] > 0                       # decisions at round >= 3
            gap = float(np.median(X[late, 1])) if late.any() else 0.1
        out[role]["variant_B"] = {
            "cap_from_round": CAP_FROM_ROUND, "cap_gap": gap,
            "walk_cap": walk_prob(out[role]["coef"], gap, CAP_FROM_ROUND)}
    out["seller"]["variant_B"]["reservation_ratio"] = th
    out["seller"]["variant_B"]["theta_n_deals"] = len(acc)


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------
def cell_of(d: cl.Dialogue) -> str:
    band = "lo" if d.buyer_target_ratio <= BAND_CUT else "hi"
    return f"{d.category}-{band}"


def profile_names() -> list:
    return [f"{c}-{b}" for c in CATEGORIES for b in BANDS]


def _describe(name: str, par: dict, sim: dict | None = None) -> str:
    cat, band = name.split("-")
    bt = "buyer target <= 0.7 of listing" if band == "lo" else "buyer target > 0.7 of listing"
    s, b = par["seller"], par["buyer"]
    txt = (f"{cat}, {bt}: buyer opens at median {np.interp(.5, LEVELS, b['rho1_q']):.2f} of "
           f"the ask; median concession {np.interp(.5, LEVELS, b['kappa_q']):.2f} (buyer) / "
           f"{np.interp(.5, LEVELS, s['kappa_q']):.2f} (seller) of the gap")
    if sim:
        txt += (f"; vs itself (no binding limits): deal rate {sim['deal_rate']:.2f}, "
                f"final {sim['final_ratio_median']:.2f} of the opening")
    return txt


def fit_profiles(dialogues, label: str) -> dict:
    """Pooled fit plus one shrunk fit per profile cell."""
    hd = haggling_dialogues(dialogues)
    moves = {d.dialogue_id: e0_moves(d) for d in hd}
    pooled = fit_params(list(moves.values()))
    profiles = {}
    for name in profile_names():
        sub = [d for d in hd if cell_of(d) == name]
        par = fit_params([moves[d.dialogue_id] for d in sub], prior=pooled)
        sim = moves_stats(simulate(par, par, n=4000, seed=_seed(name)))
        vb_s, vb_b = par["seller"]["variant_B"], par["buyer"]["variant_B"]
        profiles[name] = {
            "description": _describe(name, par, sim),
            "description_B": (f"variant B of {name}: seller lists at cost / "
                              f"{vb_s['reservation_ratio']:.2f}; walk probability capped from "
                              f"round 3 at {vb_s['walk_cap']:.2f} (seller) / "
                              f"{vb_b['walk_cap']:.2f} (buyer); other behavior as variant A"),
            "cell": {"category": name.split("-")[0], "buyer_target_band": name.split("-")[1]},
            "n_dialogues": len(sub), "n_posts": len({d.post_id for d in sub}),
            "params": par,
        }
    return {
        "meta": {
            "fitted_on": label,
            "created_by": "negotiation.data.fit_human",
            "split_salt": _split.SALT,
            "n_dialogues_partition": len(dialogues),
            "n_haggling_dialogues": len(hd),
            "n_posts": len({d.post_id for d in hd}),
            "quantile_levels": LEVELS.tolist(),
            "features": list(FEATURES),
            "shrinkage": {"lambda_logit": LAMBDA_LOGIT, "n0_quantile": N0_QUANTILE,
                          "n0_prob": N0_PROB, "n0_claim": N0_CLAIM},
            "valid_ratio": list(VALID_RATIO),
            "claim_map": {k: list(v) for k, v in CLAIM_MAP.items()},
            "claim_note": "claim probabilities are upper-bound keyword rates",
            "assumptions": "see negotiation.data.fit_human module docstring (A1-A10, B1-B2)",
            "variants": {"A": "default mapping (A1-A10)",
                         "B": "A with B1 (cost-anchored seller opening) and B2 (walk cap)"},
        },
        "pooled": {"description": f"all {label} haggling dialogues pooled", "params": pooled},
        "profiles": profiles,
    }


def _seed(name: str) -> int:
    return int.from_bytes(hashlib.sha256(name.encode()).digest()[:4], "big")


def _write(rec: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    return path


def fit_dev_profiles(write: bool = True) -> dict:
    rec = fit_profiles(cl.load_dialogues("dev"), "DEV")
    if write:
        _write(rec, DEV_PROFILES)
    return rec


def fit_heldout_profiles(allow_heldout: bool = False, write: bool = True) -> dict:
    """After the freeze only: the same fit on HELDOUT posts (guarded)."""
    ds = cl.load_dialogues("heldout", allow_heldout=allow_heldout)
    rec = fit_profiles(ds, "HELDOUT")
    rec["profiles"] = {f"heldout-{k}": v for k, v in rec["profiles"].items()}
    if write:
        _write(rec, HELDOUT_PROFILES)
    return rec


# ---------------------------------------------------------------------------
# Simulation of the fitted model (validation runner: E0 protocol, q = 0)
# ---------------------------------------------------------------------------
def simulate(seller_params: dict, buyer_params: dict, n: int, seed: int,
             costs=None, values=None, T: int = 20, variant: str = "A") -> list:
    """Play HumanCalibrated seller vs buyer; return E0-analog move lists.

    Defaults reproduce the CB situation: no binding limits (cost 0.5, value
    100.5) and no exogenous breakdown. Ratios are price / price_max (the listing
    analogue under A2)."""
    from negotiation.core import (ACCEPT, CLAIM_NAMES, NO_PRICE, OFFER, WALK, BUYER, SELLER,
                                  EnvConfig, GameStart, MatchInfo, TurnObs)
    from negotiation.opponents.human import HumanCalibrated

    cfg = EnvConfig(T=T, q=0.0)
    costs = np.full(n, 0.5) if costs is None else np.asarray(costs, float)
    values = np.full(n, 100.5) if values is None else np.asarray(values, float)
    S = HumanCalibrated(seller_params, variant=variant)
    B = HumanCalibrated(buyer_params, variant=variant)
    S.reset_match(MatchInfo(SELLER, n, cfg, np.random.default_rng([seed, 1])))
    B.reset_match(MatchInfo(BUYER, n, cfg, np.random.default_rng([seed, 2])))
    S.start_game(GameStart(0, costs))
    B.start_game(GameStart(0, values))
    offers = np.full((n, T), NO_PRICE, np.int64)
    claims = np.zeros((n, T), np.int8)
    cvals = np.zeros((n, T), np.int64)
    active = np.ones(n, bool)
    end = [None] * n
    pm = float(cfg.price_max)
    for t in range(T + 1):
        if not active.any():
            break
        mover = S if t % 2 == 0 else B
        standing = offers[:, t - 1].copy() if t >= 1 else np.full(n, NO_PRICE)
        own = np.full(n, NO_PRICE)
        if t >= 2:
            own = offers[:, t - 2].copy()
        obs = TurnObs(t, 0, t == T, active.copy(), standing, own, offers.copy(),
                      claims.copy(), cvals.copy())
        a = mover.act(obs)
        role = "seller" if t % 2 == 0 else "buyer"
        for i in np.flatnonzero(active):
            k = int(a.kind[i])
            if k == ACCEPT:
                end[i] = (role, "accept", standing[i] / pm)
                active[i] = False
            elif k == WALK or t == T:
                end[i] = (role, "walk", None)
                active[i] = False
            else:
                offers[i, t] = a.price[i]
                claims[i, t] = a.claim[i]
                cvals[i, t] = a.claim_value[i]
    out = []
    for i in range(n):
        mv = [Move(SELLER if t % 2 == 0 else BUYER, "offer", offers[i, t] / pm,
                   None if claims[i, t] == 0 else CLAIM_NAMES[int(claims[i, t])])
              for t in range(T) if offers[i, t] != NO_PRICE]
        if end[i] is not None:
            mv.append(Move(*end[i]))
        out.append(mv)
    return out


# ---------------------------------------------------------------------------
# Dialogue-level statistics (same definitions for CB and for simulations)
# ---------------------------------------------------------------------------
def moves_stats(move_lists) -> dict:
    rho1, s1, steps_b, steps_s, nb, ns, pos, fin = [], [], [], [], [], [], [], []
    ends = Counter()
    for mv in move_lists:
        if len(mv) < 2:
            continue
        R = mv[0].ratio
        offers = {"buyer": [], "seller": []}
        for m in mv:
            if m.kind == "offer":
                offers[m.role].append(m.ratio / R)
        b, s = offers["buyer"], offers["seller"]
        if mv[1].role == "buyer" and mv[1].kind == "offer":
            rho1.append(b[0])
            if len(s) >= 2:
                s1.append(s[1])
        steps_b += [y - x for x, y in zip(b, b[1:])]
        steps_s += [x - y for x, y in zip(s, s[1:])]
        nb.append(len(b))
        ns.append(len(s) - 1)
        last = mv[-1]
        if last.kind == "offer":
            ends["censored"] += 1
            continue
        ends[f"{last.role}_{last.kind}"] += 1
        if last.kind == "accept":
            f = last.ratio / R
            fin.append(f)
            if b and b[0] < 1 - 1e-9:
                pos.append((f - b[0]) / (1 - b[0]))
    ended = sum(v for k, v in ends.items() if k != "censored")
    deals = ends["buyer_accept"] + ends["seller_accept"]

    def qs(x):
        x = np.asarray(x, float)
        return [float(np.quantile(x, p)) for p in (.25, .5, .75)] if len(x) else [None] * 3

    def shares(x, top):
        x = np.minimum(np.asarray(x, int), top)
        return [float(np.mean(x == k)) for k in range(top + 1)] if len(x) else []

    nzb = [v for v in steps_b if abs(v) > 1e-9]
    nzs = [v for v in steps_s if abs(v) > 1e-9]
    return {
        "n": len(move_lists), "ended": ended,
        "deal_rate": deals / ended if ended else None,
        "walk_rate_buyer": ends["buyer_walk"] / ended if ended else None,
        "walk_rate_seller": ends["seller_walk"] / ended if ended else None,
        "opening_accept_rate": float(np.mean([mv[1].kind == "accept" for mv in move_lists
                                              if len(mv) >= 2])),
        "rho1_q": qs(rho1), "rho1_median": qs(rho1)[1],
        "seller_counter_q": qs(s1), "seller_counter_median": qs(s1)[1],
        "step_buyer_q": qs(nzb), "step_seller_q": qs(nzs),
        "insist_share_buyer": float(np.mean(np.abs(steps_b) < 1e-9)) if steps_b else None,
        "insist_share_seller": float(np.mean(np.abs(steps_s) < 1e-9)) if steps_s else None,
        "buyer_offers_shares_0to3plus": shares(nb, 3),
        "seller_counters_shares_0to3plus": shares(ns, 3),
        "buyer_offers_mean": float(np.mean(nb)), "seller_counters_mean": float(np.mean(ns)),
        "final_ratio_q": qs(fin), "final_ratio_median": qs(fin)[1],
        "final_position_q": qs(pos), "final_position_median": qs(pos)[1],
    }


# ---------------------------------------------------------------------------
# Claim-use calibration (task: upper-bound keyword rates, DEV only)
# ---------------------------------------------------------------------------
def claim_rates(dialogues) -> dict:
    """Per-role keyword rates in DEV: per dialogue, per message, per price
    proposal (first vs later), timing within the dialogue, and the E0 claim
    probabilities the human model uses. Keyword matches over-count real claims
    (spot checks in the scoping report: about 50-70% precise), so every rate
    here is an UPPER BOUND on the rate of genuine claims."""
    tags = cl.CLAIM_TAGS
    out = {"note": "upper-bound keyword rates; DEV posts only; regexes in "
                   "negotiation.data.craigslist.CLAIM_PATTERNS",
           "n_dialogues": len(dialogues), "by_role": {}}
    for role in ("buyer", "seller"):
        msgs = dial_hits = 0
        hit_msgs, hit_dial = Counter(), Counter()
        prop = {"first": Counter(), "later": Counter()}
        nprop = Counter()
        quart = {t: Counter() for t in tags}
        for d in dialogues:
            mm = [e for e in d.events if e.action == "message"]
            seen = set()
            k = 0
            for i, e in enumerate(mm):
                if e.role != role:
                    continue
                msgs += 1
                for t in e.claims:
                    hit_msgs[t] += 1
                    seen.add(t)
                    quart[t][min(int(4 * i / len(mm)), 3)] += 1
                if e.is_price_proposal:
                    pos = "first" if k == 0 else "later"
                    nprop[pos] += 1
                    for t in e.claims:
                        prop[pos][t] += 1
                    k += 1
            for t in seen:
                hit_dial[t] += 1
            dial_hits += 1
        out["by_role"][role] = {
            "messages": msgs,
            "price_proposals": dict(nprop),
            "tags": {t: {
                "per_dialogue": hit_dial[t] / max(dial_hits, 1),
                "per_message": hit_msgs[t] / max(msgs, 1),
                "per_first_proposal": prop["first"][t] / max(nprop["first"], 1),
                "per_later_proposal": prop["later"][t] / max(nprop["later"], 1),
                "position_quartile_shares": [quart[t][q] / max(sum(quart[t].values()), 1)
                                             for q in range(4)],
            } for t in tags}}
    hd = haggling_dialogues(dialogues)
    rec = records([e0_moves(d) for d in hd])
    out["e0_claim_probabilities"] = {
        role: {pos: {c: rec[role][f"claims_{pos}"][c] / max(rec[role][f"n_{pos}"], 1)
                     for c in CLAIM_MAP} | {"n_offers": rec[role][f"n_{pos}"]}
               for pos in ("first", "later")} for role in ("buyer", "seller")}
    out["e0_claim_map"] = {k: list(v) for k, v in CLAIM_MAP.items()}
    out["e0_attachment_rule"] = ("a message's claim attaches to the speaker's offer in the same "
                                 "message, else to its standing offer if unanswered, else to its "
                                 "next offer; priority outside > final > limit")
    return out


# ---------------------------------------------------------------------------
# Grouped K-fold cross-validation by post within DEV
# ---------------------------------------------------------------------------
CV_SALT = "anr-cv-fold-v1"


def fold_of(post_id: str, k: int) -> int:
    h = hashlib.sha256((CV_SALT + "|" + str(post_id)).encode()).digest()
    return int.from_bytes(h[:8], "big") % k


KEY_STATS = ("deal_rate", "opening_accept_rate", "rho1_median", "seller_counter_median",
             "final_ratio_median", "final_position_median", "buyer_offers_mean",
             "seller_counters_mean", "walk_rate_buyer", "walk_rate_seller",
             "insist_share_buyer", "insist_share_seller")


def cross_validate(k: int = 5, n_sim: int = 4000, seed: int = 7) -> dict:
    """For each fold: fit on the other folds; compare the held-out fold's CB
    statistics with the fitted model playing itself in the CB situation."""
    hd = haggling_dialogues(cl.load_dialogues("dev"))
    moves = {d.dialogue_id: e0_moves(d) for d in hd}
    folds = {d.dialogue_id: fold_of(d.post_id, k) for d in hd}
    pooled_rows, cell_rows = [], []
    for f in range(k):
        train = [d for d in hd if folds[d.dialogue_id] != f]
        test = [d for d in hd if folds[d.dialogue_id] == f]
        assert not ({d.post_id for d in train} & {d.post_id for d in test})
        pooled = fit_params([moves[d.dialogue_id] for d in train])
        obs = moves_stats([moves[d.dialogue_id] for d in test])
        sim = moves_stats(simulate(pooled, pooled, n_sim, seed + f))
        trm, tem = [moves[d.dialogue_id] for d in train], [moves[d.dialogue_id] for d in test]
        # Variant B in the closest CB analogue: the seller's cost sits at the
        # reservation proxy theta x listing, so B1 lists at exactly price_max and
        # individual rationality binds at theta (CB has no binding limit).
        th = pooled["seller"]["variant_B"]["reservation_ratio"]
        simb = simulate(pooled, pooled, n_sim, seed + f, costs=np.full(n_sim, 100 * th),
                        variant="B")
        pooled_rows.append({"fold": f, "n_test": len(test), "observed": obs, "model": sim,
                            "decisions": decision_check(pooled, trm, tem),
                            "theta_train": th,
                            "observed_share_deals_below_theta": _share_below(tem, th),
                            "model_B": moves_stats(simb),
                            "model_B_share_deals_below_theta": _share_below(simb, th),
                            "decisions_B": decision_check(pooled, trm, tem, variant="B")})
        for name in profile_names():
            tr = [moves[d.dialogue_id] for d in train if cell_of(d) == name]
            te = [moves[d.dialogue_id] for d in test if cell_of(d) == name]
            par = fit_params(tr, prior=pooled)
            sp = moves_stats(simulate(par, par, n_sim // 4, seed + 100 * f + _seed(name) % 97))
            cell_rows.append({"fold": f, "cell": name, "n_test": len(te),
                              "observed": {s: moves_stats(te)[s] for s in KEY_STATS},
                              "profile_model": {s: sp[s] for s in KEY_STATS},
                              "pooled_model": {s: sim[s] for s in KEY_STATS}})
    return {"k": k, "n_sim": n_sim, "pooled": pooled_rows, "cells": cell_rows,
            "summary": _cv_summary(pooled_rows, cell_rows)}


def decision_check(params: dict, train_moves, test_moves, variant: str = "A") -> dict:
    """Held-out decision-level check per role: mean log-loss of the fitted
    accept/offer/walk logit vs a constant-rate baseline (training-fold shares),
    and predicted vs observed acceptance by relative-gap bin. With variant "B"
    the walk cap (B2) is applied and the freed probability goes to "offer"."""
    tr, te = records(train_moves), records(test_moves)
    out = {}
    for role in ("seller", "buyer"):
        X = np.asarray(te[role]["X"], float).reshape(-1, len(FEATURES))
        y = np.asarray(te[role]["y"], int)
        Th = np.array([params[role]["coef"]["accept"], params[role]["coef"]["walk"]])
        z = np.column_stack([np.zeros(len(X)), X @ Th.T])
        P = np.exp(z - z.max(1, keepdims=True))
        P /= P.sum(1, keepdims=True)
        if variant == "B":
            vb = params[role]["variant_B"]
            k = 1 + X[:, 2] + X[:, 3]
            capped = (k >= vb["cap_from_round"]) & (P[:, 2] > vb["walk_cap"])
            P[capped, 0] += P[capped, 2] - vb["walk_cap"]
            P[capped, 2] = vb["walk_cap"]
        late = (X[:, 3] > 0)
        base = np.bincount(np.asarray(tr[role]["y"], int), minlength=3) / max(len(tr[role]["y"]), 1)
        bins = [0, .05, .1, .2, .3, .5, 1.01]
        calib = []
        for lo, hi in zip(bins, bins[1:]):
            m = (X[:, 1] >= lo) & (X[:, 1] < hi)
            if m.sum():
                calib.append({"gap_bin": [lo, min(hi, 1.0)], "n": int(m.sum()),
                              "pred_accept": float(P[m, 1].mean()),
                              "obs_accept": float(np.mean(y[m] == 1)),
                              "pred_walk": float(P[m, 2].mean()), "obs_walk": float(np.mean(y[m] == 2))})
        out[role] = {"n": int(len(y)),
                     "late_n": int(late.sum()),
                     "late_pred_walk": float(P[late, 2].mean()) if late.any() else None,
                     "late_obs_walk": float(np.mean(y[late] == 2)) if late.any() else None,
                     "late_logloss_model": (float(-np.mean(np.log(P[late][np.arange(late.sum()), y[late]])))
                                            if late.any() else None),
                     "logloss_model": float(-np.mean(np.log(P[np.arange(len(y)), y]))),
                     "logloss_baseline": float(-np.mean(np.log(base[y]))),
                     "calibration": calib}
    return out


def _share_below(move_lists, theta: float) -> float | None:
    fin = [m[-1].ratio for m in move_lists if len(m) >= 2 and m[-1].kind == "accept"]
    return float(np.mean(np.asarray(fin) < theta - 1e-9)) if fin else None


def _cv_summary(pooled_rows, cell_rows) -> dict:
    summ = {"pooled": {}, "cells": {}, "decisions": {}, "pooled_B": {}, "decisions_B": {}}
    for key in ("decisions", "decisions_B"):
        for role in ("seller", "buyer"):
            rows = [r[key][role] for r in pooled_rows]
            n = np.array([r["n"] for r in rows], float)
            ln = np.array([r["late_n"] for r in rows], float)
            summ[key][role] = {
                "n": int(n.sum()),
                "logloss_model": float(np.average([r["logloss_model"] for r in rows], weights=n)),
                "logloss_baseline": float(np.average([r["logloss_baseline"] for r in rows], weights=n)),
                "late_n": int(ln.sum()),
                "late_pred_walk": float(np.average([r["late_pred_walk"] for r in rows], weights=ln)),
                "late_obs_walk": float(np.average([r["late_obs_walk"] for r in rows], weights=ln)),
                "late_logloss_model": float(np.average([r["late_logloss_model"] for r in rows],
                                                       weights=ln))}
    for s in KEY_STATS:
        o = np.array([r["observed"][s] for r in pooled_rows], float)
        m = np.array([r["model_B"][s] for r in pooled_rows], float)
        summ["pooled_B"][s] = {"observed_mean": float(np.nanmean(o)), "model_mean": float(np.nanmean(m)),
                               "mean_abs_error": float(np.nanmean(np.abs(m - o)))}
    summ["pooled_B"]["share_deals_below_theta"] = {
        "observed_mean": float(np.mean([r["observed_share_deals_below_theta"] for r in pooled_rows])),
        "model_mean": float(np.mean([r["model_B_share_deals_below_theta"] for r in pooled_rows])),
        "theta_mean": float(np.mean([r["theta_train"] for r in pooled_rows]))}
    for s in KEY_STATS:
        o = np.array([r["observed"][s] for r in pooled_rows], float)
        m = np.array([r["model"][s] for r in pooled_rows], float)
        summ["pooled"][s] = {"observed_mean": float(np.nanmean(o)),
                             "observed_fold_sd": float(np.nanstd(o, ddof=1)),
                             "model_mean": float(np.nanmean(m)),
                             "mean_abs_error": float(np.nanmean(np.abs(m - o)))}
    for s in ("deal_rate", "rho1_median", "seller_counter_median", "final_ratio_median",
              "final_position_median", "buyer_offers_mean"):
        rows = [r for r in cell_rows if r["observed"][s] is not None and r["n_test"] >= 15]
        o = np.array([r["observed"][s] for r in rows], float)
        p = np.array([r["profile_model"][s] for r in rows], float)
        q = np.array([r["pooled_model"][s] for r in rows], float)
        ok = np.isfinite(o) & np.isfinite(p) & np.isfinite(q)
        o, p, q = o[ok], p[ok], q[ok]
        summ["cells"][s] = {
            "n_cell_folds": int(ok.sum()),
            "corr_profile_vs_observed": float(np.corrcoef(p, o)[0, 1]) if ok.sum() > 2 else None,
            "mae_profile": float(np.mean(np.abs(p - o))),
            "mae_pooled": float(np.mean(np.abs(q - o))),
        }
    return summ


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Fit human-calibrated profiles (DEV).")
    ap.add_argument("--cv", action="store_true", help="also run grouped K-fold CV")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--claims", action="store_true", help="also write the claim calibration")
    args = ap.parse_args(argv)
    rec = fit_dev_profiles()
    print(f"wrote {DEV_PROFILES.relative_to(ROOT)}: {len(rec['profiles'])} profiles, "
          f"{rec['meta']['n_haggling_dialogues']} haggling dialogues")
    for name, p in rec["profiles"].items():
        print(f"  {name:16s} n={p['n_dialogues']:4d}  {p['description']}")
    if args.claims:
        cr = claim_rates(cl.load_dialogues("dev"))
        _write(cr, AGG_DIR / "claim_rates_dev.json")
        print(json.dumps(cr["e0_claim_probabilities"], indent=1))
    if args.cv:
        cv = cross_validate(args.folds)
        _write({"k": cv["k"], "n_sim": cv["n_sim"], "summary": cv["summary"],
                "pooled_folds": cv["pooled"]}, AGG_DIR / "human_model_cv.json")
        print(json.dumps(cv["summary"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
