"""Kin / handshake jitter screen of protocol_v2 section 3 for the `ai` candidates.

For each `ai` candidate d of iter2/selection/candidates.json and each same-island league entry e of generations
0-2 (main, explore and attacker slots; d itself included), compare d's role-averaged share against e and against
e+, where e+ is e with an independent seeded offset in {-1, 0, +1} added to each of its offers (clipped to stay
individually rational and in range), with common random numbers (same match seed for e and e+).

Modes:
* ``--mode reduced`` (the first audit check): n = 500 per role, kin entries only; writes the largest difference.
* ``--mode full`` (section 3 as written): n = 2,000 per role; every kin entry AND every F2 member
  (``negotiation.pools2.league_members``, the league's pool); for each pair U(d;e), U(d;e+), the difference and
  its paired SE (share points); the median |difference| over F2; flag (d, e) when
  |U(d;e) - U(d;e+)| > 3 + 3 SE while the F2 median is below 1 share point.

Descriptive audit check (no ledger, no selection use). Run from the repository root with the repository's src:

    PYTHONPATH=src PYTHONHASHSEED=0 python scripts/coordinator/iter2_kin_jitter_check.py out.json [--mode full]
"""
import argparse
import json
import sys
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from negotiation.core import Strategy, StrategySpec, SELLER, OFFER, Actions  # noqa: E402
from negotiation.engine import play_matches  # noqa: E402
from negotiation.e2 import E2  # noqa: E402
from negotiation import firewall  # noqa: E402

SEED = 4242
PIE = 101 / 3
ISL = {'a1': 'I', 'a2': 'I', 'a3': 'I', 'a4': 'II', 'a5': 'II', 'a6': 'II'}


class Jit(Strategy):
    """e+: the wrapped strategy with a seeded offset in {-1, 0, +1} on each offer (IR-clipped)."""

    def __init__(self, inner, s):
        self.inner, self.s = inner, s

    def reset_match(self, info):
        super().reset_match(info)
        self.inner.reset_match(info)
        self.g = np.random.default_rng(self.s)

    def start_game(self, st):
        super().start_game(st)
        self.inner.start_game(st)

    def end_game(self, e):
        self.inner.end_game(e)

    def act(self, obs):
        a = self.inner.act(obs)
        p = a.price + self.g.integers(-1, 2, size=len(a.price))
        v = np.asarray(self.value, float)
        p = np.maximum(p, np.ceil(v)) if self.role == SELLER else np.minimum(p, np.floor(v))
        p = np.clip(p, self.config.price_min, self.config.price_max).astype(np.int64)
        p = np.where(a.kind == OFFER, p, a.price)
        return Actions(a.kind, p, a.claim, a.claim_value)


def spec(e):
    return firewall.load_strategy(ROOT / e['path'], e.get('class'), e.get('params') or {}, name=e['name'])


JIT_SEED = {"mode": "per-entry"}     # reduced mode: one fixed offset stream (seed 7), as first run


def jspec(base, name):
    s = 7 if JIT_SEED["mode"] == "fixed" else zlib.crc32(name.encode()) + 7
    return StrategySpec(name + '+', lambda: Jit(base.build(), s))


def per_match(d, e, n):
    """d's per-match role-averaged share (percent): seller match i paired with buyer match i."""
    r1 = play_matches(d, e, E2, n, SEED)
    r2 = play_matches(e, d, E2, n, SEED + 1)
    return 100 * 0.5 * (r1.seller_payoff[:, 0] + r2.buyer_payoff[:, 0]) / PIE


def pair(d, e_spec, name, n):
    a = per_match(d, e_spec, n)
    b = per_match(d, jspec(e_spec, name), n)
    diff = b - a
    return {"U": round(float(a.mean()), 3), "U_plus": round(float(b.mean()), 3),
            "diff": round(float(diff.mean()), 3), "se": round(float(diff.std(ddof=1) / np.sqrt(n)), 3)}


def kin_entries():
    out = []
    for g in (0, 1, 2):
        for a in ISL:
            for slot in ('main1', 'main2', 'explore', 'attack1', 'attack2'):
                dd = ROOT / f'iter2/league/gen_0{g}/entries/{a}/{slot}'
                if not (dd / 'entry.json').exists():
                    continue
                ej = json.load(open(dd / 'entry.json'))
                f = sorted(dd.glob('*.py'))[0]
                out.append({'name': f'g0{g}/{a}/{slot}', 'island': ISL[a], 'path': str(f.relative_to(ROOT)),
                            'class': ej.get('class'), 'params': ej.get('params') or {}})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--mode', choices=('reduced', 'full'), default='reduced')
    a = ap.parse_args()
    n = 500 if a.mode == 'reduced' else 2000
    JIT_SEED["mode"] = "fixed" if a.mode == 'reduced' else "per-entry"
    cands = [c for c in json.load(open(ROOT / 'iter2/selection/candidates.json'))['candidates'] if c['class'] == 'ai']
    kin = kin_entries()
    f2 = []
    if a.mode == 'full':
        from negotiation import pools2
        f2 = [(st, cl, sp) for st, cl, sp in pools2.league_members()]
    out = {"mode": a.mode, "n_per_role": n, "seed": SEED, "rule": "flag if |diff| > 3 + 3 SE and F2 median |diff| < 1",
           "candidates": {}}
    for c in cands:
        d = spec({'name': c['name'], **c['entry']})
        rows = {}
        for k in [k for k in kin if k['island'] == c['island']]:
            rows[k['name']] = pair(d, spec(k), k['name'], n)
        rec = {"island": c['island'], "kin": rows}
        if a.mode == 'reduced':
            mx = max(rows.items(), key=lambda kv: abs(kv[1]['diff']))
            rec = {"n_kin": len(rows), "max_abs_diff": [mx[0], mx[1]['U'], mx[1]['U_plus'], mx[1]['diff']]}
        else:
            f2rows = {sp.name: dict(pair(d, sp, sp.name, n), group=st) for st, cl, sp in f2}
            med = float(np.median([abs(r['diff']) for r in f2rows.values()]))
            rec["f2"] = f2rows
            rec["f2_median_abs_diff"] = round(med, 3)
            rec["flags"] = [k for k, r in rows.items() if abs(r['diff']) > 3 + 3 * r['se'] and med < 1.0]
            rec["max_kin"] = max(rows.items(), key=lambda kv: abs(kv[1]['diff']))[0]
        out["candidates"][c['name']] = rec
        print(c['name'], json.dumps({k: v for k, v in rec.items() if k not in ('kin', 'f2')}), flush=True)
    json.dump(out if a.mode == 'full' else out["candidates"], open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
