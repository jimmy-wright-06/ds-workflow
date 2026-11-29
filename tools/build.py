#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "nbconvert>=7",
#     "nbformat",
#     "markdown",
# ]
# ///
"""content/<topic>/*.ipynb|md|pdf  ->  build/ (HTML pages, PDFs, manifest.js, site files).

Run with:  uv run tools/build.py [--force]
uv reads the dependency block above, so no requirements.txt or pip is needed.
"""
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

import markdown
import nbformat
from nbconvert import HTMLExporter

ROOT = Path(__file__).resolve().parent.parent
CONTENT, SITE, BUILD = ROOT / "content", ROOT / "site", ROOT / "build"
CACHE = BUILD / ".cache.json"
SOURCE_EXT = {".ipynb", ".md", ".pdf"}   # .pdf is copied as-is and linked, not converted
KIND_ORDER = {"lecture": 0, "notes": 1, "exercise": 2}

exporter = HTMLExporter(template_name="lab", theme="dark")

MD_STYLE = (
    "body{max-width:820px;margin:2rem auto;padding:0 1rem;"
    "font-family:system-ui,sans-serif;line-height:1.6;"
    "background:#111;color:#e6e6e6}"
    "a{color:#6cb6ff}"
    "pre,code{background:#1e1e1e}"
    "pre{padding:1rem;overflow:auto;border-radius:6px}"
    "code{padding:.1rem .3rem;border-radius:4px}"
    "pre code{padding:0}"
    "table{border-collapse:collapse}"
    "td,th{border:1px solid #444;padding:.3rem .6rem}"
)


def file_hash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pretty(name):
    name = re.sub(r"^\d+[-_]*", "", name)
    return name.replace("-", " ").replace("_", " ").strip().title()


def order_of(name):
    m = re.match(r"^(\d+)", name)
    return int(m.group(1)) if m else 9999


def kind_of(stem):
    s = stem.lower()
    if s.startswith("lecture"):
        return "lecture"
    if s.startswith("exercise"):
        return "exercise"
    return "notes"


def render_ipynb(src):
    nb = nbformat.read(src, as_version=4)
    title = None
    for cell in nb.cells:
        if cell.cell_type == "markdown":
            m = re.search(r"^#\s+(.+)$", cell.source, re.M)
            if m:
                title = m.group(1).strip()
                break
    body, _ = exporter.from_notebook_node(nb)
    return body, title or pretty(src.stem)


def render_md(src):
    text = src.read_text(encoding="utf-8")
    m = re.search(r"^#\s+(.+)$", text, re.M)
    title = m.group(1).strip() if m else pretty(src.stem)
    body = markdown.markdown(text, extensions=["fenced_code", "tables", "toc"])
    page = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{html.escape(title)}</title>"
        f"<style>{MD_STYLE}</style></head><body>{body}</body></html>"
    )
    return page, title


def main():
    force = "--force" in sys.argv
    BUILD.mkdir(exist_ok=True)
    old = {} if force or not CACHE.exists() else json.loads(CACHE.read_text())
    cache, topics, expected, failed = {}, [], set(), []

    topic_dirs = sorted(
        (d for d in CONTENT.iterdir()
         if d.is_dir() and not d.name.startswith((".", "_"))),
        key=lambda d: (order_of(d.name), d.name),
    )

    for tdir in topic_dirs:
        items = []
        sources = sorted(
            f for f in tdir.glob("*") if f.is_file() and f.suffix in SOURCE_EXT
        )
        for src in sources:
            rel = src.relative_to(CONTENT)
            key = rel.as_posix()
            is_pdf = src.suffix == ".pdf"
            out = BUILD / "content" / (rel if is_pdf else rel.with_suffix(".html"))
            expected.add(out)
            digest = file_hash(src)

            cached = old.get(key)
            if cached and cached["hash"] == digest and out.exists():
                title = cached["title"]                      # unchanged -> skip
            else:
                try:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    if is_pdf:
                        shutil.copy2(src, out)
                        title = pretty(src.stem)
                        if kind_of(src.stem) == "lecture":   # lecture-01.pdf = the slides
                            title += " (Slides)"
                    else:
                        render = render_ipynb if src.suffix == ".ipynb" else render_md
                        body, title = render(src)
                        out.write_text(body, encoding="utf-8")
                    print(f"built   {key}")
                except Exception as e:                       # one bad file must not kill the build
                    print(f"FAILED  {key}: {e}")
                    failed.append(key)
                    continue

            cache[key] = {"hash": digest, "title": title}
            items.append({
                "title": title,
                "kind": kind_of(src.stem),
                "href": out.relative_to(BUILD).as_posix(),
                "source": f"content/{key}",
                "newtab": is_pdf,                            # app.js opens these in a new tab
            })

        assets = tdir / "assets"
        if assets.is_dir():
            shutil.copytree(assets, BUILD / "content" / tdir.name / "assets",
                            dirs_exist_ok=True)

        items.sort(key=lambda i: (KIND_ORDER[i["kind"]], i["href"]))
        topics.append({"id": tdir.name, "title": pretty(tdir.name), "items": items})

    # remove generated HTML/PDF for sources you deleted or renamed (assets/ is left alone)
    if (BUILD / "content").exists():
        for f in (BUILD / "content").rglob("*"):
            if (f.is_file() and f.suffix in {".html", ".pdf"}
                    and "assets" not in f.relative_to(BUILD / "content").parts
                    and f not in expected):
                f.unlink()

    for f in SITE.iterdir():
        if f.is_file():
            shutil.copy2(f, BUILD / f.name)

    # .js instead of .json so index.html also works when double-clicked (file://)
    (BUILD / "manifest.js").write_text(
        "window.MANIFEST = " + json.dumps({"topics": topics}, indent=2) + ";\n",
        encoding="utf-8",
    )
    CACHE.write_text(json.dumps(cache))

    total = sum(len(t["items"]) for t in topics)
    print(f"\n{total} pages in {len(topics)} topics, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()