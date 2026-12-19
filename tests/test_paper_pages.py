"""The paper is easy to find: paper/paper.pdf and paper/overview.pdf are byte-identical copies of the built PDFs in
report/, and the website serves web versions at /paper and /overview (app/paper.html, app/overview.html, generated
by scripts/site/build_paper_pages.py). The generated pages are CSP-clean (no inline styles or scripts), use only
same-origin assets that exist, show every figure they reference, and are reproduced exactly by the builder."""
import filecmp
import importlib.util
import json
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
PAGES = ["paper.html", "overview.html"]


def _builder():
    spec = importlib.util.spec_from_file_location("build_paper_pages", ROOT / "scripts/site/build_paper_pages.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_paper_folder_pdfs_are_copies_of_the_built_pdfs():
    for copy, src in [("paper.pdf", "report_v2.pdf"), ("overview.pdf", "overview_v2.pdf")]:
        assert filecmp.cmp(ROOT / "paper" / copy, ROOT / "report" / src, shallow=False), copy
    readme = (ROOT / "paper/README.md").read_text()
    for link in ["(paper.pdf)", "(overview.pdf)", "vercel.app/paper)", "vercel.app/overview)",
                 "../report/report_v2.md", "../report/strategies_v2.md", "../report/report.pdf", "../report/overview.pdf"]:
        assert link in readme, link
    for rel in re.findall(r"\]\((\.\./[^)]+|[a-z_]+\.pdf)\)", readme):
        assert (ROOT / "paper" / rel).resolve().exists(), rel


def test_build_script_copies_the_pdfs_and_builds_the_pages():
    sh = (ROOT / "report/build_v2.sh").read_text()
    assert "cp report_v2.pdf ../paper/paper.pdf" in sh and "cp overview_v2.pdf ../paper/overview.pdf" in sh
    assert "build_paper_pages.py" in sh


@pytest.mark.parametrize("page", PAGES)
def test_pages_are_csp_clean_and_self_contained(page):
    html = (APP / page).read_text()
    assert "<style" not in html and not re.search(r"<[^>]+\sstyle=", html), page
    assert re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html) is None, page
    assert not re.search(r"<[^>]+\son[a-z]+=", html), page
    assert not re.search(r"\$[a-z][a-z\-]*\$", re.sub(r"<pre>.*?</pre>", "", html, flags=re.S)), "template variable left"
    for u in re.findall(r'<(?:img|script|link|source)\s[^>]*(?:src|href)="([^"]+)"', html):
        assert u.startswith("/") and not u.startswith("//"), (page, u)
        assert (APP / u.lstrip("/").split("#")[0]).exists(), (page, u)
    for u in re.findall(r'<a\s[^>]*href="(/[^"#?]*)', html):          # same-site navigation
        target = APP / u.lstrip("/")
        assert (target / "index.html" if u.endswith("/") else target).exists(), (page, u)
    assert "/css/paper.css" in html and "/css/hagglelab.css" in html
    assert "This is the web version of the" in html
    if page == "paper.html":
        assert re.search(r'<a href="/paper\.html" aria-current="page">', html)


def test_paper_page_has_toc_figures_tables_and_references():
    html = (APP / "paper.html").read_text()
    src = (ROOT / "report/report_v2.md").read_text()
    assert 'class="paper-toc"' in html and 'href="#introduction"' in html
    figs = re.findall(r"!\[[^\]]*\]\(figures/v2/([^)]+\.png)\)", src)
    assert figs and all(f'src="/img/paper/{f}"' in html for f in figs)
    for f in set(re.findall(r'src="/img/paper/([^"]+)"', html)):
        assert filecmp.cmp(APP / "img/paper" / f, ROOT / "report/figures/v2" / f, shallow=False), f
    assert html.count('<div class="table-scroll"><table>') == html.count("<table")
    assert 'id="refs"' in html and html.count('class="csl-entry"') >= 20
    assert "[@" not in html and "](figures" not in html                  # no raw markdown left
    assert "https://github.com/juslu28/agentic-negotiation-research/blob/main/paper/paper.pdf" in html
    ov = (APP / "overview.html").read_text()
    assert "https://github.com/juslu28/agentic-negotiation-research/blob/main/paper/overview.pdf" in ov


def test_clean_urls_have_no_clashing_paths():
    """vercel.json serves app/ with cleanUrls, so /paper and /overview serve paper.html and overview.html."""
    cfg = json.loads((ROOT / "vercel.json").read_text())
    assert cfg["cleanUrls"] is True and cfg["outputDirectory"] == "app"
    for name in ("paper", "overview"):
        assert not (APP / name).exists(), name


def test_site_navigation_links_to_the_paper_and_the_source():
    for page in ["index.html", "plan.html", "guide.html", "study.html", *PAGES]:
        html = (APP / page).read_text()
        nav = re.search(r'<nav class="hl-nav".*?</nav>', html, re.S).group(0)
        assert re.search(r'href="/?paper\.html"', nav), page
        footer = re.search(r'<footer class="hl-footer">.*?</footer>', html, re.S).group(0)
        assert 'href="https://github.com/juslu28/agentic-negotiation-research">Source code and data</a>' in footer, page
    study = (APP / "study.html").read_text()
    for u in ['href="/paper.html"', 'href="/overview.html"', "blob/main/paper/paper.pdf", "blob/main/paper/overview.pdf"]:
        assert u in study, u


def test_builder_reproduces_the_committed_pages(tmp_path):
    if shutil.which("pandoc") is None:
        pytest.skip("pandoc is not installed: cannot regenerate app/paper.html and app/overview.html to compare")
    _builder().main(["--out", str(tmp_path)])
    for page in PAGES:
        assert (tmp_path / page).read_text() == (APP / page).read_text(), \
            f"app/{page} is out of date: run python scripts/site/build_paper_pages.py"
    built = sorted(p.name for p in (tmp_path / "img/paper").glob("*.png"))
    assert built == sorted(p.name for p in (APP / "img/paper").glob("*.png"))
    for name in built:
        assert filecmp.cmp(tmp_path / "img/paper" / name, APP / "img/paper" / name, shallow=False), name
