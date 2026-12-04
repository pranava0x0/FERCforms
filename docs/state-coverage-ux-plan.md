# State coverage, navigation and review plan

Requested November 28, 2026. Work uses `vibe/state-coverage-results-first` in this chat’s existing isolated worktree, based on merged PR #21. The other Claude worktree is read-only to this task.

## Changes

1. Put search, collection selection and reports first. A smaller change that only closes help would leave statistics and charts ahead of results; a results-first layout preserves those summaries in a disclosure. Keep the current palette, report threads and filters. Add a direct source action and a clear route back from both tools.
2. Extend the preflight to further states using verified official PDFs. Inspect captions, dates and exact source passages; retain party positions separately from commission decisions. Add real-case CLI/browser checks and record blocked sources without bypasses.
3. Make CLAUDE.md import AGENTS.md. Consolidate the active rules into a short project guide; remove duplicate principles, irrelevant framework rules, stale counts and incident narratives. Retain source, parser, privacy, publication and test safeguards. Use instruction-size and interaction-budget ideas from the requested coding-best-practices reference; do not copy private session evidence.

## Verification

Measure before/after at 375×812, 768×1024, 1280×800 and 1440×900. Record initial report depth, clicks to report/source/topic, scroll distance, time to usable content, JSON fetch counts and compressed payload estimates. Test cold/deep links, all five collections, rapid filters, empty/error states, keyboard focus, themes, saved reviews and return navigation. Real device testing is separate from browser viewport simulation.

Private filings/notes stay outside Git and remote services. Only public sources and synthetic fixtures enter tests and receipts. Run the full Python suite, palette checks and browser suite; verify source hashes/pages after expansion. Open a new PR with a plain-language description and obtain an independent review; do not merge without a new request.

## Instruction review

CLAUDE.md is now only `@AGENTS.md`. The active guide is about 9 KB across 64 lines; the instruction-budget checker reports 8.7 KB for both clients, below its 20 KB budget. Before consolidation, Claude loaded 29.5 KB and Codex reached its 32 KB startup cap.

Removed duplicate workflow/commit rules, React-only guidance, fixed corpus counts, model-specific cost anecdotes, universal “log everything” instructions that conflict with private reviews, and an unconditional assumption that every browser pane is hidden. Source/parser protections, quoted evidence, private export boundaries, actual rendering checks, secret guards and independent review remain. Detailed procedures stay in the existing source/validation guides instead of loading on every request. No private evidence from the reference project was copied.

The full unit/data suite still passes: 421 passed, 10 optional-cache skips.

The first-report baseline failed the 0.9-screen budget in all 20 collection/viewport combinations: 1.65–1.80 screens on phones, 1.04–1.16 on tablets, and up to 2.04 on desktop. A derived official-source URL in the small report index will allow a source click without expanding a report or waiting for its detail file. The index/detail round-trip remains exact; source metadata in the canonical reports is unchanged. Measure the compressed cost rather than loading another source file.

Touch testing found that later collections still required sideways swipes. A visible button grid removes those swipes at the cost of extra header height. The first report remains inside the initial screen (0.45-0.67 screens); every collection and source is reachable in one activation.
