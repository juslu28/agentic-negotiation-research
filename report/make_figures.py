"""Figures for the paper, drawn from committed files only (run from anywhere).

Inputs (all committed):
  arena/ai/gen_XX/leader_rescore.json   AI-arm leader and its S at n = 20,000 per generation
  arena/ai/gen_XX/challenger_round.json O_dev result for the leader (X_dev)
  control/seed-K/gen_XX/summary.json    control arm: best search-time S per generation (n = 500 per evaluation)
  selection/selection.json              S at n = 20,000 of A* and the control winners (selection seed)
Outputs: report/figures/fig_arena_s.png (+ .svg)

Final-result figures are added when final/ exists (see the [[RESULT]] markers in report.md).
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
GENS = range(5)
AI, CT, GREY = "#0b6e99", "#c2410c", "#6b7280"


def load(p):
    return json.loads((ROOT / p).read_text())


rescore = [load(f"arena/ai/gen_{g:02d}/leader_rescore.json") for g in GENS]
chal = [load(f"arena/ai/gen_{g:02d}/challenger_round.json") for g in GENS]
ai_s = [r["leader"]["S"] for r in rescore]
ai_arena = [r["top_arena_S"] for r in rescore]
ctl = {k: [load(f"control/seed-{k}/gen_{g:02d}/summary.json")["leader"]["S_eval"] for g in GENS] for k in range(1, 6)}
sel = load("selection/selection.json")
a_star, c_star = sel["A_star"]["top_S"], sel["C_star"]["top_S"]
u_leader = [c["odev_u_leader"] for c in chal]

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlesize": 9.5, "axes.titleweight": "bold", "figure.dpi": 150})
fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.6, 3.5), gridspec_kw={"width_ratios": [1.35, 1]})

for k, v in ctl.items():
    ax.plot(list(GENS), v, color=CT, alpha=0.30, lw=1, marker="o", ms=2.5)
mean_ctl = [sum(ctl[k][g] for k in ctl) / 5 for g in GENS]
ax.plot(list(GENS), mean_ctl, color=CT, lw=2, marker="o", ms=4)
ax.plot(list(GENS), ai_arena, color=AI, lw=1.2, ls="--", marker="s", ms=3, alpha=0.8)
ax.plot(list(GENS), ai_s, color=AI, lw=2, marker="o", ms=4)
ax.scatter([4.18], [a_star], color=AI, marker="D", s=34, zorder=5, clip_on=False)
ax.scatter([4.18], [c_star], color=CT, marker="D", s=34, zorder=5, clip_on=False)
ax.annotate("AI leader, n = 20,000 (solid);\narena top, n = 5,000 (dashed)", (1.0, ai_s[1]), xytext=(0.0, 8.25), color=AI,
            fontsize=8, arrowprops=dict(arrowstyle="-", color=AI, lw=0.6))
ax.annotate("Control, 5 replicates (thin),\nmean (thick); search-time n = 500", (1.0, mean_ctl[1]), xytext=(0.9, 5.0),
            color=CT, fontsize=8, arrowprops=dict(arrowstyle="-", color=CT, lw=0.6))
ax.annotate(f"A* {a_star:.2f}", (4.18, a_star), xytext=(4.3, a_star + 0.03), color=AI, fontsize=8, va="center")
ax.annotate(f"C* {c_star:.2f}", (4.18, c_star), xytext=(4.3, c_star - 0.22), color=CT, fontsize=8, va="center")
ax.set_xlim(-0.2, 5.0); ax.set_ylim(4.6, 8.75)
ax.set_xticks(list(GENS)); ax.set_xlabel("generation")
ax.set_ylabel("selection score S (price points)")
ax.set_title("A. Selection score S on pool F", loc="left")

xs = list(GENS)
bx.plot(xs, ai_s, color=AI, lw=2, marker="o", ms=4)
bx.plot(xs, u_leader, color=GREY, lw=2, marker="o", ms=4)
bx.fill_between(xs, u_leader, ai_s, color=GREY, alpha=0.12, lw=0)
bx.annotate("leader's S", (3, ai_s[3]), xytext=(2.1, 8.6), color=AI, fontsize=8, arrowprops=dict(arrowstyle="-", color=AI, lw=0.6))
bx.annotate("leader's surplus against the\nO_dev challenger, U(leader; c*)", (3, u_leader[3]), xytext=(0.2, 0.9), color="#374151",
            fontsize=8, arrowprops=dict(arrowstyle="-", color=GREY, lw=0.6))
bx.text(4.05, (ai_s[4] + u_leader[4]) / 2, "X_dev", color="#374151", fontsize=8, va="center")
bx.set_xlim(-0.2, 4.7); bx.set_ylim(0, 9.2); bx.set_xticks(xs); bx.set_xlabel("generation")
bx.set_ylabel("surplus (price points)")
bx.set_title("B. Leader against its O_dev challenger", loc="left")

fig.text(0.01, 0.005, "Sources: arena/ai/gen_*/leader_rescore.json and challenger_round.json; control/seed-*/gen_*/summary.json;\n"
         "selection/selection.json. Curves use different seeds and n; the diamonds are the selection scores (n = 20,000).",
         fontsize=6.3, color=GREY)
fig.tight_layout(rect=(0, 0.07, 1, 1))
fig.savefig(OUT / "fig_arena_s.png", dpi=200)
fig.savefig(OUT / "fig_arena_s.svg")
print("wrote", OUT / "fig_arena_s.png")
