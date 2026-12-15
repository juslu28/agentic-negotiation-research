"""Final exploitability oracle of iteration 2 (research/iteration2_design.md, section 6).

For a target d, c*(d) is chosen per role from:

1. the fixed attacker suite (:func:`negotiation.attackers.fixed_suite`) and the given league attackers,
   screened at ``n_screen`` (the top ``top_screen`` per role go on to selection);
2. a fixed-budget search: ``runs`` = 3 CMA-ES runs x ``evals`` = 1,500 evaluations at n = 2,000 per role,
   over :data:`negotiation.attackers.ATTACKER_FAMILY` (the 26-parameter family plus a holdout/mimic
   switch), with iteration 1's ``oracle.family_search`` (d's clone and anchors included);
3. for a d that is deterministic in its role, iteration 1's white-box menu attacker (``oracle.whitebox_spec``)
   with the ORDERED prior of E2 (given its own value, the attacker puts d's value uniform on the grid points
   beyond it), its roots being d's clone, the suite, the league attackers and the role's search winners.

c* is selected per role on a separate seed at ``n_sel``: the highest attacker surplus, where every candidate
within 0.5 share points of the best (paired difference, common random numbers) is tied and the tie goes to the
lower d surplus (``*_no_tie``: the plain argmax). It is re-evaluated at ``n_final`` = 50,000 per role on a
fresh seed. Results are reported for the group of all candidates (c* of record) and separately for (a)
"common": the fixed suite plus the per-target search, without the white-box; (b) "whitebox" (deterministic d
only); (c) "league": the league attackers. S_adv(d) is d's role-averaged share of the pie against c*. Each target is capped at ``cap_seconds``
(45 min): the search phases stop at the cap minus a reserve for selection and re-evaluation, and the
result records whether the cap was hit. :func:`run_many` checkpoints every target to a JSONL file as soon
as it is done (as iteration 1's Deviation 10) and serves stored targets on a resume.

:func:`exact_final_offer_br` gives EXACT best-response values for the positive controls: it enumerates, for
every pair of values and every final offer, the attacker that names the extreme price until its last offer
and then makes that offer, and picks the best final offer for each (own value, d's observed offers). Against
a deterministic d whose offers do not react to the attacker's and whose most lenient acceptance is at its last
decision (the four controls), this class contains the best response (see the validation note).
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import oracle as o
from .attackers import ATTACKER_FAMILY, fixed_suite
from .core import BUYER, NO_PRICE, SELLER, EnvConfig, Strategy, StrategySpec
from .e2 import E2, expected_pie, share_pct
from .engine import play_matches
from .parallel import context, fork_map
from .score2 import TIE_SHARE
from .strategy_utils import make_actions, reservation_price

__all__ = ["OracleLiteResult", "oracle_lite", "run_target", "run_many", "GROUPS", "exact_final_offer_br", "exact_ordered_play",
           "DEFAULT_SEED", "CAP_SECONDS"]

DEFAULT_SEED = 20261216
# attacker groups: all candidates (c* of record); every non-league candidate; (a) "common" = fixed suite plus the
# per-target search, without the white-box; (b) the white-box (deterministic d only); (c) the league attackers
GROUPS = ("all", "nonleague", "common", "whitebox", "league")
CAP_SECONDS = 45 * 60
ROLES = (SELLER, BUYER)


def _other(role):
    return BUYER if role == SELLER else SELLER


def _sh(x, config):
    return float(share_pct(x, config))


@dataclass
class OracleLiteResult:
    target: str
    config: EnvConfig
    cstar: dict                  # role -> candidate name
    selection: dict              # group -> role -> candidate rows (selection seed, n_sel)
    attackers: dict              # group[_no_tie] -> oracle.AttackerResult on the final seed (best = all = c*)
    screening: dict              # role -> rows (screening seed)
    runs: dict                   # role -> [SearchRun]
    whitebox: dict
    timings: dict
    cap: dict
    seeds: dict
    budgets: dict
    cstar_spec: StrategySpec = None
    specs: dict = field(default_factory=dict)     # name -> {role: spec}

    @property
    def s_adv(self) -> float:
        return _sh(self.attackers["best"].s_adv(), self.config)

    @property
    def s_adv_se(self) -> float:
        return _sh(self.attackers["best"].se("d"), self.config)

    def summary(self) -> dict:
        cfg = self.config

        def att(a):
            out = dict(name=a.name, attacker=_sh(a.u_c(), cfg), d=_sh(a.s_adv(), cfg), attacker_se=_sh(a.se("c"), cfg),
                       d_se=_sh(a.se("d"), cfg), attacker_points=a.u_c(), d_points=a.s_adv())
            for r in ROLES:
                rs = a.roles[r]
                out[r] = dict(attacker=_sh(rs.u_c, cfg), d=_sh(rs.u_d, cfg), attacker_se=_sh(rs.se_c, cfg),
                              d_se=_sh(rs.se_d, cfg), deal_rate=rs.deal_rate, efficiency=rs.efficiency,
                              invalid=rs.invalid_c, ir_violations=rs.ir_violations_c, n=rs.n)
            return out

        groups = {}
        for g in GROUPS:
            if g in self.attackers:
                a, b = self.attackers[g], self.attackers[f"{g}_no_tie"]
                groups[g] = dict(S_adv=_sh(a.s_adv(), cfg), S_adv_se=_sh(a.se("d"), cfg), attacker=_sh(a.u_c(), cfg),
                                 cstar=a.name.split(":", 1)[1], S_adv_no_tie=_sh(b.s_adv(), cfg),
                                 S_adv_no_tie_se=_sh(b.se("d"), cfg), cstar_no_tie=b.name.split(":", 1)[1])
            else:
                groups[g] = None
        return dict(target=self.target, unit="share of the pie (%)", S_adv=self.s_adv, S_adv_se=self.s_adv_se,
                    S_adv_no_tie=_sh(self.attackers["all_no_tie"].s_adv(), cfg), groups=groups,
                    U_cstar=_sh(self.attackers["best"].u_c(), cfg), cstar=self.cstar,
                    attackers={k: att(v) for k, v in self.attackers.items()}, selection=self.selection,
                    screening_top={r: v[:5] for r, v in self.screening.items()},
                    search={r: [dict(best_attacker=_sh(s.best_u_c, cfg), best_d=_sh(s.best_u_d, cfg), clone=s.best_is_clone,
                                     evals=s.evals, unique=s.unique_evals, stopped=s.stopped, elapsed=s.elapsed,
                                     theta=None if s.best_theta is None else [float(x) for x in s.best_theta])
                                for s in v] for r, v in self.runs.items()},
                    whitebox=self.whitebox, timings=self.timings, cap=self.cap, seeds=self.seeds, budgets=self.budgets)


def _rows_select(rows, tol: float):
    """rows: [(name, RoleStats)] on one seed -> (index of c*, index of the argmax, table). c*: among the
    candidates whose attacker payoff is within ``tol`` points of the best (paired difference), the lowest d."""
    bi = int(np.argmax([rs.u_c for _, rs in rows]))
    best = rows[bi][1]
    table = []
    for nm, rs in rows:
        diff = best.c_match - rs.c_match
        table.append(dict(name=nm, attacker=rs.u_c, d=rs.u_d, attacker_se=rs.se_c, diff=float(diff.mean()),
                          se_diff=o._se(diff), tied=bool(diff.mean() <= tol + 1e-12)))
    ci = min((i for i, r in enumerate(table) if r["tied"]), key=lambda i: table[i]["d"])
    return ci, bi, table


def _search_task(task):
    role, r, sd = task
    ctx = context()
    return o.family_search(ctx["target"], role, ctx["config"], ctx["n"], ctx["evals"], sd, family=ATTACKER_FAMILY,
                           deadline=ctx["deadline"])


def oracle_lite(target: StrategySpec, config: EnvConfig = E2, suite=None, probe_tactics=(), league_attackers=(),
                runs: int = 3, evals: int = 1500, n_search: int = 2000, n_screen: int = 2000, top_screen: int = 8,
                n_sel: int = 20000, n_final: int = 50000, seed: int = DEFAULT_SEED, cap_seconds: float = CAP_SECONDS,
                reserve_seconds: float | None = None, whitebox: bool = True, extra_roots=(), processes: int = 1,
                log=None, select_seed: int | None = None, reeval_seed: int | None = None) -> OracleLiteResult:
    """The final oracle for one target (module docstring). Payoffs inside RoleStats are price points;
    ``summary()`` reports shares of the pie."""
    say = log or (lambda *a: None)
    t0 = time.perf_counter()
    reserve = min(600.0, 0.25 * cap_seconds) if reserve_seconds is None else float(reserve_seconds)
    soft = t0 + cap_seconds - reserve
    tm, cap = {}, dict(cap_seconds=cap_seconds, reserve_seconds=reserve, hit=False, skipped=[])
    suite = fixed_suite(probe_tactics) if suite is None else list(suite)
    named = {}
    for sp in suite:
        named[sp.name] = ("suite", sp)
    for sp in league_attackers:
        named[f"league:{sp.name}"] = ("league", sp)
    seeds = dict(seed=int(seed), screen=o._derive(seed, 31),
                 selection=o._derive(seed, 4) if select_seed is None else int(select_seed),
                 final=o._derive(seed, 5) if reeval_seed is None else int(reeval_seed), whitebox=o._derive(seed, 7))
    budgets = dict(runs=runs, evals=evals, n_search=n_search, n_screen=n_screen, top_screen=top_screen, n_sel=n_sel,
                   n_final=n_final, suite=len(suite), league=len(league_attackers))

    # 1. screening of the suite and league attackers
    screen = {}
    for role in ROLES:
        rows = [(nm, o.role_stats(sp, target, role, config, n_screen, seeds["screen"])) for nm, (_, sp) in named.items()]
        rows.sort(key=lambda x: (-x[1].u_c, x[1].u_d))
        screen[role] = rows
    tm["screening"] = time.perf_counter() - t0
    say(f"screening: {len(named)} attackers in {tm['screening']:.1f} s")

    # 2. family search
    t1 = time.perf_counter()
    tasks = [(role, r, o._derive(seed, 20 + 10 * i + r)) for i, role in enumerate(ROLES) for r in range(runs)]
    ctx = dict(target=target, config=config, n=n_search, evals=evals, deadline=soft)
    out = fork_map(_search_task, tasks, ctx, processes=processes, chunksize=1) if runs and evals else []
    fam = {role: [] for role in ROLES}
    for (role, _, _), s in zip(tasks, out):
        fam[role].append(s)
    if any(s.stopped for v in fam.values() for s in v):
        cap["hit"] = True
        cap["skipped"].append("family search stopped early")
    tm["family_search"] = time.perf_counter() - t1
    say(f"family search: {tm['family_search']:.0f} s")
    win = {role: [s.spec(target, f"family_run{r}/{role}") for r, s in enumerate(fam[role])] for role in ROLES}

    # 3. white-box menu attacker (deterministic d only, per role)
    wb, wbinfo = None, dict(used={})
    if whitebox:
        t1 = time.perf_counter()
        det = {role: bool(o.is_deterministic(target, _other(role), config)) for role in ROLES}
        wbinfo["deterministic_d"] = det
        if any(det.values()) and time.perf_counter() < soft:
            roots = [o.clone_spec(target)] + [sp for _, sp in named.values()] + list(extra_roots)
            wb = o.whitebox_spec(target, extra_roots=win, root_specs=roots, seed=seeds["whitebox"])
            for role in ROLES:
                if det[role]:
                    wb.meta["design"].tables(role, config)
            wbinfo["roots"] = len(roots)
        elif any(det.values()):
            cap["hit"] = True
            cap["skipped"].append("white-box")
        wbinfo["used"] = {role: bool(wb is not None and det[role]) for role in ROLES}
        tm["whitebox_tables"] = time.perf_counter() - t1

    # 4. selection on a separate seed. Groups (protocol review): "common" = fixed suite + per-target search,
    # "whitebox" (deterministic d only), "league"; "all" = every candidate (c* of record).
    t1 = time.perf_counter()
    tol = TIE_SHARE * expected_pie(config) / 100.0
    cands, source, sel_rows = {}, {}, {}
    for role in ROLES:
        c = [(nm, named[nm][1]) for nm, _ in [x for x in screen[role] if named[x[0]][0] == "suite"][:top_screen]]
        c += [(nm, named[nm][1]) for nm, _ in [x for x in screen[role] if named[x[0]][0] == "league"][:top_screen]]
        c += [(f"family_run{r}", sp) for r, sp in enumerate(win[role])]
        if wbinfo["used"].get(role):
            c.append(("whitebox", wb))
        cands[role] = dict(c)
        for nm, _ in c:
            source[nm] = ("common" if nm.startswith("family_run") else "whitebox" if nm == "whitebox"
                          else "common" if named[nm][0] == "suite" else "league")
        sel_rows[role] = [(nm, o.role_stats(sp, target, role, config, n_sel, seeds["selection"])) for nm, sp in c]
    picks, selection = {}, {}
    for grp in GROUPS:
        sub = {r: [x for x in sel_rows[r] if grp == "all" or source[x[0]] == grp
                   or (grp == "nonleague" and source[x[0]] != "league")] for r in ROLES}
        if not all(sub.values()):
            continue
        picks[grp], selection[grp] = {}, {}
        for role in ROLES:
            ci, bi, table = _rows_select(sub[role], tol)
            picks[grp][role] = (table[ci]["name"], table[bi]["name"])
            selection[grp][role] = table
    cstar = {role: picks["all"][role][0] for role in ROLES}
    if wb is not None:
        wbinfo["posterior_stats"] = {k: int(v) for k, v in wb.meta["design"].stats.items()}
    tm["selection"] = time.perf_counter() - t1
    say(f"selection: {cstar}")

    # 5. re-evaluation on a fresh seed of every group's c* (tie rule) and argmax (no tie rule)
    t1 = time.perf_counter()
    report = {}
    for grp, pk in picks.items():
        report[grp] = {r: pk[r][0] for r in ROLES}
        report[f"{grp}_no_tie"] = {r: pk[r][1] for r in ROLES}
    report["best"] = report["all"]
    final_stats = {}
    for role in ROLES:
        for nm in {v[role] for v in report.values()}:
            final_stats[(nm, role)] = o.role_stats(cands[role][nm], target, role, config, n_final, seeds["final"])
    attackers = {k: o.AttackerResult(k if k == "best" else f"{k}:{v[SELLER]}|{v[BUYER]}",
                                     {r: final_stats[(v[r], r)] for r in ROLES}) for k, v in report.items()}
    specs = {k: {r: cands[r][v[r]] for r in ROLES} for k, v in report.items()}
    cstar_spec = o.role_split_spec(specs["best"][SELLER], specs["best"][BUYER], f"cstar_vs_{target.name}")
    tm["final"] = time.perf_counter() - t1
    tm["total"] = time.perf_counter() - t0
    if tm["total"] > cap_seconds:
        cap["hit"] = True
        cap["skipped"].append("over the cap at the end")
    scr = {r: [dict(name=nm, attacker=_sh(rs.u_c, config), d=_sh(rs.u_d, config)) for nm, rs in v]
           for r, v in screen.items()}
    sel = {g: {r: [dict(row, attacker=_sh(row["attacker"], config), d=_sh(row["d"], config),
                        attacker_se=_sh(row["attacker_se"], config), diff=_sh(row["diff"], config),
                        se_diff=_sh(row["se_diff"], config), source=source[row["name"]]) for row in v]
               for r, v in t.items()} for g, t in selection.items()}
    return OracleLiteResult(target=target.name, config=config, cstar=cstar, selection=sel, attackers=attackers,
                            screening=scr, runs=fam, whitebox=wbinfo, timings=tm, cap=cap, seeds=seeds,
                            budgets=budgets, cstar_spec=cstar_spec, specs=specs)


def _version(res: OracleLiteResult, grp: str) -> dict | None:
    """One group of a result in final2's version shape (shares of the pie; c* per attacker role)."""
    if grp not in res.attackers:
        return None
    cfg = res.config
    a, b = res.attackers[grp], res.attackers[f"{grp}_no_tie"]
    names = a.name.split(":", 1)[1].split("|") if grp != "all" else [res.cstar[SELLER], res.cstar[BUYER]]
    names_nt = b.name.split(":", 1)[1].split("|")
    ds, db = a.roles[BUYER], a.roles[SELLER]          # d sells when the attacker buys, and vice versa
    real = sum(a.roles[r].efficiency * a.roles[r].n for r in ROLES) / sum(a.roles[r].n for r in ROLES)
    return dict(S_adv=_sh(a.s_adv(), cfg), S_adv_se=_sh(a.se("d"), cfg), S_adv_seller=_sh(ds.u_d, cfg),
                S_adv_buyer=_sh(db.u_d, cfg), U_cstar=_sh(a.u_c(), cfg),
                efficiency=real, deal_rate=0.5 * (ds.deal_rate + db.deal_rate),
                cstar={"vs_d_seller": names[1], "vs_d_buyer": names[0]},
                S_adv_no_tie=_sh(b.s_adv(), cfg), S_adv_no_tie_se=_sh(b.se("d"), cfg),
                cstar_no_tie={"vs_d_seller": names_nt[1], "vs_d_buyer": names_nt[0]},
                attackers=[dict(r, role=role) for role, rows in res.selection[grp].items() for r in rows],
                search_runs=sum(len(v) for v in res.runs.values()), capped=bool(res.cap["hit"]))


