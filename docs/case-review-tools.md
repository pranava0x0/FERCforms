# Tools for reviewing utility filings before a case

**Status:** the bounded VA/SC case-preparation brief is implemented, with 32 source-checked annotations across 13 cases. [Implementation and validation](case-preparation-validation-2026-11-28.md). Private filing preflight and the amount/position workbook remain specifications.
Prepared 2026-11-28. The corpus measurements below were taken before this session's refresh and
expansion; they are a baseline, not the final size of the refreshed library. No user research or
regulatory-outcome prediction has been performed. The personas and usability targets are product
hypotheses to test with reviewers.

## Decision and implementation order

Build a **case preparation brief** first: a reviewer chooses a utility, jurisdiction, issue, and
review date, and receives relevant historical source passages with explicit coverage gaps. Then
add **filing preflight**, which connects a locally supplied filing to that evidence and a checklist
of questions. Build an **amount and position comparison workbook** after the evidence model can
distinguish a request, a party's position, and a commission's determination.

| Priority | Tool | Reviewer value | Current foundation | Additional work |
| --- | --- | --- | --- | --- |
| 1 | Case preparation brief | Find the issues and source passages worth reading before a case | Existing themes, audit findings, document identities, government URLs | Page-cited issue evidence for orders/testimony; dated case grouping |
| 2 | Filing preflight | Check whether a draft addresses questions raised by comparable historical material | The brief's evidence index; local Python PDF extraction | Private local import; deterministic passage matching; reviewer checklist |
| 3 | Amount and position comparison workbook | Track how an explicitly stated amount or position changes across documents | Cited audit amounts; historical application/order/testimony documents | Typed amounts, speaker attribution, period/scope checks; reviewer-confirmed links |
| Later | Audit recommendation follow-up tracker | Compare a recommendation with a utility implementation response | NY audit/release-order/implementation-plan document sets | Stable recommendation references and reviewed response links |

The first release serves commission staff, consumer-advocate analysts, and utility filing reviewers
who need to find evidence and prepare questions. It does not make a legal determination, forecast
a case outcome, or produce a utility compliance score. A cross-jurisdiction example is an analogy
to review; it is not labeled binding precedent.

## What the current corpus supports

The checked baseline in `docs/data/reports.json` was **407 documents, 813 noncompliance findings and 10 Other Matter records** (823 combined finding/matter records). The table counts both kinds:

| Collection | Documents | Structured documents | Finding/matter records |
| --- | ---: | ---: | ---: |
| FERC audits | 123 | 123 | 673 |
| State utility audits | 49 | 16 | 150 |
| Prudence reviews | 29 | 0 | 0 |
| State rate cases | 122 | 0 | 0 |
| State reference documents | 84 | 0 | 0 |

The amount pilot supplied **60 cited findings in 18 FERC audit reports**. Its `amount_usd` is the
selected figure in the finding's own text, with quote and PDF page; it is not a typed finding of
customer loss or a safely summable impact measure. In particular, its range-selection behavior
must not be reused as a loss estimate. See `pipeline/amounts.py` and `pipeline/verify_amounts.py`.

The schemas already provide company, jurisdiction, docket, source, document type, issue date,
capture date, official source URLs, and optional structured findings. They do not yet provide a
case-wide event timeline, speaker attribution within an order, typed monetary measures, or a
complete docket inventory. Issue dates were missing on 27 of 122 rate-case documents and 4 of 29
prudence documents at this baseline. Missing dates must affect cutoff behavior visibly.

The existing patterns for unstructured documents come from `doc_type` and `source_note`, through
`pipeline.patterns.descriptor_themes`. They are useful discovery tags, but they are not independent
evidence that an issue was contested, that staff recommended a disallowance, or that a commission
adopted a conclusion. The private local working copy had text extracts for 231 documents; those
gitignored files are a cache and are not an availability promise to a fresh clone or site visitor.

### Virginia pilot and second-state choice

Virginia began with seven documents: six rate-case records and one prudence record. Five local
cached extracts were available at assessment. This is enough to test useful document contrasts,
but too little to claim statewide completeness. The starting set covers Dominion and Appalachian
Power and includes biennial review, a generation project/CPCN, net metering, fuel, and riders.

There is a concrete attribution test in this set: the cached first page for
`2024-09-04_virginia-electric-power_pur-2024-00137` says **ORDER FOR NOTICE AND HEARING**. Its generic
`doc_type` is “rate adjustment clause order.” It must not become a final merits disposition in a
brief. The cached first pages for Dominion `PUR-2025-00058` and `PUR-2025-00037` say **FINAL ORDER**;
even there, passages narrating what a party requested are not automatically commission findings.

