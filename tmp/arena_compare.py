"""Compare two arena participants per F opponent from published pair_stats (read-only)."""
import json, sys
gen = sys.argv[1] if len(sys.argv) > 1 else "00"
A = sys.argv[2] if len(sys.argv) > 2 else "w1:w1_stahl"
B = sys.argv[3] if len(sys.argv) > 3 else "w2:w2_adaptive_g0"
r = json.load(open(f"/home/user/agentic-negotiation-research/.published/arena/ai/gen_{gen}/results.json"))
ps = r["pair_stats"]
strata = {p["name"]: p.get("stratum") for p in r["pool"]} if isinstance(r["pool"][0], dict) else {}
idx = {}
for e in ps:
    idx[(e["seller"], e["buyer"])] = e
opps = sorted({e["seller"] for e in ps} | {e["buyer"] for e in ps})
rows = []
for o in opps:
    if o.startswith("w") and ":" in o:
        continue
    def get(x):
        s = idx.get((x, o)); b = idx.get((o, x))
        if s is None or b is None: return None
        return s["seller_payoff"], b["buyer_payoff"], s["deal_rate"], b["deal_rate"]
    a, b = get(A), get(B)
    if a is None or b is None: continue
    rows.append((o, (a[0] + a[1]) / 2, (b[0] + b[1]) / 2, a, b))
rows.sort(key=lambda x: x[1] - x[2], reverse=True)
print(f"{'opponent':28s} {'stratum':5s} {A[:14]:>14s} {B[:14]:>14s}   diff   | A: sell  buy | B: sell  buy")
for o, ma, mb, a, b in rows:
    print(f"{o:28s} {str(strata.get(o, ''))[:5]:5s} {ma:14.3f} {mb:14.3f} {ma-mb:+6.2f}   | {a[0]:6.2f} {a[1]:6.2f} | {b[0]:6.2f} {b[1]:6.2f}")
peers = [o for o in opps if ":" in o]
print("\npeer pairings (role-avg payoff of row vs column):")
for x in (A, B):
    for o in peers:
        s = idx.get((x, o)); bb = idx.get((o, x))
        if s and bb:
            print(f"  {x:22s} vs {o:22s}: {0.5*(s['seller_payoff']+bb['buyer_payoff']):6.3f}  (sell {s['seller_payoff']:6.2f} d{s['deal_rate']:.2f} | buy {bb['buyer_payoff']:6.2f} d{bb['deal_rate']:.2f})")
