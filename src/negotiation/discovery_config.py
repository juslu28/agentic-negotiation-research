"""Every constant and hyperparameter of the discovery procedure, in one place.

Protocol sections 5-7 (``research/protocol.md``) plus the design changes the
coordinator relayed from the protocol review (2026-11-29):

* S(d) = W_L * U(d; L_F) + W_H * U(d; H_F) with weights 2/3 and 1/3 (the
  held-out pool has the human stratum as 1 of 3 strata), over ALL of F for
  every candidate, F members' own self-play cells included;
* only CANDIDATE (worker) submissions can beat the leader; challengers that
  exceed it are reported separately;
* the control arm is 4 independent CMA-ES + random-search lineages on S over
  the 26-parameter family, run after AI discovery with a per-generation budget
  matched to the realized AI spending; no control arena or challenger rounds;
* sensitivity environments S1 (q = 0), S2 (q = 0.10), S3 (doubled scale).

The control's code and these hyperparameters are hashed before discovery
(:func:`config_fingerprint`), so nothing the control or the tuned baselines
use is defined anywhere else.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from .core import EnvConfig

PROTOCOL_VERSION = "draft v0.2 + review changes of 2026-11-29"

# ---------------------------------------------------------------------------
# Environments
# ---------------------------------------------------------------------------
def e0_config() -> EnvConfig:
    """Primary environment E0 (protocol section 2)."""
    return EnvConfig(T=20, q=0.05, K=1, claims_enabled=False, name="E0")


def double_scale_config(q: float = 0.05) -> EnvConfig:
    """S3: E0 at doubled scale -- prices 0..200, value and cost grids {1, 3, ..., 199}."""
    grid = tuple(float(1 + 2 * k) for k in range(100))
    return EnvConfig(T=20, q=q, K=1, claims_enabled=False, price_min=0, price_max=200,
                     seller_cost_grid=grid, buyer_value_grid=grid, name="S3_double_scale")


def sensitivity_configs() -> dict:
    """The fixed sensitivity environments of the final evaluation (and the eligibility battery)."""
    e0 = e0_config()
    return {"S1": dataclasses.replace(e0, q=0.0, name="S1_q0"),
            "S2": dataclasses.replace(e0, q=0.10, name="S2_q10"),
            "S3": double_scale_config()}


# ---------------------------------------------------------------------------
# Scores (protocol sections 6.3 and 7)
# ---------------------------------------------------------------------------
STRATUM_L = "L_F"
STRATUM_H = "H_F"
STRATUM_PEERS = "P_nonkin"
S_WEIGHTS = {STRATUM_L: 2.0 / 3.0, STRATUM_H: 1.0 / 3.0}               # selection score S
A_WEIGHTS = {STRATUM_L: 1.0 / 3.0, STRATUM_H: 1.0 / 3.0, STRATUM_PEERS: 1.0 / 3.0}  # arena score A
# (A is descriptive for workers; an empty peer stratum renormalizes A over L_F and H_F.)

# ---------------------------------------------------------------------------
# Arena and discovery (protocol sections 5.1, 5.3, 6)
# ---------------------------------------------------------------------------
N_ARENA = 5_000              # matches per role per ordered pairing
N_SELECT = 20_000            # matches per role per opponent for S at selection
BUDGET_GAMES = 100_000_000   # per AI worker (and the nominal per-lineage control budget)
G_MAX = 12                   # generations g = 0 .. G_MAX - 1
MAX_ACTIVE = 6               # active strategies per author
DELTA_BEAT_MIN = 0.10        # points
DELTA_BEAT_SE_MULT = 2.0     # delta_beat = max(DELTA_BEAT_MIN, mult * SE of the paired S difference)
DELTA_TIE_SE = 2.0           # selection ties: within this many SEs of the paired difference to the top
STOP_UNBEATEN_RUN = 3        # stop after this many consecutive unbeaten generations ...
STOP_COUNT_FROM_GEN = 5      # ... counting generations g >= this index only
DEADLINE_UTC = "2026-11-30T16:00:00+00:00"
BUDGET_EXHAUSTED_BELOW = 200_000   # an author is out of budget below one standard evaluation
ARENA_PROCESSES = 4
TRACE_GAMES_PER_ROLE = 5     # traces.json: 5 games as seller + 5 as buyer per (strategy, opponent)
CHALLENGER_LIFETIME = 1      # an O_dev challenger stays active for this many generations

# Behavioral identity (deduplication of submissions and of the ranking set): identical own
# action logs against the probe battery (firewall probes + baselines + theory delegates),
# both roles, PROBE_N matches at PROBE_SEED, in each listed environment.
PROBE_N = 64

# ---------------------------------------------------------------------------
# Seeds (common random numbers). Every seed is derived from a fixed entropy
# value and a key, so the schedule is pre-specified and arms never share draws
# by accident.
# ---------------------------------------------------------------------------
_ENTROPY = {"arena": 0x5EED_A2E4A, "select": 0x5EED_5E1EC, "probe": 0x5EED_9208E,
            "control_eval": 0x5EED_C0E7A, "control_lineage": 0x5EED_C0119, "tune_eval": 0x5EED_70E7A,
            "tune_search": 0x5EED_70511}


def derive_seed(kind: str, *keys: int) -> int:
    """A 32-bit seed from SeedSequence([entropy(kind), *keys])."""
    ss = np.random.SeedSequence([_ENTROPY[kind], *[int(k) for k in keys]])
    return int(ss.generate_state(1, dtype=np.uint32)[0])


def arena_seed(g: int) -> int:
    """CRN seed of arena generation g (the same for every participant and pairing)."""
    return derive_seed("arena", g)


SELECT_SEED = derive_seed("select", 0)
PROBE_SEED = derive_seed("probe", 0)

# ---------------------------------------------------------------------------
# Control arm (protocol 5.2 as revised): 4 independent lineages maximizing S
# ---------------------------------------------------------------------------
CONTROL_LINEAGES = ("s1", "s2", "s3", "s4")
CONTROL_REPLICATES = (1, 2, 3, 4, 5)      # seed 1 enters the primary contrast
CONTROL_EVAL_N = 500                      # matches per role per F opponent in one objective evaluation
CONTROL_PROCESSES = 2
CONTROL_NICE = 10
RANDOM_FRACTION = 0.20                    # share of evaluations drawn uniformly on the cube
ODEV_DEFAULT_BUDGET_GAMES = 1_000 * 2_000 * 2   # protocol 6.5: 1,000 evaluations at n = 2,000, 2 roles


def control_eval_seed(replicate: int, g: int) -> int:
    """CRN seed of the control objective in generation g (shared by the lineages of a replicate)."""
    return derive_seed("control_eval", replicate, g)


def control_lineage_seed(replicate: int, lineage: int) -> int:
    """CMA-ES seed (initial mean, samples) of lineage ``lineage`` (0-based) of replicate ``replicate``."""
    return derive_seed("control_lineage", replicate, lineage)


def control_search_seed(replicate: int, lineage: int) -> int:
    """Seed of the lineage's uniform random-search stream."""
    return derive_seed("control_lineage", replicate, lineage, 1)


