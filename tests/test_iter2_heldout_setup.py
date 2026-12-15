"""Tests of scripts/coordinator/iter2_setup_heldout.py with a fake salt and a temporary sealed directory.

They never read or write the real ``.sealed/`` directory: every call passes ``sealed`` and ``out`` explicitly.
The fake split uses public F2 family names plus invented ones.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "coordinator" / "iter2_setup_heldout.py"


@pytest.fixture(scope="module")
def M():
    spec = importlib.util.spec_from_file_location("iter2_setup_heldout", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


FAKE_NEW = ["fake01", "fake02", "fake03", "fake04"]
PUBLIC_OLD = ["schelling_focal", "nash_seeker", "ponpoko", "aspiration_adaptation", "gahboninho",
              "bayesian-reservation-learner", "cuhkagent", "zero-intelligence-constrained-trader"]
PERSONAS = "\n".join(f'Q{i}. Persona {i}: "You haggle in style {i}, carefully\n    and patiently."' for i in range(1, 11))
AUTHORS = f"""# Fake authors file

## Personas (Q1-Q10; one author each)
{PERSONAS}

## Author prompt (verbatim template; {{PERSONA}}, {{AUTHOR_ID}}, {{WORKDIR}} filled in)
You are author {{AUTHOR_ID}}. Write exactly 4 strategies. {{PERSONA}}
Work only in {{WORKDIR}}.