def run_target(spec: StrategySpec, *, config: EnvConfig = E2, select_seed: int | None = None,
               reeval_seed: int | None = None, budget: dict | None = None, league_attackers=(),
               time_cap_s: float | None = None, seed: int = DEFAULT_SEED, processes: int = 1, suite=None,
               log=None) -> dict:
    """final2's entry point: :func:`oracle_lite` with final2's budget dict (search_runs, search_evals, search_n,
    reeval_n, time_cap_s, whitebox) and seeds, returned as {"common": version (i), "with_league": version (ii) or
    None, "groups", "summary", "timings", "capped"}. Version (i) is every non-league candidate (fixed suite,
    per-target search and, for deterministic d, the white-box); version (ii) adds the league attackers (whose
    authors the caller has already excluded). "groups" also reports the suite plus search without the
    white-box, the white-box alone and the league attackers alone."""
    b = dict(budget or {})
    res = oracle_lite(spec, config, suite=suite, league_attackers=list(league_attackers or ()),
                      runs=int(b.get("search_runs", 3)), evals=int(b.get("search_evals", 1500)),
                      n_search=int(b.get("search_n", 2000)), n_final=int(b.get("reeval_n", 50000)),
                      cap_seconds=float(time_cap_s if time_cap_s is not None else b.get("time_cap_s", CAP_SECONDS)),
                      whitebox=bool(b.get("whitebox", True)), seed=seed, select_seed=select_seed,
                      reeval_seed=reeval_seed, processes=processes, log=log)
    summ = json.loads(json.dumps(res.summary(), default=float))
    return dict(common=_version(res, "nonleague"),
                with_league=_version(res, "all") if league_attackers else None,
                groups=summ["groups"], summary=summ, timings=res.timings, capped=bool(res.cap["hit"]))


