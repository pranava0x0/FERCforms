# FERC Document Analysis

A static explorer of utility audits and regulatory cases (`docs/`), plus a local-only filing-review tool (`tools/preflight/`). Python 3.9+ pipeline, Pydantic schemas, vanilla HTML/CSS/JS. No new framework or paid service.

## Working here

- Check Git status first. Never stash, reset or overwrite someone else's changes, or run overlapping pipeline stages on the same records.
- Check [BACKLOG.md](BACKLOG.md) and [ISSUES.md](ISSUES.md) before starting; add new requests to the backlog.
- Decide routine choices within the request yourself. Explain schema, editorial and migration changes before making them.
- Keep changes small. Use plain language, and say what passed, failed or wasn't checked.

## Source data

- Official sources only: `.gov`, legacy `*.state.xx.us`, or the allowlist in `pipeline.sources`. Never invent a URL or use a third-party mirror. Read the PDF's caption and pages 1–3 before labeling utility, docket, type and date.
- Quote findings and recommendations exactly, with source URL, capture date, physical PDF page and source hash. Unknown values stay explicit; never infer a day from a month or URL.
- Never present a request, position or recommendation as an adopted outcome, or infer legal effect from a caption. Stance, sentiment and contested judgments need a curator. No compliance, trust or credibility scores.
- Label dollar figures "Amount cited", with their sentence and page. Don't sum them or call them refunds, disallowances or harm. Never mix nominal and real dollars in one series; missing years are gaps, not zero.
- Five collections: `ferc_audit`, `prudence_review`, `state_audit`, `state_rate_case`, `state_reference`. Keys live in `pipeline/build.py`; frontend copies must pass parity tests. Commission self-audits, templates and administrative records are references.
- State and legal documents stay metadata-only unless a parser is validated for that format. Parsers need structural anchors, bounded regions, document-type dispatch and a check against any self-stated count. Keep the garbage-text guard green.
- Never hand-edit `docs/data/*` or `docs/llms*.txt`. Edit seeds, reviewed sidecars or source records, regenerate, inspect the diff, and commit inputs and outputs together.
- Preserve reviewed records. Use `--ids … --overwrite` only for a deliberate correction; never bulk-restructure or run a from-scratch pipeline. Only Git-indexed `report.json` files publish: `git add -f` approves a reviewed one, and `--exclude-untracked` only leaves local artifacts out.
- Don't bypass access challenges. Cache downloads, identify the client, limit rate and size, and back off on 429. Record inaccessible sources instead of looping. Process large PDFs one at a time.
- One failed discovery can be logged and skipped; schema, source or publication failures must stop. Checkpoint ingests in `data/ingest_log.jsonl` and `data/ingest_manifest.jsonl`.

Recipes and safe stage order: [data sources](docs/data-sources.md) and the [refresh skill](.claude/skills/refresh-ferc-data/SKILL.md).

## Private preflight

- Drafts, packets and reviewer notes stay local, outside any Git checkout or synced folder. Never publish them, send them to a model or remote service, or log their text, filenames or notes. Test with synthetic drafts or public PDFs.
- Keep loopback binding, Host/Origin/session checks, bounded disposable PDF parsing, text-only rendering and explicit, exclusive, owner-only exports. No autosave or browser storage. Clear cancels pending imports, leaving the page clears state, and an older export never marks newer edits saved.
- Every question needs an exact draft citation and a verified historical passage. Keep source claims read-only and separate from human edits. Preserve date/form scope, self-source exclusion and position/outcome distinctions. No match is not an all-clear: disclose missing, scanned, unsearched and capped material.
- Catalog rebuilds keep jurisdictions and verified source bytes; never silently drop missing or changed sources. Previous-snapshot migration validation is build-only; normal reviews use strict validation. [Usage](docs/private-filing-preflight.md).

## Code and UI

- Reuse existing modules. Keep one definition per shared value and test unavoidable copies. Type functions, use `pathlib` and `logging`, validate external data strictly, and never swallow errors.
- No house visual style: don't import a look from other projects.
- Render external and draft text as text. Handle loading, empty, error and null states ("Not stated", never blank). Visibly mark generated text.
- Keep source excerpts, review questions and topic matches visibly separate from findings. Keep source links and dates.
- Colors are CSS tokens; status colors stay distinct from the accent. Both themes need 4.5:1 text contrast. Controls need 44px touch targets and visible keyboard focus. Honor reduced motion.
- Check 375×812, 768×1024 and desktop in real Playwright rendering, with no page overflow. Keep first load small, load report details on demand, and measure clicks/scroll to first report before and after navigation changes.

## Checks

| Task | Command |
| --- | --- |
| Unit/data | `python -m pytest -q --ignore=tests/e2e` |
| Browser (Python ≥3.10, Chrome) | `python -m pytest tests/e2e -q` |
| Contrast | `python -m pytest tests/test_palette.py -q` |
| Preview | `python -m http.server -d docs 8000` |
| Seed inventory | `python -m pipeline.seed_inventory --jurisdiction VA SC` |
| Ingest a seed | `python -m pipeline.sources --seed data/seeds/FILE.json` |
| Regenerate site data | `python -m pipeline.build`, `python -m pipeline.patterns`, `python -m pipeline.csv_export`, `python -m pipeline.static_counts` |
| Audit failure patterns | `python -m pipeline.failure_patterns` |
| Private review | `python -m pipeline.preflight review INPUT --jurisdiction VA --as-of YYYY-MM-DD --output /private/new.json` |
| Private viewer | `python -m pipeline.preflight serve --port 0` |
| Verify catalog | `python -m pipeline.preflight_catalog --verify` |
| Public-case replay | `python -m pipeline.preflight_evaluate --out /absolute/public-qa.json --evaluated-at YYYY-MM-DD` |

- Add a regression test for each reproduced bug. Run the full suite for substantial changes; UI changes also need browser and contrast checks. A skipped check is not a pass.
- Before installing or upgrading packages, check [security.md](security.md) and the [advisory index](https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt); refresh a sweep older than seven days. Keep versions pinned.

## Commits and PRs

- Run `git config core.hooksPath .githooks` once per clone. Never use `--no-verify`, amend pushed commits or weaken the credential ignore rules. Keep the existing commit identity.
- No secrets, personal names, personal emails, local device paths or Claude session/project links in files, comments, commits or PRs. Review the diff for them before pushing.
- Never credit an AI agent: no co-author trailers or "Generated with" lines.
- Confirm every intended file reached the commit. Open and merge PRs only within the user's granted scope, after checking review feedback.
