"""Core types shared by the engine, the strategies, and the analysis code.

This module is the CONTRACT between the negotiation engine and every strategy
(baselines, human-calibrated opponent models, and AI-designed strategies).

The game (environment E0 of ``research/theory_scoping.md``, generalized)
-------------------------------------------------------------------------
* A seller with private cost ``c`` and a buyer with private value ``v``.
  By default both are drawn iid from the discrete uniform grid
  {0.5, 1.5, ..., 99.5}; prices are integers 0..100.
* Alternating offers. Turns ``0 .. T-1`` are offer turns: the seller moves on
  even turns (and opens at turn 0), the buyer on odd turns. With ``T`` even the
  buyer makes the last offer, at turn ``T-1``. Turn ``T`` is the seller's
  final response: it may only ACCEPT or WALK.
* At a turn ``t >= 1`` the mover may ACCEPT the standing offer (deal at that
  price), WALK (no deal), or make an OFFER. An OFFER rejects the standing
  offer and makes a counter-offer. After each rejection (an OFFER at
  ``t >= 1``) the talks break down with probability ``q`` *before* the
  counter-offer is delivered. At turn 0 the seller may OFFER or WALK.
* An OFFER may carry one cheap-talk claim (a code plus an integer value; see
  ``CLAIM_*``). Claims have no mechanical effect: the engine never enforces
  them. Whether claims are enabled is a config flag.
* Payoffs: buyer ``v - p``, seller ``p - c`` on a deal at price ``p``; 0 for
  both without a deal.
* A MATCH is ``K`` consecutive games between the same two strategy instances,
  with fresh private values each game. A strategy may keep memory across the
  games of one match, but never across matches (fresh instances per match).

What a strategy may observe (the information firewall)
-------------------------------------------------------
Only: public game parameters (``EnvConfig``), its own role and its own private
value, the offers/claims/actions exchanged so far, the public outcomes of
earlier games in the same match, and whatever it learned during development.
Never the opponent's private value, the opponent's identity, or the internals
of the engine or of other strategies. The engine passes copies of public
arrays only; automated firewall tests enforce the rest.

Batch interface
---------------
For speed the engine runs ``n`` independent matches in lockstep. Every array
in an observation has leading dimension ``n``. Entries for matches whose
current game has already ended (``active == False``) are ignored.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType

import numpy as np

# ---------------------------------------------------------------------------
# Action kinds
# ---------------------------------------------------------------------------
OFFER = 0
ACCEPT = 1
WALK = 2
ACTION_NAMES = MappingProxyType({OFFER: "offer", ACCEPT: "accept", WALK: "walk"})   # read-only

# ---------------------------------------------------------------------------
# Cheap-talk claims (attached to an OFFER; ignored on ACCEPT/WALK)
# ---------------------------------------------------------------------------
CLAIM_NONE = 0
CLAIM_FINAL = 1     # "This is my final offer." (claim_value ignored)
CLAIM_OUTSIDE = 2   # "I have another offer at X."  seller: another buyer pays X;
                    #  buyer: another seller asks X.  claim_value = X
CLAIM_LIMIT = 3     # "My limit is X."  buyer: "my budget is X";
                    #  seller: "I can't go below X".  claim_value = X
CLAIM_NAMES = MappingProxyType({   # read-only: strategies share this module
    CLAIM_NONE: "none",
    CLAIM_FINAL: "final",
    CLAIM_OUTSIDE: "outside",
    CLAIM_LIMIT: "limit",
})
N_CLAIMS = 4

# ---------------------------------------------------------------------------
# End reasons of a game
# ---------------------------------------------------------------------------
END_RUNNING = 0
END_ACCEPT_SELLER = 1   # seller accepted the buyer's standing offer
END_ACCEPT_BUYER = 2    # buyer accepted the seller's standing offer
END_WALK_SELLER = 3
END_WALK_BUYER = 4
END_BREAKDOWN = 5       # random breakdown after a rejection
END_DEADLINE = 6        # seller rejected the buyer's final offer at turn T
END_INVALID = 7         # an invalid action (counted; treated as a walk)
END_NAMES = MappingProxyType({     # read-only: strategies share this module
    END_RUNNING: "running",
    END_ACCEPT_SELLER: "seller_accepted",
    END_ACCEPT_BUYER: "buyer_accepted",
    END_WALK_SELLER: "seller_walked",
    END_WALK_BUYER: "buyer_walked",
    END_BREAKDOWN: "breakdown",
    END_DEADLINE: "deadline",
    END_INVALID: "invalid_action",
})

SELLER = "seller"
BUYER = "buyer"
NO_PRICE = -1  # sentinel for "no offer / no deal"


def default_value_grid() -> np.ndarray:
    """The E0 type grid {0.5, 1.5, ..., 99.5}."""
    return np.arange(100, dtype=np.float64) + 0.5


@dataclass(frozen=True)
class EnvConfig:
    """Public game parameters. Every field is common knowledge."""

    T: int = 20                      # offer turns; T even => buyer offers last
    q: float = 0.05                  # breakdown probability after each rejection
    price_min: int = 0
    price_max: int = 100
    K: int = 1                       # games per match
    claims_enabled: bool = True
    # Private values are drawn iid uniform from these grids (public knowledge).
    seller_cost_grid: tuple = tuple(default_value_grid().tolist())
    buyer_value_grid: tuple = tuple(default_value_grid().tolist())
    name: str = "E0"
    # "independent" (iteration 1, E0): cost and value drawn iid from their grids, so no deal is possible
    # when value <= cost. "ordered" (iteration 2, E2): two distinct points of the common grid are drawn
    # uniformly at random and the buyer gets the higher one, so a deal is always possible.
    value_mode: str = "independent"

    def __post_init__(self):
        if self.T < 2 or self.T % 2:
            raise ValueError("T must be an even integer >= 2 (the buyer offers last)")
        if not (0.0 <= self.q < 1.0):
            raise ValueError("q must be in [0, 1)")
        if self.K < 1:
            raise ValueError("K must be >= 1")
        if self.price_min >= self.price_max:
            raise ValueError("price_min must be < price_max")
        if self.value_mode not in ("independent", "ordered"):
            raise ValueError('value_mode must be "independent" or "ordered"')
        if self.value_mode == "ordered" and tuple(self.seller_cost_grid) != tuple(self.buyer_value_grid):
            raise ValueError("value_mode 'ordered' needs one common value grid for both roles")

    @property
    def cost_grid(self) -> np.ndarray:
        return np.asarray(self.seller_cost_grid, dtype=np.float64)

    @property
    def value_grid(self) -> np.ndarray:
        return np.asarray(self.buyer_value_grid, dtype=np.float64)

    def mover(self, t: int) -> str:
        """Role that moves at turn t (seller on even turns incl. the final response)."""
        return SELLER if t % 2 == 0 else BUYER


@dataclass
class MatchInfo:
    """Given once per batch of matches, before the first game."""

    role: str                        # SELLER or BUYER
    n: int                           # number of parallel matches in the batch
    config: EnvConfig
    rng: np.random.Generator         # the strategy's own random stream


@dataclass
class GameStart:
    """Given at the start of each game of the match."""

    game_index: int                  # 0 .. K-1
    value: np.ndarray                # float [n]: own cost (seller) or own value (buyer)


@dataclass
class TurnObs:
    """Everything the mover may observe at turn ``t`` of the current game.

    ``offers[:, s]`` is the price offered at turn s (``NO_PRICE`` if no offer
    was made at turn s, e.g. later turns or ended games). The seller's offers
    are in the even columns and the buyer's in the odd columns. ``claims`` and
    ``claim_values`` are aligned with ``offers``.
    """

    t: int
    game_index: int
    final_response: bool             # True only at t == T (seller: accept or walk)
    active: np.ndarray               # bool [n]
    standing: np.ndarray             # int [n]: opponent's latest offer, NO_PRICE if none
    own_last: np.ndarray             # int [n]: own latest offer, NO_PRICE if none
    offers: np.ndarray               # int [n, T]
    claims: np.ndarray               # int8 [n, T]
    claim_values: np.ndarray         # int [n, T]


@dataclass
class Actions:
    """A strategy's reply for every match in the batch (inactive entries ignored)."""

    kind: np.ndarray                 # int [n]: OFFER / ACCEPT / WALK
    price: np.ndarray                # int [n]: offered price (used when kind == OFFER)
    claim: np.ndarray = None         # int [n]: CLAIM_* code (default: none)
    claim_value: np.ndarray = None   # int [n]: claim value (default: 0)

    def __post_init__(self):
        n = len(self.kind)
        if self.claim is None:
            self.claim = np.zeros(n, dtype=np.int64)
        if self.claim_value is None:
            self.claim_value = np.zeros(n, dtype=np.int64)

    @staticmethod
    def offers(price, claim=None, claim_value=None) -> "Actions":
        price = np.asarray(price, dtype=np.int64)
        return Actions(np.full(price.shape[0], OFFER, dtype=np.int64), price,
                       None if claim is None else np.asarray(claim, dtype=np.int64),
                       None if claim_value is None else np.asarray(claim_value, dtype=np.int64))