# Budget: in generation g each lineage may spend schedule[g] = the most games any AI worker's
# ledger charged in generation g (control runs after AI discovery). No total cap by default
# (a sum of per-generation maxima can exceed one worker's 100M; the total is reported).
CONTROL_TOTAL_CAP = None
CONTROL_SUBMIT_HASH_MAX = 60   # behavior hashes tried, best first, to find MAX_ACTIVE distinct submissions


# ---------------------------------------------------------------------------
# CMA-ES: (mu/mu_w, lambda)-CMA-ES with the standard defaults (Hansen 2016,
# "The CMA Evolution Strategy: A Tutorial", Table 1) on the unit cube.
# ---------------------------------------------------------------------------
CMA_SIGMA0 = 0.3             # initial step size (unit cube)
CMA_SIGMA_MAX = 1.0          # cap on sigma (the cube's side)
CMA_SIGMA_MIN = 1e-8         # restart from a fresh random mean below this
CMA_BOUNDS = "mirror"        # infeasible samples are reflected into [0, 1]^d (used in the update)
CMA_INJECT_RANDOM = True     # the best random-search point replaces the worst CMA sample if better
                             # (Hansen 2011 injection, Mahalanobis norm clipped)


def cma_defaults(dim: int) -> dict:
    """Standard strategy parameters for dimension ``dim`` (maximization)."""
    n = int(dim)
    lam = 4 + int(math.floor(3 * math.log(n)))
    mu = lam // 2
    w = np.log((lam + 1) / 2.0) - np.log(np.arange(1, mu + 1))
    w = w / w.sum()
    mueff = 1.0 / float(np.sum(w ** 2))
    cs = (mueff + 2) / (n + mueff + 5)
    ds = 1 + 2 * max(0.0, math.sqrt((mueff - 1) / (n + 1)) - 1) + cs
    cc = (4 + mueff / n) / (n + 4 + 2 * mueff / n)
    c1 = 2 / ((n + 1.3) ** 2 + mueff)
    cmu = min(1 - c1, 2 * (mueff - 2 + 1 / mueff) / ((n + 2) ** 2 + mueff))
    chi_n = math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n ** 2))
    return dict(dim=n, lam=lam, mu=mu, weights=w.tolist(), mueff=mueff, cs=cs, ds=ds, cc=cc, c1=c1,
                cmu=cmu, cm=1.0, chi_n=chi_n, hsig_threshold=1.4 + 2 / (n + 1),
                n_random=int(round(RANDOM_FRACTION / (1 - RANDOM_FRACTION) * lam)))


