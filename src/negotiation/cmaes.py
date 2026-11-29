"""(mu/mu_w, lambda)-CMA-ES on the unit cube, plus uniform random search (numpy only).

Standard strategy parameters (Hansen 2016, "The CMA Evolution Strategy: A
Tutorial", Table 1) from ``discovery_config.cma_defaults``; maximization.
Samples outside [0, 1]^d are mirrored back into the cube, and the mirrored
point is used in the update (Lamarckian repair). Every point used in the
update has its Mahalanobis step norm clipped at ``sqrt(d) + 2d/(d+2)``
(Hansen 2011, "Injecting external solutions into CMA-ES"), which makes
repaired and injected points safe. Random search: each iteration also draws
``n_random`` uniform points (20% of evaluations by default); the best one
replaces the worst CMA sample in the update if it is better.

The whole state (including both random generators) round-trips through
``to_dict`` / ``from_dict`` (JSON), so a search can stop and resume exactly.
"""
from __future__ import annotations

import math

import numpy as np

from . import discovery_config as dc

__all__ = ["mirror", "CMAES", "run_search"]


def mirror(x: np.ndarray) -> np.ndarray:
    """Reflect points into [0, 1] coordinate-wise."""
    y = np.mod(np.asarray(x, dtype=float), 2.0)
    return np.where(y > 1.0, 2.0 - y, y)


def _rng_state(rng: np.random.Generator) -> dict:
    return rng.bit_generator.state


def _rng_from(state: dict) -> np.random.Generator:
    bg = np.random.PCG64()
    bg.state = state
    return np.random.Generator(bg)


class CMAES:
    def __init__(self, dim: int, seed: int, mean=None, sigma: float = dc.CMA_SIGMA0, lam: int | None = None):
        self.p = dc.cma_defaults(dim)
        if lam is not None:          # a non-default population size recomputes the weights
            self.p = _with_lambda(self.p, int(lam))
        self.dim = int(dim)
        self.rng = np.random.Generator(np.random.PCG64(seed))
        self.mean = self.rng.random(dim) if mean is None else np.asarray(mean, dtype=float).copy()
        self.sigma = float(sigma)
        self.C = np.eye(dim)
        self.ps = np.zeros(dim)
        self.pc = np.zeros(dim)
        self.iteration = 0
        self.restarts = 0
        self._eig()

    @property
    def lam(self) -> int:
        return int(self.p["lam"])

    def _eig(self):
        self.C = 0.5 * (self.C + self.C.T)
        d2, B = np.linalg.eigh(self.C)
        d2 = np.maximum(d2, 1e-20)
        self.B, self.D = B, np.sqrt(d2)
        self.invsqrtC = (B / self.D) @ B.T

    def ask(self) -> np.ndarray:
        """``lam`` candidate points in the cube (mirrored)."""
        z = self.rng.standard_normal((self.lam, self.dim))
        y = (z * self.D) @ self.B.T
        return mirror(self.mean + self.sigma * y)

    def tell(self, X: np.ndarray, f: np.ndarray) -> None:
        """Update from points X [lam, d] (any points in the cube) with fitness f (maximized)."""
        p = self.p
        n = self.dim
        X = np.asarray(X, dtype=float)
        f = np.asarray(f, dtype=float)
        if X.shape != (self.lam, n) or f.shape != (self.lam,):
            raise ValueError("tell needs lam points and lam fitness values")
        Y = (X - self.mean) / self.sigma
        cap = math.sqrt(n) + 2.0 * n / (n + 2.0)
        norms = np.linalg.norm(Y @ self.invsqrtC.T, axis=1)
        Y = Y * np.minimum(1.0, cap / np.maximum(norms, 1e-300))[:, None]
        order = np.argsort(-f, kind="stable")[: p["mu"]]
        w = np.asarray(p["weights"])
        Ysel = Y[order]
        yw = w @ Ysel
        self.mean = self.mean + p["cm"] * self.sigma * yw
        self.ps = (1 - p["cs"]) * self.ps + math.sqrt(p["cs"] * (2 - p["cs"]) * p["mueff"]) * (self.invsqrtC @ yw)
        ps_norm = float(np.linalg.norm(self.ps))
        hsig = ps_norm / math.sqrt(1 - (1 - p["cs"]) ** (2 * (self.iteration + 1))) < \
            p["hsig_threshold"] * p["chi_n"]
        self.pc = (1 - p["cc"]) * self.pc + (hsig * math.sqrt(p["cc"] * (2 - p["cc"]) * p["mueff"])) * yw
        dh = (1 - hsig) * p["cc"] * (2 - p["cc"])
        rank_mu = (Ysel * w[:, None]).T @ Ysel
        self.C = (1 - p["c1"] - p["cmu"] + p["c1"] * dh) * self.C + p["c1"] * np.outer(self.pc, self.pc) + \
            p["cmu"] * rank_mu
        self.sigma = min(dc.CMA_SIGMA_MAX, self.sigma * math.exp((p["cs"] / p["ds"]) * (ps_norm / p["chi_n"] - 1)))
        self.iteration += 1
        self._eig()
        if self.sigma * float(self.D.max()) < dc.CMA_SIGMA_MIN or float(self.D.max() / self.D.min()) > 1e7:
            self.restart()

    def restart(self) -> None:
        """Fresh random mean, initial step size and identity covariance (same generator)."""
        self.mean = self.rng.random(self.dim)
        self.sigma = dc.CMA_SIGMA0
        self.C = np.eye(self.dim)
        self.ps = np.zeros(self.dim)
        self.pc = np.zeros(self.dim)
        self.restarts += 1
        self._eig()

    # -- serialization --------------------------------------------------------
    def to_dict(self) -> dict:
        return {"dim": self.dim, "p": self.p, "mean": self.mean.tolist(), "sigma": self.sigma,
                "C": self.C.tolist(), "ps": self.ps.tolist(), "pc": self.pc.tolist(), "iteration": self.iteration,
                "restarts": self.restarts, "rng": _rng_state(self.rng)}

    @classmethod
    def from_dict(cls, d: dict) -> "CMAES":
        es = cls.__new__(cls)
        es.dim, es.p = int(d["dim"]), dict(d["p"])
        es.mean, es.sigma = np.asarray(d["mean"], float), float(d["sigma"])
        es.C, es.ps, es.pc = np.asarray(d["C"], float), np.asarray(d["ps"], float), np.asarray(d["pc"], float)
        es.iteration, es.restarts = int(d["iteration"]), int(d["restarts"])
        es.rng = _rng_from(d["rng"])
        es._eig()
        return es


