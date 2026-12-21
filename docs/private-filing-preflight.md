# Private filing preflight

This local tool pairs draft passages with questions and historical source passages. It covers selected records in 36 states, DC and twelve held FERC audit form contexts. It does not validate numeric/XBRL form fields, determine compliance, predict a case outcome or assign a risk score. [Latest tests and added states](state-coverage-validation-2026-11-28.md).

State keys: AR, AZ, CA, CO, CT, DE, FL, ID, IL, IN, KS, KY, LA, MD, MN, MO, MS, MT, ND, NE, NJ, NM, NY, OR, PA, RI, SC, SD, TN, TX, UT, VA, WA, WI; also DC and FERC. Many states have only one dated source. Coverage is selected historical evidence, not complete dockets or statewide history.

## Start a review

Use the existing Python pipeline environment. No new runtime package, API key or external service is needed. Run from this repository:

```sh
mkdir -p "$HOME/.local/share/ferc-preflight"
python -m pipeline.preflight review "/absolute/path/to/draft.pdf" \
  --jurisdiction VA --as-of 2026-11-28 \
  --output "$HOME/.local/share/ferc-preflight/review-01.json"
python -m pipeline.preflight serve --port 8765
```

Open the loopback URL printed by the server. If the port is busy, use `--port 0` to choose an available local port. Select the generated JSON packet, then click **Open review**. The viewer validates immutable draft/source fields against the local catalog. Use the page picker and previous/next controls for long filings, and topic/status filters to narrow the question list. Draft links select the cited page and scroll to the exact highlighted text. Sticky Questions, Draft, Export and Explorer shortcuts and a Back control keep long reviews navigable; historical links open official sources or hash-checked cached public PDFs.

For South Carolina use `--jurisdiction SC`. For FERC use `--jurisdiction FERC --form 1` (or `2`, `3-Q`, `6`, `6-Q`, `60`, `65`, `552`, `549D`, `501-G`, `580`, `714`).

Filtering uses report context, not passage-specific applicability. Two legacy tags are corrected with quoted audit-scope receipts: Ohio Power's `3` becomes `3-Q`; NET Mexico's superseded `549` mention becomes the audited `549D`. The viewer discloses both corrections and their exact PDF pages.

`--company "Exact source company"` and `--docket "Exact docket"` prioritize matches; they do not exclude other same-jurisdiction examples. `--analogies` explicitly enables other jurisdictions, clearly labeled as analogies rather than applicable precedent. A historical source needs a recorded date on or before `--as-of`; receipts distinguish issuance, filed/entered and printed document dates. A signature date does not prove public availability or commission adoption. An identical source PDF is excluded from its own review evidence. Caption receipts also correct a document label when the held URL identifies a different filing. An unverified day remains unknown and is excluded from the cutoff.

## Inputs and limits

- PDF: physical PDF pages, PyMuPDF text extraction; no OCR. An encrypted or malformed PDF is rejected. Low-text pages remain visible as limited/unavailable, not issue-free.
- UTF-8 `.txt`: one text section, explicitly without invented PDF page numbers.
- Page-indexed JSON: `{"pages":[{"page":7,"text":"Exact supplied page text…"}]}`. Page labels are supplied by the user and have not been verified against a PDF.

Limits are 50 MiB input bytes, 500 PDF/supplied pages, 8 million extracted characters, 3,000 characters per searched draft segment, 100 suggested questions and 24 MiB per packet. A supplied page label may retain its original number (for example, 868); the cap counts supplied pages. PDF extraction runs in a disposable process with a 45-second wall-clock deadline, a 40-second CPU allowance and a 1 GiB data-segment limit on supported POSIX systems. It is not a security sandbox. Coverage exposes searched segments and omitted questions. Short, visibly garbled, table-of-contents and overlong text may be unsearched; review the original filing for layout, tables, images and text outside the admitted segments. No matches never means an all-clear.

Large packets can take tens of seconds to validate on import and export because each action rechecks the review. A near-limit synthetic text review took about 24 seconds per action on the tested machine; timings vary. Keep the viewer open while it reports validation in progress, or use Clear to discard the pending import.

## Questions and audit history

Each catalog topic has its own suggested question. The wording names the checks that recur in held FERC audit findings on that topic, such as Commission approval of depreciation rates or the split of membership dues between lobbying and other activities. [Recurring FERC audit failure patterns](audit-failure-patterns.md) lists the counts behind them; regenerate it with `python -m pipeline.failure_patterns` after the corpus changes.

When eligible sources include audit findings on a matched topic, the question card shows how many audit findings and audit reports have a verified passage on that topic, and their issue-date range. The count uses the same jurisdiction, form and as-of scope as the review. It is context for the reviewer, not a score, risk estimate or prediction, and the server rejects a packet whose counts were edited.

