# About the FERC Audit Explorer

## What is this?

The **FERC Audit Explorer** is a static, public-interest tool that gathers findings from **FERC utility audits** — electric (Form 1), gas (Form 2), and oil (Form 6) — issued from 2014 to present. It surfaces **common patterns of noncompliance** and staff recommendations across years, utilities, and sectors, so analysts, journalists, and advocates can spot systemic issues without reading 100+ individual PDFs.

**Key facts:**
- **Source:** Audit reports published at [ferc.gov/audits](https://www.ferc.gov/audits) and the FERC eLibrary
- **Coverage:** <!-- count:records -->607<!-- /count --> records: <!-- count:ferc_audit -->127<!-- /count --> FERC audits, <!-- count:prudence_review -->50<!-- /count --> prudence reviews, <!-- count:state_audit -->113<!-- /count --> state commission audits, <!-- count:state_rate_case -->227<!-- /count --> state rate-case documents and <!-- count:state_reference -->90<!-- /count --> state reference documents. FERC's audit list was last read on <!-- count:listing_captured_at -->2026-11-28<!-- /count -->
- **Extraction:** Findings and recommendations quoted **verbatim** from each report's Executive Summary or findings section — no paraphrase, no LLM-judged editorial calls
- **Data is the product:** Every finding carries a source URL and capture date; users can trace any claim back to its original PDF
- **Zero backend:** Static baked JSON + vanilla HTML/CSS/JS, hosted on GitHub Pages. No ads, no cookies, no tracking
- **Open:** Codebase at [github.com/pranava0x0/FERCforms](https://github.com/pranava0x0/FERCforms); data in `docs/data/*.json` and `llms.txt`

---

## Why does this matter?

FERC audits surface the **operational and financial compliance failures** that affect utility ratepayers — improper cost allocations, missing documentation, policy violations. A single audit finding might note "$X million overcharged to customers" or "failure to implement required tariff." But finding those patterns requires reading hundreds of reports individually.

This explorer **structures that corpus** so you can ask:
- *What compliance issues recur across utilities?*
- *Which utilities show the most findings?*
- *What themes carry the largest ratepayer impact?*
- *How has noncompliance changed over time?*

The north-star feature (in development): **"audit my filing"** — given a company's Form 1 or other regulatory submission, flag the issues a FERC auditor would likely raise, using the pattern library mined here.

---

## How to use this explorer

**Read a report:** Click any card to expand its thread — each finding of noncompliance, with the staff recommendations nested beneath, quoted verbatim from the original PDF.

**Spot the trends:** The "Top patterns of noncompliance" strip ranks the issues FERC raises most. Tap one to narrow the stream to reports with that issue.

**Filter & search:** Narrow by industry, FERC form, audit type, function, or year — or type a company or keyword in the Search box. Picks within one filter widen the results; picks across different filters narrow them.

**Trace the source:** Every card links to FERC's original PDF via *View on eLibrary*. All findings are quoted verbatim with a capture date so you can verify the source.

---

## Collections & scope

The explorer spans **five collections**:

1. **FERC Audits** (<!-- count:ferc_audit -->127<!-- /count --> reports) — FERC's direct audits of electric, gas, and oil utilities; financial (FA) and non-financial/compliance (PA) types; issued 2014–present.
2. **Prudence Reviews** (<!-- count:prudence_review -->50<!-- /count --> documents) — FERC formal-challenge orders and judges' decisions, and state decisions, on fuel-cost and investment prudence.
3. **State PUC Audits** (<!-- count:state_audit -->113<!-- /count --> documents) — Management, rate and fuel-cost audits from state utility commissions.
4. **State Rate Cases** (<!-- count:state_rate_case -->227<!-- /count --> documents) — Rate-case orders, testimony and settlements, listed for reference.
5. **State Reference Docs** (<!-- count:state_reference -->90<!-- /count --> documents) — Related commission documents that are not an audit of a utility.

The records come from <!-- count:jurisdictions -->48<!-- /count --> jurisdictions, FERC included. FERC audits and some state management audits are broken into findings and recommendations. Other documents are listed with their source link.

### What the FERC audit collection is missing

FERC prints how many findings and recommendations each audit made in its yearly Report on Enforcement. Against those counts, <!-- count:partly_captured -->61<!-- /count --> of the <!-- count:ferc_audit -->127<!-- /count --> audits here hold fewer recommendations than FERC made. Their cards say so and link FERC's page.

These <!-- count:not_held -->16<!-- /count --> completed audits are not held yet:

<!-- count:not_held_list -->

| Audit | Docket | Issued | FERC's counts | Where counted |
| --- | --- | --- | --- | --- |
| [Northern Indiana Public Service Company LLC](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20261222-3022&optimized=false) | FA25-5 | 2026-12-22 | not stated in a yearly report yet | [FERC eLibrary](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20261222-3022&optimized=false) |
| [Exelon Corporation](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20151222-3019&optimized=false) | PA13-15 | 2015-12-22 | 5 findings, 12 recommendations | [2016 Report on Enforcement, PDF p. 44](https://www.ferc.gov/sites/default/files/2020-05/11-17-16-enforcement.pdf#page=44) |
| Natural Gas Pipeline Company of America | PA13-5 | 2015-10-30 | 8 findings, 24 recommendations | [2016 Report on Enforcement, PDF p. 46](https://www.ferc.gov/sites/default/files/2020-05/11-17-16-enforcement.pdf#page=46) |
| [American Electric Power, Inc.](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20150730-3016&optimized=false) | PA13-17 | 2015-07-30 | FERC's yearly report does not state its counts | [2015 Report on Enforcement, PDF p. 48](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=48) |
| [Public Service Company of Colorado](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20150721-3028&optimized=false) | PA13-14 | 2015-07-21 | 13 findings, 32 recommendations | [2015 Report on Enforcement, PDF p. 45](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=45) |
| [Baltimore Gas and Electric Company](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20150604-3011&optimized=false) | FA13-13 | 2015-06-04 | 4 findings, 11 recommendations | [2015 Report on Enforcement, PDF p. 45](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=45) |
| [Ameren Illinois Company](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20150414-3015&optimized=false) | FA13-1 | 2015-04-14 | 10 findings, 24 recommendations | [2015 Report on Enforcement, PDF p. 43](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=43) |
| Southern Natural Gas Company | FA13-7 | 2015-04-14 | 7 findings, 20 recommendations | [2015 Report on Enforcement, PDF p. 46](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=46) |
| Union Electric Company | FA13-2 | 2015-03-27 | 10 findings, 27 recommendations | [2015 Report on Enforcement, PDF p. 44](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=44) |
| [Tenaska Energy, Inc.](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20150211-3020&optimized=false) | PA13-18 | 2015-02-11 | 6 findings, 19 recommendations | [2015 Report on Enforcement, PDF p. 47](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=47) |
| [Columbia Gas Transmission, LLC](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20141230-3009&optimized=false) | FA13-5 | 2014-12-30 | 8 findings, 29 recommendations | [2015 Report on Enforcement, PDF p. 46](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=46) |
| [Southwestern Public Service Company](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20141117-3025&optimized=false) | FA13-4 | 2014-11-17 | 7 findings, 25 recommendations | [2015 Report on Enforcement, PDF p. 44](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=44) |
| [Duquesne Light Company](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20141113-3046&optimized=false) | FA13-3 | 2014-11-13 | 9 findings, 45 recommendations | [2015 Report on Enforcement, PDF p. 44](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=44) |
| [Ruby Pipeline, LLC](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20141113-0028&optimized=false) | FA13-12 | 2014-11-10 | 5 findings, 14 recommendations | [2015 Report on Enforcement, PDF p. 47](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=47) |
| [Public Service Enterprise Group, Inc.](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20141016-3065&optimized=false) | PA13-13 | 2014-10-16 | 2 findings, 7 recommendations | [2015 Report on Enforcement, PDF p. 47](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=47) |
| [PPL Corporation](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20141009-3029&optimized=false) | FA12-12 | 2014-10-09 | 10 findings, 33 recommendations | [2015 Report on Enforcement, PDF p. 43](https://www.ferc.gov/sites/default/files/2020-05/11-19-15-enforcement.pdf#page=43) |

<!-- /count -->

---

## Technical approach

**Data pipeline:**
1. **Source discovery:** FERC eLibrary AdvancedSearch API + browser-captured docket listings for state PUCs (Cloudflare/WAF-blocked sites use Chrome MCP capture).
2. **PDF extraction:** pdfplumber + PyMuPDF for text, OCR fallback (tesseract) for scanned reports.
3. **Structure extraction:** Pattern-matched TOC parsing → findings → recommendations; Pydantic validation with no-regression snapshot tests.
4. **Pattern mining:** Keyword rules + theme tagging for common noncompliance patterns (below-the-line, affiliate, depreciation, AFUDC, cost-of-service, etc.).
5. **Baking:** Static JSON (`docs/data/*.json`) → vanilla JS renderer. No database, no backend.

**Code:** All CLI-driven, agent-verifiable. Re-runs are idempotent and cacheable.

---

## Limitations & scope

- **No enforcement cases** — the FERC collection holds audit reports. Civil-penalty and market-manipulation cases are not included.
- **Historical, not prospective** — we surface *past* compliance failures, not *future* regulatory proposals. For pending rules, see LegiScan or the FERC Notice of Proposed Rulemaking.
- **Extracted findings are a subset** — we parse the Executive Summary and findings sections. The detailed section of each PDF (guidance, full calculations, remediation) is not extracted. A dollar amount appears only where the quoted text states it.
- **State coverage is partial** — the state documents are a selection. We have not collected every state commission's audits. See [State coverage breakdown](state-coverage.md) for what's here and what's planned.
- **No LLM judgment** — every statement is quoted verbatim. We don't rephrase, score, or invent severity ratings. This trades breadth for trustworthiness.

---

## Related Projects

The FERC Audit Explorer draws inspiration and lessons from these related tools and initiatives in the public-interest data & regulatory transparency space:

### Data Integration & Infrastructure
- **[PUDL (Public Utility Data Liberation Project)](https://pudl.readthedocs.io/)** — Open-source pipeline that aggregates energy data from FERC, EIA, EPA, PHMSA into analysis-ready databases. Covers operational/financial data (capacity, costs, generation). If you want to cross-reference our audit findings against the Form 1 numbers being audited, PUDL is the foundational infrastructure.

### Official Archives & Raw Data
- **[FERC eLibrary](https://elibrary.ferc.gov/)** — Official FERC searchable docket repository. The source for all our FERC audit PDFs and prudence reviews. Upstream of this explorer.
- **[data.ferc.gov](https://data.ferc.gov/)** — FERC's open data catalog. Structured datasets (EQRs, annual reports). Complementary to our findings library.

### Curated Public Datasets & Investigations
- **[ProPublica Data Store](https://www.propublica.org/datastore/)** — Curated, fact-checked datasets from ProPublica's investigative journalism (e.g., IRS audit rates by county, hospital pricing). Demonstrates how to combine journalism + data to surface patterns.
- **[InvestigateWest](https://www.investigatewest.org/)** — Pacific Northwest nonprofit newsroom doing accountability investigations on energy, environment, and public health. Shows how pattern-mining feeds investigative narrative.

### Legislative & Regulatory Tracking
- **[LegiScan](https://legiscan.com/)** — Tracks bills and legislation across all 50 states + Congress. Complementary for prospective (future) regulation vs. our retrospective audit findings.
- **[Ballotpedia Administrative State Index](https://ballotpedia.org/Administrative_State_Index)** — Reference for state and federal agencies and their audit authorities. Good for understanding *which agencies audit*; this explorer shows *what they found*.

### State-level Filing Centers
- State Public Utility Commission dockets (PA PUC, Texas PUCT, Oregon PUC, California CPUC, etc.) — The fragmented filing centers we're systematically harvesting. Each state's system is different, limiting cross-state analysis; that's why we've built unified access.

---

## Data & Citation

**License:** The extracted findings and patterns are available under [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) (attribute to this explorer). Source documents (PDFs) remain under FERC's and the state PUCs' respective licenses (typically public domain as government works).

**Cite this explorer:**
```
FERC Audit Explorer. (2026). A browsable analysis of FERC utility audit findings, 2014–present.
Retrieved from https://pranava0x0.github.io/FERCforms/
```

**Machine-readable formats:**
- **[llms.txt](llms.txt)** — Structured plain-text summary of the corpus (the llms.txt convention)
- **[llms-full.txt](llms-full.txt)** — Full findings-level corpus in llms.txt format
- **[reports.json](data/reports.json)** — Raw structured data (reports + findings + patterns)

---

## Contact & Contributing

This is an independent public-interest tool built to serve analysts, journalists, and advocates. For questions, suggestions, or to report a data error:

- **GitHub:** [github.com/pranava0x0/FERCforms](https://github.com/pranava0x0/FERCforms) (issues, discussion)
- **Data verification:** Every finding is quoted verbatim with a source PDF link. If you find an inaccuracy, open an issue.

**Not affiliated with FERC.** This explorer is an independent analysis tool; it is not an official FERC product and does not represent FERC's views.