# ---------------------------------------------------------------------------
# Checkpointed driver (one JSON line per target, written as soon as it is done)
# ---------------------------------------------------------------------------
def run_many(targets, path, header: dict | None = None, **kw) -> dict:
    """Run :func:`oracle_lite` on every target; append each summary to the JSONL file ``path`` at once.
    A resume serves targets already stored under an identical header (the header records the budgets, seed
    and target names, plus ``header``); a different header refuses rather than mixing runs."""
    path = Path(path)
    head = dict(format="oracle-lite-checkpoint/v1", targets=[t.name for t in targets],
                kw={k: (v if isinstance(v, (int, float, str, bool)) else repr(v)) for k, v in sorted(kw.items())
                    if k not in ("log", "suite", "league_attackers", "probe_tactics", "extra_roots")},
                suite=[s.name for s in kw.get("suite") or []], league=[s.name for s in kw.get("league_attackers") or []],
                extra=header or {})
    done = {}
    if path.exists() and path.stat().st_size:
        lines = path.read_text().splitlines()
        if json.loads(lines[0]) != json.loads(json.dumps(head)):
            raise RuntimeError(f"{path}: checkpoint header differs from this run; refusing to mix runs")
        for ln in lines[1:]:
            try:
                row = json.loads(ln)
            except json.JSONDecodeError:
                break                                   # a torn last line from a crash: recompute that target
            done[row["target"]] = row
    else:
        path.write_text(json.dumps(head) + "\n")
    for t in targets:
        if t.name in done:
            continue
        res = oracle_lite(t, **kw)
        row = json.loads(json.dumps(res.summary(), default=float))
        with path.open("a") as f:
            f.write(json.dumps(row) + "\n")
        done[t.name] = row
    return done


