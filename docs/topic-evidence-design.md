# Page-cited topic evidence — 2026-11-28

The user requested patterns across legal orders, testimony, and other reference documents, with deep Virginia and South Carolina examples. Findings remain reserved for validated audit parsers. Existing theme names and keyword rules remain canonical.

## Additive migration

Store `data/processed/<id>/evidence.json` separately from the reviewed `report.json`. Each sidecar identifies its report, official source URL, source-PDF SHA256, physical PDF page count, capture date, literal document caption when recognized, and bounded verbatim excerpts. Each excerpt carries an existing theme, its actual triggering keyword, physical PDF page, and exact PDF text block. No subjective speaker, adoption, or disposition is inferred.

`pipeline.evidence` reads cached PDFs only; it does not replace extraction text or findings. It rejects TOC leaders, broken glyph text, short furniture, oversized blocks and non-prose blocks. All accepted quotes must be independently locatable on their cited page. `--verify` reopens the PDF, checks its hash, every quote, keyword, caption and page. Source/caption mismatches fail rather than silently dropping evidence.

Build attaches validated sidecars to `reports.json`, exports `topic_evidence.json`, and includes the same excerpts in llms-full/context outputs. Pattern summaries gain separate evidence/excerpt counts; evidence may increase topic-document counts, never finding/recommendation or customer-harm counts. Sidecars are reproducible, committed source artifacts. Legacy records need no rewrite.

## Presentation and limits

Non-audit tabs say recurring topics rather than patterns of noncompliance. Their cards distinguish topic matches in source excerpts from descriptor-only tags. A quote can narrate an applicant or staff position even inside a final order; matching does not mean the commission adopted it. Original document type and literal caption remain visible. Keyword selection supplies reading leads, not a complete issue inventory or a legal conclusion.

The UI exposes jurisdiction filtering (including VA and SC), source excerpts, exact PDF page links, and match terms. Excerpts are included in search. Empty/missing/scanned/walled PDFs retain their reference state with explicit coverage limits. Audit-only descriptions remain audit-only. No new theme, harm rule, legal finding, monetary aggregation or private-upload service is introduced.

## Verification

Synthetic PDFs cover whole-block preservation, TOC rejection, page numbering, keyword boundaries, source/hash/quote mismatch and idempotent writes. Corpus checks keep all cited pages and quotes valid and assert unchanged findings for reference records. Verify desktop, dark mode and 375×812 flows by opening VA/SC records, theme filters and source links. A fresh build from committed sidecars must work without raw PDFs; source verification is a separate explicit CLI check.

Reviewed VA/SC paragraphs live in `data/topic_evidence_curated.json`; regeneration verifies the same source hash and replaces automatic excerpts for those themes with the reviewed passages. A changed source PDF requires deliberate review rather than silently moving its quotes. Reference-only supplemental terms (cost allocation, cost shifting, minimum demand, collateral and specific billing-correction terms) do not modify audit theme or harm rules.
