"""Reveal of the iteration-2 held-out pool R2 (protocol v2 section 8.3 step 5). Run once, after Manifest 1.

Copies `.sealed/iter2/heldout/r2/` to `iter2/heldout/`, publishes the split salt, the family list, the sealed
author prompts and the new-family specifications under `iter2/heldout/reveal/`, verifies each against the hash
committed before discovery, and recomputes the literature split from the salt.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEALED = ROOT / ".sealed" / "iter2"
OUT = ROOT / "iter2" / "heldout"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    if not (ROOT / "iter2" / "freeze" / "manifest.json").exists():
        sys.exit("Manifest 1 does not exist: no reveal before the freeze")
    if OUT.exists():
        sys.exit(f"{OUT} exists: the reveal has already run")
    shutil.copytree(SEALED / "heldout" / "r2", OUT)
    rv = OUT / "reveal"
    rv.mkdir()
    for f in ("split_salt.txt", "L_families.json", "L_split.json", "heldout_authors_iter2.md", "SPECS_R2_new.md",
              "d017_rescale.json"):
        shutil.copy(SEALED / f, rv / f)
    pub_h = json.loads((ROOT / "iter2" / "heldout_public.json").read_text())
    pub_l = json.loads((ROOT / "iter2" / "pools" / "L_split_public.json").read_text())
    checks = {}
    checks["author_prompts_sha256"] = sha((rv / "heldout_authors_iter2.md").read_bytes()) == pub_h["heldout_authors_iter2_md_sha256"]
    checks["new_family_specs_sha256"] = sha((rv / "SPECS_R2_new.md").read_bytes()) == pub_h["SPECS_R2_new_md_sha256"]
    salt_raw = (rv / "split_salt.txt").read_bytes()
    salt = salt_raw.decode().strip()
    checks["salt_sha256"] = pub_l["salt_sha256"] in (sha(salt_raw), sha(salt.encode()))
    fam_raw = (rv / "L_families.json").read_bytes()
    fams = json.loads(fam_raw)
    fam_list = fams["families"] if isinstance(fams, dict) else fams
    fam_names = [f if isinstance(f, str) else f.get("family", f.get("name")) for f in fam_list]
    cands = {sha(fam_raw), sha(json.dumps(sorted(fam_names)).encode()), sha("\n".join(sorted(fam_names)).encode()),
             sha(json.dumps(sorted(fam_names), separators=(",", ":")).encode())}
    checks["families_sha256"] = pub_l["families_sha256"] in cands
    order = sorted(fam_names, key=lambda f: hashlib.sha256(f"{salt}:{f}".encode()).hexdigest())
    r2 = sorted(order[1::2])
    f2 = sorted(order[0::2])
    split = json.loads((rv / "L_split.json").read_text())
    checks["split_recomputed_F2_matches_public"] = f2 == sorted(json.loads(json.dumps(pub_l["F2"])))
    sealed_r2 = split.get("R2") or split.get("heldout") or []
    checks["split_recomputed_R2_matches_sealed"] = r2 == sorted(sealed_r2)
    man = json.loads((OUT / "manifest_r2.json").read_text())
    lr = sorted({m["cluster"] for m in man["members"] if m["stratum"] == "L_R"})
    missing = [m["name"] for m in man["members"] if m["entry"].get("kind") == "file" and not (ROOT / m["entry"]["path"]).is_file()]
    bad_hash = [m["name"] for m in man["members"] if m["entry"].get("kind") == "file" and m["entry"].get("source_sha256")
                and (ROOT / m["entry"]["path"]).is_file() and sha((ROOT / m["entry"]["path"]).read_bytes()) != m["entry"]["source_sha256"]]
    rep = {"format": "iter2-reveal/v1", "checks": checks, "R2_families_recomputed": r2, "L_R_clusters_in_manifest": lr,
           "members": len(man["members"]), "missing_files": missing, "hash_mismatches": bad_hash}
    (rv / "reveal_report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