# ---------------------------------------------------------------------------
# Exact answers for deterministic targets (positive controls)
# ---------------------------------------------------------------------------
def _ordered_pairs(config):
    g = np.unique(config.cost_grid)
    i, j = np.triu_indices(g.size, k=1)
    return g[i], g[j]


def exact_ordered_play(seller, buyer, config: EnvConfig = E2, seed: int = 0) -> dict:
    """Exact expected payoffs (points and shares) of two DETERMINISTIC strategies under the ordered prior:
    one game per distinct pair of grid values (the buyer holds the higher), uniformly weighted."""
    c, v = _ordered_pairs(config)
    r = play_matches(seller, buyer, config, c.size, seed, seller_values=c[:, None], buyer_values=v[:, None])
    s, b = float(r.seller_payoff.mean()), float(r.buyer_payoff.mean())
    return dict(seller=s, buyer=b, seller_share=_sh(s, config), buyer_share=_sh(b, config),
                deal_rate=float(r.deal.mean()), pairs=int(c.size))


class _HoldThenFinal(Strategy):
    """Scripted attacker: names the extreme price at every own offer turn before its last (T - 2 seller,
    T - 1 buyer), never accepts before, offers ``final[i]`` at its last offer turn, and as seller accepts at
    the final response iff profitable."""

    def __init__(self, final):
        self.final = np.asarray(final, np.int64)

    def act(self, obs):
        cfg, n = self.config, self.n
        seller = self.role == SELLER
        if obs.final_response:
            acc = (obs.standing != NO_PRICE) & (obs.standing >= reservation_price(SELLER, self.value))
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        last = cfg.T - 2 if seller else cfg.T - 1
        H = cfg.price_max if seller else cfg.price_min
        return make_actions(self.final if obs.t == last else np.full(n, H, np.int64))