def _with_lambda(p: dict, lam: int) -> dict:
    p = dict(p)
    mu = lam // 2
    w = np.log((lam + 1) / 2.0) - np.log(np.arange(1, mu + 1))
    w = w / w.sum()
    p.update(lam=lam, mu=mu, weights=w.tolist(), mueff=1.0 / float(np.sum(w ** 2)))
    n = p["dim"]
    mueff = p["mueff"]
    p["cs"] = (mueff + 2) / (n + mueff + 5)
    p["ds"] = 1 + 2 * max(0.0, math.sqrt((mueff - 1) / (n + 1)) - 1) + p["cs"]
    p["cc"] = (4 + mueff / n) / (n + 4 + 2 * mueff / n)
    p["c1"] = 2 / ((n + 1.3) ** 2 + mueff)
    p["cmu"] = min(1 - p["c1"], 2 * (mueff - 2 + 1 / mueff) / ((n + 2) ** 2 + mueff))
    return p


def run_search(es: CMAES, objective, max_evals: int, *, search_rng: np.random.Generator,
               n_random: int | None = None, inject: bool = dc.CMA_INJECT_RANDOM, initial=(),
               log=None) -> list:
    """Spend exactly ``max_evals`` evaluations: first the ``initial`` points, then iterations of
    ``lam`` CMA samples plus ``n_random`` uniform points; a last partial iteration (fewer than
    lam + n_random evaluations left) evaluates CMA samples without an update.

    ``objective(X) -> f`` evaluates a batch of points (rows) and returns their fitness.
    Returns ``[(x, f, source)]`` for every evaluation, in order.
    """
    n_random = es.p["n_random"] if n_random is None else int(n_random)
    out = []
    left = int(max_evals)
    init = [np.asarray(x, float) for x in initial][:left]
    if init:
        fi = objective(np.array(init))
        out += [(x, float(v), "initial") for x, v in zip(init, fi)]
        left -= len(init)
    while left > 0:
        Xc = es.ask()
        if left >= es.lam + n_random:
            Xr = search_rng.random((n_random, es.dim)) if n_random else np.zeros((0, es.dim))
            f = np.asarray(objective(np.vstack([Xc, Xr])), float)
            fc, fr = f[: es.lam], f[es.lam:]
            out += [(x, float(v), "cma") for x, v in zip(Xc, fc)]
            out += [(x, float(v), "random") for x, v in zip(Xr, fr)]
            left -= es.lam + n_random
            Xu, fu = Xc.copy(), fc.copy()
            if inject and n_random and fr.max() > fu.min():
                k, j = int(np.argmin(fu)), int(np.argmax(fr))
                Xu[k], fu[k] = Xr[j], fr[j]
            es.tell(Xu, fu)
            if log:
                log(es, out)
        else:
            Xc = Xc[:left]
            f = np.asarray(objective(Xc), float)
            out += [(x, float(v), "cma-partial") for x, v in zip(Xc, f)]
            left = 0
    return out
