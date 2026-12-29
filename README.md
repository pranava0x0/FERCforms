# FERC Document Analysis

Static tooling to **download, extract, structure, and visualize FERC audit reports** — surfacing the findings of noncompliance and corrective recommendations that recur across the corpus.

The first module is the **FERC Audit Explorer** — electric (Form 1), gas (Form 2) and oil (Form 6) audits. The longer-term goal is an *"audit-my-document"* tool that flags likely issues in a filing using patterns mined from historical audits.

The explorer holds <!-- count:records -->607<!-- /count --> records in **five collections, one per tab**, each with its own top stats/patterns:

- **FERC Audits** (<!-- count:ferc_audit -->127<!-- /count -->): FERC audit reports, parsed into findings → recommendations. <!-- count:partly_captured -->61<!-- /count --> of them hold fewer recommendations than FERC says it made, and <!-- count:not_held -->16<!-- /count --> completed audits are not held yet; `python -m pipeline.ferc_counts` lists both.
- **Prudence Reviews** (<!-- count:prudence_review -->50<!-- /count -->): FERC and state prudence determinations (formal challenges, fuel/cost prudence, ALJ decisions).
- **State PUC Audits** (<!-- count:state_audit -->113<!-- /count -->): state commission rate, fuel-cost and management audits.
- **State Rate Cases** (<!-- count:state_rate_case -->227<!-- /count -->): rate-case orders, testimony and settlements, listed for reference.
- **State Reference Docs** (<!-- count:state_reference -->90<!-- /count -->): related state commission documents that are not an audit of a utility.

FERC audits **and** the PA management & operations audits are structured into verbatim findings → recommendations; other prudence orders and state docs (legal orders, testimony, settlements) are **metadata-only** — captured with their source link + full provenance, "Listed for reference" (see [DATA_STRUCTURE.md §8](DATA_STRUCTURE.md); per-source acquisition in [docs/data-sources.md](docs/data-sources.md)).

## Principles

- **Static-first.** A Python CLI pipeline produces JSON; a vanilla HTML/CSS/JS site (`docs/`) reads it. Hosted on GitHub Pages. No backend, no framework.
- **Source.** FERC publishes final audit reports at <https://www.ferc.gov/audits>; this corpus covers reports **issued 2014–present**. Every record carries its source URL and capture date.

## Layout

```
pipeline/      CLI stages: listing → backfill → fetch → extract → structure → patterns → build
  config.py    single source of truth (paths, URLs, tunables)
data/
  listing.json scraped audit index (the seed; committed)
  raw/         downloaded PDFs (gitignored — re-fetchable from listing.json)
  processed/   per-report extracted text + structured JSON
docs/          GitHub Pages site (HTML/CSS/JS) + baked data/*.json
tests/         pytest suite
```

## Quickstart

```bash
pip install -r requirements.txt          # all deps already present in this env

python -m pipeline.listing                # parse data/listing.json from the live snapshot (71 reports, 2019+)
python -m pipeline.backfill               # add FY2014-2018 from a Wayback snapshot (+49 -> 120; ferc.gov-only)
python -m pipeline.sources                # ingest prudence reviews + state PUC audits from data/seeds/*.json (metadata-only)
python -m pipeline.fetch                  # download report PDFs -> data/raw/ (rate-limited, cached)
python -m pipeline.classify               # tag each PDF by FERC form -> industry (electric/gas/oil)
python -m pipeline.extract                # PDF -> per-page text (all reports; --limit N to cap)
python -m pipeline.structure              # text -> findings + recommendations (+ FA/PA audit_type)
python -m pipeline.patterns               # cross-report themes
python -m pipeline.build                  # bake docs/data/*.json + llms.txt (all forms)

python -m pipeline.static_counts          # fill the counts in README and the About pages
python -m pipeline.ferc_counts            # list audits that hold less than FERC says it found

python -m http.server -d docs 8000                       # preview at http://localhost:8000
pytest -q                                                # run the test suite
```

**Scope:** all FERC utility audits — electric (Form 1), gas (Form 2) and oil (Form 6),
both financial (FA) and non-financial (PA), for every available year. The live /audits page
lists 2019+; FY2014-2018 are backfilled from a saved Internet Archive Wayback snapshot
(ferc.gov-origin only — see [ISSUES.md](ISSUES.md)). The pipeline is **idempotent**
(re-runs skip cached downloads), and the whole corpus is structured end-to-end.

## Project docs

- [AGENTS.md](AGENTS.md) — project rules and commands (CLAUDE.md just imports it)
- [DATA_STRUCTURE.md](DATA_STRUCTURE.md) — the document/data model across FERC docs
- [docs/data-sources.md](docs/data-sources.md) — how every document is acquired, per regulator (scraping guide)
- To refresh or extend the dataset, use the **refresh-ferc-data** skill (`.claude/skills/refresh-ferc-data/`)
- [BACKLOG.md](BACKLOG.md) · [ISSUES.md](ISSUES.md) · [security.md](security.md)
