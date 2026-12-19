"""Render the paper and the overview as pages of the website.

    python scripts/site/build_paper_pages.py            # writes app/paper.html, app/overview.html, app/img/paper/*.png
    python scripts/site/build_paper_pages.py --out DIR  # writes the same files under DIR (used by the tests)

report/report_v2.md -> paper.html and report/overview_v2.md -> overview.html, with pandoc (markdown+smart,
--citeproc with the bibliography named in each file's front matter, run from report/ as report/build_v2.sh does)
and the template scripts/site/paper_template.html (the site's header and footer). The site's Content-Security-Policy
allows no inline styles or scripts, so the pandoc output is post-processed: style attributes (image widths, table
column widths, cell alignment, page breaks) become classes styled in app/css/paper.css, and every table is wrapped
in a container that scrolls sideways on a phone. The figures the paper references are copied from report/figures/v2/
to img/paper/. The output is deterministic; do not edit the generated HTML by hand.
"""
import argparse
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "report"
TEMPLATE = ROOT / "scripts" / "site" / "paper_template.html"
GH = "https://github.com/juslu28/agentic-negotiation-research/blob/main/paper/"

DOCS = [
    {
        "src": "report_v2.md", "out": "paper.html", "slug": "paper", "toc": True,
        "vars": {
            "pagetitle": "The paper", "eyebrow": "The paper", "doc-kind": "paper", "is-paper": "true",
            "pdf-url": GH + "paper.pdf",
            "other-note": "For a short, plain-language read, see", "other-href": "/overview.html",
            "other-label": "the overview",
            "description": "The full research paper behind HaggleLab: AI-designed bargaining strategies against a "
                           "tuned conventional baseline, evaluated once on opponents neither side had seen.",
        },
    },
    {
        "src": "overview_v2.md", "out": "overview.html", "slug": "overview", "toc": False,
        "vars": {
            "pagetitle": "The overview", "eyebrow": "The overview", "doc-kind": "overview",
            "pdf-url": GH + "overview.pdf",
            "other-note": "For the methods, all results and the references, see", "other-href": "/paper.html",
            "other-label": "the full paper",
            "description": "A plain-language overview of the research behind HaggleLab: can AI agents invent a "
                           "better way to haggle?",
        },
    },
]

FIG_RE = re.compile(r'<img src="figures/v2/([A-Za-z0-9_\-]+\.png)"( style="width:([0-9.]+)%")?')
ALIGN_RE = re.compile(r' style="text-align: (left|right|center);"')


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">II", head[16:24])


def width_class(pct):
    """Nearest multiple of 5 between 40 and 100 (classes .fig-w40 ... .fig-w100 in app/css/paper.css)."""
    return "fig-w%d" % min(100, max(40, int(5 * round(float(pct) / 5))))


TABLE_RE = re.compile(r'<table(?: style="width:100%;")?>\s*(?:<caption>(.*?)</caption>\s*)?(.*?)</table>', re.S)


def table(m):
    """A table scrolls sideways inside its own box; its caption sits above that box so it never scrolls away."""
    inner = f'<div class="table-scroll"><table>\n{m.group(2)}</table></div>'
    if m.group(1) is None:
        return inner
    return f'<figure class="table-figure">\n<figcaption>{m.group(1)}</figcaption>\n{inner}\n</figure>'


def postprocess(html, figures):
    def fig(m):
        name = m.group(1)
        figures.add(name)
        w, h = png_size(REPORT / "figures" / "v2" / name)
        cls = width_class(m.group(3)) if m.group(3) else "fig-w100"
        return f'<img src="/img/paper/{name}" class="{cls}" width="{w}" height="{h}" loading="lazy"'

    html = FIG_RE.sub(fig, html)
    html = re.sub(r"<colgroup>.*?</colgroup>\s*", "", html, flags=re.S)     # column widths: automatic layout
    html = ALIGN_RE.sub(lambda m: f' class="ta-{m.group(1)[0]}"', html)
    html = re.sub(r'<div style="break-before: page">\s*</div>', '<div class="page-break"></div>', html)
    html = TABLE_RE.sub(table, html)
    left = re.findall(r'<[^>]*\sstyle="[^"]*"', html)
    if left:
        sys.exit(f"unhandled style attributes in the pandoc output: {left[:5]}")
    if "<style" in html or re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html):
        sys.exit("the pandoc output contains an inline <style> or <script>")
    if re.search(r"\$[a-z][a-z\-]*\$", re.sub(r"<pre>.*?</pre>", "", html, flags=re.S)):
        sys.exit("a template variable was not filled")
    return html


def render(doc, out_dir, figures):
    args = ["pandoc", doc["src"], "--from", "markdown+smart", "--to", "html5", "--citeproc",
            "--template", str(TEMPLATE), "--no-highlight", "--mathml", "--wrap=none",
            "-V", "slug=" + doc["slug"]]
    if doc["toc"]:
        args += ["--toc", "--toc-depth=2"]
    for k, v in doc["vars"].items():
        args += ["-V" if k != "pagetitle" else "-M", f"{k}={v}"]
    html = subprocess.run(args, cwd=REPORT, check=True, capture_output=True, text=True).stdout
    html = postprocess(html, figures)
    target = out_dir / doc["out"]
    target.write_text(html, encoding="utf-8")
    return target


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=str(ROOT / "app"), help="site folder to write into (default: app/)")
    a = ap.parse_args(argv)
    if shutil.which("pandoc") is None:
        sys.exit("pandoc is not installed")
    out = Path(a.out)
    img = out / "img" / "paper"
    img.mkdir(parents=True, exist_ok=True)
    figures, written = set(), []
    for doc in DOCS:
        written.append(render(doc, out, figures))
    for name in sorted(figures):
        shutil.copyfile(REPORT / "figures" / "v2" / name, img / name)
        written.append(img / name)
    for stale in sorted(img.glob("*.png")):
        if stale.name not in figures:
            stale.unlink()
            print("removed", stale)
    for p in written:
        print("wrote", p)


if __name__ == "__main__":
    main()
