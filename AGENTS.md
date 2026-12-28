# FERC Document Analysis

## Purpose and stack

A static explorer of utility audits and regulatory cases, plus a local filing-review tool. Findings and recommendations are verbatim source data; topic excerpts and review questions are separate reading aids. Use the existing Python 3.9+ pipeline, Pydantic schemas and vanilla HTML/CSS/JS. The public site is `docs/`; private viewer assets are `tools/preflight/`. No new framework or paid service.

## Before work

- Inspect Git status, branches/worktrees and other sessions’ edits. Use an owned branch/worktree; never stash, reset or overwrite someone else’s changes. Do not run overlapping pipeline stages against the same records.
- Read relevant code before editing. Check [BACKLOG.md](BACKLOG.md) and [ISSUES.md](ISSUES.md); read [DESIGN.md](DESIGN.md) for UI and editorial work. Add newly requested work to the backlog.
- Explore → plan → code → verify. For substantial changes, compare approaches and record the chosen scope before editing. Routine choices within granted scope do not need another approval. Explain editorial/schema changes and migrations before implementation.
- Keep changes small and complete each requested item. Test, document and commit at natural boundaries. Report what passed, failed or remains unverified; use plain language in UI, docs and PRs.

## Source and data safeguards

- Official government sources only: `.gov`, legacy `*.state.xx.us`, or the exact commission-domain allowlist in `pipeline.sources`. Discover a real document URL; never invent one or use a third-party mirror. Fetch the PDF and read its caption/pages 1–3 before labeling utility, docket, type and date. Keep source URL, capture date, physical PDF page and source hash with quoted evidence.
- Quote exactly. Do not paraphrase a quote, infer a day from a month/URL, promote a request or recommendation to an adopted outcome, or infer legal effect from a caption. Unknown values stay explicit. Stance/sentiment and contested editorial judgments require a curator. No compliance, trust or credibility scores.
- Five collections: `ferc_audit`, `prudence_review`, `state_audit`, `state_rate_case`, `state_reference`. Canonical keys are in `pipeline/build.py`; frontend mirrors must pass parity tests. Commission self-audits, templates and administrative records are references, not utility audits.
- State/legal documents stay metadata-only unless a format-specific parser is validated. Findings parsers need structural anchors, bounded regions, correct document-type dispatch and any available self-stated count. Unrecognized formats fall back to metadata-only. Keep the corpus garbage-text guard green.
- Preserve reviewed records on refresh. Use targeted `--ids … --overwrite` only for a deliberate correction; never bulk-restructure the corpus. Public stages publish only Git-indexed `report.json` files and stop on any other processed record; `git add -f` a reviewed record to approve it, and use `--exclude-untracked` only to leave local artifacts out.
- Edit seeds, reviewed sidecars or source records, then regenerate; never hand-edit `docs/data/*` or `docs/llms*.txt`. Commit seeds, processed records and their generated outputs together. New `data/processed/<id>/report.json` files may require `git add -f`; verify tracking and `git log -1 --stat`.
- The FERC audit index is browser-captured; older years use the saved Wayback snapshot. Do not bypass access challenges. Cache downloads, identify the client, rate-limit per host and back off on 429. Bound downloads/timeouts and record inaccessible sources instead of retry loops.
- Discovery can log an individual failure and continue; schema/source/publication failures must stop unsafe output. Checkpoint completed ingest units and update `data/ingest_log.jsonl` plus `data/ingest_manifest.jsonl` with failures and resume points. Large PDFs are processed one at a time.

## Private preflight

- Drafts, packets and reviewer notes stay local, outside every Git checkout and unshared/unsynced. Never publish them, send them to a model/remote service, or log their text, filenames or notes. Tests use synthetic drafts or public PDFs.
- Keep loopback binding, Host/Origin/session checks, bounded disposable PDF parsing, text-only rendering and explicit exclusive owner-only exports. No automatic saves or browser storage. Clear must invalidate pending imports; an older export must not mark newer edits saved. Leaving the page clears review state.
- Every suggested question needs an exact draft citation and verified historical passage. Keep source claims read-only and human edits separate. Preserve date/form scope, self-source exclusion and position/outcome distinctions. No match is not an all-clear; disclose missing/scanned/unsearched material and caps.
- Catalog rebuilds preserve jurisdictions and previously verified source bytes; never silently drop missing/changed sources. Previous-snapshot migration validation is build-only. Normal reviews use current strict validation. [Usage and maintenance](docs/private-filing-preflight.md).

