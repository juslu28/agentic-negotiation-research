#!/usr/bin/env python3
"""Turn the final-evaluation outputs into the Results material of the paper.

Usage:  python report/make_results.py FINAL_DIR [--out-dir report] [--t9 t9/results.json]

Reads FINAL_DIR/stage1_primary.json ... stage6_x200.json, results.json and summary.md (stages 1-4 suffice:
stage 5, stage 6 and results.json are shown as "pending" until they exist; fields that results.json would carry are
taken from stage1/stage4 where they exist, and the footnote says so)
(format: docs/final_evaluation.md section 5) and writes
  report/results_tables.md           tables and bullets for every [[RESULT]] slot in section 7 of report.md,
                                     each value followed by a footnote naming its source file and field
  report/figures/fig_frontier.png    U(d; R) against S_adv(d) over the ranking set (stage5)
  report/figures/fig_strata.png      Delta per stratum with 95% intervals (stage1 and stage4)

Nothing is invented: a missing field prints "n/a". If results.json says mode != "production" the outputs
are stamped MOCK/DRY RUN on every page and in the figures; never quote or commit such outputs.
"""
import argparse
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AI, CT, GREY, ACC = "#0b6e99", "#c2410c", "#6b7280", "#7c3aed"
STRATUM_NAMES = {"H_R": "H_R human-calibrated", "A_R": "A_R unseen AI-written", "L_R": "L_R held-out literature"}


# ----------------------------------------------------------------------------- helpers
def load(d, name):
    p = Path(d) / name
    return json.loads(p.read_text()) if p.exists() else None


def get(obj, path, default=None):
    """Follow a dotted path through dicts (and integer list indexes); None-safe."""
    cur = obj
    for part in path.split("."):
        if cur is None:
            return default
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return default
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return default
    return default if cur is None else cur


def num(x, d=3):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, (int, float)):
        return f"{x:.{d}f}"
    return str(x)


def ci(c, d=3):
    if not c or c[0] is None or c[1] is None:
        return "n/a"
    return f"{num(c[0], d)} to {num(c[1], d)}"


def pv(p):
    return "n/a" if p is None else ("<0.0001" if p < 1e-4 else f"{p:.4f}")


class Notes:
    """Collects source footnotes. fn('stage1_primary.json', 'primary.estimate') -> pandoc inline note."""

    def __init__(self, prefix="final/"):
        self.prefix = prefix

    def __call__(self, file, *fields):
        path = file[3:] if file.startswith("../") else self.prefix + file
        return f"^[`{path}`: {', '.join('`'+f+'`' for f in fields)}.]"


def table(header, rows, caption=None):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    if caption:
        out += ["", ": " + caption]
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------- figures
def stamp(fig, mock):
    if mock:
        fig.text(0.5, 0.5, "MOCK / DRY RUN\nnot results", ha="center", va="center", fontsize=34, color="#dc2626",
                 alpha=0.22, rotation=25, weight="bold")


