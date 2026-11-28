"""Tests for the eLibrary fetcher (pipeline/fetch.py) — no network.

Network behavior is exercised by the live `fetch` CLI; here we cover the pure
logic: URL construction, caching, and the listing round-trip, using fakes.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from pipeline import config, fetch
from pipeline.models import ListingEntry


def _entry(acc: str = "20250929-3000") -> ListingEntry:
    return ListingEntry(
        id="x",
        company="X Co",
        company_raw="X Co (PA00-0)",
        docket="PA00-0",
        accession_number=acc,
        issued_date=date(2025, 9, 29),
        source_page_url=f"https://elibrary.ferc.gov/eLibrary/filelist?accession_number={acc}",
        pdf_download_url=f"https://elibrary.ferc.gov/eLibraryWebAPI/api/File/DownloadPDF?accesssionNumber={acc}",
        captured_at=date(2026, 2, 3),
    )


class _FakeResp:
    def __init__(self, content=b"%PDF-" + b"1" * 5000, status=200, ctype="application/pdf"):
        self.content = content
        self.status_code = status
        self.headers = {"content-type": ctype}

    def raise_for_status(self):
        pass


class _FakeSession:
    def __init__(self):
        self.cookies = {}
        self.calls = {"get": 0, "post": 0}

    def get(self, *a, **k):
        self.calls["get"] += 1
        self.cookies = {"TS": "seeded"}
        return _FakeResp()

    def post(self, *a, **k):
        self.calls["post"] += 1
        return _FakeResp()


def test_filelist_url():
    url = fetch._filelist_url("20250929-3000")
    assert url.startswith("https://elibrary.ferc.gov/eLibrary/filelist")
    assert "accession_number=20250929-3000" in url


def test_download_uses_cache(tmp_path):
    entry = _entry()
    dest = tmp_path / f"{entry.accession_number}.pdf"
    dest.write_bytes(b"%PDF-" + b"0" * 2000)  # valid-sized cache
    # session=None would raise if the network were touched — cache must short-circuit.
    assert fetch.download_pdf(None, entry, tmp_path) == dest


def test_tiny_cache_is_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REQUEST_DELAY_SECONDS", 0)
    entry = _entry()
    dest = tmp_path / f"{entry.accession_number}.pdf"
    dest.write_bytes(b"%PDF-")  # truncated (< 1 KB) — not a usable cache
    session = _FakeSession()
    out = fetch.download_pdf(session, entry, tmp_path)
    assert out.read_bytes().startswith(b"%PDF-")
    assert out.stat().st_size > 1024
    assert session.calls["post"] == 1


def test_retry_then_succeed(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REQUEST_DELAY_SECONDS", 0)
    monkeypatch.setattr(config, "BACKOFF_BASE_SECONDS", 0)
    entry = _entry()

    class FlakySession(_FakeSession):
        def post(self, *a, **k):
            self.calls["post"] += 1
            if self.calls["post"] == 1:
                return _FakeResp(content=b"<html>rejected", ctype="text/html")
            return _FakeResp()

    session = FlakySession()
    out = fetch.download_pdf(session, entry, tmp_path)
    assert out.exists()
    assert session.calls["post"] == 2  # first rejected, second ok


def test_native_single_public_pdf_avoids_combined_generation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "REQUEST_DELAY_SECONDS", 0)
    content = b"%PDF-" + b"x" * 5000

    class NativeSession(_FakeSession):
        def __init__(self) -> None:
            super().__init__()
            self.posted = []

        def get(self, url: str, **kwargs: Any) -> _FakeResp:
            if "GetFileListFromP8" not in url:
                return super().get(url, **kwargs)
            response = _FakeResp(ctype="application/json")
            response.json = lambda: {"DataList": [{
                "ID": "actual-file-id", "Availability_Mode": "P",
                "MimeType": "application/pdf", "File_Size_Num": len(content),
            }]}
            return response

        def post(self, url: str, **kwargs: Any) -> _FakeResp:
            self.posted.append((url, kwargs["json"]))
            return _FakeResp(content=content, ctype="application/octet-stream")

    session = NativeSession()
    result = fetch.download_pdf(session, _entry(), tmp_path)
    assert result.read_bytes() == content
    assert len(session.posted) == 1
    assert session.posted[0][0].endswith("/DownloadP8File")
    assert session.posted[0][1]["fileidLst"] == ["actual-file-id"]


def test_native_route_never_omits_additional_attachments(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "REQUEST_DELAY_SECONDS", 0)

    class MultipleFilesSession(_FakeSession):
        def get(self, url: str, **kwargs: Any) -> _FakeResp:
            if "GetFileListFromP8" not in url:
                return super().get(url, **kwargs)
            response = _FakeResp(ctype="application/json")
            response.json = lambda: {"DataList": [
                {"ID": "first", "Availability_Mode": "P", "MimeType": "application/pdf"},
                {"ID": "second", "Availability_Mode": "P", "MimeType": "application/pdf"},
            ]}
            return response

        def post(self, url: str, **kwargs: Any) -> _FakeResp:
            assert "DownloadPDF?" in url
            return super().post(url, **kwargs)

    assert fetch.download_pdf(MultipleFilesSession(), _entry(), tmp_path).exists()


def test_load_listing_roundtrip(tmp_path):
    entry = _entry()
    path = tmp_path / "listing.json"
    path.write_text(json.dumps([json.loads(entry.model_dump_json())]))
    out = fetch.load_listing(path)
    assert len(out) == 1
    assert out[0].accession_number == entry.accession_number


def test_malformed_native_filelist_falls_back_to_combined(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "REQUEST_DELAY_SECONDS", 0)

    class MalformedSession(_FakeSession):
        def get(self, url: str, **kwargs: Any) -> _FakeResp:
            if "GetFileListFromP8" not in url:
                return super().get(url, **kwargs)
            response = _FakeResp(ctype="application/json")
            response.json = lambda: {"DataList": {"unexpected": "shape"}}
            return response

        def post(self, url: str, **kwargs: Any) -> _FakeResp:
            assert "DownloadPDF?" in url
            return super().post(url, **kwargs)

    assert fetch.download_pdf(MalformedSession(), _entry(), tmp_path).exists()


@pytest.mark.parametrize("status", [429, 503])
def test_native_errors_back_off_before_combined_request(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    events = []
    monkeypatch.setattr(fetch.time, "sleep", lambda delay: events.append(("sleep", delay)))

    class RateLimitedSession(_FakeSession):
        def get(self, url: str, **kwargs: Any) -> _FakeResp | fetch.requests.Response:
            if "GetFileListFromP8" not in url:
                return super().get(url, **kwargs)
            response = fetch.requests.Response()
            response.status_code = status
            return response

        def post(self, url: str, **kwargs: Any) -> _FakeResp:
            events.append(("post", url))
            return super().post(url, **kwargs)

    assert fetch.download_pdf(RateLimitedSession(), _entry(), tmp_path).exists()
    post_index = next(i for i, event in enumerate(events) if event[0] == "post")
    assert ("sleep", config.BACKOFF_BASE_SECONDS) in events[:post_index]
