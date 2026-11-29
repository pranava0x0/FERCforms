# Private filing preflight

This local tool pairs draft passages with questions and historical source passages. It supports VA, SC, CA, FL, IL, MO, NJ, NY, PA and held FERC audit form contexts, including Forms 1, 2 and 6. It does not validate numeric/XBRL form fields, determine compliance, predict a case outcome or assign a risk score. [Validation and source coverage](private-preflight-validation-2026-11-28.md).

## Start a review

Use the existing Python pipeline environment. No new runtime package, API key or external service is needed. Run from this repository:

```sh
mkdir -p "$HOME/.local/share/ferc-preflight"
python -m pipeline.preflight review "/absolute/path/to/draft.pdf" \
  --jurisdiction VA --as-of 2026-11-28 \
  --output "$HOME/.local/share/ferc-preflight/review-01.json"
python -m pipeline.preflight serve --port 8765
```

Open the loopback URL printed by the server. If the port is busy, use `--port 0` to choose an available local port. Select the generated JSON packet, then click **Open review**. The viewer validates immutable draft/source fields against the local catalog. Draft links jump to the exact extracted text; historical links open official sources or hash-checked cached public PDFs.

For South Carolina use `--jurisdiction SC`. For FERC use `--jurisdiction FERC --form 1` (or `2`, `3-Q`, `6`, `6-Q`, `60`, `65`, `552`, `549D`, `501-G`, `580`, `714`). Filtering uses report context, not passage-specific applicability. Two legacy tags are corrected with quoted audit-scope receipts: Ohio Power's `3` becomes `3-Q`; NET Mexico's superseded `549` mention becomes the audited `549D`. The viewer discloses both corrections and their exact PDF pages. `--company "Exact source company"` and `--docket "Exact docket"` prioritize matches; they do not exclude other same-jurisdiction examples. `--analogies` explicitly enables other jurisdictions, clearly labeled as analogies rather than applicable precedent. Every historical passage must have an issuance date on or before `--as-of`. An identical source PDF is excluded from its own review evidence.

## Inputs and limits

- PDF: physical PDF pages, PyMuPDF text extraction; no OCR. An encrypted or malformed PDF is rejected. Low-text pages remain visible as limited/unavailable, not issue-free.
- UTF-8 `.txt`: one text section, explicitly without invented PDF page numbers.
- Page-indexed JSON: `{"pages":[{"page":7,"text":"Exact supplied page text…"}]}`. Page labels are supplied by the user and have not been verified against a PDF.

Limits are 50 MiB input bytes, 500 PDF/supplied pages, 8 million extracted characters, 3,000 characters per searched draft segment, 100 suggested questions and 24 MiB per packet. A supplied page label may retain its original number (for example, 868); the cap counts supplied pages. PDF extraction runs in a disposable process with a 45-second deadline and CPU/memory limits where supported by the OS. It is not a security sandbox. Coverage exposes searched segments and omitted questions. Short/low-text, table-of-contents and overlong text may be unsearched; review the original filing for layout, tables, images and text outside the admitted segments. No matches never means an all-clear.

## Edit and save

Edit questions, reviewer status and notes in the viewer. Source quotes, dates, roles, outcomes, hashes and draft citations are read-only. Negation/exception terms are flagged as context; they are not interpreted as a violation. Repeated exact draft segments share one question per topic and show an occurrence count. Unsupported questions are omitted rather than supplied with an invented citation.

Click **Export review packet** with a new absolute `.json` path in an existing private directory. Choose an unshared folder that is not cloud-synced. The server rejects every path inside this repository, its other worktrees, or another Git checkout, including resolved symlinks. It completes an owner-only file before publishing it and never overwrites an existing file; a failed write leaves no partial packet. Selecting/opening a packet and editing a note do not save anything. Export before opening another packet, reloading, or closing the tab. **Clear this session** clears in-memory review state and cancels a pending import; it does not delete explicitly saved packets.

Packets record the input byte hash, extractor, engine/rules version, source catalog version, scope, exact draft text/citations and selected historical evidence. Retain the original filing: an imported packet is not a signed attestation of its original bytes. Validation rechecks source inventory and deterministic question/citation consistency, not the original file. Same bytes and versions produce the same evidence IDs. Adding unrelated states does not invalidate saved work when the scoped inventory/results remain identical. Changes to rules or the review's source inventory require regenerating the packet, so changed evidence cannot silently inherit an old assessment.

## Privacy and source coverage

Raw filings are read by the CLI on this machine. The viewer uses a browser file picker; validation and explicit export send packet data only to its loopback server. No draft, filename, hash, notes or matched terms are sent to a remote service. No analytics, model calls, browser storage, raw-filing upload route, directory listing or automatic persistence is included. The server binds only `127.0.0.1`, checks Host/Origin and a session token for POSTs, returns `no-store`, and logs no request bodies. Stop it with Ctrl-C when finished.

Keep private inputs and saved packets outside Git and outside the public site's directories. The committed `data/preflight_catalog.json` contains only historical public-source evidence; it never contains imported drafts or reviewer work. VA/SC use reviewed position/outcome annotations, preserving party requests, staff recommendations, agreements and commission determinations. Other admitted historical evidence is a labeled excerpt, not a newly inferred finding or adopted rule.

Coverage counts held, form/date-compatible, verified and actually searched documents separately. A source without a cached verified passage contributes no flag. Quoted document jurisdiction identifies the filing's origin; it does not establish the applicability of an attached or quoted rule. Current legal effect and complete docket coverage are not asserted. Human relevance/time-saving evaluation remains unperformed.

Maintainers can recheck all admitted public quotations and hashes with `python -m pipeline.preflight_catalog --verify` when the public PDF cache is present. Normal private reviews need only the committed catalog and make no source downloads.