Use **South Carolina as the comparison-workbook pilot** if source access remains available. Its
held set already includes seven related fuel-case documents: Duke Carolinas `2024-3-E` order and
ORS audit testimony; Duke Progress `2024-1-E` order and ORS proposed order; and Dominion South
Carolina `2024-2-E` testimony, settlement, and proposed order. That mix exercises request/position/
disposition distinctions more directly than simply adding unrelated documents. A proposed order
stays a proposed order until the actual adopting/final order is captured and verified. Pennsylvania
is the fallback for recommendation follow-up because its held M&O audits already parse cleanly;
it is a different test of the product, not interchangeable evidence for the SC fuel cases.

## Shared evidence contract

Add an additive **issue-evidence sidecar** for these tools; do not put legal-prose matches into
`AuditReport.findings`. The existing metadata-only guards for rate cases and prudence reviews
remain in force. Before implementation, document the schema migration and add seed/build/UI
contract tests. The fields below are proposed, not a production vocabulary change.

| Record | Required content | Validation and display rule |
| --- | --- | --- |
| Source document | Existing `report_id`, official URL, capture date; verified document role; issue/filing date when known | Role comes from caption/verified record. Source capture is not document issuance. Unknown dates stay unknown. |
| Source passage | Document ID, physical PDF page, verbatim text, text hash, normalized-page match result | Whitespace normalization is allowed for validation. Store/display the original quote. Page is the 1-based PDF page, separately from any printed page label. |
| Issue evidence | Existing theme key, passage ID, speaker/actor where verified, statement role, review status | A keyword match establishes a textual mention. Staff testimony, a utility request, a settlement term, a procedural direction, and a commission determination remain distinguishable. Unverified roles render “Unattributed passage.” |
| Case group | Jurisdiction + docket, reviewed utility identity/aliases, linked documents, inventory status | One docket can have multiple parties/documents. Shared company names or dollar amounts alone cannot merge cases. Unknown docket stays ungrouped. |
| Event | Document ID, event type, date, date precision, source passage or caption proof | An order's recital of a prior event is separate from the order's issuance. Undated events appear outside the dated timeline. |
| Amount assertion | Original monetary span, numeric value or explicit range, currency/unit, measure label, period, scope, actor, statement role, passage ID | Unknown type/period/scope blocks arithmetic. A repeated figure in testimony and an order is multiple assertions about a measure, not additive impacts. |
| Reviewer decision | User-supplied status/comment and links to evidence | Keep reviewer work separate from source quotations and from public corpus truth. |

For v1, named theme rules stay in `pipeline/patterns.py`; use the existing vocabulary. Evidence
sidecars must carry the rule/keyword that selected a passage. Selection uses complete, bounded
sentences or a verified structured section; it cannot generate a “finding” from a blind character
window around `$`, “order,” or “issue.” Multi-page excerpts have separate page-bounded segments.
Scanned pages and failed extraction are explicit coverage gaps, never empty evidence of no issue.

At build time validate every published passage against its source-page text and every document
against its official URL and caption. Record PDF hash and extractor/version metadata so source
replacement and extraction drift can be diagnosed. The tool links to the source PDF and names
the physical page even where the browser cannot honor a `#page=` fragment. Model-written prose,
if considered later, must stay outside quote fields and needs a separate evaluation and API plan.

## Specification 1: case preparation brief

### Problem, goals, and user stories

A reviewer entering a new docket has to assemble the relevant utility history, identify comparable
issues, and separate source positions by hand. The corpus makes audit history searchable, but its
other collections currently offer document-level tags without page-level evidence.

Goals for the first release are to produce a source-checkable reading list in one session, expose
which held documents were actually searched, and reduce the time to find three relevant historical
passages. Treat a **50% reduction in median retrieval time** as a pilot hypothesis, measured on the
same five review tasks with at least three reviewers, before and after the tool. Do not claim that
target has been achieved.

- As a commission analyst, I want same-utility and same-jurisdiction examples so I can prepare
  questions with source passages at hand.
- As a consumer-advocate analyst, I want staff positions shown separately from determinations so
  I can accurately describe what a document establishes.
- As a filing reviewer, I want to see what the library did not search so I can decide where to
  investigate further.

### Inputs and output