Four topics exist only in the checker, not in the public explorer: income taxes and deferred income taxes, regulatory assets and liabilities, merger and acquisition costs, and asset retirement obligations. They come from recurring FERC audit findings that had no explorer topic. Their terms live in `PREFLIGHT_ONLY_RULES` in `pipeline/preflight_catalog.py` and are matched in a separate pass, so they never displace passages for explorer topics.

A catalog rebuild needs every previously verified source PDF in `data/raw/`. Project threads keep a durable copy in the project folder `source-pdf-cache/raw/`; copy it into `data/raw/` before `--verify` or a rebuild.

## Edit and save

Edit questions, reviewer status and notes in the viewer. Source quotes, dates, roles, outcomes, hashes and draft citations are read-only. Negation/exception terms are flagged as context; they are not interpreted as a violation. Repeated exact draft segments share one question per topic and show an occurrence count. Unsupported questions are omitted rather than supplied with an invented citation.

Click **Export review packet** with a new absolute `.json` path in an existing private directory. Choose an unshared folder that is not cloud-synced. The server rejects every path inside this repository, its other worktrees, or another Git checkout, including resolved symlinks. It completes an owner-only file before publishing it and never overwrites an existing file; a failed write leaves no partial packet.

Selecting/opening a packet and editing a note do not save anything. Export before opening another packet, reloading, navigating away, or closing the tab. **Clear this session** clears in-memory review state and cancels a pending import; it does not delete explicitly saved packets. Back to explorer opens the public original page; the sticky Explorer link does the same during a long review. Neither carries draft data or a referrer. Leaving the viewer clears in-memory state before a browser-history return; export first.

Private edit fields disable spellcheck, autocomplete and autocorrection, and the page requests no translation. If edits change while an export is pending, the completed export is labeled as an earlier version and the newer edits remain unsaved.

Packets record the input byte hash, extractor, engine/rules version, source catalog version, scope, exact draft text/citations and selected historical evidence. Retain the original filing: an imported packet is not a signed attestation of its original bytes. Validation rechecks source inventory and deterministic question/citation consistency, not the original file. Same bytes and versions produce the same evidence IDs. Adding unrelated states does not invalidate saved work when the scoped inventory/results remain identical. Changes to rules or the review's source inventory require regenerating the packet, so changed evidence cannot silently inherit an old assessment.

## Privacy and source coverage

Raw filings are read by the CLI on this machine. The viewer uses a browser file picker; validation and explicit export send packet data only to its loopback server. No draft, filename, hash, notes or matched terms are sent to a remote service. No analytics, model calls, browser storage, raw-filing upload route, directory listing or automatic persistence is included. The server binds only `127.0.0.1`, checks Host/Origin and a session token for POSTs, returns `no-store`, and logs no request bodies. Clear the viewer or close its tab, then stop it with Ctrl-C when finished. Stopping the server does not erase draft text from an open browser tab.

Keep private inputs and saved packets outside Git and outside the public site's directories. The committed `data/preflight_catalog.json` contains only historical public-source evidence; it never contains imported drafts or reviewer work. Reviewed position/outcome annotations preserve party requests, staff recommendations, agreements and commission determinations. Other admitted historical evidence is a labeled excerpt, not a newly inferred finding or adopted rule. Generic leads exclude citation-list footnotes, biographies and exhibit inventories. Manually reviewed numbered testimony retains its original line numbers.

Coverage counts held, form/date-compatible, verified and actually searched documents separately. Commission reference records are held in the inventory but excluded from utility-case questions. A source without a verified passage contributes no flag. Quoted document jurisdiction identifies the filing's origin; it does not establish the applicability of an attached or quoted rule. Current legal effect and complete docket coverage are not asserted. Human relevance/time-saving evaluation remains unperformed.

Maintainers can recheck all admitted public quotations and hashes with `python -m pipeline.preflight_catalog --verify` when the public PDF cache is present. Normal private reviews need only the committed catalog and make no source downloads. Rebuild with `python -m pipeline.preflight_catalog --verified-at YYYY-MM-DD`; omitting `--states` preserves the current jurisdiction set. A missing/changed previously verified PDF cannot silently erase its snapshot: restore the verified public cache before rebuilding. A rebuild validates the previous saved payload and source inventory before applying current passage rules to the replacement; normal reviews always use current passage checks. Catalog publication is atomic. Each quotation is checked against the same in-memory bytes whose hash is recorded.

Replay public cases with `python -m pipeline.preflight_evaluate --out /absolute/path/to/public-qa.json --evaluated-at YYYY-MM-DD`. The command accepts held report IDs, never private filing paths; it verifies public PDF bytes before invoking the actual review CLI. It tests the latest eligible public input per jurisdiction and held FERC form, with optional `--extra-reports` IDs. Only public identifiers, source hashes, extractor versions, result fingerprints, coverage counts and timings enter the QA receipt. Temporary review packets are removed after each case. Zero questions in an early case may mean no eligible historical evidence, not that the filing is issue-free.
