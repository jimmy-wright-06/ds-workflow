#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nbconvert>=7",
#     "nbformat",
#     "markdown",
# ]
# ///
"""content/<course>/<section>/<topic>/*.ipynb|md|pdf
   ->  build/<course>/ (HTML pages, PDFs, manifest.js)
   ->  build/index.html and build/courses.js (course picker).

The standard sections are lectures/, exercises/, labs/ and exams/ (in that
order). Any other folder inside a course is treated as an extra section and is
always appended after the standard ones, even if its name starts with a number.

Renames are tracked in content/redirects.json (committed, unlike build/). The
build writes a redirect at the old URL whenever a file or topic folder moves, so
published links keep working after a rename.

Run with:  uv run tools/build.py [--force] [--clean] [--course SLUG]
uv reads the dependency block above, so no requirements.txt or pip is needed.
"""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
import tomllib
from pathlib import Path

import markdown
import nbformat
from nbconvert import HTMLExporter

# File names may contain non-ASCII characters (e.g. Cyrillic); keep printing
# them from crashing the build on consoles with a legacy code page.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CONTENT, SITE, BUILD = ROOT / "content", ROOT / "site", ROOT / "build"
CACHE = BUILD / ".cache.json"
# Rename history. This file is committed (unlike build/), so redirects survive
# the clean rebuild that CI runs on every push.
REDIRECT_DB = CONTENT / "redirects.json"
SOURCE_EXT = {".ipynb", ".md", ".pdf"}
KIND_ORDER = {"lecture": 0, "exercise": 0, "lab": 0, "exam": 0, "notes": 1}

# (folder inside a course, title on the site, file-name prefix that gets that label)
SECTIONS = [
    ("lectures", "Lectures", "lecture"),
    ("exercises", "Exercises", "exercise"),
    ("labs", "Labs", "lab"),
    ("exams", "Exams", "exam"),
]

COURSE_SITE_FILES = ("app.js", "style.css", "theme.js")
LANDING_SITE_FILES = ("landing.js", "style.css", "theme.js", "404.html")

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
    """Inside lectures/, `lecture*` is a Lecture; inside labs/, `lab*` is a Lab.
    Anything else in any folder is Notes."""
    return section_kind if stem.lower().startswith(section_kind) else "notes"


def section_kind_of(folder):
    """Label files in a custom section from the folder name when possible."""
    name = folder.lower()
    for kind in ("lecture", "exercise", "lab", "exam"):
        if name.startswith(kind):
            return kind
    return "notes"


def discover_sections(cdir):
    """Standard sections first, then every other folder (always at the end)."""
    known = {folder for folder, _, _ in SECTIONS}
    ordered = list(SECTIONS)

    extra = sorted(
        (d for d in cdir.iterdir()
         if d.is_dir() and not d.name.startswith((".", "_")) and d.name not in known),
        key=lambda d: (order_of(d.name), d.name.lower()),
    )
    for d in extra:
        ordered.append((d.name, pretty(d.name), section_kind_of(d.name)))

    return ordered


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


def load_course_meta(cdir):
    meta = {"title": pretty(cdir.name), "description": "", "order": 9999}
    meta_file = cdir / "course.toml"
    if not meta_file.is_file():
        return meta

    try:
        data = tomllib.loads(meta_file.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"WARN    content/{cdir.name}/course.toml: {e}")
        return meta

    title = data.get("title")
    if isinstance(title, str) and title.strip():
        meta["title"] = title.strip()

    description = data.get("description")
    if isinstance(description, str):
        meta["description"] = description.strip()

    order = data.get("order")
    if isinstance(order, int):
        meta["order"] = order

    return meta


def load_courses():
    """content/<course>/ -> list of course dicts, sorted for the landing page."""
    courses = []
    if not CONTENT.is_dir():
        return courses

    for cdir in CONTENT.iterdir():
        if not cdir.is_dir() or cdir.name.startswith((".", "_")):
            continue

        slug = cdir.name
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
            print(f"skipped content/{slug}/ (slug must be lowercase letters, digits and hyphens)")
            continue

        meta = load_course_meta(cdir)
        courses.append({
            "slug": slug,
            "dir": cdir,
            "title": meta["title"],
            "description": meta["description"],
            "order": meta["order"],
        })

    courses.sort(key=lambda c: (c["order"], c["title"].lower(), c["slug"]))
    return courses