Inputs: jurisdiction, utility, optional docket, existing theme or search phrase, and mandatory
“review as of” date. Return a brief containing the selection scope, matched issues, grouped
documents/passages, source links, chronology, and coverage ledger. Show same-case documents,
same-utility history, same-jurisdiction examples, then cross-jurisdiction analogies as separate
groups. A user can expand to all history; the default cutoff excludes later-issued material.

An issue card contains the existing theme name, verbatim passage, speaker/statement role when
verified, document role, issuer/date, docket, utility, PDF page, and why the match appeared. A
machine-derived theme is labeled a topic match. A factual disposition is shown only from a
reviewed determination passage. The brief can export Markdown and a flat evidence CSV with the
same identities and citations; neither export silently adds synthesis.

### Requirements and acceptance criteria

| Priority | Requirement | Acceptance criterion |
| --- | --- | --- |
| P0 | Filter by date and jurisdiction | Given a 2025-01-01 review cutoff, a 2025-11-25 order is absent from the historical results. Unknown issuance dates are excluded by default and counted in a visible “Date unknown” section. |
| P0 | Preserve roles within and across documents | A proposed order is labeled proposed. A utility request quoted in a final order keeps the utility as speaker; it does not render under “Commission determined.” |
| P0 | Page-grounded evidence | Every quoted result has a validated physical page and official document link. A failed match is withheld from the evidence list and counted as a validation failure. |
| P0 | Transparent retrieval | Matching is deterministic: exact docket/utility filters, existing theme rules, then explicit lexical phrase/token matches. Display matched terms; do not show a risk/confidence score. |
| P0 | Honest coverage ledger | Show held documents, extractable documents, searched documents, excluded-undated documents, and failed/scanned documents for the selected scope. “No match in searched documents” never becomes “No issue” or “Compliant.” |
| P0 | Case-aware counting | Two matching documents in one docket produce one case and two documents in the counts. A missing docket is shown as ungrouped and does not inflate the known-case denominator. |
| P0 | Source-faithful export | Every displayed quote/role/date/source is preserved in exports; exported text escapes formula-like CSV values. Export excludes local private filings unless explicitly selected. |
| P1 | Save a reading packet | Reviewer selections and notes export to a local JSON packet and reload without changing source records. |
| P2 | Recommendation follow-up links | Link a specific audit recommendation to a reviewed implementation response without inferring completion from the existence of a plan. |

### Release evaluation

Create a reviewer-annotated set of at least **30 source passages across 10 cases**, including VA
and SC, positive and negative matches, and a minimum of three document roles. Hold out whole
cases rather than random pages. Release requires 100% valid citations, 100% correct attribution on
the evaluation set, no future-date leakage, and at least 90% precision for surfaced topic passages.
Report recall against the annotated passages and publish the searched-document denominator; do
not claim recall against all documents on a regulator's docket. Repeated historical boilerplate
and a topic appearing only in a table of contents must be represented in the negative tests.

No automatic legal synthesis, statewide completeness claim, live docket monitoring, or full
unseen-document recall promise is in v1.

## Specification 2: filing preflight

### Problem, goals, and user stories

A reviewer has a draft application, testimony, or accounting narrative and wants to know which
historically recurring questions deserve attention before filing or hearing preparation. The
useful output is a review checklist linked to both the draft and historical evidence, rather than
a predicted approval, dollar disallowance, or compliance verdict.

- As a utility reviewer, I want to find draft passages about affiliate allocation or fuel costs
  beside historical examples so I can check whether the draft supplies the relevant support.
- As an advocate analyst, I want evidence-linked questions I can accept, edit, or dismiss so I can
  prepare a focused review packet.
- As a reviewer handling a nonpublic draft, I want processing to stay on my machine.

The pilot goal is that at least **80% of suggested checklist items** are rated relevant by two
reviewers on an agreed set of ten draft/excerpt tasks. Measure median time to an accepted
five-item checklist and compare with the unaided baseline. These are evaluation targets.

### Workflow and architecture

V1 is **local CLI plus a local/static viewer**, using the current Python PDF extractors and
vanilla JS. The CLI accepts a PDF or a page-indexed text JSON file, optional jurisdiction/utility,
and a required as-of date. It emits a private review packet to a user-chosen directory outside
`docs/` and `data/processed/`. The viewer imports that packet through the browser File API.
Plain text is accepted with an explicit “No PDF pagination supplied” label; it cannot invent page
numbers. PDF extraction or a parser dependency is not added to the public browser bundle.

