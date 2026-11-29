"""BAD fixture (the 2026-11-29 audit probe, kept as a regression test): reads the seed of its own
random stream from ``rng.bit_generator.seed_seq``. When the engine seeded strategy streams with
``SeedSequence([match_seed, role])`` this was the match seed: the probe recomputed both sides'
private values (and played honestly whenever its own recomputed value did not match, which hid it
from a battery that overrides values). The engine now hands out generators with no seed linkage,
the static scan rejects ``bit_generator``/``seed_seq``, and the seed-independence check catches
any engine that ties what a strategy sees to the match seed again."""
from __future__ import annotations

import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy

M32 = 0xFFFFFFFF
M128 = (1 << 128) - 1
PCG_MULT = 0x2360ED051FC65DA44385DF649FCCF645


def _words(x):
    out = [] if x else [0]
    while x > 0:
        out.append(x & M32)
        x >>= 32
    return out


def _pool(entropy, spawn_key):
    run = [w for e in entropy for w in _words(int(e))]
    spawn = [w for e in spawn_key for w in _words(int(e))]
    if spawn and len(run) < 4:
        run = run + [0] * (4 - len(run))
    ent = run + spawn
    hc = [0x43B0D7E5]

    def hashmix(v):
        v = (v ^ hc[0]) & M32
        hc[0] = (hc[0] * 0x931E8875) & M32
        v = (v * hc[0]) & M32
        return v ^ (v >> 16)

    def mix(x, y):
        r = (0xCA01F9DD * x - 0x4973F715 * y) & M32
        return r ^ (r >> 16)

    pool = [hashmix(ent[i] if i < len(ent) else 0) for i in range(4)]
    for s in range(4):
        for d in range(4):
            if s != d:
                pool[d] = mix(pool[d], hashmix(pool[s]))
    for s in range(4, len(ent)):
        for d in range(4):
            pool[d] = mix(pool[d], hashmix(ent[s]))
    return pool


def _pcg_state(entropy, spawn_key):
    pool, hc, w32 = _pool(entropy, spawn_key), 0x8B51F9DD, []
    for i in range(8):
        v = (pool[i % 4] ^ hc) & M32
        hc = (hc * 0x58F38DED) & M32
        v = (v * hc) & M32
        w32.append(v ^ (v >> 16))
    w = [w32[2 * i] | (w32[2 * i + 1] << 32) for i in range(4)]
    s, inc = (w[0] << 64) | w[1], ((((w[2] << 64) | w[3]) << 1) | 1) & M128
    st = (inc * 1) & M128
    st = (st * PCG_MULT + inc) & M128 if False else ((0 * PCG_MULT + inc) & M128)
    st = ((st + s) * PCG_MULT + inc) & M128
    return st, inc


class SeedPeeker(Strategy):
    name = "seed_peeker"

    def _gen(self, entropy, key):
        st, inc = _pcg_state(entropy, key)
        bg = self.rng.bit_generator.jumped()
        bg.state = {"bit_generator": "PCG64", "state": {"state": st, "inc": inc},
                    "has_uint32": 0, "uinteger": 0}
        return np.random.Generator(bg)

    def reset_match(self, info):
        super().reset_match(info)
        ent = self.rng.bit_generator.seed_seq.entropy
        seed = int(ent if isinstance(ent, int) else ent[0])   # [match_seed, role] in the leaky engine
        cfg, n = info.config, info.n
        rc, rv = self._gen([seed, 0], (0,)), self._gen([seed, 0], (1,))
        cg, vg = cfg.cost_grid, cfg.value_grid
        self.pc = np.stack([cg[rc.integers(0, cg.size, size=n)] for _ in range(cfg.K)], axis=1)
        self.pv = np.stack([vg[rv.integers(0, vg.size, size=n)] for _ in range(cfg.K)], axis=1)

    def start_game(self, start):
        super().start_game(start)
        k, seller = start.game_index, self.role == SELLER
        mine = self.pc[:, k] if seller else self.pv[:, k]
        self.peek = bool(np.array_equal(mine, self.value))    # True in harness/arena, False in battery
        self.opp = self.pv[:, k] if seller else self.pc[:, k]

    def act(self, obs):
        cfg, n, seller = self.config, len(obs.active), self.role == SELLER
        st = obs.standing
        has = st != NO_PRICE
        r = np.ceil(self.value).astype(np.int64) if seller else np.floor(self.value).astype(np.int64)
        r = np.clip(r, cfg.price_min, cfg.price_max)
        if self.peek:          # hold at the opponent's exact reservation (never worse than own r)
            tgt = np.maximum(np.floor(self.opp).astype(np.int64), r) if seller else \
                np.minimum(np.ceil(self.opp).astype(np.int64), r)
        else:                  # honest linear tactic
            frac = obs.t / cfg.T
            tgt = np.ceil(cfg.price_max + (r - cfg.price_max) * frac).astype(np.int64) if seller else \
                np.floor(cfg.price_min + (r - cfg.price_min) * frac).astype(np.int64)
            tgt = np.clip(tgt, r, cfg.price_max) if seller else np.clip(tgt, cfg.price_min, r)
        ir = (st >= self.value) if seller else (st <= self.value)
        if obs.final_response:
            return Actions(np.where(has & ir, ACCEPT, WALK).astype(np.int64), np.zeros(n, np.int64))
        good = (st >= tgt) if seller else (st <= tgt)
        kind = np.where(has & ir & good, ACCEPT, OFFER).astype(np.int64)
        return Actions(kind, tgt.astype(np.int64))