def load_redirect_db():
    """Read the committed rename/redirect history.

    Shape:
        items:     {"<course>/<section>/<topic>/<file>": {href, hash, title, ...}}
        redirects: {"<course>": {"<old href>": "<current href>"}}
    """
    db = {"items": {}, "redirects": {}}
    if not REDIRECT_DB.is_file():
        return db
    try:
        data = json.loads(REDIRECT_DB.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"WARN    ignoring {REDIRECT_DB.name}: {e}")
        return db
    if isinstance(data.get("items"), dict):
        db["items"] = data["items"]
    if isinstance(data.get("redirects"), dict):
        db["redirects"] = data["redirects"]
    return db


def save_redirect_db(db):
    text = json.dumps(db, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    old = None
    if REDIRECT_DB.is_file():
        try:
            old = REDIRECT_DB.read_text(encoding="utf-8")
        except OSError:
            pass
    if old != text:
        REDIRECT_DB.write_text(text, encoding="utf-8")


def match_entries(old_items, entries):
    """Pair current files with their previous records, even after a rename.

    An exact path always wins. Otherwise a file is considered the same when its
    content hash matches, or when its title/name and section match. This is what
    lets a renamed file or folder keep its old URL working.
    """
    pairs = []
    for new in entries:
        for old_key, old in old_items.items():
            if new["key"] == old_key:
                pairs.append((10_000, new["key"], old_key))
                continue

            same_hash = old.get("hash") == new["hash"]
            same_title = bool(new["title"]) and old.get("title") == new["title"]
            same_stem = old.get("stem") == new["stem"]
            same_section = old.get("section") == new["section"]

            if not (same_hash or (same_title and same_section)
                    or (same_stem and same_section)):
                continue

            score = 0
            if same_hash:
                score += 500
            if same_title:
                score += 200
            if same_stem:
                score += 150
            if same_section:
                score += 50
            if old.get("topic") == new["topic"]:
                score += 25
            pairs.append((score, new["key"], old_key))

    pairs.sort(reverse=True)
    matched_new, matched_old, result = set(), set(), {}
    for _, new_key, old_key in pairs:
        if new_key in matched_new or old_key in matched_old:
            continue
        result[new_key] = old_key
        matched_new.add(new_key)
        matched_old.add(old_key)
    return result


def update_redirects(db, slug, entries):
    """Refresh this course's records and return old href -> current href."""
    prefix = slug + "/"
    old_items = {k: v for k, v in db["items"].items() if k.startswith(prefix)}
    matched = match_entries(old_items, entries)

    changes = {}
    new_items = {}
    for entry in entries:
        old_key = matched.get(entry["key"])
        old = old_items.get(old_key) if old_key else None
        if old and old.get("href") and old["href"] != entry["href"]:
            changes[old["href"]] = entry["href"]
        new_items[entry["key"]] = {
            "href": entry["href"],
            "hash": entry["hash"],
            "title": entry["title"],
            "section": entry["section"],
            "topic": entry["topic"],
            "stem": entry["stem"],
        }

    for key in old_items:
        del db["items"][key]
    db["items"].update(new_items)

    current_hrefs = {entry["href"] for entry in entries}
    redirects = db["redirects"].setdefault(slug, {})

    # Existing redirects that pointed at an intermediate URL now point at the
    # newest one (handles a file being renamed several times).
    for src, dst in list(redirects.items()):
        if dst in changes:
            redirects[src] = changes[dst]
    redirects.update(changes)

    # Follow chains, drop redirects that would shadow a live page, and drop
    # redirects whose destination no longer exists.
    for src, dst in list(redirects.items()):
        seen = set()
        while dst in redirects and dst not in seen:
            seen.add(dst)
            dst = redirects[dst]
        if src == dst or src in current_hrefs or dst not in current_hrefs:
            del redirects[src]
        else:
            redirects[src] = dst

    if not redirects:
        db["redirects"].pop(slug, None)
    return dict(redirects)


def redirect_page(target):
    escaped = html.escape(target, quote=True)
    script_target = json.dumps(target).replace("<", "\\u003c")
    return (
        "<!doctype html>\n<html lang=\"en\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"robots\" content=\"noindex\">\n"
        "<title>Redirecting...</title>\n"
        f"<link rel=\"canonical\" href=\"{escaped}\">\n"
        f"<meta http-equiv=\"refresh\" content=\"0; url={escaped}\">\n"
        "<script>\n"
        f"  var target = {script_target};\n"
        "  location.replace(target + location.search + location.hash);\n"
        "</script>\n"
        "</head>\n<body>\n"
        f"<p>This page has moved. <a href=\"{escaped}\">Continue</a>.</p>\n"
        "</body>\n</html>\n"
    )


def write_redirects(out_root, redirects, expected):
    """Materialise redirects so old URLs keep working after a rename.

    HTML pages get a redirect stub. PDFs are copied to the old path because a
    static host cannot serve an HTML redirect from a .pdf URL.
    """
    for old_href, new_href in sorted(redirects.items()):
        old, new = out_root / old_href, out_root / new_href
        if old in expected:
            continue
        if old.suffix == ".html":
            old.parent.mkdir(parents=True, exist_ok=True)
            rel = os.path.relpath(new, old.parent).replace(os.sep, "/")
            old.write_text(redirect_page(rel), encoding="utf-8")
        elif old.suffix == ".pdf" and new.suffix == ".pdf" and new.is_file():
            old.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(new, old)
        else:
            continue
        expected.add(old)
        print(f"redirect {old_href} -> {new_href}")


def clean_stale_content(out_root, expected):
    """Remove generated HTML/PDF for sources you deleted or renamed.
    assets/ is left alone."""
    croot = out_root / "content"
    if not croot.exists():
        return

    for f in croot.rglob("*"):
        if (f.is_file() and f.suffix in {".html", ".pdf"}
                and "assets" not in f.relative_to(croot).parts
                and f not in expected):
            f.unlink()

    # Drop folders left empty by the files we just removed.
    for d in sorted((d for d in croot.rglob("*") if d.is_dir()),
                    key=lambda p: len(p.parts), reverse=True):
        try:
            d.rmdir()
        except OSError:
            pass


def build_course(course, old_cache, force, redirect_db):
    """Build one course into build/<slug>/ and return its summary/cache/failures."""
    slug, cdir = course["slug"], course["dir"]
    out_root = BUILD / slug
    out_root.mkdir(parents=True, exist_ok=True)

    cache, entries, sections, expected, failed = {}, [], [], set(), []

    for folder, sec_title, sec_kind in discover_sections(cdir):
        sdir = cdir / folder
        if not sdir.is_dir():                       # optional folders stay hidden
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
                rel = src.relative_to(cdir)          # e.g. lectures/01-x/lecture-01.ipynb
                key = f"{slug}/{rel.as_posix()}"
                is_pdf = src.suffix == ".pdf"
                kind = kind_of(src.stem, sec_kind)
                out = out_root / "content" / (rel if is_pdf else rel.with_suffix(".html"))
                expected.add(out)
                digest = file_hash(src)

                cached = old_cache.get(key)
                if not force and cached and cached["hash"] == digest and out.exists():
                    title = cached["title"]           # unchanged -> skip
                else:
                    try:
                        out.parent.mkdir(parents=True, exist_ok=True)
                        if is_pdf:
                            shutil.copy2(src, out)
                            title = pretty(src.stem)
                            if kind == "lecture":      # lecture-01.pdf = the slides
                                title += " (Slides)"
                        else:
                            render = render_ipynb if src.suffix == ".ipynb" else render_md
                            body, title = render(src)
                            out.write_text(body, encoding="utf-8")
                        print(f"built   {key}")
                    except Exception as e:             # one bad file must not kill the build
                        print(f"FAILED  {key}: {e}")
                        failed.append(key)
                        continue

                cache[key] = {"hash": digest, "title": title}
                href = out.relative_to(out_root).as_posix()
                items.append({
                    "title": title,
                    "kind": kind,
                    "href": href,
                    "source": f"content/{key}",
                    "newtab": is_pdf,                  # app.js opens these in a new tab
                })
                entries.append({
                    "key": key,
                    "href": href,
                    "hash": digest,
                    "title": title,
                    "section": folder,
                    "topic": tdir.name,
                    "stem": src.stem,
                })

            assets = tdir / "assets"
            if assets.is_dir():
                shutil.copytree(
                    assets,
                    out_root / "content" / folder / tdir.name / "assets",
                    dirs_exist_ok=True,
                )

            items.sort(key=lambda i: (KIND_ORDER[i["kind"]], i["href"]))
            topics.append({"id": tdir.name, "title": pretty(tdir.name), "items": items})

        if topics:                                     # do not list an empty folder
            sections.append({"id": folder, "title": sec_title, "topics": topics})

    redirects = update_redirects(redirect_db, slug, entries)
    write_redirects(out_root, redirects, expected)
    clean_stale_content(out_root, expected)

    shutil.copy2(SITE / "course.html", out_root / "index.html")
    for name in COURSE_SITE_FILES:
        shutil.copy2(SITE / name, out_root / name)

    manifest = {
        "course": {
            "slug": slug,
            "title": course["title"],
            "description": course["description"],
        },
        "sections": sections,
    }
    (out_root / "manifest.js").write_text(
        "window.MANIFEST = " + json.dumps(manifest, indent=2) + ";\n",
        encoding="utf-8",
    )

    total = sum(len(t["items"]) for s in sections for t in s["topics"])
    n_topics = sum(len(s["topics"]) for s in sections)
    summary = {
        "slug": slug,
        "title": course["title"],
        "description": course["description"],
        "topics": n_topics,
        "pages": total,
    }
    return {"summary": summary, "cache": cache, "failed": failed}


def build_landing(summaries):
    for name in LANDING_SITE_FILES:
        shutil.copy2(SITE / name, BUILD / name)
    shutil.copy2(SITE / "index.html", BUILD / "index.html")

    (BUILD / "courses.js").write_text(
        "window.COURSES = " + json.dumps(summaries, indent=2) + ";\n",
        encoding="utf-8",
    )


def prune_stale_courses(known_slugs):
    """Remove build/<old-course>/ folders and stale content from the old layout."""
    for d in BUILD.iterdir():
        if d.is_dir() and d.name not in known_slugs:
            shutil.rmtree(d)


def main():
    parser = argparse.ArgumentParser(description="Build the course sites.")
    parser.add_argument("--force", action="store_true", help="rebuild every file")
    parser.add_argument("--clean", action="store_true", help="delete build/ first")
    parser.add_argument("--course", metavar="SLUG", help="build only one course")
    args = parser.parse_args()

    if args.clean and BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True, exist_ok=True)

    all_courses = load_courses()
    if not all_courses:
        print("no courses found in content/")

    if args.course:
        selected = [c for c in all_courses if c["slug"] == args.course]
        if not selected:
            print(f"course not found: {args.course}")
            sys.exit(1)
        to_build = selected
    else:
        to_build = all_courses

    old_cache = {}
    if not args.force and CACHE.exists():
        try:
            old_cache = json.loads(CACHE.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"WARN    ignoring {CACHE.name}: {e}")

    redirect_db = load_redirect_db()

    cache, summaries, failed = {}, [], []
    for course in to_build:
        result = build_course(course, old_cache, args.force, redirect_db)
        cache.update(result["cache"])
        summaries.append(result["summary"])
        failed.extend(result["failed"])

    if args.course:
        # Keep the other courses and the landing page as they are. Merge the
        # cache so a later full build can still skip unchanged files.
        merged = dict(old_cache)
        merged.update(cache)
        CACHE.write_text(json.dumps(merged), encoding="utf-8")
    else:
        known_slugs = {c["slug"] for c in all_courses}
        prune_stale_courses(known_slugs)
        # Forget redirect history that belongs to courses that no longer exist.
        for key in list(redirect_db["items"]):
            if key.partition("/")[0] not in known_slugs:
                del redirect_db["items"][key]
        for slug in list(redirect_db["redirects"]):
            if slug not in known_slugs:
                del redirect_db["redirects"][slug]
        build_landing(summaries)
        CACHE.write_text(json.dumps(cache), encoding="utf-8")

    save_redirect_db(redirect_db)

    total = sum(s["pages"] for s in summaries)
    n_topics = sum(s["topics"] for s in summaries)
    print(f"\n{total} pages in {n_topics} topics, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