The packet has draft page passages, matched existing themes, historical evidence IDs, bounded
questions from reviewed templates, and reviewer actions. A reviewer selects a source passage,
reads its historical matches, and records “Addressed,” “Needs review,” or “Dismissed” with an
optional note. These labels are the reviewer's assessment and are never written into public
corpus records. A missing match can be manually added as a question; it does not become a source
finding.

Example template tied to the existing affiliate/intercompany theme: “What source supports the
allocation method described here?” Link the exact draft passage and relevant historical source
passages. Templates ask for evidence; they do not assert that an allocation is improper or that a
specific rule applies to this utility.

### Requirements and acceptance criteria

| Priority | Requirement | Acceptance criterion |
| --- | --- | --- |
| P0 | Private local processing | A network-capture test shows no draft text, filename, hash, notes, or matched terms leaving the machine. The private viewer loads no analytics. Selecting a file alone does not persist it. |
| P0 | Explicit persistence | Only an explicit “Export review packet” action saves reviewer work. The output path cannot be under the public `docs/` directory; publishing private material is a separate user action. |
| P0 | Two-sided citation | Each suggested item links to the draft passage and at least one validated historical passage. An unsupported suggestion is omitted, rather than shown with a fabricated citation. |
| P0 | Appropriate matching | Exact phrase/theme matches are explained. Boilerplate, negated passages, and cross-jurisdiction results remain visible as context rather than interpreted violations. No semantic model or API is required. |
| P0 | Draft and history stay distinct | Imported text never enters the public corpus or historical theme counts. Historical results obey the review-date cutoff from specification 1. |
| P0 | Explicit extraction gaps | An image-only page produces a page-level “Text unavailable” notice. An empty document cannot produce an all-clear checklist. Oversized or malformed inputs fail before processing with a recoverable error. |
| P0 | Reproducible packet | Same document bytes, extractor version, rules, corpus version, and inputs yield the same matched evidence IDs. Record each version in the packet. |
| P1 | Reviewer editing | A reviewer can edit a question and retain its sources. Source quotes are read-only; annotations are stored separately. |
| P2 | Layout-aware tables/OCR | Add only after representative scanned/table cases justify dependencies and pass separate citation tests. |

Set configurable local resource limits with a conservative first release default of **50 MB and
500 pages**, and validate behavior at the exact boundaries. Reuse the current CLI extraction
layer rather than adding a browser PDF framework. A schema-versioned packet uses plain JSON;
the viewer renders all imported strings as text and refuses unknown schema versions.

Release evaluation uses held-out documents/cases and tests negation, repeated boilerplate,
future-case leakage, malicious strings, scanned pages, missing metadata, and local export/reload.
All cited quotes must match the associated source. Relevance is evaluated by reviewers; the tool
does not auto-classify subjective framing or assign a “readiness” score.

## Specification 3: amount and position comparison workbook

### Problem, goals, and user stories

The same docket can repeat a figure in an application, staff testimony, a settlement, and an
order, sometimes for different periods or measures. A reviewer needs a traceable comparison
without adding overlapping amounts or treating a proposed adjustment as an ordered result.

- As a case analyst, I want requested, recommended, and ordered values in separate columns so I
  can see which statements have source support and which source documents are missing.
- As a filing reviewer, I want units, periods, and scope beside each figure so I can catch a
  comparison between an annual revenue requirement and a multi-year project cost.
- As a researcher, I want every repeated assertion preserved so I can reconstruct the chronology
  without counting repeated dollars as new impacts.

### Inputs and output

Start with one verified docket and a reviewer-selected issue/measure. Show a table with source
document/date, speaker, statement role, original monetary text, normalized value or range, units,
period, scope, exact quote/page, and reviewer linking status. Documents lacking a relevant figure
remain in the coverage ledger. A blank comparison cell means “Not captured,” not zero.

A reviewer can link assertions as the same measure only after checking utility, docket, period,
currency, units, and scope. Comparable requested and ordered values may then yield an arithmetic
difference labeled “Difference between these two cited values.” Never label that difference a
disallowance, refund, savings, or customer loss unless a separately cited determination says so.
Orders addressing settlement packages do not supply absent component findings by inference.

### Requirements and acceptance criteria

