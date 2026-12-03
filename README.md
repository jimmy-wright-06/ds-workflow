# Courses

Study notes, lectures and exercises for several courses. The site is generated
from `content/`, so you only ever add files there.

Each course gets its own site at `/<course-slug>/`, and the root page is a course
picker. All courses share the same build code, styles and workflow.

## Structure

Every course is a folder in `content/` whose name is the URL slug (lowercase
letters, digits and hyphens). Inside it, `lectures/` and `exercises/` are the
standard folders; `labs/` and `exams/` are optional and only appear when the
folder exists.

Any other folder inside the course is treated as an extra section. Extra
sections are always listed after `lectures/`, `exercises/`, `labs/` and `exams/`
even if their name starts with a number (for example `macedonian-lectures/`).
Topic folders inside a section are ordered by their numeric prefix, so new
topics without a number are appended at the end.

```
content/
├── data-science/
│   ├── course.toml                  title, description and order
│   ├── lectures/
│   │   └── 02-linear-regression/    -> "Linear Regression"
│   │       ├── lecture-01.ipynb     extended lecture explanation
│   │       ├── lecture-01.pdf       lecture slides (opens in a new tab)
│   │       ├── cheatsheet.md        anything else becomes Notes
│   │       └── assets/              images, referenced as assets/pic.png
│   ├── exercises/
│   │   └── 02-linear-regression/
│   │       ├── exercise-01.ipynb
│   │       ├── exercise-02.ipynb
│   │       └── assets/
│   ├── labs/                        optional
│   └── exams/                       optional
└── example-course/                  demo course with all four folders
```

Use the same topic name in the folders of one course so they line up on that
course's site.

### Renaming files and folders

You can rename files, topic folders (and move a file between sections) without
breaking existing links. The build remembers where each file used to live in
`content/redirects.json` and writes a redirect from the old URL to the new one.
PDFs are copied to their old URL because a static host cannot redirect a `.pdf`
file.

`content/redirects.json` is generated, but it must be committed: CI rebuilds the
site from scratch, and this file is what tells it about past names. Run a build
after moving things and commit the changed file with the rest of your changes.

Only the course folder name (which is also the URL slug) is still fixed; see
[Course metadata](#course-metadata).

### Course metadata

Add a `course.toml` to the course folder:

```toml
title = "Data Science"
description = "Study notes, lectures and exercises."
order = 1
```

`order` controls the position on the course picker. If `course.toml` is missing,
the folder name is used as the title.

Do not rename a course folder after publishing, since its URL would change and
redirects only cover files and folders inside a course.

### Naming

The folder sets the section, and the start of the file name sets the label:

| Where / name starts with           | Label    |
|------------------------------------|----------|
| in `lectures/`, starts `lecture`   | Lecture  |
| in `exercises/`, starts `exercise` | Exercise |
| in `labs/`, starts `lab`           | Lab      |
| in `exams/`, starts `exam`         | Exam     |
| anything else, in any folder       | Notes    |

Rules:

- Use `lecture`, `exercise`, `lab` and `exam` exactly. Anything else is listed as Notes.
- Put files directly in the topic folder. Do not nest them deeper.
- `.ipynb` and `.md` are converted to HTML. `.pdf` is copied as-is and linked.
- Start every notebook with a `# Title` in the first markdown cell. It becomes the link text.
- Run all cells (Restart & Run All) before saving, because outputs are baked into the HTML.
- Math goes in notebooks (`$...$`). Plain `.md` files do not render LaTeX.

## Build

```bash
uv run tools/build.py             # build changed files
uv run tools/build.py --force     # rebuild everything
uv run tools/build.py --clean     # delete build/ and rebuild everything
uv run tools/build.py --course data-science   # build only one course
python -m http.server -d build    # preview
```

`--course` only updates that course. Run a normal build to refresh the root
course picker and remove stale course folders.

Preview URLs:

- `http://localhost:8000/` — course picker
- `http://localhost:8000/data-science/` — Data Science
- `http://localhost:8000/example-course/` — demo course

Then `git add . && git commit && git push`.

## Add a course

1. Create `content/<course-slug>/course.toml`.
2. Add `lectures/` and `exercises/` folders, plus `labs/` or `exams/` if needed.
3. Add topic folders named `NN-slug` and put files inside them.
4. Run `uv run tools/build.py --force` and preview the new course.
5. Commit and push. The course appears on the root page automatically.

The `example-course/` folder is a small demo showing all four sections. Delete it
when you no longer need it.

## Rules

- Edit only `content/`. `build/` is generated and safe to delete.
- Renaming files and topic folders is safe; run a build and commit the updated
  `content/redirects.json` so old links keep redirecting.
- Do not rename a course folder after publishing, since its URL is the slug.
- Keep big datasets out of git (`content/<course>/<section>/<topic>/data/` is gitignored).
- If the build prints `FAILED`, open that notebook, Restart & Run All, save, and build again.
