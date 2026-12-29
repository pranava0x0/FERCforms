"""FERC's stated audit counts beside what the library holds."""
from __future__ import annotations

import json
import re

from pipeline import config, ferc_counts


def _records() -> dict[str, dict]:
    index = json.loads((config.SITE_DATA_DIR / "reports_index.json").read_text(encoding="utf-8"))
    return {r["docket"]: r for r in index if r["collection"] == "ferc_audit"}


def test_stated_counts_add_up_to_ferc_yearly_totals() -> None:
    """Every year FERC totals is checked; a year that differs must say why."""
    stated = ferc_counts.load_stated()
    for fy, source in stated.sources.items():
        rows = [a for a in stated.audits if str(a.fy) == fy]
        groups = [g for g in stated.group_counts if str(g.fy) == fy]
        total = sum(a.recommendations or 0 for a in rows) + sum(g.recommendations for g in groups)
        assert len(rows) + sum(len(g.dockets) for g in groups) == (source.audits or len(rows)), fy
        if source.recommendations is not None and total != source.recommendations:
            assert source.note, f"FY{fy}: rows add to {total}, FERC prints {source.recommendations}, and no note says why"
    dockets = [a.docket for a in stated.audits]
    assert len(dockets) == len(set(dockets))


def test_library_never_holds_more_findings_than_ferc_states() -> None:
    over = [f"{d}: {r['finding_count']} > {r['findings_stated']}" for d, r in _records().items()
            if r["findings_stated"] is not None and r["finding_count"] > r["findings_stated"]]
    assert not over, over


def test_southern_company_audits_match_their_shared_count() -> None:
    stated = ferc_counts.load_stated()
    records = _records()
    for group in stated.group_counts:
        assert sum(records[d]["finding_count"] for d in group.dockets) == group.findings
        assert all(records[d]["recs_stated"] is None for d in group.dockets)


def test_audits_not_held_are_named_with_a_source() -> None:
    meta = json.loads((config.SITE_DATA_DIR / "meta.json").read_text(encoding="utf-8"))
    rows = meta["ferc_audits_not_held"]
    assert rows and not {r["docket"] for r in rows} & set(_records())
    assert all(r["company"] and r["issued_date"] and r["source"]["url"].startswith("https://") for r in rows)


def test_static_pages_state_the_built_counts() -> None:
    from pipeline import static_counts

    for path, text in static_counts.rendered_pages().items():
        current = path.read_text(encoding="utf-8")
        assert "<!-- count:" in current
        assert current == text, f"{path.name} is stale: run python -m pipeline.static_counts"


def test_remedy_shares_leave_out_findings_without_captured_recommendations() -> None:
    from pipeline.failure_patterns import load_patterns, render_markdown

    patterns = load_patterns()
    assert patterns.findings_with_recommendations < patterns.findings
    top = patterns.remedies[0]
    share = round(100 * top.findings / patterns.findings_with_recommendations)
    assert f"| {top.label} | {top.findings} | {share}% |" in render_markdown(patterns)


def test_yearly_report_wording_fills_only_findings_without_their_own() -> None:
    details = json.loads((config.SITE_DATA_DIR / "findings_ferc_audit.json").read_text(encoding="utf-8"))
    filled = [f for r in details.values() for f in r["findings"] if f.get("yearly_report")]
    assert len(filled) == len(ferc_counts.load_stated().finding_descriptions)
    assert all(not f["summary"] and f["yearly_report"]["source"]["pdf_page"] for f in filled)


def test_about_page_uses_only_defined_colors() -> None:
    """An undefined variable is dropped silently: every link on the page looked like plain text."""
    about = (config.DOCS_DIR / "about.html").read_text(encoding="utf-8")
    css = (config.DOCS_DIR / "css" / "styles.css").read_text(encoding="utf-8")
    assert set(re.findall(r"var\((--[\w-]+)", about)) <= set(re.findall(r"^\s*(--[\w-]+):", css, re.M))
