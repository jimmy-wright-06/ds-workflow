#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "nbconvert>=7",
#     "nbformat",
#     "markdown",
# ]
# ///
"""content/{lectures,exercises}/<topic>/*.ipynb|md|pdf
   ->  build/ (HTML pages, PDFs, manifest.js, site files).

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
SOURCE_EXT = {".ipynb", ".md", ".pdf"}   # .pdf is copied as-is and linked, not convertedKIND_ORDER = {"lecture": 0, "exercise": 0, "notes": 1}
KIND_ORDER = {"lecture": 0, "exercise": 0, "notes": 1}

# (folder inside content/, title on the site, file-name prefix that gets that label)
SECTIONS = [
    ("lectures", "Lectures", "lecture"),
    ("exercises", "Exercises", "exercise"),
]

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


ROMAN = {"i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"}
ACRONYMS = {"ai", "ml", "dl", "nlp", "sql", "cnn", "rnn", "pca", "api", "gpu",
            "cpu", "eda", "etl", "knn", "svm"}      # add your own here


def pretty(name):
    """'01-supervised-learning-ii' -> 'Supervised Learning II'.
    Capitalizes each word, keeps roman numerals/acronyms upper-case, and keeps
    punctuation you typed in the folder name (e.g. 'age-of-ai,-data-science')."""
    name = re.sub(r"^\d+[-_]*", "", name)
    out = []
    for w in name.replace("-", " ").replace("_", " ").split():
        core = w.rstrip(",.;:")
        tail = w[len(core):]
        if core.lower() in ROMAN or core.lower() in ACRONYMS:
            core = core.upper()
        else:
            core = core[:1].upper() + core[1:]
        out.append(core + tail)
    return " ".join(out)


def order_of(name):
    m = re.match(r"^(\d+)", name)
    return int(m.group(1)) if m else 9999


def kind_of(stem, section_kind):
    """Inside lectures/, `lecture*` is a Lecture; inside exercises/, `exercise*` is
    an Exercise. Anything else in either folder is Notes."""
    return section_kind if stem.lower().startswith(section_kind) else "notes"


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
    cache, sections, expected, failed = {}, [], set(), []

    for folder, sec_title, sec_kind in SECTIONS:
        sdir = CONTENT / folder
        if not sdir.is_dir():
            print(f"skipped content/{folder}/ (folder not found)")
            continue

        topics = []
        topic_dirs = sorted(
            (d for d in sdir.iterdir()
             if d.is_dir() and not d.name.startswith((".", "_"))),
            key=lambda d: (order_of(d.name), d.name),
        )

        for tdir in topic_dirs:
            items = []
            sources = sorted(
                f for f in tdir.glob("*") if f.is_file() and f.suffix in SOURCE_EXT
            )
            for src in sources:
                rel = src.relative_to(CONTENT)               # e.g. lectures/01-x/lecture-01.ipynb
                key = rel.as_posix()
                is_pdf = src.suffix == ".pdf"
                kind = kind_of(src.stem, sec_kind)
                out = BUILD / "content" / (rel if is_pdf else rel.with_suffix(".html"))
                expected.add(out)
                digest = file_hash(src)

                cached = old.get(key)
                if cached and cached["hash"] == digest and out.exists():
                    title = cached["title"]                  # unchanged -> skip
                else:
                    try:
                        out.parent.mkdir(parents=True, exist_ok=True)
                        if is_pdf:
                            shutil.copy2(src, out)
                            title = pretty(src.stem)
                            if kind == "lecture":            # lecture-01.pdf = the slides
                                title += " (Slides)"
                        else:
                            render = render_ipynb if src.suffix == ".ipynb" else render_md
                            body, title = render(src)
                            out.write_text(body, encoding="utf-8")
                        print(f"built   {key}")
                    except Exception as e:                   # one bad file must not kill the build
                        print(f"FAILED  {key}: {e}")
                        failed.append(key)
                        continue

                cache[key] = {"hash": digest, "title": title}
                items.append({
                    "title": title,
                    "kind": kind,
                    "href": out.relative_to(BUILD).as_posix(),
                    "source": f"content/{key}",
                    "newtab": is_pdf,                        # app.js opens these in a new tab
                })

            assets = tdir / "assets"
            if assets.is_dir():
                shutil.copytree(assets, BUILD / "content" / folder / tdir.name / "assets",
                                dirs_exist_ok=True)

            items.sort(key=lambda i: (KIND_ORDER[i["kind"]], i["href"]))
            topics.append({"id": tdir.name, "title": pretty(tdir.name), "items": items})

        sections.append({"id": folder, "title": sec_title, "topics": topics})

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
        "window.MANIFEST = " + json.dumps({"sections": sections}, indent=2) + ";\n",
        encoding="utf-8",
    )
    CACHE.write_text(json.dumps(cache))

    total = sum(len(t["items"]) for s in sections for t in s["topics"])
    n_topics = sum(len(s["topics"]) for s in sections)
    print(f"\n{total} pages in {n_topics} topics, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()