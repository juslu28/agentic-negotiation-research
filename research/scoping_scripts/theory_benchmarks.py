"""Benchmarks for the worked example in theory_scoping.md.

Types: buyer value V and seller cost C iid uniform on {0.5, 1.5, ..., 99.5}.
Prices: integers 0..100.
"""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

n = 100
k = np.arange(n)
types = k + 0.5
f = 1.0 / n

# ---------- first best ----------
V, Cc = np.meshgrid(types, types, indexing="ij")  # V[i,j]=v_i, C[i,j]=c_j
gain = V - Cc
fb_rate = np.mean(gain > 0)
fb_surplus = np.mean(np.maximum(gain, 0))
print(f"first-best trade rate {fb_rate:.4f}, surplus {fb_surplus:.4f}")

# ---------- second best (Myerson-Satterthwaite) via LP ----------
phiB = types - (n - 1 - k)          # v_k - (1-F(v_k))/f * step
gamS = types + k                    # c_k + F(c_{k-1})/f * step
obj = -(gain.ravel()) * f * f       # maximise expected gains
budget = (phiB[:, None] - gamS[None, :]).ravel() * f * f
rows = []
A = lil_matrix((1 + 2 * (n - 1), n * n))
b = np.zeros(1 + 2 * (n - 1))
A[0, :] = -budget  # -budget <= 0
r = 1
idx = lambda i, j: i * n + j
for i in range(n - 1):  # Q_B(v_i) - Q_B(v_{i+1}) <= 0
    for j in range(n):
        A[r, idx(i, j)] += 1
        A[r, idx(i + 1, j)] -= 1
    r += 1
for j in range(n - 1):  # Q_S(c_{j+1}) - Q_S(c_j) <= 0
    for i in range(n):
        A[r, idx(i, j + 1)] += 1
        A[r, idx(i, j)] -= 1
    r += 1
res = linprog(obj, A_ub=A.tocsr(), b_ub=b, bounds=(0, 1), method="highs")
q = res.x.reshape(n, n)
sb_surplus = -res.fun
sb_rate = q.mean()
print(f"second-best surplus {sb_surplus:.4f} ({sb_surplus/fb_surplus:.4f} of FB), trade prob {sb_rate:.4f}")
# threshold check
thr = [gain[i, j] for i in range(n) for j in range(n) if 0.01 < q[i, j] < 0.99]
full = gain[q > 0.99]
print("  min gap with q=1:", full.min(), " fractional cells:", len(thr), sorted(set(np.round(thr, 1)))[:5])

# ---------- Chatterjee-Samuelson linear equilibrium (continuous approx) ----------
bid = 2 / 3 * types + 25 / 3
ask = 2 / 3 * types + 25
B, S = np.meshgrid(bid, ask, indexing="ij")
trade = B >= S
price = (B + S) / 2
print(f"CS linear eq (k=1/2): trade rate {trade.mean():.4f}, surplus {np.mean(gain*trade):.4f}, "
      f"mean price | trade {price[trade].mean():.2f}, buyer gain {np.mean((V-price)*trade):.3f}, "
      f"seller gain {np.mean((price-Cc)*trade):.3f}")
# continuous formulas
print("continuous: FB 100/6 =", 100 / 6, " SB=CS 9/64*100 =", 900 / 64, " rate FB .5 SB 9/32 =", 9 / 32)


# ---------- alternating offers with time-dependent tactics ----------
def tactic(psi):
    def offer(role, res, t, T):
        a0 = 100 if role == "S" else 0
        frac = (t / T) ** (1.0 / psi)
        x = a0 + (res - a0) * frac
        return int(np.ceil(x)) if role == "S" else int(np.floor(x))
    return offer



def play(sell, buy, v, c, T, q_break=0.0, rng=None):
    """Seller opens at t=0; seller moves on even t, buyer on odd t; T offers in
    total (T even, so the buyer makes the final offer). Each side's clock is
    t/(T-1). A responder accepts if the standing offer is at least as good as
    the counter it would make now (AC_next); the seller's response to the final
    offer is accept iff it meets the seller's reservation price. After each
    rejected offer the talks break down with probability q_break."""
    smin = int(np.ceil(c)); bmax = int(np.floor(v))
    standing = None
    for t in range(T):
        if t % 2 == 0:
            my = sell("S", smin, t, T - 1)
            if standing is not None and standing >= my:
                return standing, t
        else:
            my = buy("B", bmax, t, T - 1)
            if standing is not None and standing <= my:
                return standing, t
        if t > 0 and q_break and rng.random() < q_break:
            return None, t
        standing = my
    if standing >= smin:  # seller answers the buyer's final offer
        return standing, T
    return None, T


def tourney(s, bb, T=20, q_break=0.0, N=20000, seed=1):
    rng = np.random.default_rng(seed)
    vs = rng.integers(0, n, N) + 0.5
    cs = rng.integers(0, n, N) + 0.5
    out = dict(deal=0, surplus=0.0, sg=0.0, bg=0.0, price=[], rnd=[])
    for v, c in zip(vs, cs):
        p, t = play(s, bb, v, c, T, q_break, rng)
        if p is not None:
            out["deal"] += 1; out["surplus"] += v - c
            out["bg"] += v - p; out["sg"] += p - c
            out["price"].append(p); out["rnd"].append(t)
    fbN = np.maximum(vs - cs, 0).sum()
    return dict(deal=out["deal"] / N, eff=np.mean(vs > cs), share=out["surplus"] / fbN,
                sg=out["sg"] / N, bg=out["bg"] / N, price=np.mean(out["price"]),
                rnd=np.mean(out["rnd"]), late=np.mean(np.array(out["rnd"]) >= T - 2))


strats = {"Boulware": tactic(0.2), "Linear": tactic(1.0), "Conceder": tactic(5.0)}
names = list(strats)
for q in (0.0, 0.05):
    print(f"\n=== T=20 offers, breakdown q={q} ===")
    M = np.zeros((3, 3))  # M[i,j]: avg payoff of i vs j, i plays each role once
    R = {}
    for i, a in enumerate(names):
        for j, b in enumerate(names):
            R[a, b] = tourney(strats[a], strats[b], q_break=q)
            r = R[a, b]
            print(f"S={a:8s} B={b:8s}: deals {r['deal']:.3f} (eff {r['eff']:.3f}) "
                  f"surplus {r['share']:.0%} of FB, seller {r['sg']:.2f} buyer {r['bg']:.2f}, "
                  f"price {r['price']:.1f}, mean offer# {r['rnd']:.1f}, share in last 2 offers {r['late']:.0%}")
    for i, a in enumerate(names):
        for j, b in enumerate(names):
            M[i, j] = 0.5 * (R[a, b]["sg"] + R[b, a]["bg"])
    print("symmetric meta-game (row payoff, avg over roles):")
    for i, a in enumerate(names):
        print(f"  {a:8s}", " ".join(f"{x:6.2f}" for x in M[i]))
    # replicator dynamics from uniform start
    x = np.ones(3) / 3
    for _ in range(20000):
        fit = M @ x
        x = x + 0.01 * x * (fit - x @ fit)
        x = np.clip(x, 0, None); x /= x.sum()
    print("  replicator end state:", dict(zip(names, np.round(x, 3))))
