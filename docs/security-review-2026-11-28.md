# Security review — PR #19

Reviewed November 28, 2026 using the [vibe-coding-security advisory index](https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt), generated the same day. No standalone skill or executable by that name was present; this was a direct applicability review of the published index plus project checks, not a claimed run of an unavailable scanner.

## Findings and fixes

**Issue [#20](https://github.com/pranava0x0/FERCforms/issues/20): addressed.** The old optional harness pinned Playwright 1.58.0 and launched its old bundled Chromium without explicit sandboxing. It now pins **Playwright 1.65.2**, requires Python >=3.10 only for optional E2E tooling, and launches maintained installed Google Chrome with `chromium_sandbox=True`. A live CDP command-line check observed **Chrome 158.0.8127.38**, no `--no-sandbox`, and no `--disable-setuid-sandbox`. The regression records browser version and fails on those flags. Provision Chrome with `python -m playwright install chrome` only when it is not already installed; there is no fallback to the old binary. This addresses test-tooling maintenance, not evidence of a production compromise.

The [official release notes](https://playwright.dev/python/docs/release-notes) and [PyPI release metadata](https://pypi.org/pypi/playwright/json) were checked before updating the dependency. Runtime pipeline pins were retained; no new runtime dependency or model API was added.

## Advisory applicability

The 131,797-byte compact index was checked against the runtime packages and optional E2E packages. No applicable listed advisory was found. Matches mentioning **Pydantic AI/Deep** and **Agno PandasTools** concern different products, absent here; they do not establish a vulnerability in this project's ordinary Pydantic or pandas usage. Generic prose containing “requests” was not treated as an advisory against the Python requests package. The receipt records the index SHA256 and actual local package/browser versions.

The repository has no MCP-server configuration or model-backed execution path to which the index's MCP/tool-execution advisories apply. The existing Pages deployment workflow remains the same main-branch/manual, static-artifact publish flow; no new workflow, `pull_request_target`, secret-consuming build or automatic folder-open command was introduced. Review of workflow history found its original commit, not the unexpected `wfx-docs` workflow modification described in the index.

## Application checks

- **Source integrity:** official HTTPS source, report identity, PDF hash and page bounds are checked for each brief annotation. Cached builds check exact quote and attribution text on their cited pages; strict verification fails if an expected verified PDF is missing. Offline builds use committed receipts and do not claim a new source fetch.
- **Untrusted source text:** quote, speaker, metadata and phrase strings use DOM text nodes. Browser tests inject HTML/event-handler text and verify no element or script executes. No `eval`, HTML insertion or model call is used in the brief.
- **Exports:** Markdown escapes source markup; CSV quotes fields and prefixes formula-leading cells, including whitespace-prefixed formulas. Actual browser downloads are parsed and compared with displayed evidence, including both citations.
- **Privacy:** the brief page loads only same-site static assets and JSON, and has no private-file input or analytics. No API key is required. Export requires a click.
- **Credentials:** a bounded scan of **846 text files** returned zero credential-pattern matches. It reported counts and paths only, not candidate values. The normal pre-commit guard also remains enabled.

Evidence: `data/sources/security-review-20261128.json`. These checks do not constitute a comprehensive CVE audit, penetration test or guarantee against every compromise. Future browser/package changes still require an updated applicability review and a fresh sandbox/version check.
