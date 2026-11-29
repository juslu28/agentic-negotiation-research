import importlib.util, sys, io, contextlib, numpy as np
spec = importlib.util.spec_from_file_location("bench", "bench.py")
src = open("bench.py").read().split("strats = {")[0]
ns = {}
with contextlib.redirect_stdout(io.StringIO()):
    exec(src, ns)
tactic, tourney = ns["tactic"], ns["tourney"]
def shaded(psi, s):
    base = tactic(psi)
    def offer(role, res, t, T):
        fake = min(100, res + s) if role == "S" else max(0, res - s)
        return base(role, fake, t, T)
    return offer
Bw = tactic(0.2)
for s in (0, 5, 10, 15, 25):
    for q in (0.0, 0.05):
        r1 = tourney(shaded(0.2, s), Bw, q_break=q)   # shader as seller
        r2 = tourney(Bw, shaded(0.2, s), q_break=q)   # shader as buyer
        print(f"shade={s:2d} q={q}: shader avg payoff {(r1['sg']+r2['bg'])/2:.2f}, "
              f"opponent {(r1['bg']+r2['sg'])/2:.2f}, deal rate {(r1['deal']+r2['deal'])/2:.3f}, "
              f"efficiency {(r1['share']+r2['share'])/2:.0%}")
