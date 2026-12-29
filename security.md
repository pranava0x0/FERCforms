# Security & Supply-Chain Log

Per [AGENTS.md](AGENTS.md), check advisories before package changes.

## Advisory sweeps

| Date (UTC) | Source | Result |
| --- | --- | --- |
| 2026-12-29 | https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt | Index generated 2026-12-28. The page was read in part (the first third) and searched for the one package restored in a disposable environment, the already declared PyMuPDF 1.26.5; no entry matched. No project dependency changed. |
| 2026-12-09 | https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt | Checked the current index before recreating the missing disposable Python 3.12 browser harness. No Playwright/pytest advisory matched. Restored existing project pins, Playwright 1.65.2 and pytest 8.4.2, in a new isolated environment; no project dependencies changed. |
| 2026-12-04 | https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt | Reviewed before restoring the disposable Python 3.12 browser-test environment. No matching Playwright/pytest advisory found; pinned Playwright 1.65.2 and pytest 8.4.2 restored, no project dependency changes. Pydantic AI advisories concern a different package. |
| 2026-11-28 | https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt | Case-brief / PR #19 follow-up: reviewed the current 131,797-byte advisory index against declared runtime and E2E packages, project code and workflow. No applicable listed package advisory found. Pydantic AI/Deep and Agno PandasTools entries concern different packages not used here. Updated optional Playwright 1.58.0 → 1.65.2, switched to maintained installed Chrome with `chromium_sandbox=True`; launched Chrome 158.0.8127.38 with neither `--no-sandbox` nor `--disable-setuid-sandbox`. See the detailed review and source/version receipt below. |
| 2026-11-28 | https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt | Refreshed before restoring missing declared dependencies in a project-local virtual environment. No matching package advisory found for beautifulsoup4, pydantic, pandas, or lxml in the current compact index. Existing pinned requirements retained; no new project dependencies. |
| 2026-06-02 | https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt | Reviewed (70 KB index, generated 2026-06-01). **No new packages installed this session** (multi-source expansion, parser, docs, and a corpus provenance audit — all on the existing deps). No listed advisory matches this project's dependency set (pdfplumber, PyMuPDF, pydantic, requests, pandas, beautifulsoup4, lxml, pytest). |
| 2026-05-22 | https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt | Reviewed (47 KB index). **No new packages installed this session** — every dependency (pdfplumber, PyMuPDF, pydantic, requests, pandas, beautifulsoup4, lxml, pytest) was already present in the environment. No listed advisory matches this project's dependency set. |
| 2026-07-16 | https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt | Reviewed (index generated 2026-07-15). **One new DEV-only dependency added: `playwright==1.58.0`** in the new `requirements-dev.txt`, for `tests/e2e/` (the analyst-UX spec's acceptance criteria, which need a browser that actually paints — see AGENTS.md). Already present in the environment; no install was performed. **No advisory listed for playwright**, nor for any existing dependency (pdfplumber, PyMuPDF, pydantic, requests, pandas, beautifulsoup4, lxml, pytest). The index's dev-tooling entries (Nx Console extension compromise; the Miasma / Mini Shai-Hulud / IronWorm npm+PyPI worm campaigns) name none of this project's packages. Note `playwright` pulls a browser binary via `playwright install` — a real supply-chain surface, which is why it is dev-only and `requirements.txt` (what the pipeline and CI need) is unchanged. |

**Last updated:** 2026-12-29.

Private preflight follow-up (PR #21): refreshed the same 131,797-byte advisory index (SHA256 `15733228a70f2a3bf2b665b323761d4b8cd89aeeaa78473a27d7f788c5e59462`), with no applicable listed package advisory and no new runtime dependency. Checked loopback Host/Origin/session controls, bounded disposable PDF parsing, text-only rendering, explicit atomic owner-only export and blocked Git publication paths. Nine feature/test files had no credential-pattern matches. Additional regressions cover FIFO inputs, deeply nested/invalid UTF-8 JSON, oversized length headers, session readiness and edits during export. [Validation and limits](docs/private-preflight-validation-2026-11-28.md); receipt `data/sources/private-preflight-security-20261128.json`.

## Dependency and application posture

- Python pipeline dependencies remain in `requirements.txt`; no new runtime package or backend was added for the brief. Optional browser tests use `requirements-dev.txt` and Python >=3.10. Playwright 1.65.2 was installed in an isolated test environment after the advisory review.
- The public site uses baked government-source data. The brief loads local static JSON, has no private-file import, model API or analytics, and exports only after an explicit click. Source text renders through `textContent`; formula-leading CSV cells are escaped. Browser regressions exercise both paths.
- Source ingestion validates official-government URLs; FERC eLibrary uses the documented public session/download path. Static data is not executed as instructions. This is broader than the original FERC-only asset path.
- Scan of 846 tracked/new text files found no matching credential patterns; no values were printed. This is a bounded pattern scan, not proof that arbitrary credentials cannot exist.
- The sole open GitHub issue, #20, is addressed by the browser update, maintained Chrome channel, explicit sandboxing and a live-command-line regression. The PR closes it on merge.

Detailed review: [security-review-2026-11-28.md](docs/security-review-2026-11-28.md). Evidence: `data/sources/security-review-20261128.json`.

## Notes

FERC's challenge-protected audit index remains browser-captured; no challenge-solving or authentication bypass was introduced. Refresh the advisory index before future dependency changes. The index review is an applicability check against that feed, not a comprehensive vulnerability or penetration test.

State/navigation follow-up: no package or service was added. Return-navigation tests check that the public request has no draft data or referrer and that browser history cannot restore a review. A valid public PDF reproduced the 30-second CPU ceiling; its allowance is now 40 seconds within the existing 45-second outer deadline. Stopped workers reveal only a safe reason/exit status and never save partial output. Source, input, memory, local-export and no-storage boundaries remain enforced. See `data/sources/preflight-parser-limit-20261128.json`.
