"""Lay versions of the research figures for HaggleLab's study page (app/img/research/).

Plotting only: reads the finished analysis output iter2/analysis/final_report.json (written by
scripts/iter2/final_analysis.py from the one-time final test) and the frozen ranking set
iter2/freeze/ranking_set.json, both read-only. Nothing is simulated or evaluated here.
Labels use the site's plain names (app/data/strategy_names_v2.json via the report's "plain" field) and its
glossary: share of the pie, worst-case share, test opponents, computer tuning, design cycle.
Run: python scripts/site/site_figures.py
"""
from __future__ import annotations

import json
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "app" / "img" / "research"
REP = json.loads((ROOT / "iter2" / "analysis" / "final_report.json").read_text())
RS = json.loads((ROOT / "iter2" / "freeze" / "ranking_set.json").read_text())
ROLES = RS["roles"]
A, C = ROLES["A_star"], ROLES["C_star"]
ROWS = {r["code"]: r for r in REP["master_table"]}
GROUPS = ("C_R", "L_R", "A_R", "H_R")
GROUP_NAME = {"C_R": "Common\ntactics", "L_R": "Published\nprograms", "A_R": "Written by other\nAI agents",
              "H_R": "Models of human\nhagglers (not people)"}
COL = {"ai": "#257de0", "control": "#f47230", "derived": "#00b894", "other": "#8a8a8a"}
KIND = {"ai": "Designed by AI agents", "control": "Computer tuning (each run's winner)",
        "derived": "Versions of the AI agents' pick made by the study", "other": "Other strategies (theory, tactics, published, short rules)"}
INK, GREY, DPI = "#191919", "#555555", 160


def kind(code: str) -> str:
    k = ROWS[code]["class"]
    return k if k in ("ai", "control", "derived") else "other"


def name(code: str) -> str:
    return ROWS[code]["plain"]


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.25, lw=0.6)
    ax.tick_params(labelsize=9)


def save(fig, fn):
    fig.tight_layout()
    fig.savefig(OUT / fn, dpi=DPI)
    w, h = fig.get_size_inches() * DPI
    plt.close(fig)
    print(f"{fn}: {int(round(w))} x {int(round(h))}")


def fig_frontier():
    fig, ax = plt.subplots(figsize=(9, 6.4))
    shown = [c for c in ROWS if c != "never_trade"]
    for k in ("ai", "control", "derived", "other"):
        cs = [c for c in shown if kind(c) == k]
        ax.scatter([ROWS[c]["U_R2"] for c in cs], [ROWS[c]["S_adv_i"] for c in cs], s=52, c=COL[k], label=KIND[k],
                   edgecolor="white", lw=1.2, zorder=3)
    marks = {C: "the computer-tuned pick", A: "the AI agents' pick"}
    for c, (dx, dy, ha) in {C: (-12, 8, "right"), A: (-26, -30, "right"), ROLES["island_champions"]["I"]: (20, -15, "left"),
                            "pocket_pocket_seed_3": (-30, 2, "right")}.items():
        lab = name(c) + (f" ({marks[c]})" if c in marks else "")
        # a thin leader line ties each label to its own point (several points sit close together)
        ax.annotate(lab, (ROWS[c]["U_R2"], ROWS[c]["S_adv_i"]), xytext=(dx, dy), textcoords="offset points",
                    fontsize=8.5, color=GREY, ha=ha, va="center",
                    arrowprops=dict(arrowstyle="-", color=GREY, lw=0.7, shrinkA=2, shrinkB=4))
    ax.set_xlabel("Share of the pie against the test opponents (%)")
    ax.set_ylabel("Worst-case share: kept against an opponent built to beat it (%)")
    ax.set_title("Each finalist: share of the pie and worst-case share (top right is best on both)\n"
                 "Never Trade, at 0 and 0, is not shown", fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    style(ax)
    save(fig, "final_frontier.png")


def fig_deltas():
    per = REP["why_A_lost"]["per_opponent"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6), sharey=True)
    for ax, key, ttl in zip(axes, ("delta_seller", "delta_buyer"), ("As a seller", "As a buyer")):
        for i, g in enumerate(GROUPS):
            ys = [r[key] for r in per if r["stratum"] == g]
            ax.scatter(np.full(len(ys), i) + np.linspace(-0.25, 0.25, len(ys)), ys, s=16, c=COL["ai"], alpha=0.75,
                       edgecolor="none")
            ax.hlines(np.mean(ys), i - 0.32, i + 0.32, color=INK, lw=2)
        ax.axhline(0, color=GREY, lw=0.8)
        ax.set_xticks(range(len(GROUPS)), [GROUP_NAME[g] for g in GROUPS], fontsize=8)
        ax.set_title(ttl, fontsize=10)
        style(ax)
    axes[0].set_ylabel("AI agents' pick minus computer-tuned pick\n(points of share of the pie)")
    fig.suptitle("The AI agents' pick against the computer-tuned pick, one dot per test opponent (bar: group average;\n"
                 "below zero, the AI agents' pick kept less). Looked at after the results were in.", fontsize=10)
    save(fig, "final_deltas.png")


def fig_population():
    ag, cw = list(ROLES["agent_best"].values()), list(ROLES["control_winners"].values())
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.4))
    for ax, key, lab in zip(axes, ("U_R2", "S_adv_i"), ("Share of the pie against the test opponents (%)", "Worst-case share (%)")):
        for i, (cs, col) in enumerate(((ag, COL["ai"]), (cw, COL["control"]))):
            ys = [ROWS[c][key] for c in cs]
            ax.scatter(np.full(len(ys), i) + np.linspace(-0.12, 0.12, len(ys)), ys, s=52, c=col, edgecolor="white", lw=1.2)
            ax.hlines(st.median(ys), i - 0.25, i + 0.25, color=INK, lw=2)
        ax.annotate("the computer-tuned pick", (1.12, ROWS[C][key]), xytext=(6, 0), textcoords="offset points", fontsize=8, color=GREY)
        ax.set_xticks([0, 1], [f"Each AI agent's\nbest ({len(ag)})", f"Each computer-tuning\nrun's winner ({len(cw)})"], fontsize=8.5)
        ax.set_xlim(-0.6, 1.9)
        ax.set_ylabel(lab, fontsize=9)
        style(ax)
    fig.suptitle("Every AI agent's best strategy against every computer-tuning run's winner (bar: median)", fontsize=10)
    save(fig, "final_population.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fig_frontier()
    fig_deltas()
    fig_population()