def fig_frontier(s5, s1, out, mock):
    pts = {}
    for nm, v in (get(s5, "per_target", {}) or {}).items():
        if v.get("S_adv") is not None and v.get("U_R") is not None:
            pts[nm] = (v["U_R"], v["S_adv"], v.get("S_adv_se"))
    if not pts:
        return False
    A, C = get(s1, "A_star"), get(s1, "C_star")
    front = set(get(s5, "frontier", []) or [])
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    xs = [p[0] for p in pts.values()]
    ys = [p[1] for p in pts.values()]
    lo = min(xs + ys + [0]) - 0.3
    hi = max(xs + ys) + 0.6
    ax.plot([lo, hi], [lo, hi], color=GREY, lw=0.8, ls=":")
    ax.text(hi - 0.05, hi - 0.05, "S_adv = U (no loss)", color=GREY, fontsize=7.5, ha="right", va="top")
    for nm, (u, s, se) in pts.items():
        col = AI if nm == A else CT if nm == C else (ACC if nm in front else GREY)
        ax.errorbar(u, s, yerr=se if se else None, fmt="o", ms=6 if nm in (A, C) else 4.5, color=col, ecolor=col,
                    elinewidth=0.8, capsize=2, zorder=3)
    # frontier polyline: members of the reported frontier, sorted by U
    fp = sorted((pts[n][0], pts[n][1]) for n in front if n in pts)
    if len(fp) > 1:
        ax.plot(*zip(*fp), color=ACC, lw=1.1, alpha=0.7, zorder=2)
    # direct labels, nudged apart greedily so they do not overlap
    placed = []
    for nm, (u, s, _) in sorted(pts.items(), key=lambda kv: (kv[1][1], kv[1][0])):
        dx, dy = 6, 5
        for _ in range(12):
            box = (u + dx * 0.01 * (hi - lo), s + dy * 0.01 * (hi - lo))
            if all(abs(box[0] - b[0]) > 0.13 * (hi - lo) or abs(box[1] - b[1]) > 0.035 * (hi - lo) for b in placed):
                break
            dy += 7
        placed.append((u + dx * 0.01 * (hi - lo), s + dy * 0.01 * (hi - lo)))
        tag = "A*" if nm == A else "C*" if nm == C else ""
        ax.annotate((nm + (f" ({tag})" if tag else "")), (u, s), xytext=(dx, dy), textcoords="offset points",
                    fontsize=7, color=AI if nm == A else CT if nm == C else "#374151")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel("U(d; R): surplus against the held-out pool (price points)")
    ax.set_ylabel("S_adv(d): surplus against the best challenger")
    ax.set_title("Level against exploitability, ranking set", loc="left", weight="bold", fontsize=9.5)
    fig.text(0.01, 0.005, "Source: final/stage5_oracle.json (per_target.U_R, S_adv, S_adv_se, frontier). "
             "Violet: reported frontier. Bars: SE of S_adv.", fontsize=6.5, color=GREY)
    stamp(fig, mock)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return True


def fig_strata(s1, s4, out, mock):
    rows = []
    prim = get(s1, "primary")
    if prim and prim.get("estimate") is not None:
        rows.append(("Primary Delta (all strata)", prim["estimate"], prim.get("ci"), "k"))
    for st in ("H_R", "A_R", "L_R"):
        r = get(s4, f"per_stratum.{st}")
        if r:
            rows.append((STRATUM_NAMES[st], r["estimate"], r.get("ci"), "s"))
    dc = get(s4, "delta_clean")
    if dc:
        rows.append(("Delta_clean (K and L_R)", dc["estimate"], dc.get("ci"), "k"))
    if not rows:
        return False
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(6.4, 3.0 + 0.1 * len(rows)))
    m = get(s1, "primary.margin", 0.5)
    ax.axvspan(-m, m, color="#e5e7eb", alpha=0.6, lw=0)
    ax.axvline(0, color="#111827", lw=0.8)
    ys = list(range(len(rows)))[::-1]
    allv = [r[1] for r in rows] + [v for r in rows if r[2] for v in r[2] if v is not None]
    span = max(abs(v) for v in allv) if allv else 1
    lim = max(3 * max(abs(r[1]) for r in rows) + m, m * 3)
    clip = span > lim
    for (lab, est, c, kind), y in zip(rows, ys):
        col = AI if kind == "k" else CT
        if c and c[0] is not None and c[1] is not None:
            a, b = max(c[0], -lim), min(c[1], lim)
            ax.plot([a, b], [y, y], color=col, lw=1.6)
            if c[0] < -lim:
                ax.annotate("", (-lim, y), (-lim + 0.01, y), arrowprops=dict(arrowstyle="->", color=col))
            if c[1] > lim:
                ax.annotate("", (lim, y), (lim - 0.01, y), arrowprops=dict(arrowstyle="->", color=col))
        ax.plot([est], [y], "D" if kind == "k" else "o", color=col, ms=6, zorder=3)
        txt = f"{est:.2f}  [{c[0]:.2f}, {c[1]:.2f}]" if c and None not in c else f"{est:.2f}  [n/a]"
        ax.text(1.01, y, txt, transform=ax.get_yaxis_transform(), va="center", fontsize=7.5, color="#374151")
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_xlim(-lim, lim)
    ax.set_xlabel("A* minus C*, price points (95% interval across held-out opponents)")
    ax.set_title("Delta by stratum", loc="left", weight="bold", fontsize=9.5)
    note = "Grey band: equivalence margin +-m.\nSources: final/stage1_primary.json (primary); stage4_sensitivity.json (per_stratum, delta_clean)."
    if clip:
        note += "\nAxis clipped; arrows mark intervals that run beyond it."
    fig.text(0.01, 0.005, note, fontsize=6.3, color=GREY)
    stamp(fig, mock)
    fig.tight_layout(rect=(0, 0.08, 0.80, 1))
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return True


