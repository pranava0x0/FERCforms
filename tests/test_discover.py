"""FERC completion detection and full-pagination regression guards."""
from __future__ import annotations

from datetime import date
from unittest.mock import Mock

import pytest

from pipeline import discover


def _hit(description: str, accession: str = "20260721-3030") -> dict:
    return {
        "acesssionNumber": accession, "issuedDate": "07/21/2026", "category": "Issuance",
        "description": description, "docketNumbers": ["PA24-7-000"],
    }


def test_completion_detects_approved_final_audit_not_only_issuing() -> None:
    hit = _hit("Letter order approving Houston Pipe Line Company LP's Final Audit Report covering the period under PA24-7.")
    assert discover.completed_audit(hit, date(2026, 5, 7), date(2026, 11, 28))
    hit["description"] = "Letter informing Houston Pipe Line that the Commission is commencing an audit under PA24-7."
    assert not discover.completed_audit(hit, date(2026, 5, 7), date(2026, 11, 28))


def test_completion_trusts_a_final_report_file_over_a_wrong_description() -> None:
    hit = _hit("Letter informing Northern Indiana Public Service Company LLC that the Commission has commenced an audit under FA25-5.")
    assert not discover.completed_audit(hit, date(2026, 5, 7), date(2026, 12, 29))
    hit["transmittals"] = [{"fileName": "FA25-5-000 - Northern Indiana Final Audit Report.pdf"}]
    assert discover.completed_audit(hit, date(2026, 5, 7), date(2026, 12, 29))
    hit["transmittals"] = [{"fileName": "FA25-5-000_Final_Audit_Report.pdf"}]
    assert discover.completed_audit(hit, date(2026, 5, 7), date(2026, 12, 29))
    hit["transmittals"] = [{"fileName": "FA25-5-000 Draft Final Report.pdf"}]
    assert not discover.completed_audit(hit, date(2026, 5, 7), date(2026, 12, 29))


def test_completion_accepts_a_final_report_that_mentions_when_the_audit_began() -> None:
    hit = _hit("Letter order approving the Final Audit Report for the audit commenced on May 1, 2024 under PA24-7.")
    assert discover.completed_audit(hit, date(2026, 5, 7), date(2026, 12, 29))


def test_completion_rejects_unrelated_dockets_and_outside_dates() -> None:
    hit = _hit("Letter order issuing audit report.")
    hit["docketNumbers"] = ["AD07-13-000"]
    assert not discover.completed_audit(hit, date(2026, 5, 7), date(2026, 11, 28))
    hit["docketNumbers"] = ["PA24-7-000"]
    assert not discover.completed_audit(hit, date(2026, 7, 21), date(2026, 11, 28))


def test_search_reads_all_pages_using_actual_spa_parameters(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(discover.time, "sleep", lambda _delay: None)
    responses = []
    for accession in ("20260721-3030", "20260806-3006"):
        response = Mock()
        response.json.return_value = {"data": {"success": True, "totalHits": 2, "searchHits": [_hit("Final audit report", accession)]}}
        responses.append(response)
    session = Mock()
    session.post.side_effect = responses
    hits, pages = discover.search_all(session, date(2026, 5, 7), date(2026, 11, 28))
    assert len(hits) == 2
    assert pages[-1]["unique_seen"] == 2
    requests = [call.kwargs["json"] for call in session.post.call_args_list]
    assert [request["curPage"] for request in requests] == [1, 2]
    assert requests[0]["dateSearches"] == [{"dateType": "issued_date", "startDate": "2026/05/08", "endDate": "2026/11/28"}]


def test_search_refuses_repeated_first_page(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(discover.time, "sleep", lambda _delay: None)
    session, response = Mock(), Mock()
    response.json.return_value = {"success": True, "totalHits": 2, "searchHits": [_hit("Final audit report")]}
    session.post.return_value = response
    with pytest.raises(ValueError, match="repeated or empty page"):
        discover.search_all(session, date(2026, 5, 7), date(2026, 11, 28))


def test_search_refuses_truncated_result_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(discover.time, "sleep", lambda _delay: None)
    session, response = Mock(), Mock()
    response.json.return_value = {"success": True, "totalHits": 2, "searchHits": [_hit("Final audit report")]}
    session.post.return_value = response
    with pytest.raises(ValueError, match="Search incomplete"):
        discover.search_all(session, date(2026, 5, 7), date(2026, 11, 28), max_pages=1)


def test_search_refuses_more_unique_results_than_reported_total(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(discover.time, "sleep", lambda _delay: None)
    session, response = Mock(), Mock()
    response.json.return_value = {"success": True, "totalHits": 1, "searchHits": [
        _hit("Final audit report", "20260721-3030"), _hit("Final audit report", "20260806-3006"),
    ]}
    session.post.return_value = response
    with pytest.raises(ValueError, match="reported only 1"):
        discover.search_all(session, date(2026, 5, 7), date(2026, 11, 28))
