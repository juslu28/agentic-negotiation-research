"""FAKE K fitter (test fixture; invented content, reads no data).

fit(partition, allow_heldout, seed) writes profiles/human_k_<partition>.json next to this file;
partition "heldout" needs allow_heldout=True and freeze/manifest.json in the working directory."""
import json
from pathlib import Path

from kdata import CELLS, fake_params

HERE = Path(__file__).resolve().parent


def fit(partition: str = "dev", allow_heldout: bool = False, seed=None):
    if partition == "heldout":
        if not allow_heldout:
            raise PermissionError("FAKE: the heldout partition needs allow_heldout=True")
        if not Path("freeze/manifest.json").is_file():
            raise PermissionError("FAKE: no freeze/manifest.json in the working directory")
    rec = {"meta": {"fake": True, "partition": partition, "seed": seed},
           "profiles": {f"k-{partition}-{c}": {"cell": c, "params": fake_params(c, partition, seed or 0)}
                        for c in CELLS}}
    out = HERE / "profiles" / f"human_k_{partition}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    return str(out)
