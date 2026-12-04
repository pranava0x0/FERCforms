# Private filing preflight

User-authorized run: November 28, 2026, through 22:00 America/New_York (03:00 UTC November 29). Work is isolated on `vibe/private-filing-preflight`, based on merged PR #19. The other Claude worktree and the public explorer are outside this change's editing scope.

## Approach

Use the specified local Python CLI plus vanilla-JavaScript viewer. A browser PDF framework would add a runtime library; a hosted upload service would add an unnecessary privacy boundary. Existing PyMuPDF extraction and a committed historical evidence catalog let the review work offline.

The CLI reads a PDF, UTF-8 text, or page-indexed JSON and reviews it in memory. Only an explicit output argument writes a private packet, outside repository/worktree publication paths. The loopback-only viewer imports packets through the File API and validates them with the local server; reviewer edits stay in browser memory. An explicit export saves via that server to a user-entered private path, with the same path protections. No automatic persistence, external API, analytics, model calls or raw-filing upload route.

## Evidence and scope

- Start with VA and SC's source-checked annotations; retain speaker, role and outcome distinctions. Add page-verified FERC audit findings and recommendations for Forms 1, 2, 6 and other held form contexts. These are historical reading leads, not predictions or validations of a form's numeric/XBRL fields.
- Expand to additional states from held, readable official sources, verifying every admitted quotation and physical PDF page. Do not infer findings from document descriptors. Track held/readable/verified/excluded counts and case/form coverage.
- Every suggested question links to an exact draft passage and at least one source passage with official URL, physical page, PDF hash, document identity/date, and evidence ID. Unsupported questions are withheld. Questions ask what support to review; they never declare a violation or approval prospect.
- Required as-of date; exclude future/undated sources. Optional utility/docket priority, exact FERC form filter, and explicit cross-state analogies. Matching uses existing topic vocabulary and explained literal keywords. Negation and boilerplate are visible context, not interpreted noncompliance.

## Privacy and limits

Inputs default to at most 50 MiB / 500 PDF pages, with bounded text and packet sizes. Reject encrypted/malformed/oversized inputs and expose low-text pages without claiming OCR or an all-clear. Text inputs have no invented PDF pagination. Imports render as text; historical citations are immutable. Reviewer status, edited questions and notes remain separate. Packet versions record draft hash, extractor, rules and corpus identity for deterministic replay.

Serve only the viewer assets on loopback, with no directory listing, request-body logs or permissive CORS. Guard Host/Origin and explicit export requests. No draft enters `docs/`, corpus seeds, processed reports, generated public data, Git, or remote review tools. Fixtures use synthetic drafts or already-public documents.

## Delivery and verification

1. Implement catalog + CLI and negative/input/resource/source tests; commit working source contracts.
2. Implement local viewer, source/draft navigation, reviewer actions and explicit export/reload; test real CLI → browser → local export. Verify no non-loopback network requests or automatic disk writes, hostile strings, cutoff, empty/scanned/error states, 375×812 and dark mode.
3. Test additional whole cases/forms/states, add only verified evidence, document coverage and failures. Open a PR, review its diff and any new comments, fix valid issues, and rerun affected/full checks. Keep adding supported state coverage within the run window; leave a clear final resume point.

No new themes, subjective stance labels, risk scores, automatic legal conclusions or amount aggregation are introduced. Human relevance and time-saving measurements remain future work.
