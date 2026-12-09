# Transmission data refresh

Scope: held FERC completed-mile observations and dataset-44 transmission additions,
plus EIA's numeric GDP deflator. This does not refresh other document collections.
The original screenshot's Yes Energy/Ventyx population is not available here.

Use the existing project Python environment; no additional dependencies.

1. `python -m pipeline.transmission_accounts validate --live` compares a fresh
   official export with held filings. If changed, inspect the source and run
   `python -m pipeline.transmission_accounts refresh --force` to accept it.
   A fresh checkout also needs `refresh --force`: original XLSX archives are
   ignored and regenerated ZIP container hashes differ even when facts match.
2. `python -m pipeline.transmission_verify` compares every held fact and column
   against 100-row JSON API pages. Pages use a unique year/CID/filing/account sort and resume by query and dataset vintage;
   `--force` re-downloads all pages. A changed vintage aborts. The canonical
   export hash, not the most recent cache pointer, identifies the input.
3. `python -m pipeline.transmission_eia refresh --force` captures numeric annual
   and quarterly GDPDIUS values from EIA's STEO API; annual values must reconcile
   with the quarterly mean. Set EIA_API_KEY locally or use the public DEMO_KEY.
   Keys and echoed API request URLs must never enter receipts.
4. `python -m pipeline.transmission validate --live` checks pinned mileage
   documents. New report discovery still requires an official browser snapshot;
   see [methodology](docs/transmission-methodology.md).
5. `python -m pipeline.build`, unit tests, and `pytest tests/e2e` rebuild and check
   the actual chart, filters, CSV, citations, missing years and mobile layout.
   Review canonical and baked diffs together before committing.

Published captures and hashes are retained separately from validation dates.
Failures append to `data/transmission/ingest_log.jsonl`; incomplete runs never
replace a published snapshot. API validation proves agreement with public
source data, not the accuracy of a utility's books. Matching-filing selection
cannot detect a newer filing containing no transmission-addition facts.

For the session's separate VA/SC timeline, use the bounded discovery and
validation commands in [large-load methodology](docs/large-load-methodology.md).

If browser tests use a separate Python ≥3.10 environment, set
`PREFLIGHT_PYTHON=/absolute/path/to/the/pipeline/.venv/bin/python` so the existing
private-tool browser tests use the environment with the runtime dependencies.

## Account explorer and BAAJA sources

The normal `pipeline.build` also generates the annual account overview and deferred
utility detail. Both derive from the validated Form 1 snapshot; the overview pins
the detail file's hash so mixed deployments fail visibly. No new financial series
or chart-digitized values are introduced.

For the separate official BAAJA source roster, run `python -m pipeline.baaja capture`
(first capture), `python -m pipeline.baaja validate --live` (fresh hashes and exact
passages), then `python -m pipeline.baaja bake`. See
[scope and data gaps](docs/baaja-tool-assessment.md). Changed sources require review;
refresh is a pinned-source check, not automatic discovery of later legislation.


## December 9 expansion checkpoint

The VA application/policy-exhibit expansion is now included in normal large-load
validation. Use `--match 'Application|Order'` for the PUR-2026-00131 watcher to find
applications as well as orders; preserve each document’s literal role and date basis.
See [the expanded source record](docs/large-load-methodology.md). A timeout is logged
as access-unverified, not a source change or an empty docket. The December 9 refresh
retains the three unavailable SC PDFs at their last verified hashes.

## Rider T1 follow-through

`python -m pipeline.rider_t1 --live` checks the three reviewed tariff/workpaper/status
PDFs sequentially, preserves source/output bytes on failure, and regenerates the
seven-class allocation JSON and Markdown table. Without `--live`, it validates and
parses the pinned local PDF. Use it after source ingestion and before the normal
public build. This is a separate forecast workpaper series, never merged into
Form 1 additions. [Scope, source chain and commands](docs/rider-t1-followthrough.md).