# ---------------------------------------------------------------------------
# Tuned baselines (protocol 5.3, comparator classes b and c)
# ---------------------------------------------------------------------------
TUNE_BUDGET_GAMES = 100_000_000
TUNE_EVAL_N = 2_000          # matches per role per F opponent in one objective evaluation
TUNE_PROCESSES = 2
TUNE_SEED_PHASES = 4         # the objective's CRN seed changes this many times over the budget
TUNE_FINAL_REEVAL = 10       # evaluations reserved to re-score the best points on a common final seed
# Search spaces (unit cube -> natural units).
# static (class b): the 26-parameter family's coordinates opening, psi, shade, final_margin;
#   every other coordinate at its default (= the Faratin time-dependent tactic).
TUNE_STATIC_COORDS = ("opening", "psi", "shade", "final_margin")
# adaptive (class c): comparators/relative_tft.py, parameter: (lo, hi), linear scale.
TUNE_ADAPTIVE_RANGES = {"initial": (0.0, 1.0), "reciprocity": (0.0, 2.0), "shading": (0.0, 50.0),
                        "floor": (0.0, 0.5)}


def tune_eval_seed(family: str, phase: int) -> int:
    return derive_seed("tune_eval", {"static": 1, "adaptive": 2}[family], phase)


def tune_search_seed(family: str) -> int:
    return derive_seed("tune_search", {"static": 1, "adaptive": 2}[family])


# Exact (enumerated) evaluations are charged as this many matches per opponent per role.
EXACT_CHARGE_N = 10_000


# ---------------------------------------------------------------------------
# Fingerprint
# ---------------------------------------------------------------------------
def _public_constants() -> dict:
    out = {}
    for k, v in sorted(globals().items()):
        if k.isupper() and not k.startswith("_") and isinstance(v, (int, float, str, tuple, dict, bool,
                                                                     type(None))):
            out[k] = v
    return out


def config_fingerprint() -> str:
    """sha256 over this file's source and the derived seeds (record it before discovery)."""
    src = Path(__file__).read_bytes()
    seeds = {"arena": [arena_seed(g) for g in range(G_MAX)], "select": SELECT_SEED, "probe": PROBE_SEED}
    payload = json.dumps({"src": hashlib.sha256(src).hexdigest(), "seeds": seeds}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def as_dict() -> dict:
    """All constants (for results files)."""
    d = {k: (list(v) if isinstance(v, tuple) else v) for k, v in _public_constants().items()}
    d["config_fingerprint"] = config_fingerprint()
    return d
