"""The root vercel.json and app/vercel.json agree, the site is served from app/, and every page (HaggleLab's home,
plan, guide and research pages, the web versions of the paper and the overview, and the iteration-1 research
explorer at /research/) is same-origin only and CSP-clean. Links (<a href>) to the project's GitHub repository are
navigation, not resources, and are allowed; on the paper pages, so are the reference list's links to cited works."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
PAGES = ["index.html", "plan.html", "guide.html", "study.html", "paper.html", "overview.html", "research/index.html"]
PAPER_PAGES = {"paper.html", "overview.html"}       # their <a> links to cited works are navigation too
REPO = "https://github.com/juslu28/agentic-negotiation-research"


def _load(p):
    return json.loads((ROOT / p).read_text())


def test_configs_identical():
    assert _load("vercel.json") == _load("app/vercel.json")


def test_vercel_settings():
    c = _load("vercel.json")
    assert c["outputDirectory"] == "app"
    assert c["framework"] is None            # no Python auto-detection (PYTHON_ENTRYPOINT_NOT_FOUND)
    assert c["installCommand"] == "" and c["buildCommand"] == ""
    for p in PAGES:
        assert (APP / p).exists(), p


def test_csp_is_same_origin_only():
    c = _load("vercel.json")
    hdr = {h["key"]: h["value"] for r in c["headers"] for h in r["headers"]}
    csp = hdr["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "script-src 'self'" in csp and "style-src 'self'" in csp
    assert "unsafe-inline" not in csp and "http" not in csp
    assert any(r["source"].startswith("/data/") for r in c["headers"])      # cache headers for app/data/


def _refs(html, any_link=False):
    """Every src/href except <a> links to the project's GitHub repository (any external <a> link if any_link)."""
    pat = r'https?://[^"]*' if any_link else re.escape(REPO) + r'(?:/[^"]*)?'
    links = set(re.findall(r'<a\s[^>]*href="(%s)"' % pat, html))
    return [u for u in re.findall(r'(?:src|href)="([^"]+)"', html) if u not in links]


def test_pages_have_no_external_resources_and_all_local_refs_exist():
    for p in PAGES:
        html = (APP / p).read_text()
        base = (APP / p).parent
        for u in _refs(html, any_link=p in PAPER_PAGES):
            assert not u.startswith(("http:", "https:", "//", "data:")), (p, u)
            if u.startswith("#") or u.startswith("mailto:"):
                continue
            path = u.split("#")[0].split("?")[0]
            target = APP / path.lstrip("/") if path.startswith("/") else base / path
            if path.endswith("/") or path in ("", "./"):
                target = target / "index.html"
            assert target.exists(), (p, u)


def test_pages_are_csp_clean():
    """No inline scripts, style elements or style attributes (blocked by the CSP); the meta CSP matches."""
    csp = {h["key"]: h["value"] for r in _load("vercel.json")["headers"] for h in r["headers"]}["Content-Security-Policy"]
    for p in PAGES:
        html = (APP / p).read_text()
        assert re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html) is None, p
        assert "<style" not in html and " style=" not in html, p
        assert not re.search(r"<[^>]+\son[a-z]+=", html), p          # no inline event handlers
        meta = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html).group(1)
        assert meta == csp.replace("; frame-ancestors 'none'", ""), p


def test_research_page_uses_root_absolute_paths():
    """/research and /research/ serve the same file, so its assets and data must not be page-relative."""
    html = (APP / "research/index.html").read_text()
    for u in _refs(html):
        assert u.startswith(("/", "#")), u
    js = (APP / "research/app.js").read_text()
    assert 'getJSON("data/' not in js and 'getJSON("/data/' in js


def test_scripts_and_styles_are_self_hosted():
    for f in list((APP / "js").rglob("*.js")) + list((APP / "css").rglob("*.css")):
        text = f.read_text()
        assert not re.search(r"https?://(?!www\.w3\.org/2000/svg)", text), f
