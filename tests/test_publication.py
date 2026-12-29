"""Publication inventory gate: only Git-indexed processed records may reach docs/data."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from pipeline import build, config
from pipeline.models import AuditReport
from pipeline.publication import PublicationInventoryError, publishable_reports


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _write(processed: Path, rid: str) -> Path:
    report = AuditReport(
        id=rid, company="X", company_raw="X",
        source_page_url="https://elibrary.ferc.gov/x", pdf_download_url="https://elibrary.ferc.gov/dl",
        captured_at=date(2026, 12, 3), page_count=1,
    )
    path = processed / rid / "report.json"
    path.parent.mkdir(parents=True)
    path.write_text(report.model_dump_json())
    return path


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    processed = tmp_path / "data" / "processed"
    _write(processed, "approved")
    _git(tmp_path, "add", "-f", "data/processed/approved/report.json")
    return tmp_path


def test_untracked_record_stops_publication(repo: Path) -> None:
    processed = repo / "data" / "processed"
    _write(processed, "discovery-candidate")
    with pytest.raises(PublicationInventoryError, match="discovery-candidate"):
        publishable_reports(processed)


def test_exclude_untracked_publishes_only_approved(repo: Path, caplog: pytest.LogCaptureFixture) -> None:
    processed = repo / "data" / "processed"
    _write(processed, "discovery-candidate")
    reports = publishable_reports(processed, exclude_untracked=True)
    assert [r.id for r in reports] == ["approved"]
    assert "discovery-candidate" in caplog.text


def test_staged_record_is_the_approval_step(repo: Path) -> None:
    processed = repo / "data" / "processed"
    _write(processed, "reviewed-new")
    _git(repo, "add", "-f", "data/processed/reviewed-new/report.json")
    assert {r.id for r in publishable_reports(processed)} == {"approved", "reviewed-new"}


def test_invalid_approved_record_stops_instead_of_silently_skipping(repo: Path) -> None:
    path = repo / "data" / "processed" / "approved" / "report.json"
    data = json.loads(path.read_text())
    data["page_count"] = "not a number"
    path.write_text(json.dumps(data))
    _git(repo, "add", "-f", "data/processed/approved/report.json")
    with pytest.raises(PublicationInventoryError, match="schema validation"):
        publishable_reports(path.parent.parent)


def test_approved_record_rewritten_since_staging_stops(repo: Path) -> None:
    """Approval covers reviewed content: a rerun that rewrites a tracked record must not
    publish the unreviewed version just because the path is in the index."""
    path = repo / "data" / "processed" / "approved" / "report.json"
    data = json.loads(path.read_text())
    data["company"] = "Rewritten by a rerun"
    path.write_text(json.dumps(data))
    with pytest.raises(PublicationInventoryError, match="changed since approval"):
        publishable_reports(path.parent.parent, exclude_untracked=True)
    _git(repo, "add", "-f", "data/processed/approved/report.json")
    assert publishable_reports(path.parent.parent)[0].company == "Rewritten by a rerun"


def test_unstaged_deletion_of_approved_record_stops(repo: Path) -> None:
    processed = repo / "data" / "processed"
    (processed / "approved" / "report.json").unlink()
    with pytest.raises(PublicationInventoryError, match="missing from disk: approved"):
        publishable_reports(processed, exclude_untracked=True)
    _git(repo, "rm", "-q", "--cached", "data/processed/approved/report.json")
    assert publishable_reports(processed) == []


def test_rejected_csv_export_keeps_existing_file(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pipeline import csv_export

    processed = repo / "data" / "processed"
    _write(processed, "unapproved")
    monkeypatch.setattr(config, "PROCESSED_DIR", processed)
    out = tmp_path / "findings.csv"
    out.write_text("previous valid export\n", encoding="utf-8")
    with pytest.raises(PublicationInventoryError):
        csv_export.export_findings_csv(output_path=out)
    assert out.read_text(encoding="utf-8") == "previous valid export\n"


def test_large_load_publisher_refuses_unapproved_edit(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The standalone large-load timeline publishes report fields too; it must not
    bypass approval when an approved record was edited without staging."""
    from pipeline import large_load

    path = repo / "data" / "processed" / "approved" / "report.json"
    data = json.loads(path.read_text())
    data["company"] = "Unreviewed company"
    path.write_text(json.dumps(data))
    monkeypatch.setattr(config, "PROCESSED_DIR", path.parent.parent)
    with pytest.raises(PublicationInventoryError, match="changed since approval"):
        large_load.bake(tmp_path)
    assert not (tmp_path / "large_load.json").exists()


def test_directory_outside_git_checkout_stops(tmp_path: Path) -> None:
    outside = tmp_path / "processed"
    _write(outside, "loose")
    with pytest.raises(PublicationInventoryError):
        publishable_reports(outside)


def test_build_cli_refuses_untracked_record(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    processed = repo / "data" / "processed"
    _write(processed, "crawler-junk")
    monkeypatch.setattr(config, "PROCESSED_DIR", processed)
    monkeypatch.setattr(sys, "argv", ["build", "--out", str(tmp_path / "out")])
    with pytest.raises(PublicationInventoryError, match="crawler-junk"):
        build.main()
    assert not (tmp_path / "out" / "reports.json").exists()


def test_committed_site_data_matches_approved_records() -> None:
    """Generated-output parity: committed reports.json and findings.csv are exactly what
    the approved records bake to, so a seed/report cannot land without its rebuild."""
    from pipeline import ferc_counts
    from pipeline.evidence import load_evidence

    reports = publishable_reports(config.PROCESSED_DIR)
    reports.sort(key=lambda r: (r.issued_date or date.min, r.id), reverse=True)
    baked = build.bake_report_dicts(reports, load_evidence(config.PROCESSED_DIR, reports),
                                      ferc_counts.stated_by_docket(ferc_counts.load_stated()))
    committed = json.loads((config.SITE_DATA_DIR / "reports.json").read_text(encoding="utf-8"))
    assert [d["id"] for d in baked] == [d["id"] for d in committed]
    assert json.loads(json.dumps(baked, default=str)) == committed


def test_committed_findings_csv_matches_approved_records(tmp_path: Path) -> None:
    from pipeline import csv_export

    out = csv_export.export_findings_csv(output_path=tmp_path / "findings.csv")
    assert out.read_bytes() == (config.SITE_DATA_DIR / "findings.csv").read_bytes()