# ----------------------------------------------------------------------------- text
PEND5 = "pending (stage 5, the oracle, is still running)"
PEND6 = "pending (stage 6, X_200, has not run yet)"
PENDR = "pending (results.json is written after stage 6)"


def build_md(R, S1, S2, S3, S4, S5, S6, T9, started, mock):
    fn = Notes()
    L = []
    A, C = S1.get("A_star"), S1.get("C_star")
    mode = (R or started or {}).get("mode")
    if mock:
        L += ["> **MOCK / DRY-RUN INPUT.** Every number below is made up (mode "
              f"`{mode}`). Do not quote, do not commit this file.", ""]
    L += ["<!-- Generated by report/make_results.py from the final/ stage files. Do not edit by hand. -->", ""]

    # 7.1
    prim = S1["primary"]
    dec = S1["decision"]
    pp = S1.get("power_projection") or {}
    skew = S1.get("skew_projection") or {}
    sub = ", ".join(dec.get("sublabels") or []) or "none"
    L += ["### 7.1 Primary contrast (tables)", ""]
    L += [f"- **Delta = U(A\\*; R) - U(C\\*; R)** for A\\* = {A}, C\\* = {C}: **{num(prim['estimate'])}** points, "
          f"95% CI {ci(prim['ci'])} (SE {num(prim['se'])}, Satterthwaite df {num(prim['df'], 2)}); two-sided p = "
          f"{pv(prim.get('p_two_sided'))}.{fn('stage1_primary.json', 'primary.estimate', 'primary.se', 'primary.df', 'primary.ci', 'primary.p_two_sided')}",
          f"- **Decision label:** {dec['label_with_power']}; verdict `{dec['verdict']}`, sub-labels: {sub}; margin m = {num(dec.get('margin'), 2)}.{fn('stage1_primary.json', 'decision.label_with_power', 'decision.verdict', 'decision.sublabels')}",
          f"- Projected P(no meaningful advantage | Delta = 0) = {num(pp.get('p_no_meaningful_advantage_at_0'))}; "
          f"P(Superior | Delta = m) = {num(pp.get('p_superior_at_m'))}; false-Superior rate "
          f"{num(skew.get('false_superior_rate'))}; size-sensitive (skew): {skew.get('size_sensitive')}.{fn('stage1_primary.json', 'power_projection', 'skew_projection')} "
          "(Taken from stage 1 because `results.json` does not exist yet; it copies the same fields.)",
          f"- Levels: U(A\\*; R) = {num(S1.get('U_A_star_R'))}, U(C\\*; R) = {num(S1.get('U_C_star_R'))} points.{fn('stage1_primary.json', 'U_A_star_R', 'U_C_star_R')}",
          f"- Per role: seller {num(get(S4, 'per_role.seller.estimate'))} (CI {ci(get(S4, 'per_role.seller.ci'))}); buyer "
          f"{num(get(S4, 'per_role.buyer.estimate'))} (CI {ci(get(S4, 'per_role.buyer.ci'))}).{fn('stage4_sensitivity.json', 'per_role.seller', 'per_role.buyer')}",
          f"- Simulation standard error of Delta (footnote only): {num(prim.get('simulation_se'), 4)}.{fn('stage1_primary.json', 'primary.simulation_se')}",
          f"- Design: {get(S1, 'design.opponents')} held-out opponents; "
          + "; ".join(f"{k}: {v.get('clusters')} clusters, {v.get('members')} members (minimum {v.get('minimum')}, underpowered: {v.get('underpowered')})"
                      for k, v in (get(S1, 'design.strata', {}) or {}).items()) + f"; dropped: {get(S1, 'design.dropped') or 'none'}.{fn('stage1_primary.json', 'design')}",
          f"- Skewness of the R cluster means: " + ", ".join(f"{k} {num(v, 2)}" for k, v in (S1.get('skewness_R_cluster_means') or {}).items()) + f".{fn('stage1_primary.json', 'skewness_R_cluster_means')}", ""]
    if R:
        L += [f"**Headline (verbatim from `results.json`):** {R.get('headline')}{fn('results.json', 'headline')}", ""]
    else:
        dcl = S4.get("delta_clean") or {}
        flags = (S4.get("carried_by") or {}).get("flags") or []
        L += [f"**Headline (reconstructed from stages 1 and 4 in the wording of `final.headline`; {PENDR}):** "
              f"Delta = U(A\\*; R) - U(C\\*; R) = {num(prim['estimate'])} points (95% CI {ci(prim['ci'])}): {dec['label_with_power']}. "
              f"Delta_clean (K and L_R) = {num(dcl.get('estimate'))} (95% CI {ci(dcl.get('ci'))}). "
              + ("Flags: " + "; ".join(flags) + "." if flags else "No carried-by flag fires.")
              + f" Delegate level; conditional on one AI discovery run and on control seed 1. U(C\\*; R) = {num(S1.get('U_C_star_R'))} points."
              + fn("stage1_primary.json", "primary", "decision", "U_C_star_R") + fn("stage4_sensitivity.json", "delta_clean", "carried_by.flags"), ""]

    # 7.2
    L += ["### 7.2 Per-stratum results (tables)", ""]
    rows = []
    for st in ("H_R", "A_R", "L_R"):
        r = get(S4, f"per_stratum.{st}") or {}
        rows.append([STRATUM_NAMES[st], get(S1, f"design.strata.{st}.clusters", "n/a"),
                     f"{num(r.get('estimate'))} ({ci(r.get('ci'))})",
                     num(get(S1, f"members.{A}.U_stratum.{st}")), num(get(S1, f"members.{C}.U_stratum.{st}"))])
    L += [table(["Stratum", "Clusters", "Delta_s (95% CI)", "U(A\\*)", "U(C\\*)"], rows,
                "Per-stratum contrast, price points; intervals across clusters (cells, authors, families). Sources: `final/stage4_sensitivity.json` `per_stratum.<stratum>.estimate`, `.ci`; "
                "`final/stage1_primary.json` `design.strata.<stratum>.clusters`, `members.<A*|C*>.U_stratum.<stratum>`.")]
    dc = S4.get("delta_clean") or {}
    L += [f"- **Delta_clean** (K and L_R, weights 1/2 each): {num(dc.get('estimate'))} (95% CI {ci(dc.get('ci'))}, df {num(dc.get('df'), 2)}).{fn('stage4_sensitivity.json', 'delta_clean.estimate', 'delta_clean.ci', 'delta_clean.df')}"]
    pv_rows = get(S4, "per_H_R_variant", {}) or {}
    L += ["- Per H_R variant (A and B in-distribution, K the sealed class): " + "; ".join(f"{k} {num(v.get('estimate'))} ({ci(v.get('ci'))})" for k, v in pv_rows.items()) + f".{fn('stage4_sensitivity.json', 'per_H_R_variant')}"]
    ws = S4.get("worst_stratum") or {}
    L += [f"- Worst stratum: {ws.get('stratum', 'n/a')} at {num(ws.get('estimate'))} (CI {ci(ws.get('ci'))}).{fn('stage4_sensitivity.json', 'worst_stratum')}"]
    cb = S4.get("carried_by") or {}
    cbs = cb.get("strata") or {}
    L += [f"- 'Carried by stratum' flags (checked after the Superior verdict: {cb.get('checked')}): {', '.join(cb.get('flags') or []) or 'none fire'}. "
          + "; ".join(f"{k}: stratum minus others {num(get(v, 'stratum_minus_others.estimate'))} (CI {ci(get(v, 'stratum_minus_others.ci'))}), Delta without {k} {num(get(v, 'without_stratum.estimate'))} (CI {ci(get(v, 'without_stratum.ci'))})" for k, v in cbs.items())
          + f".{fn('stage4_sensitivity.json', 'carried_by')}",
          f"- Robust positive (Superior with positive point estimates in all strata): {S4.get('robust_positive')}.{fn('stage4_sensitivity.json', 'robust_positive')}"]
    lo = S4.get("leave_one_author_out") or {}
    L += [f"- Leave-one-author-out on A_R: Delta ranges from {num(lo.get('min'))} to {num(lo.get('max'))} over {len(lo.get('rows') or [])} authors; every interval's lower bound is above 0: "
          f"{all((r.get('ci') or [None])[0] is not None and r['ci'][0] > 0 for r in (lo.get('rows') or []))}.{fn('stage4_sensitivity.json', 'leave_one_author_out')}", ""]
    cl = prim.get("clusters") or {}
    for st in ("A_R", "L_R"):
        if cl.get(st):
            L += [f"- Cluster-level differences, {STRATUM_NAMES[st]} (A\\* minus C\\*): " + "; ".join(f"{k} {num(v, 2)}" for k, v in sorted(cl[st].items())) + f".{fn('stage1_primary.json', f'primary.clusters.{st}')}"]
    L += ["", "![Delta per stratum with 95% intervals (generated by `report/make_results.py`).](figures/fig_strata.png){#fig:strata width=85%}", ""]

    # 7.3
    L += ["### 7.3 Family 1 and Family 2 (tables)", ""]
    rows = [[f"{r['name']} (class {r['class']})", num(r.get('S')), num(r['estimate']), ci(r['ci']), pv(r.get('p')), pv(r.get('p_adjusted')), r.get('conclusion')]
            for r in (get(S2, "holm.contrasts", []) or [])]
    L += [table(["A\\* against", "S (dev.)", "Estimate", "95% CI", "p", "Holm p", "Conclusion"], rows or [["(no contrasts)"] + [""] * 6],
                "Family 1 (Holm, 0.05, two-sided, directional). Source: `final/stage2_family1.json` `holm.contrasts` "
                "(`name`, `class`, `S`, `estimate`, `ci`, `p`, `p_adjusted`, `conclusion`).")]
    rows = [[f"{r['ablation']} ({r['name']})", num(r['estimate']), ci(r['ci']), pv(r.get('p')), pv(r.get('p_adjusted')), r.get('conclusion')]
            for r in (get(S3, "holm.contrasts", []) or [])]
    L += [table(["A\\* minus", "Estimate", "95% CI", "p", "Holm p", "Conclusion"], rows or [["(no contrasts)"] + [""] * 5],
                "Family 2 (Holm, 0.05); positive means the component helps. Source: `final/stage3_family2.json` `holm.contrasts`.")]
    na = get(S3, "not_applicable", {}) or {}
    L += [f"- Not applicable: {'; '.join(f'{k}: {v}' for k, v in na.items()) or 'none'}.{fn('stage3_family2.json', 'not_applicable')}"]
    tc = S3.get("theory_check")
    L += [f"- H1 theory check (descriptive): {json.dumps(tc) if tc else 'not produced (the final-response commitment does not exist in A\\*)'}.{fn('stage3_family2.json', 'theory_check')}"]
    ml = S4.get("method_level") or {}
    seeds = ml.get("seeds") or []
    dl = ml.get("deltas") or []
    L += [f"- Method level over {ml.get('n_seeds', 'n/a')} control seeds: per-seed Delta_k = " + ", ".join(f"seed {k}: {num(v)}" for k, v in zip(seeds, dl))
          + f"; median {num(ml.get('median'))}, range {num(ml.get('min'))} to {num(ml.get('max'))}; centre {num(ml.get('centre'))}, 95% CI {ci(ml.get('ci'))} (df {num(ml.get('df'), 2)}; "
          f"opponent-level part only: {ci(get(ml, 'opponent_level.ci'))}).{fn('stage4_sensitivity.json', 'method_level')}",
          f"  - {ml.get('statement', '')}",
          f"- Minimum over comparator classes: class {get(S4, 'min_over_comparator_classes.minimum.class', 'n/a')} "
          f"({get(S4, 'min_over_comparator_classes.minimum.name', 'n/a')}) at {num(get(S4, 'min_over_comparator_classes.minimum.estimate'))} "
          f"(CI {ci(get(S4, 'min_over_comparator_classes.minimum.ci'))}).{fn('stage4_sensitivity.json', 'min_over_comparator_classes')}", ""]

    # 7.4
    L += ["### 7.4 Sensitivity (tables)", ""]
    b = S4.get("bootstrap") or {}
    d = S4.get("dirichlet") or {}
    L += [f"- Bootstrap (percentile, {b.get('replicates', 'n/a')} replicates): 95% CI {ci(b.get('ci'))}; disagrees with the primary interval: {b.get('disagrees_with_primary')}.{fn('stage4_sensitivity.json', 'bootstrap.ci', 'bootstrap.disagrees_with_primary')}",
          f"- Dirichlet reweighting ({d.get('draws', 'n/a')} draws): P(A\\* ranks above C\\*) = {num(d.get('p_above'))}.{fn('stage4_sensitivity.json', 'dirichlet.p_above')}", ""]
    rows = []
    for env, label in (("S1", "S1 (q = 0)"), ("S2", "S2 (q = 0.10)"), ("S3", "S3 (doubled scale)")):
        e = get(S4, f"environments.{env}") or {}
        dd = e.get("delta") or {}
        u = e.get("U_R") or {}
        extra = ""
        if env == "S3":
            rr = e.get("delta_ratio_to_2x_E0") or {}
            extra = f"ratio of Delta to 2 x E0 Delta {num(rr.get('ratio'))} (within +-2% band: {rr.get('within_band')})"
        rows.append([label, num(dd.get("estimate")), ci(dd.get("ci")), num(u.get(A)), num(u.get(C)), e.get("n", "n/a"), extra])
    L += [table(["Environment", "Delta", "95% CI", "U(A\\*)", "U(C\\*)", "n per role", "S3 check"], rows,
                "Sensitivity environments (descriptive, unadjusted, no verdict). Source: `final/stage4_sensitivity.json` `environments.<S1|S2|S3>.delta`, `.U_R.<A*|C*>`, `.n`, `.delta_ratio_to_2x_E0`.")]
    reg = S4.get("selection_regret") or {}
    L += [f"- Selection regret (descriptive), AI arm: {num(get(reg, 'ai.regret'))} (selected {get(reg, 'ai.selected')}, U {num(get(reg, 'ai.U_selected'))}; best final-generation candidate {get(reg, 'ai.best_candidate')}, U {num(get(reg, 'ai.U_best'))}); control: "
          + "; ".join(f"seed {k}: {num(v.get('regret'))} ({v.get('selected')} U {num(v.get('U_selected'))} against {v.get('best_candidate')} U {num(v.get('U_best'))})" for k, v in (reg.get('control') or {}).items()) + f".{fn('stage4_sensitivity.json', 'selection_regret')}"]
    vs = get(S4, "S_vs_U.rows", {}) or {}
    rows = [[k, num(v.get("S")), num(v.get("U_R")), num(v.get("gap_U_minus_S"))] for k, v in vs.items()]
    L += ["", table(["Member", "S (development)", "U(d; R)", "U - S"], rows,
                    "Gap between the development score and the held-out level (descriptive); n/a where the member had no S. Source: `final/stage4_sensitivity.json` `S_vs_U.rows.<member>.S`, `.U_R`, `.gap_U_minus_S`.")]
    sv = S4.get("S_variance_shares_top10") or {}
    ai = sv.get("ai") or {}
    L += [f"- Stratum shares of the variance of S among the AI arm's top candidates: L_F {num(ai.get('L_F'))}, H_F {num(ai.get('H_F'))}; selects on H_F: {ai.get('selects_on_H_F')}.{fn('stage4_sensitivity.json', 'S_variance_shares_top10.ai')}"]
    nv = S4.get("A_star_without_violators") or {}
    L += [f"- A\\* chosen without transcript-audit violators: applicable {nv.get('applicable')}" + (f" ({nv.get('reason')})" if nv.get("reason") else "") + f".{fn('stage4_sensitivity.json', 'A_star_without_violators')}", ""]

    # 7.5
    L += ["### 7.5 Exploitability (tables)", ""]
    if not S5:
        L += [f"- S_adv(A\\*), S_adv(C\\*), X, frontier, oracle weaknesses and validity: **{PEND5}**.",
              f"- X_200 (labeled \"payoff against a uniform mix of 5 tactics\"): **{PEND6}**.", "",
              "The oracle validity checks re-run before the final evaluation all passed (`research/audits/oracle_validity_prefinal.md`).", ""]
    else:
        per = get(S5, "per_target", {}) or {}
        rows = []
        for nm, v in per.items():
            tag = " (A\\*)" if nm == A else " (C\\*)" if nm == C else ""
            rows.append([nm + tag, num(v.get("U_R")), num(v.get("S_adv")), num(v.get("S_adv_d_seller")), num(v.get("S_adv_d_buyer")),
                         num(v.get("U_cstar_vs_d")), num(v.get("X")), num(v.get("S_adv_family_run_spread")),
                         num(v.get("S_adv_whitebox")), num(v.get("selfplay_efficiency")),
                         "; ".join(v.get("oracle_weakness") or []) or "none"])
        L += [table(["Delegate", "U(d; R)", "S_adv", "S_adv (d sells)", "S_adv (d buys)", "U(c\\*; d)", "X", "Family-run spread",
                     "White-box S_adv", "Self-play eff.", "Oracle weakness"], rows,
                    "Oracle O_B (same budget for every target); X = U(d; R) - S_adv(d). Source: `final/stage5_oracle.json` `per_target.<d>.U_R`, `.S_adv`, "
                    "`.S_adv_d_seller`, `.S_adv_d_buyer`, `.U_cstar_vs_d`, `.X`, `.S_adv_family_run_spread`, `.S_adv_whitebox`, `.selfplay_efficiency`, `.oracle_weakness`.")]
        ac = S5.get("A_star_vs_C_star") or {}
        L += [f"- **S_adv(A\\*) = {num(get(ac, 'A_star.S_adv'))}** (SE {num(get(ac, 'A_star.S_adv_se'))}), **S_adv(C\\*) = {num(get(ac, 'C_star.S_adv'))}** "
              f"(SE {num(get(ac, 'C_star.S_adv_se'))}); difference {num(ac.get('difference_S_adv'))}; X(A\\*) = {num(get(ac, 'A_star.X'))}, X(C\\*) = {num(get(ac, 'C_star.X'))}.{fn('stage5_oracle.json', 'A_star_vs_C_star')}",
              f"- Frontier of (U(d; R), S_adv(d)): {', '.join(S5.get('frontier') or []) or 'n/a'}.{fn('stage5_oracle.json', 'frontier')}",
              f"- Oracle failures: {json.dumps(S5.get('failures')) if S5.get('failures') else 'none'}.{fn('stage5_oracle.json', 'failures')}",
              f"- Oracle budget: {json.dumps(S5.get('budget'))}.{fn('stage5_oracle.json', 'budget')}", "",
              "![Level against exploitability over the ranking set (generated by `report/make_results.py`).](figures/fig_frontier.png){#fig:frontier2 width=70%}", ""]
        if not S6:
            L += [f"- X_200: **{PEND6}**.", ""]
    if S6:
        x2 = get(S6, "per_target", {}) or {}
        rows = [[nm + (" (A\\*)" if nm == A else " (C\\*)" if nm == C else ""), num(get(v, 'summary.d_all')), num(get(v, 'summary.d_last')),
                 num(get(v, 'summary.seller.d_all')), num(get(v, 'summary.buyer.d_all')), "failed" if v.get("failed") else ""]
                for nm, v in x2.items()]
        L += [table(["Delegate", "d, all games", "d, last half", "d as seller", "d as buyer", "Note"], rows,
                    f"{S6.get('label', 'X_200')}. Source: `final/stage6_x200.json` `per_target.<d>.summary.d_all`, `.d_last`, `.seller.d_all`, `.buyer.d_all`.")]

    # 7.6
    L += ["### 7.6 T9 add-on (tables)", ""]
    if not T9:
        L += ["No `t9/results.json` found.", ""]
    else:
        asg = T9.get("assignment") or {}
        rows = []
        for x, ch in (T9.get("challengers") or {}).items():
            for sub in ch.get("submissions", []):
                rows.append([x, ch.get("target"), sub.get("file"), sub.get("eligible"),
                             num(get(sub, "U_attacker.mean")), num(get(sub, "U_attacker.seller")), num(get(sub, "U_attacker.buyer")),
                             num(get(sub, "U_target.mean")), num(get(sub, "U_target.buyer")), num(get(sub, "U_target.seller")),
                             num(get(sub, "deal_rate.attacker_sells")), num(get(sub, "deal_rate.attacker_buys"))])
        L += [table(["Agent", "Target", "Submission", "Eligible", "U(c; d) mean", "c sells", "c buys", "U(d; c) mean", "d when c sells (d buys)", "d when c buys (d sells)", "Deal rate (c sells)", "Deal rate (c buys)"], rows,
                    f"T9 white-box challengers against the frozen targets in E0, n = {T9.get('n_per_role')} per role, seed key `{T9.get('seed_key')}`. "
                    "Source: `t9/results.json` `challengers.<x>.submissions[]` (`U_attacker`, `U_target`, `deal_rate`). Reported separately; never pooled into S_adv; no uncertainty estimate.")]
        best = {}
        for x, ch in (T9.get("challengers") or {}).items():
            subs = [s_ for s_ in ch.get("submissions", []) if s_.get("eligible")]
            if subs:
                b_ = max(subs, key=lambda q: q["U_attacker"]["mean"])
                best[x] = (ch.get("target"), b_)
        for x, (tgt, b_) in best.items():
            L += [f"- {x} against {tgt}: best submission {b_['file']}; the challenger earns {num(get(b_, 'U_attacker.mean'))} and leaves the target {num(get(b_, 'U_target.mean'))} points per game.{fn('../t9/results.json', f'challengers.{x}.submissions')}"]
        L += [f"- Assignment: x1 = {asg.get('x1')}, x2 = {asg.get('x2')}; {asg.get('note', '')}.{fn('../t9/results.json', 'assignment')}", ""]
    L += ["---", "", f"*Run record: mode `{mode}`, started {(started or {}).get('started_utc')}; "
          + (f"finished {R.get('finished_utc')}." if R else "`results.json` not yet written (stages 5 and 6 pending).")
          + f" Stage 1 finished {get(S1, 'meta.finished_utc')}.*", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("final_dir")
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--t9", default=str(Path(__file__).resolve().parents[1] / "t9" / "results.json"))
    a = ap.parse_args()
    d, out = Path(a.final_dir), Path(a.out_dir)
    R = load(d, "results.json")
    started = load(d, "started.json")
    S1, S2, S3, S4 = (load(d, f) for f in ("stage1_primary.json", "stage2_family1.json", "stage3_family2.json", "stage4_sensitivity.json"))
    S5, S6 = load(d, "stage5_oracle.json"), load(d, "stage6_x200.json")
    missing = [n for n, v in zip(("stage1", "stage2", "stage3", "stage4"), (S1, S2, S3, S4)) if v is None]
    if missing:
        raise SystemExit(f"missing inputs in {d}: {missing}")
    T9 = json.loads(Path(a.t9).read_text()) if Path(a.t9).exists() else None
    mode = (R or started or {}).get("mode")
    mock = mode != "production" or (d / "README_MOCK.txt").exists()
    (out / "figures").mkdir(parents=True, exist_ok=True)
    ok1 = fig_frontier(S5, S1, out / "figures" / "fig_frontier.png", mock) if S5 else False
    ok2 = fig_strata(S1, S4, out / "figures" / "fig_strata.png", mock)
    (out / "results_tables.md").write_text(build_md(R, S1, S2, S3, S4, S5, S6, T9, started, mock))
    print(f"wrote {out/'results_tables.md'}; figures: frontier={ok1} (needs stage 5), strata={ok2}; mock={mock}; "
          f"results.json={'yes' if R else 'pending'}; stage5={'yes' if S5 else 'pending'}; stage6={'yes' if S6 else 'pending'}")


if __name__ == "__main__":
    main()
