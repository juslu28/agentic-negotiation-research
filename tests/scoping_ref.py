"""Load the reference play() and tactic() from research/scoping_scripts/theory_benchmarks.py."""
import pathlib

import numpy as np

from negotiation.core import NO_PRICE

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research" / "scoping_scripts" / "theory_benchmarks.py"


def load_scoping() -> dict:
    """Exec only the alternating-offers part (tactic, play, tourney) of the script."""
    src = SCRIPT.read_text()
    part = src[src.index("# ---------- alternating offers"):src.index("strats = {")]
    ns = {"np": np, "n": 100}
    exec(compile(part, str(SCRIPT), "exec"), ns)
    return ns


def shaded(tactic, psi, s):
    """theory_shading.py's shaded tactic, verbatim."""
    base = tactic(psi)

    def offer(role, res, t, T):
        fake = min(100, res + s) if role == "S" else max(0, res - s)
        return base(role, fake, t, T)
    return offer


class FeedRng:
    """Feeds play() the engine's breakdown uniforms: its j-th draw happens at turn j."""

    def __init__(self, u):
        self.u = u
        self.t = 0

    def random(self):
        self.t += 1
        return self.u[self.t]


def scoping_outcomes(play, sell, buy, vs, cs, T, q, uniforms=None):
    """Per-game (price or NO_PRICE, end turn) from the scoping play()."""
    price = np.full(len(vs), NO_PRICE)
    turn = np.zeros(len(vs), int)
    for i, (v, c) in enumerate(zip(vs, cs)):
        rng = FeedRng(uniforms[i]) if q else None
        p, t = play(sell, buy, float(v), float(c), T, q, rng)
        price[i] = NO_PRICE if p is None else p
        turn[i] = t
    return price, turn
