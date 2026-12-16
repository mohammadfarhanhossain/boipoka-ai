# Merge notes — Boipoka AI lineage consolidated into this repo

This repository is the single home for what used to be three local folders:

| Folder | Period | Role |
| --- | --- | --- |
| `on time book data scraping` | Nov 8–9, 2026 | First end-to-end build: Flask app + `salesman/` package + 262MB catalogue FTS DB + master CSV + generated datasets. Has its own old GitHub history. |
| `on time book data scraping - progressive` | Nov 10–11, 2026 | Progressive two-tier comparator iteration; `salesman/` here is byte-identical to this repo's package for shared modules. No git repo. |
| `boipoka ai` (this repo) | Dec 10, 2026 → | Production app evolved from the progressive tree. |

## How the merge was decided (hash comparison)

Every shared code file was hash-compared across the three trees:

- `salesman/` modules that are identical everywhere needed no action.
- Files where this repo differs are the **newer** versions (e.g. `comparator_engine.py` matches progressive exactly; `salesman_engine.py`, `rag_engine.py`, `catalog_fts.py`, `book_graph.py`, `search_engine.py`, `config_manager.py` exist here in their newest form; the older scraping folder lacks `book_graph`/`search_engine`/`config_manager` entirely).
- `salesman/boipoka_chat_ui.py`: this repo's version supersedes progressive's — progressive still had a simulated Google login (`prompt()` with a hardcoded fake email) and a missing `</button>`; this repo has real OAuth redirects plus the GitHub button.
- `app.py`: this repo's 278KB full app supersedes scraping's 217KB and progressive's 36KB partial variant. The scraping folder's uncommitted edits were on the older lineage and were not carried over.

## What was merged in from the legacy folders

- `static/salesman-widget.js` (from scraping) — the `/widget.js` route serves this file; Boipoka was returning the `// widget not found` stub without it.
- `master_combined_catalog.csv` (24MB, from scraping) — catalogue rebuild source for `salesman/catalog_fts.py`; the server warned it was missing.
- `dataset/` (Alpaca + ShareGPT Bengali instruction JSONL + manifest, from scraping) — output of `salesman/dataset_pipeline.py`, which expects `dataset/` at the project root.
- `tools/legacy-scraping/` — one-off check/test scripts from scraping (`test_rag_pipeline.py`, `check_images_in_csv.py`, DB/image checks, live-compare experiment + its requirements).
- `legacy/bookprise-comparing-scraper/` — the standalone BookPrice comparing scraper (own git history excluded), kept as legacy reference.
- `docs/legacy-scraping-readme.md` — the November README, kept for history.

## What was NOT merged (and why)

- **Databases**: this repo's December SQLite stores are the newest; the legacy folders' DBs are ancestors (the Nov 9 catalogue DB is already preserved here as `catalog_fts.sqlite3.bak`). All `*.sqlite3` stay gitignored.
- **Secrets**: no `config.json`/`.env` files were copied from anywhere (see `config.json.example`).
- Progressive's `run.bat` and partial `app.py`/`config.json`: superseded/trivial, skipped.
- `scratch/*.pyc` and nested `.git` directories: excluded.

## Local legacy folders

The two `on time book data scraping*` folders remain on disk as archives;
their code is superseded by this repo. They can be deleted once this merge
is confirmed — their GitHub history (scraping folder's remote) is unaffected.
