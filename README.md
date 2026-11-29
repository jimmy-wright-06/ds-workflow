# Data Science

Study notes, lectures and exercises. The site is generated from `content/`, so you only ever add files there.

## Structure

`content/` has two fixed folders, `lectures/` and `exercises/`. Inside each, every topic is a folder named `NN-slug` (`NN` sets the order, `slug` becomes the title):

```
content/
├── lectures/
│   └── 02-linear-regression/        -> "Linear Regression"
│       ├── lecture-01.ipynb         extended lecture explanation
│       ├── lecture-01.pdf           lecture slides (opens in a new tab)
│       ├── cheatsheet.md            anything else becomes Notes
│       └── assets/                  images, referenced as assets/pic.png
└── exercises/
    └── 02-linear-regression/
        ├── exercise-01.ipynb
        ├── exercise-02.ipynb
        └── assets/
```

Use the same topic name in both folders so they line up on the site.

### Naming

The folder sets the section, and the start of the file name sets the label:

| Where / name starts with           | Label    |
|------------------------------------|----------|
| in `lectures/`, starts `lecture`   | Lecture  |
| in `exercises/`, starts `exercise` | Exercise |
| anything else, in either folder    | Notes    |

Rules:

- Use `lecture` and `exercise` exactly (watch the spelling of `exercise`). Anything else is listed as Notes.
- Put files directly in the topic folder. Do not nest them deeper.
- `.ipynb` and `.md` are converted to HTML. `.pdf` is copied as-is and linked.
- Start every notebook with a `# Title` in the first markdown cell. It becomes the link text.
- Run all cells (Restart & Run All) before saving, because outputs are baked into the HTML.
- Math goes in notebooks (`$...$`). Plain `.md` files do not render LaTeX.

## Build

```bash
uv run tools/build.py             # build changed files
uv run tools/build.py --force     # rebuild everything
python -m http.server -d build    # preview at http://localhost:8000
```

Then `git add . && git commit && git push`.

## Rules

- Edit only `content/`. `build/` is generated and safe to delete.
- Do not rename a topic folder after publishing, since links to it would change.
- Keep big datasets out of git (`content/*/*/data/` is gitignored).
- If the build prints `FAILED`, open that notebook, Restart & Run All, save, and build again.