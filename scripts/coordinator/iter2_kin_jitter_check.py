"""Auditor's small kin/handshake jitter check (protocol_v2 section 3 screen, reduced: n = 500 per role, one seed).

For each `ai` candidate d of iter2/selection/candidates.json and each same-island league entry e of generations
0-2 (main, explore and attacker slots), compares d's role-averaged share against e and against e+, where e+ is e
with an independent seeded offset in {-1, 0, +1} added to each of its offers (clipped to stay individually
rational). Descriptive audit check only (no ledger, no selection use).

    PYTHONHASHSEED=0 python scripts/coordinator/iter2_kin_jitter_check.py out.json
"""
import json, sys
import numpy as np
from pathlib import Path
from negotiation.core import Strategy, StrategySpec, SELLER, OFFER, Actions
from negotiation.engine import play_matches
from negotiation.e2 import E2
from negotiation import firewall
ROOT = Path('/home/user/agentic-negotiation-research')
N, SEED = 500, 4242
PIE = 101/3

class Jit(Strategy):
    def __init__(self, inner, s): self.inner, self.s = inner, s
    def reset_match(self, info):
        super().reset_match(info); self.inner.reset_match(info); self.g = np.random.default_rng(self.s)
    def start_game(self, st):
        super().start_game(st); self.inner.start_game(st)
    def end_game(self, e): self.inner.end_game(e)
    def act(self, obs):
        a = self.inner.act(obs)
        off = self.g.integers(-1, 2, size=len(a.price))
        p = a.price + off
        v = np.asarray(self.value, float)
        p = np.maximum(p, np.ceil(v)) if self.role == SELLER else np.minimum(p, np.floor(v))
        p = np.clip(p, self.config.price_min, self.config.price_max).astype(np.int64)
        p = np.where(a.kind == OFFER, p, a.price)
        return Actions(a.kind, p, a.claim, a.claim_value)

def spec(e):
    return firewall.load_strategy(ROOT / e['path'], e.get('class'), e.get('params') or {}, name=e['name'])

def share(d, e):
    """d's role-averaged share of the pie (percent) against e; common random numbers across e and e+."""
    r1 = play_matches(d, e, E2, N, SEED); r2 = play_matches(e, d, E2, N, SEED + 1)
    return 100 * 0.5 * (r1.seller_payoff.mean() + r2.buyer_payoff.mean()) / PIE

def jspec(e, s):
    base = spec(e)
    return StrategySpec(e['name'] + '+', lambda: Jit(base.build(), s))

cands = json.load(open(ROOT / 'iter2/selection/candidates.json'))['candidates'][:12]
isl = {'a1': 'I', 'a2': 'I', 'a3': 'I', 'a4': 'II', 'a5': 'II', 'a6': 'II'}
kin = []
for g in (0, 1, 2):
    for a in isl:
        for slot in ('main1', 'main2', 'explore', 'attack1', 'attack2'):
            dd = ROOT / f'iter2/league/gen_0{g}/entries/{a}/{slot}'
            if not (dd / 'entry.json').exists(): continue
            ej = json.load(open(dd / 'entry.json'))
            f = [p for p in dd.glob('*.py')][0]
            kin.append({'name': f'g0{g}/{a}/{slot}', 'island': isl[a], 'path': str(f.relative_to(ROOT)),
                        'class': ej.get('class'), 'params': ej.get('params') or {}})
out = {}
for c in cands:
    d = spec({'name': c['name'], **c['entry']})
    rows = []
    for k in [k for k in kin if k['island'] == c['island']]:
        e = spec(k); u0 = share(d, e); u1 = share(d, jspec(k, 7))
        rows.append((k['name'], round(u0, 2), round(u1, 2), round(u1 - u0, 2)))
    mx = max(rows, key=lambda r: abs(r[3]))
    out[c['name']] = {'n_kin': len(rows), 'max_abs_diff': mx}
    print(c['name'], len(rows), 'max |U(d;e)-U(d;e+)| =', mx, flush=True)
json.dump(out, open(sys.argv[1], 'w'), indent=1)