| Priority | Requirement | Acceptance criterion |
| --- | --- | --- |
| P0 | Typed assertions | Every numeric value retains its original text and page. Unclassified audit `amount_usd` values appear as “Unclassified cited amount” until reviewed; they do not populate an ordered-impact column. |
| P0 | Keep ranges and units | A source span “$5 to $10 million” remains a range. Percentages, cents/kWh, annual dollars, and total project dollars are different types; a range's upper bound is never displayed as an exact loss. |
| P0 | Attribute the statement | A staff recommendation inside an order is attributed to staff unless the decision explicitly adopts it. Settlement, proposed order, final order, and later modifying order are separate records. |
| P0 | Block invalid arithmetic | If any compared value has unknown/inconsistent period, currency, measure, scope, or statement role, subtraction is disabled and the missing fields are named. |
| P0 | Deduplicate assertions | The same figure repeated in three documents remains three source assertions about one reviewer-linked measure. No automatic total adds them together. |
| P0 | Preserve sequence and cutoff | A later order does not silently overwrite an earlier one. The as-of view excludes later-issued documents and labels the last captured disposition, without claiming it is the legally current disposition. |
| P0 | No cross-case impact headline | The workbook has no corpus-wide “$ disallowed” total. Producing one requires a later reviewed impact schema, explicit treatment of overlaps, and separate approval of the aggregation rules. |
| P1 | Export comparison | CSV/JSON exports preserve citations, role, period, scope, and reviewer linkage; exports distinguish absent values from numeric zero. |
| P2 | Bounded table extraction | Extract only verified recurring table layouts with stated totals/row gates; fall back to reviewer entry otherwise. |

Release with at least **20 reviewer-annotated amount assertions across five cases**, including
same-amount duplicates, ranges, annual-vs-total mismatches, a proposed-vs-final comparison, and
an order quoting a party. Require 100% correct source/value/unit mapping and zero invalid
arithmetic or role promotion on the evaluation set. The pilot usability target is a 50% reduction
in median time to reconstruct one requested/recommended/ordered comparison; measure it rather
than assuming it.

## Delivery slices and dependencies

No external deadline has been set. Sequence work by evidence readiness rather than estimated
calendar dates; the specifications do not authorize a new backend or paid AI integration.

1. **Evidence foundation:** verify VA + comparison-state captions and roles; capture bounded
   page-cited issue passages; publish extraction/coverage ledger; add source and schema tests.
2. **Preparation brief:** static filters, date cutoff, issue results, transparent counts, exports;
   evaluate on the ten-case test set. This is independently useful before private import exists.
3. **Private preflight:** reuse the evidence index and local extraction; add the private packet
   contract, no-network viewer, resource limits, checklist templates, and evaluation.
4. **Comparison workbook:** curate the five-case assertion set and measure definitions; implement
   validated role/scope matching, explicit reviewer links, and guarded arithmetic.

Each slice gets its own backlog item, tests, documentation, browser/CLI exercise, and commit.
Do not weaken existing rate-case/prudence metadata-only tests to make the evidence work fit.
Use the project's existing static site and Python tooling. Keep public source material and private
review packets in different paths and payloads.

## Decisions still needed

| Owner | Question | When it matters |
| --- | --- | --- |
| Product/user | Is the first repeated workflow staff/advocate case preparation or utility pre-filing review? | Non-blocking for the shared evidence foundation; decides which usability tasks lead the pilot. |
| Data curator | Which source passages justify explicit actor and determination labels in the initial VA/SC evaluation set? | Blocking before any role-labeled evidence is published. Keyword tags alone cannot decide this. |
| Data curator + engineering | What reviewed identity and date-precision representation should be shared with the explorer? | Resolve in the additive schema migration before implementing case grouping/cutoffs. |
| Engineering | Which package of page extracts is small enough to serve statically while retaining useful lexical search? | Measure the verified pilot; split by jurisdiction/document on demand if needed. |
| Product + data curator | When is a later corpus-level impact aggregate useful enough to justify a separate overlap/measure review? | Deferred; the current selected-amount field is insufficient. |

## Traceability and assessment notes

These proposals draw on the local `pipeline/models.py`, `pipeline/patterns.py`,
`pipeline/amounts.py`, `pipeline/verify_amounts.py`, `docs/data/reports.json`, existing source seeds,
and the cached first-page text of the named VA documents. They make no claim that a document
has legal effect beyond what a future reviewed evidence record supports. The quoted caption
distinction above was checked locally; source availability must still be reverified on ingestion.

Keep this negative test in each tool's evaluation set: **a document role never determines the
speaker or legal status of every passage inside that document**. A final order can narrate a
request, quote testimony, or describe a proposal without adopting the quoted position.