## Code and UI

- Use existing modules and vocabulary. Add a helper only for a repeated need. Keep one canonical definition for shared values; test unavoidable mirrors. Type Python functions, use `pathlib.Path` and `logging`, and validate external data with strict schemas. No silent catch-all failures.
- Handle null, loading, empty and error states. Render external/draft text as text; retain source links and dates. Measure before optimizing. Keep first-load data small and load report details on demand.
- Test 375×812, 768×1024 and desktop widths, both themes and keyboard focus. Controls need 44px touch targets, readable contrast and no page overflow. Use existing color tokens/system fonts and `[hidden] { display:none }`.
- Measure paths to useful information: first report depth, source/report clicks, scroll distance, navigation and interaction time. Record before/after results with clear budgets; do not infer usability from a screenshot alone.
- Use real Playwright rendering for scrolling, lazy loading, animation and sticky layouts. Check visibility and viewport geometry before trusting pane measurements. Use distinct fixtures (`site_page`, `site_browser`), not names that shadow plugin fixtures.

## Verification and commands

Run from this checkout using the existing pipeline environment. Browser tests require Python ≥3.10 and the declared dev dependencies/maintained Chrome. Check [security.md](security.md) and the [advisory index](https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt) before package installs/upgrades; refresh a sweep older than seven days. Keep pinned dependencies.

| Task | Command |
| --- | --- |
| Unit/data checks | `python -m pytest -q` |
| Browser checks | `python -m pytest tests/e2e -q` |
| UI contrast | `python -m pytest tests/test_palette.py -q` |
| Public preview | `python -m http.server -d docs 8000` |
| Seed inventory | `python -m pipeline.seed_inventory --jurisdiction VA SC` |
| New source ingestion | `python -m pipeline.sources --seed data/seeds/FILE.json` |
| Public regeneration | `python -m pipeline.build`, `python -m pipeline.patterns`, `python -m pipeline.csv_export` |
| Audit failure patterns | `python -m pipeline.failure_patterns` |
| Private review | `python -m pipeline.preflight review INPUT --jurisdiction VA --as-of YYYY-MM-DD --output /private/new.json` |
| Private viewer | `python -m pipeline.preflight serve --port 0` |
| Catalog verification | `python -m pipeline.preflight_catalog --verify` |
| Public-case replay | `python -m pipeline.preflight_evaluate --out /absolute/public-qa.json --evaluated-at YYYY-MM-DD` |

For ingestion recipes and safe stage order, use [docs/data-sources.md](docs/data-sources.md) and the [refresh skill](.claude/skills/refresh-ferc-data/SKILL.md). Never apply a from-scratch pipeline sequence to the reviewed corpus.

- Add meaningful regressions for reproduced bugs, including real data shapes, boundaries and asynchronous failures. Run the full suite for substantial changes; UI changes also need browser and palette checks. Use the feature before declaring done.
- Inspect regenerated data diffs and source quotations. Confirm tests actually ran; distinguish missing optional-cache/browser checks from passes. Verify all intended files reached the commit; do not weaken credential ignore globs.
- Use bounded inline searches/Python for local analysis and simple lookups. Delegate only when authorized and worthwhile; source finders must dedupe against the inventory, fetch/read every candidate, return real URLs and log failures. Evaluate delegated results/cost when provided and record reusable lessons in the relevant guide or issue.
- Await tool-managed background jobs; no shell sleep/poll waiters. Stop only owned processes and leave other sessions untouched.
- Keep personal names, personal emails, local device paths (`/Users/…`, shared-folder mounts) and Claude session/project links out of files, comments, commit messages and PR text. Enable the commit-message filter once per clone: `git config core.hooksPath .githooks`.
- No secrets in code/logs, no `--no-verify`, no AI co-author trailers or tool credit lines in commits or PRs, no amendments to pushed commits. Respect existing commit identity. Review the diff for private information before pushing. Open/merge PRs only within the user’s granted scope; check independent review feedback before merge.