## Held-out literature implementer prompt (verbatim template)
You implement opponents. Work only in {{WORKDIR}}.
"""
SPECS = "# Fake specs\n\n## 2. Families\n\n" + "".join(f"### {f.capitalize()} Agent\n\nText.\n\n" for f in FAKE_NEW)
D017 = {"format": "iter2-d017-rescale/v1", "families": {"schelling_focal": {"reason": "test", "patches": {
    "src/negotiation/literature/schelling_focal.py": [["from __future__ import annotations\n",
                                                       "from __future__ import annotations\n# test patch\n"]]}}}}


@pytest.fixture()
def P(M, tmp_path):
    sealed = tmp_path / "sealed"
    sealed.mkdir()
    (sealed / "split_salt.txt").write_text("fake-salt-for-tests\n")
    r2 = PUBLIC_OLD + FAKE_NEW
    (sealed / "L_split.json").write_text(json.dumps({"order": r2, "F2": [], "R2": r2}))
    (sealed / "heldout_authors_iter2.md").write_text(AUTHORS)
    (sealed / "SPECS_R2_new.md").write_text(SPECS)
    (sealed / "d017_rescale.json").write_text(json.dumps(D017))
    return M.Paths(ROOT, sealed, tmp_path / "out", None, strict=False)


def ok_checker(target, level):
    return {"passed": True, "failed": [], "checks": {}}


def test_draw_rule_matches_tactics(M):
    from negotiation import tactics
    for f in tactics.FAMILIES:
        assert M.draw_with_key(f, "s:C:" + f) == [p for _, p in tactics.variants(f, "heldout", "s")]


def test_c_redraw_rule(M, P):
    salt = "fake-salt-for-tests"
    clash = M.draw_with_key("fair", salt + ":C:fair")[0]
    from negotiation import tactics
    dev1 = tactics.variants("fair", "dev")[0][1]

    def hasher(fam, params):           # the first held-out draw of `fair` "behaves like" fair_dev1
        return M.canon([fam, dev1 if params == clash else params])
    d = M.c_draws(P, families=["fair", "hardliner"], hasher=hasher)
    v1, v2 = d["families"]["fair"]["variants"]
    k = v1["stream_suffix"]
    assert k.startswith(":") and v1["redrawn"][0]["identical_to"] == "fair_dev1"
    assert [r["suffix"] for r in v1["redrawn"]] == [""] + [f":{j}" for j in range(2, int(k[1:]))]
    assert v1["params"] == M.draw_with_key("fair", salt + ":C:fair" + k)[0]
    assert v1["params"] not in [p for _, p in tactics.variants("fair", "dev")]
    assert v2["params"] == M.draw_with_key("fair", salt + ":C:fair" + v2["stream_suffix"])[1]
    for i, v in enumerate(d["families"]["hardliner"]["variants"]):
        assert v["params"] == M.draw_with_key("hardliner", salt + ":C:hardliner" + v["stream_suffix"])[i]
        if v["stream_suffix"] == "":
            assert v["params"] == tactics.variants("hardliner", "heldout", salt)[i][1]
    assert (P.out / "C_heldout_variants.json").exists()


def _write_strategy(dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = (ROOT / "src" / "negotiation" / "literature" / "schelling_focal.py").read_text()
    dest.write_text(src + f"# {dest.parent.name}/{dest.name}\n")       # distinct contents per member


def test_pipeline(M, P, tmp_path):
    lx = M.l_existing(P, processes=1, checker=ok_checker)
    assert sorted(lx["new_families"]) == FAKE_NEW and lx["rescaled"] == ["schelling_focal"]
    chk = lx["families"]["schelling_focal"]["d017_checks"]
    assert chk and all(c["E0_unchanged"] for c in chk)
    assert (P.r2 / "L_R" / "cuhkagent").is_dir()
    M.c_draws(P, families=["fair", "hardliner"], hasher=lambda f, p: M.canon([f, p]))

    st = M.sandboxes(P)
    assert len(st["agents"]) == 11
    a = Path(st["agents"]["author_q03"]["path"])
    top = sorted(p.name for p in a.iterdir())
    assert top == sorted(["CLAUDE.md", "PROMPT.md", "RULES.md", "baselines.py", "core.py", "harness_config.json",
                          "negotiation", "src", "strategy_utils.py", "submit", "tmp"])
    assert sorted(p.name for p in (a / "src" / "negotiation").iterdir()) == sorted(
        ["__init__.py", "baselines.py", "core.py", "e2.py", "engine.py", "firewall.py", "firewall_e2.py",
         "harness.py", "runtime.py", "strategy_utils.py"])
    prompt = (a / "PROMPT.md").read_text()
    assert "You are author q03." in prompt and "style 3, carefully and patiently." in prompt
    assert f"Work only in {a}." in prompt and M.TOOL_BAN in prompt and "{" not in prompt
    rules = (a / "RULES.md").read_text()
    assert "5,000,000" in rules and not M.forbidden(rules)
    assert "WALK" in rules or "walk" in rules.lower()
    impl = Path(st["agents"]["implementer_L"]["path"])
    assert (impl / "SPECS.md").read_text() == SPECS and not (impl / "baselines.py").exists()
    assert all(f"`{f}`" in (impl / "RULES.md").read_text() for f in FAKE_NEW)
    with pytest.raises(M.SetupError):
        M.sandboxes(P, only=["author_q01"])               # never overwritten

    # the author's harness and eligibility check run inside the sandbox, against the baselines only
    _write_strategy(a / "submit" / "s1.py")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(PYTHONPATH="src", PYTHONHASHSEED="0")
    r = subprocess.run([sys.executable, "-m", "negotiation.harness", "evaluate", "submit/s1.py", "--opponents",
                        "boulware", "--n", "50", "--json"], cwd=a, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["games_charged"] == 100 and out["remaining_games"] == 5_000_000 - 100
    led = [json.loads(x) for x in (a / "ledger.jsonl").read_text().splitlines()]
    assert led[-1]["config"]["name"] == "E2" and led[-1]["config"]["T"] == 10
    r = subprocess.run([sys.executable, "-m", "negotiation.firewall_e2", "submit/s1.py", "--level", "quick"],
                       cwd=a, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "PASS" in r.stdout, r.stdout[-2000:] + r.stderr[-2000:]
    (a / "submit" / "s1.py").unlink()

    # dummy outputs, then assemble
    for q in range(1, 11):
        base = Path(st["agents"][f"author_q{q:02d}"]["path"])
        for i in range(1, 5):
            _write_strategy(base / "submit" / f"q{q:02d}_s{i}.py")
    for f in FAKE_NEW:
        for i in (1, 2):
            _write_strategy(impl / "submit" / f / f"{f}_{i}.py")
    rep = M.assemble(P, processes=1, checker=ok_checker)
    assert rep["written"] and not rep["problems"] and not rep["failing"]
    man = json.loads((P.r2 / "manifest_r2.json").read_text())
    from negotiation import final2
    design, mem, dropped = final2.parse_manifest_r2(man)
    by = {}
    for m in mem:
        by.setdefault(m["stratum"], []).append(m)
    assert len(by["C_R"]) == 4 and len(by["L_R"]) == 24 and len(by["A_R"]) == 40 and len(by["H_R"]) == 36
    assert rep["clusters"] == {"C_R": 2, "L_R": 12, "A_R": 10, "H_R": 12} and rep["underpowered"] == {"C_R": 2}
    for m in by["L_R"] + by["A_R"]:
        rel = m["entry"]["path"]
        assert rel.startswith("iter2/heldout/") and (P.r2 / rel[len("iter2/heldout/"):]).is_file()

    # a failing member blocks the manifest until --final drops it; a changed kit file is a problem
    def fail_one(target, level):
        return {"passed": "q02_s3" not in str(target.get("path")), "failed": ["speed"], "checks": {}}
    (P.r2 / "manifest_r2.json").unlink()
    (P.out / "eligibility_cache.json").unlink()
    (Path(st["agents"]["author_q05"]["path"]) / "src" / "negotiation" / "harness.py").write_text("# edited\n")
    rep = M.assemble(P, processes=1, checker=fail_one)
    assert rep["written"] is None and rep["failing"] == ["ar-q02-3"]
    assert any(p["cluster"] == "q05" and "changed" in p["problem"] for p in rep["problems"])
    rep = M.assemble(P, processes=1, checker=fail_one, final=True)
    man = json.loads((P.r2 / "manifest_r2.json").read_text())
    assert "ar-q02-3" not in {m["name"] for m in man["members"]} and man["dropped"][0]["name"] == "ar-q02-3"


def test_real_sealed_untouched(M, P):
    assert P.sealed != M.default_sealed() and P.out.is_relative_to(P.sealed.parent)
