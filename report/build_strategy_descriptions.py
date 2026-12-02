"""Rebuild report/strategy_descriptions.json from report/strategies.md.
Run from the repo root: python report/build_strategy_descriptions.py"""
import json, re
from pathlib import Path
LABELS = {"w4:w4_probe_e": "A* (AI winner)", "c1_s2_g04_5": "C* (best non-AI)"}
text = Path("report/strategies.md").read_text()
parts = re.split(r"^### `([^`]+)`(?: — (.*))?$", text, flags=re.M)
out = {}
for i in range(1, len(parts), 3):
    name, label, body = parts[i], parts[i+1], parts[i+2]
    body = re.split(r"^(?:---|## )", body, flags=re.M)[0].strip()
    m = re.match(r"> (.*?)\n", body + "\n")
    summary = m.group(1).strip()
    desc = body[m.end():].strip()
    out[name] = {"label": label.strip(), "summary": summary, "description": desc}
shared = re.search(r"^## The other strategies found by search.*?\*\*What they share\.\*\*(.*?)^\| Member", text, flags=re.M | re.S)
for k in ("c2_s2_g04_1", "c3_s1_g04_3", "c4_s2_g04_3", "c5_s3_g04_6"):
    out[k]["description"] += "\n\n**What they share.**" + shared.group(1).rstrip()
Path("report/strategy_descriptions.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(len(out), "members")