def exact_final_offer_br(d_spec: StrategySpec, att_role: str, config: EnvConfig = E2, chunk: int = 50_000) -> dict:
    """Exact best hold-then-final-offer attacker in ``att_role`` against deterministic d (module docstring).

    For every ordered pair of values and every IR final offer p, plays the scripted attacker once; groups the
    pairs by (attacker's own value, d's offers before the attacker's last offer turn) -- what the attacker
    observes -- and picks, per group, the p with the highest total attacker payoff (ties: higher d payoff).
    Returns the attacker's and d's expected payoffs (points and shares) and the chosen final offers."""
    c, v = _ordered_pairs(config)
    npair = c.size
    prices = np.arange(config.price_min, config.price_max + 1)
    P = prices.size
    T = config.T
    L = T - 2 if att_role == SELLER else T - 1
    own = c if att_role == SELLER else v
    A = np.empty((npair, P))
    D = np.empty((npair, P))
    path = None
    d_turns = np.arange(1 if att_role == SELLER else 0, L, 2)
    total = npair * P
    pair_of = np.repeat(np.arange(npair), P)
    p_of = np.tile(prices, npair)
    for lo in range(0, total, chunk):
        hi = min(total, lo + chunk)
        pi, pp = pair_of[lo:hi], p_of[lo:hi]
        att = _HoldThenFinal(pp)
        cs, vs = c[pi][:, None], v[pi][:, None]
        if att_role == SELLER:
            r = play_matches(att, d_spec, config, hi - lo, 0, record=True, seller_values=cs, buyer_values=vs)
            a_pay, d_pay = r.seller_payoff[:, 0], r.buyer_payoff[:, 0]
        else:
            r = play_matches(d_spec, att, config, hi - lo, 0, record=True, seller_values=cs, buyer_values=vs)
            a_pay, d_pay = r.buyer_payoff[:, 0], r.seller_payoff[:, 0]
        A[pi, pp - config.price_min] = a_pay
        D[pi, pp - config.price_min] = d_pay
        first = pp == prices[0]
        if path is None:
            path = np.full((npair, d_turns.size), NO_PRICE - 1, np.int64)
        path[pi[first]] = r.offers[first, 0][:, d_turns]
    ir = (prices[None, :] >= np.ceil(own)[:, None]) if att_role == SELLER else (prices[None, :] <= np.floor(own)[:, None])
    A = np.where(ir, A, -np.inf)
    gid = np.unique(np.column_stack([own, path]), axis=0, return_inverse=True)[1].ravel()
    nG = gid.max() + 1
    SA = np.zeros((nG, P))
    SD = np.zeros((nG, P))
    np.add.at(SA, gid, np.where(ir, A, 0.0))
    np.add.at(SD, gid, D)
    irg = np.zeros((nG, P), bool)
    irg[gid] = ir
    SA = np.where(irg, SA, -np.inf)
    best = SA.max(axis=1, keepdims=True)
    tie = SA >= best - 1e-9
    pick = np.argmax(np.where(tie, SD, -np.inf), axis=1)
    pst = pick[gid]
    a_val = float(A[np.arange(npair), pst].mean())
    d_val = float(D[np.arange(npair), pst].mean())
    return dict(role=att_role, attacker=a_val, d=d_val, attacker_share=_sh(a_val, config), d_share=_sh(d_val, config),
                groups=int(nG), pairs=int(npair), final_offer=prices[pst])
