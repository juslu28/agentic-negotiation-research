"""The root vercel.json and app/vercel.json agree, and the site is served from app/."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(p):
    return json.loads((ROOT / p).read_text())


def test_configs_identical():
    assert _load("vercel.json") == _load("app/vercel.json")


def test_vercel_settings():
    c = _load("vercel.json")
    assert c["outputDirectory"] == "app"
    assert c["framework"] is None            # no Python auto-detection (PYTHON_ENTRYPOINT_NOT_FOUND)
    assert c["installCommand"] == "" and c["buildCommand"] == ""
    assert (ROOT / c["outputDirectory"] / "index.html").exists()


def test_csp_is_same_origin_only():
    c = _load("vercel.json")
    hdr = {h["key"]: h["value"] for r in c["headers"] for h in r["headers"]}
    csp = hdr["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "script-src 'self'" in csp
    assert "unsafe-inline" not in csp and "http" not in csp
    assert any(r["source"].startswith("/data/") for r in c["headers"])      # cache headers for app/data/


def test_page_has_no_external_resources():
    html = (ROOT / "app" / "index.html").read_text()
    import re
    for u in re.findall(r'(?:src|href)="([^"]+)"', html):
        assert not u.startswith(("http:", "https:", "//")), u