@dataclass
class GameEnd:
    """Public outcome of a finished game (never the opponent's private value)."""

    game_index: int
    deal: np.ndarray                 # bool [n]
    price: np.ndarray                # int [n], NO_PRICE if no deal
    end_turn: np.ndarray             # int [n]: turn at which the game ended
    end_reason: np.ndarray           # int [n]: END_* code
    offers: np.ndarray               # int [n, T]: full public offer record
    claims: np.ndarray               # int8 [n, T]
    claim_values: np.ndarray         # int [n, T]


class Strategy:
    """Base class for every negotiation strategy.

    Lifecycle for one batch of ``n`` matches of ``K`` games::

        reset_match(info)
        for k in range(K):
            start_game(GameStart(k, own_values))
            act(obs) ... (only on the strategy's own turns, while any game is active)
            end_game(GameEnd(...))

    Subclasses implement ``act`` and may override the hooks. A strategy must be
    deterministic given its ``info.rng`` stream, must never read anything
    outside its observations, and must return valid actions:

    * ACCEPT only when a standing offer exists (``t >= 1``);
    * at ``final_response`` only ACCEPT or WALK;
    * prices inside ``[config.price_min, config.price_max]``;
    * individual rationality: never ACCEPT, and never OFFER, a price that would
      give its own principal a negative payoff.
    """

    name: str = "strategy"

    def reset_match(self, info: MatchInfo) -> None:
        self.info = info
        self.role = info.role
        self.n = info.n
        self.config = info.config
        self.rng = info.rng

    def start_game(self, start: GameStart) -> None:
        self.game_index = start.game_index
        self.value = start.value

    def act(self, obs: TurnObs) -> Actions:  # pragma: no cover - abstract
        raise NotImplementedError

    def end_game(self, end: GameEnd) -> None:
        pass


@dataclass
class StrategySpec:
    """A named recipe that builds a fresh strategy instance for each match batch."""

    name: str
    factory: object                  # zero-argument callable returning a Strategy
    family: str = ""                 # e.g. "baseline", "human-calibrated", "w1"
    meta: dict = field(default_factory=dict)

    def build(self) -> Strategy:
        s = self.factory()
        s.name = self.name
        return s
