"""Private review contracts: exact draft/source pairs and no implicit writes."""
from __future__ import annotations

import json
import os
import signal
import http.client
import hashlib
import multiprocessing
import time
import threading
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Iterator
from multiprocessing.connection import Connection

import fitz
import pytest

from pipeline import config
from pipeline.preflight import Draft, Scope, protected_roots, read_draft, review, validate_packet, write_packet
from pipeline import preflight_catalog
from pipeline import preflight
from pipeline.models import AuditReport
from pipeline.preflight_catalog import Catalog, SourceEvidence, digest, literal_topic_terms, load_catalog, substantive_reference, verify_catalog
from pipeline.preflight_server import make_server


@pytest.fixture
def catalog() -> Catalog:
    documents, evidence = [], []
    for i, (state, issued, forms) in enumerate([
        ("VA", "2025-01-01", []), ("SC", "2025-02-01", []), ("VA", "2026-01-01", []),
        ("VA", None, []), ("FERC", "2024-01-01", ["1"]), ("FERC", "2024-01-01", ["2"]),
        ("FERC", "2024-01-01", ["6"]),
    ]):
        documents.append({"id": f"doc-{i}", "jurisdiction": state, "collection": "ferc_audit" if state == "FERC" else "state_rate_case",
            "company": f"Utility {i}", "docket": f"case-{i}", "issued_date": issued, "date_receipt": None, "doc_type": "Source document",
            "forms": forms, "form_receipt": None, "source_url": f"https://www.ferc.gov/source-{i}.pdf", "source_page_url": "https://www.ferc.gov/audits",
            "pdf_sha256": "a"*64, "page_count": 2, "low_text_pages": [], "evidence_count": 1, "omitted_fields": 0, "coverage_note": "verified fixture"})
        evidence.append({"id": f"e-{i}", "document_id": f"doc-{i}", "theme": "Fuel & purchased-power cost recovery",
            "kind": "Document topic excerpt", "quote": "The source discusses fuel costs and the supporting records in this historical proceeding.",
            "pdf_page": 2, "speaker": "Not separately annotated", "statement_role": "Source excerpt", "outcome": "No outcome annotated",
            "attribution_quote": None, "attribution_page": None, "finding_index": None, "recommendation_number": None})
    payload = {"schema_version": 1, "verified_at": "2026-11-28", "extractor": "fixture", "rules": {
        "Fuel & purchased-power cost recovery": ["fuel cost", "purchased power"], "Cost of service & rates": ["cost allocation"]},
        "documents": documents, "evidence": evidence}
    return Catalog.model_validate({**payload, "corpus_version": digest(payload)})


def draft_file(tmp_path: Path, text: str = "The proposed fuel costs and purchased power expenses are supported by the following schedules for this filing.") -> Draft:
    path = tmp_path / "private.txt"
    path.write_text(text)
    return read_draft(path)


def test_review_is_deterministic_exact_and_never_persists(tmp_path: Path, catalog: Catalog) -> None:
    draft = draft_file(tmp_path)
    before = sorted(p.name for p in tmp_path.iterdir())
    scope = Scope(jurisdiction="VA", as_of=date(2025, 6, 1))
    packet = review(draft, scope, catalog)
    assert packet == review(draft, scope, catalog)
    assert len(packet.items) == 1
    item = packet.items[0]
    assert item.source_ids == ["e-0"]
    assert item.draft_citation.quote == draft.pages[0].text[item.draft_citation.start:item.draft_citation.end]
    assert "not findings" in packet.limitations[0]
    assert before == sorted(p.name for p in tmp_path.iterdir())
    assert packet.coverage["future_documents_excluded"] == 1
    assert packet.coverage["undated_documents_excluded"] == 1


def test_analogies_and_exact_form_scope(tmp_path: Path, catalog: Catalog) -> None:
    draft = draft_file(tmp_path)
    for form, expected in [("1", "e-4"), ("2", "e-5"), ("6", "e-6")]:
        p = review(draft, Scope(jurisdiction="FERC", form=form, as_of=date(2025, 6, 1)), catalog)
        assert p.items[0].source_ids == [expected]
        assert p.coverage["form_excluded_documents"] == 2
    p = review(draft, Scope(jurisdiction="VA", as_of=date(2025, 6, 1), analogies=True), catalog)
    assert p.items[0].source_ids[0] == "e-0"
    assert "e-1" in p.items[0].source_ids
    with pytest.raises(ValueError, match="FERC form"):
        review(draft, Scope(jurisdiction="VA", form="1", as_of=date(2025, 6, 1)), catalog)


def test_negation_is_context_not_an_inferred_violation(tmp_path: Path, catalog: Catalog) -> None:
    p = review(draft_file(tmp_path, "We do not propose to recover fuel costs from these customer accounts and no purchased power charges are requested."), Scope(jurisdiction="VA", as_of=date(2025, 6, 1)), catalog)
    assert len(p.items) == 1 and p.items[0].negation_context
    assert p.items[0].question.startswith("What records support")
    assert p.items[0].status == "needs_review"


def test_source_selection_prefers_shared_terms_then_honors_docket_priority(tmp_path: Path, catalog: Catalog) -> None:
    value = json.loads(catalog.model_dump_json(exclude={"corpus_version"}))
    value["documents"][2]["issued_date"] = "2025-02-01"
    value["evidence"][0]["quote"] = "The source reviewed purchased power expenses and the related supporting records for this proceeding."
    extended = Catalog.model_validate({**value, "corpus_version": digest(value)})
    draft = draft_file(tmp_path, "The purchased power expenses are supported by the following detailed schedules and accounting records.")
    packet = review(draft, Scope(jurisdiction="VA", as_of=date(2025,6,1)), extended)
    assert packet.items[0].source_ids[0] == "e-0"
    packet = review(draft, Scope(jurisdiction="VA", docket="case-2", as_of=date(2025,6,1)), extended)
    assert packet.items[0].source_ids[0] == "e-2"


def test_commission_reference_records_do_not_generate_utility_case_questions(tmp_path: Path, catalog: Catalog) -> None:
    value = json.loads(catalog.model_dump_json(exclude={"corpus_version"}))
    value["documents"][0].update(collection="state_reference", evidence_count=0)
    value["evidence"] = [e for e in value["evidence"] if e["document_id"] != "doc-0"]
    reference = Catalog.model_validate({**value, "corpus_version": digest(value)})
    packet = review(draft_file(tmp_path), Scope(jurisdiction="VA", as_of=date(2025,6,1)), reference)
    assert not packet.items and packet.coverage["reference_documents_excluded"] == 1
    assert packet.coverage["same_input_documents_excluded"] == 0
    assert packet.coverage["eligible_review_documents"] == 0


def test_catalog_ids_allow_held_parentheses_but_never_path_components(catalog: Catalog) -> None:
    value = json.loads(catalog.documents[0].model_dump_json())
    assert preflight_catalog.CatalogDocument.model_validate(dict(value,id="dc-rps-report-(1)")).id == "dc-rps-report-(1)"
    for bad in ("../private", "..", "a/b", "a\\b", "%2e%2e", "", "a?b"):
        with pytest.raises(ValueError):
            preflight_catalog.CatalogDocument.model_validate(dict(value,id=bad))


def test_toc_duplicates_unsupported_and_blank_never_all_clear(tmp_path: Path, catalog: Catalog) -> None:
    phrase = "Fuel costs and purchased power expenses are described in the following substantive schedules for review."
    p = review(draft_file(tmp_path, "Table of contents\nFuel costs ............ 7\n\n" + phrase + "\n\n" + phrase), Scope(jurisdiction="VA", as_of=date(2025, 6, 1)), catalog)
    assert len(p.items) == 1 and p.items[0].occurrences == 2
    p = review(draft_file(tmp_path, "The cost allocation method is described in detail for all customer classes and the relevant billing periods."), Scope(jurisdiction="VA", as_of=date(2025, 6, 1)), catalog)
    assert not p.items and p.coverage["topics_without_eligible_evidence"] == 1
    assert "No eligible cited question" in p.limitations[-1]
    p = review(draft_file(tmp_path, " "), Scope(jurisdiction="VA", as_of=date(2025, 6, 1)), catalog)
    assert p.coverage["draft_low_text_sections"] == 1 and not p.items
    assert "No match does not mean no issue" in p.limitations[1]


def test_packet_edits_preserve_source_and_draft_immutability(tmp_path: Path, catalog: Catalog) -> None:
    p = review(draft_file(tmp_path), Scope(jurisdiction="VA", as_of=date(2025, 6, 1)), catalog)
    value = json.loads(p.model_dump_json())
    value["items"][0].update(question="My reviewer question?", status="addressed", note="Checked locally")
    assert validate_packet(value, catalog).items[0].status == "addressed"
    for field, replacement in [("original_question", "changed"), ("source_ids", ["e-2"]), ("matched_terms", ["fake"])]:
        altered = json.loads(p.model_dump_json())
        altered["items"][0][field] = replacement
        with pytest.raises(ValueError):
            validate_packet(altered, catalog)
    value = json.loads(p.model_dump_json())
    value["evidence"][0]["quote"] = "This substituted source quote is long enough but has not been admitted to the catalog."
    with pytest.raises(ValueError, match="Read-only evidence"):
        validate_packet(value, catalog)


def test_explicit_private_output_is_exclusive_and_mode_600(tmp_path: Path, catalog: Catalog) -> None:
    packet = review(draft_file(tmp_path), Scope(jurisdiction="VA", as_of=date(2025, 6, 1)), catalog)
    out = tmp_path / "review.json"
    assert write_packet(packet, out) == out
    assert os.stat(out).st_mode & 0o777 == 0o600
    assert validate_packet(json.loads(out.read_text()), catalog) == packet
    with pytest.raises(FileExistsError):
        write_packet(packet, out)
    for out in [config.ROOT / "docs/private.json", config.ROOT / "data/processed/private.json", config.ROOT / "private.json"]:
        with pytest.raises(ValueError, match="outside all repository"):
            write_packet(packet, out)
    link = tmp_path / "public-link"
    link.symlink_to(config.DOCS_DIR, target_is_directory=True)
    with pytest.raises(ValueError, match="outside all repository"):
        write_packet(packet, link / "review.json")


def make_pdf(path: Path, count: int, text: str = "") -> None:
    with fitz.open() as pdf:
        for _ in range(count):
            page = pdf.new_page()
            if text:
                page.insert_text((50, 50), text)
        pdf.save(path)


def test_pdf_and_resource_boundaries(tmp_path: Path) -> None:
    path = tmp_path / "filing.pdf"
    make_pdf(path, 2, "Fuel costs and purchased power are supported by the attached schedules.")
    size = path.stat().st_size
    draft = read_draft(path, max_bytes=size, max_pages=2)
    assert [p.page_number for p in draft.pages] == [1, 2]
    with pytest.raises(ValueError, match="bytes"):
        read_draft(path, max_bytes=size-1)
    with pytest.raises(ValueError, match="1–1 pages"):
        read_draft(path, max_pages=1)
    blank = tmp_path / "scan.pdf"
    make_pdf(blank, 1)
    assert read_draft(blank).pages[0].low_text
    path.write_bytes(b"%PDF-broken")
    with pytest.raises(ValueError, match="could not be read"):
        read_draft(path)


def test_text_and_page_json_contract(tmp_path: Path) -> None:
    draft = draft_file(tmp_path)
    assert draft.pages[0].page_number is None
    assert "no PDF pagination" in draft.pages[0].label
    path = tmp_path / "pages.json"
    path.write_text(json.dumps({"pages": [{"page": 7, "text": draft.pages[0].text}]}))
    assert read_draft(path).pages[0].page_number == 7
    path.write_text(json.dumps({"pages": [{"page": 868, "text": draft.pages[0].text}]}))
    assert read_draft(path).pages[0].page_number == 868
    for value in [{"pages": [{"page": True, "text": "bad"}]}, {"pages": [{"page": 1, "text": "a"}, {"page": 1, "text": "b"}]}, {"pages": [], "unexpected": 1}]:
        path.write_text(json.dumps(value))
        with pytest.raises(ValueError):
            read_draft(path)


def stalled_pdf_worker(data: bytes, max_pages: int, connection: Connection) -> None:
    time.sleep(10)


def crashed_pdf_worker(data: bytes, max_pages: int, connection: Connection) -> None:
    connection.close()


def invalid_pdf_worker(data: bytes, max_pages: int, connection: Connection) -> None:
    connection.send_bytes(b'{"pages": false}')
    connection.close()


def cpu_limited_pdf_worker(data: bytes, max_pages: int, connection: Connection) -> None:
    os.kill(os.getpid(), signal.SIGXCPU)


@pytest.mark.parametrize("worker,timeout,message", [
    (stalled_pdf_worker, 0.15, "time limit"),
    (crashed_pdf_worker, 5, "stopped before completion"),
    (invalid_pdf_worker, 5, "invalid page inventory"),
    pytest.param(cpu_limited_pdf_worker, 5, "CPU time limit", marks=pytest.mark.skipif(
        not hasattr(signal, 'SIGXCPU'), reason='POSIX CPU-limit signal unavailable')),
])
def test_disposable_pdf_worker_failure_leaves_no_children_or_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        worker: object, timeout: float, message: str) -> None:
    before = {p.pid for p in multiprocessing.active_children()}
    files = set(tmp_path.iterdir())
    monkeypatch.setattr(preflight, "_pdf_worker", worker)
    with pytest.raises(ValueError, match=message):
        preflight.extract_private_pdf(b"%PDF-synthetic", 500, timeout=timeout)
    assert {p.pid for p in multiprocessing.active_children()} == before
    assert set(tmp_path.iterdir()) == files


def test_failed_export_is_atomic_and_relative_paths_are_rejected(tmp_path: Path, catalog: Catalog, monkeypatch: pytest.MonkeyPatch) -> None:
    packet = review(draft_file(tmp_path), Scope(jurisdiction="VA", as_of=date(2025, 6, 1)), catalog)
    with pytest.raises(ValueError, match="absolute"):
        write_packet(packet, Path("relative-review.json"))
    before = set(tmp_path.iterdir())
    def fail_flush(descriptor: int) -> None:
        raise OSError("synthetic full disk")
    monkeypatch.setattr(preflight.os, "fsync", fail_flush)
    with pytest.raises(OSError, match="full disk"):
        write_packet(packet, tmp_path / "failed.json")
    assert set(tmp_path.iterdir()) == before


def test_unknown_dates_scope_and_future_sources(tmp_path: Path, catalog: Catalog) -> None:
    draft = draft_file(tmp_path)
    p = review(draft, Scope(jurisdiction="VA", as_of=date(2020, 1, 1)), catalog)
    assert not p.items and p.coverage["searched_documents"] == 0
    with pytest.raises(ValueError, match="no catalog inventory"):
        review(draft, Scope(jurisdiction="ZZ", as_of=date(2025, 1, 1)), catalog)


def test_committed_catalog_has_verifiable_state_and_form_coverage() -> None:
    catalog = load_catalog()
    assert {"VA", "SC", "FERC"} <= {d.jurisdiction for d in catalog.documents}
    for form in ("1", "2", "6"):
        assert any(d.jurisdiction == "FERC" and form in d.forms and d.evidence_count for d in catalog.documents)
    assert len(catalog.evidence) >= 100


def test_verified_issue_dates_exclude_adoption_effective_and_month_only_dates(tmp_path: Path) -> None:
    catalog = load_catalog()
    ca = next(d for d in catalog.documents if "ca-a24-02-012" in d.id)
    assert ca.issued_date == date(2025,6,16)
    assert ca.date_receipt and "6/16/2025" in ca.date_receipt.quote
    draft = draft_file(tmp_path, "The ERRA compliance application and its fuel adjustment clause costs are supported by the following schedules and reporting records.")
    before = review(draft, Scope(jurisdiction="CA", as_of=date(2025,6,13)), catalog)
    assert all(e.document_id != ca.id for e in before.evidence)
    after = review(draft, Scope(jurisdiction="CA", as_of=date(2025,6,16)), catalog)
    assert any(e.document_id == ca.id for e in after.evidence)
    mo = next(d for d in catalog.documents if "eo-2022-0027_union" in d.id)
    assert mo.issued_date == date(2021,9,15)
    assert mo.date_receipt and "September 15, 2021" in mo.date_receipt.quote
    nj = next(d for d in catalog.documents if "2022-12_pseg" in d.id)
    assert nj.issued_date is None and nj.evidence_count > 0
    nj_review = review(draft, Scope(jurisdiction="NJ", as_of=date(2026,11,28)), catalog)
    assert all(e.document_id != nj.id for e in nj_review.evidence)
    wi = next(d for d in catalog.documents if d.id=="wisconsin-electric-power_wi-very-large-customer-bespoke-tariffs-sc-fisher")
    assert wi.date_receipt and wi.date_receipt.basis=="filing" and wi.issued_date==date(2026,1,23)


def test_missing_or_changed_cache_cannot_erase_verified_catalog_sources(catalog: Catalog) -> None:
    preflight_catalog.preserve_verified_sources(catalog,catalog)
    value = json.loads(catalog.model_dump_json(exclude={"corpus_version"}))
    value["documents"][0].update(pdf_sha256=None,page_count=0,evidence_count=0)
    value["evidence"] = [e for e in value["evidence"] if e["document_id"]!="doc-0"]
    downgraded = Catalog.model_validate({**value,"corpus_version":digest(value)})
    with pytest.raises(ValueError,match="source bytes missing or changed"):
        preflight_catalog.preserve_verified_sources(catalog,downgraded)
    value = json.loads(catalog.model_dump_json(exclude={"corpus_version"}))
    value["documents"][0]["pdf_sha256"] = "b"*64
    changed = Catalog.model_validate({**value,"corpus_version":digest(value)})
    with pytest.raises(ValueError,match="source bytes missing or changed"):
        preflight_catalog.preserve_verified_sources(catalog,changed)


def test_verified_ferc_form_contexts_use_scope_not_legacy_mentions(tmp_path: Path) -> None:
    catalog = load_catalog()
    ohio = next(d for d in catalog.documents if d.id.startswith("2019-09-06_ohio-power"))
    net_mexico = next(d for d in catalog.documents if d.id.startswith("2024-03-07_net-mexico"))
    assert ohio.forms == ["1", "3-Q"] and ohio.form_receipt
    assert net_mexico.forms == ["549D"] and net_mexico.form_receipt
    draft = draft_file(tmp_path, "FERC Form No. 549D reporting and tariff administration are supported by the detailed source records and internal control schedules.")
    packet = review(draft, Scope(jurisdiction="FERC", form="549D", as_of=date(2026,11,28)), catalog)
    docs = {d.id:d for d in packet.documents}
    assert any(e.document_id == net_mexico.id for e in packet.evidence)
    assert all("549D" in docs[e.document_id].forms for e in packet.evidence)
    for form in ("3", "549"):
        with pytest.raises(ValueError, match="supported FERC form"):
            review(draft, Scope(jurisdiction="FERC", form=form, as_of=date(2026,11,28)), catalog)


@pytest.fixture
def local_server(catalog: Catalog) -> Iterator[ThreadingHTTPServer]:
    server = make_server(0, catalog)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def http_call(server: ThreadingHTTPServer, method: str, path: str, body: object = None, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=3)
    data = None if body is None else json.dumps(body)
    conn.request(method, path, body=data, headers=headers or {})
    response = conn.getresponse()
    result = response.status, dict(response.getheaders()), response.read()
    conn.close()
    return result


def local_headers(server: ThreadingHTTPServer) -> dict[str, str]:
    status, _, body = http_call(server, "GET", "/session")
    assert status == 200
    return {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{server.server_address[1]}",
            "X-Preflight-Session": json.loads(body)["session"]}


def test_server_is_loopback_no_directory_or_upload_access(local_server: ThreadingHTTPServer) -> None:
    assert local_server.server_address[0] == "127.0.0.1"
    status, headers, _ = http_call(local_server, "GET", "/")
    assert status == 200 and headers["Cache-Control"] == "no-store"
    assert "connect-src 'self'" in headers["Content-Security-Policy"]
    assert "Access-Control-Allow-Origin" not in headers
    assert headers["Referrer-Policy"] == "no-referrer"
    for path in ["/../data/case_annotations.json", "/docs/index.html", "/source/../../private.pdf", "/data", "/upload"]:
        assert http_call(local_server, "GET", path)[0] == 404
    assert http_call(local_server, "GET", "/session", headers={"Host": "attacker.example"})[0] == 403
    assert http_call(local_server, "GET", "/session", headers={"Origin": "https://attacker.example"})[0] == 403


def test_server_rejects_csrf_and_unbounded_bodies(local_server: ThreadingHTTPServer) -> None:
    headers = local_headers(local_server)
    assert http_call(local_server, "POST", "/export", {}, {"Content-Type": "application/json"})[0] == 403
    assert http_call(local_server, "POST", "/export", {}, {**headers, "Origin": "https://attacker.example"})[0] == 403
    assert http_call(local_server, "POST", "/upload", {}, headers)[0] == 404
    assert http_call(local_server, "POST", "/validate", {}, {**headers, "Content-Length": "999999999"})[0] == 413
    assert http_call(local_server, "POST", "/validate", {}, {**headers, "Content-Type": "text/plain"})[0] == 415


def test_local_validate_and_explicit_export(tmp_path: Path, local_server: ThreadingHTTPServer, catalog: Catalog) -> None:
    packet = review(draft_file(tmp_path), Scope(jurisdiction="VA", as_of=date(2025, 6, 1)), catalog)
    body = json.loads(packet.model_dump_json())
    headers = local_headers(local_server)
    before = set(tmp_path.iterdir())
    status, _, response = http_call(local_server, "POST", "/validate", body, headers)
    assert status == 200 and json.loads(response)["items"]
    assert set(tmp_path.iterdir()) == before
    target = tmp_path / "export.json"
    assert http_call(local_server, "POST", "/export", {"path": str(target), "packet": body}, headers)[0] == 200
    assert validate_packet(json.loads(target.read_text()), catalog) == packet
    assert http_call(local_server, "POST", "/export", {"path": str(target), "packet": body}, headers)[0] == 409
    assert http_call(local_server, "POST", "/export", {"path": str(config.DOCS_DIR / "private.json"), "packet": body}, headers)[0] == 400


def test_other_git_checkout_and_other_worktree_output_are_blocked(tmp_path: Path, catalog: Catalog) -> None:
    packet = review(draft_file(tmp_path), Scope(jurisdiction="VA", as_of=date(2025, 6, 1)), catalog)
    other = tmp_path / "another-project"
    other.mkdir()
    (other / ".git").mkdir()
    with pytest.raises(ValueError, match="outside all Git"):
        write_packet(packet, other / "private.json")
    for root in protected_roots():
        with pytest.raises(ValueError, match="outside all repository"):
            write_packet(packet, root / "private.json")


def test_identical_input_is_never_its_own_historical_evidence(tmp_path: Path, catalog: Catalog) -> None:
    draft = draft_file(tmp_path)
    draft.sha256 = "a"*64
    packet = review(draft, Scope(jurisdiction="VA", as_of=date(2025,6,1)), catalog)
    assert not packet.items
    assert packet.coverage["same_input_documents_excluded"] == 1
    assert packet.coverage["date_eligible_documents"] == 1
    assert packet.coverage["eligible_review_documents"] == 0


def test_irrelevant_catalog_expansion_preserves_saved_reviewer_work(tmp_path: Path, catalog: Catalog) -> None:
    packet = review(draft_file(tmp_path), Scope(jurisdiction="VA", as_of=date(2025,6,1)), catalog)
    value = json.loads(catalog.model_dump_json(exclude={"corpus_version"}))
    doc = dict(value["documents"][1], id="other-state", jurisdiction="PA", evidence_count=0)
    value["documents"].append(doc)
    expanded = Catalog.model_validate({**value,"corpus_version":digest(value)})
    packet.items[0].note = "Keep this local review note"
    assert validate_packet(json.loads(packet.model_dump_json()), expanded).items[0].note == "Keep this local review note"
    value["documents"][0]["company"] = "Changed source identity"
    changed = Catalog.model_validate({**value,"corpus_version":digest(value)})
    with pytest.raises(ValueError, match="Read-only documents"):
        validate_packet(json.loads(packet.model_dump_json()), changed)


def test_biography_and_embedded_word_noise_are_not_admitted() -> None:
    assert not substantive_reference("Dr. Fang developed expert witness testimony to support Nova Scotia Power's hedging practice.")
    assert substantive_reference("The Commission reviewed the fuel costs and the record supporting the proposed fuel factor.")
    assert not substantive_reference("618 See PNM Resp. Br. at 113, discussing how other parties attempted to capitalize on this issue.")
    assert not substantive_reference("APPENDIX A (Commission calculation of the rate base and revenue requirement)")
    assert not substantive_reference("Ex.-SC-Fisher-13\nA stipulation in another utility's rate case, cited only in the exhibit list.")
    rules = {"fuel": ["fuel cost", "erra compliance"]}
    assert literal_topic_terms("Sierra compliance and biofuel costs are unrelated words.", rules) == {}
    assert literal_topic_terms("Fuel costs are reviewed in this ERRA compliance case.", rules) == {"fuel":["fuel cost","erra compliance"]}
    accounting = {"Capitalization vs. expense":["capitaliz"]}
    assert not literal_topic_terms("We capitalize on this opportunity and they capitalize on the issue.",accounting)
    assert literal_topic_terms("Interest was capitalized on construction costs.",accounting)


def test_committed_generic_sources_use_prose_and_reviewed_recommendations_keep_roles() -> None:
    catalog = load_catalog()
    assert all(substantive_reference(e.quote) for e in catalog.evidence if e.kind=="Document topic excerpt")
    nm = next(e for e in catalog.evidence if e.id=="nm-pnm-he-cost-of-service-recommendations")
    assert nm.statement_role=="Recommendation" and nm.outcome=="No commission outcome annotated"
    assert "has no legal effect" in nm.attribution_quote
    md = next(e for e in catalog.evidence if e.id=="md-bge-budget-approval-not-prudence")
    assert "not making a prudency finding" in md.quote
    wi = next(e for e in catalog.evidence if e.id=="wi-fisher-capacity-only-fuel-cost-position")
    assert wi.statement_role=="Reported position — adoption not captured" and wi.pdf_page==44


def test_generic_and_party_quotes_cannot_be_promoted_to_outcomes(catalog: Catalog) -> None:
    source = json.loads(catalog.evidence[0].model_dump_json())
    source["outcome"] = "Approved in the quoted passage"
    with pytest.raises(ValueError, match="generic source excerpts"):
        SourceEvidence.model_validate(source)
    source.update(kind="Reviewed position/outcome", statement_role="Request / proposal", attribution_quote=source["quote"], attribution_page=2)
    with pytest.raises(ValueError, match="party positions"):
        SourceEvidence.model_validate(source)


def test_new_orders_keep_recommendations_separate_from_decisions() -> None:
    catalog = load_catalog()
    evidence = {e.id: e for e in catalog.evidence}
    recommendation = evidence['vt-2020-department-adjustor-recommendation']
    assert recommendation.statement_role == 'Recommendation'
    assert recommendation.outcome == 'No commission outcome annotated'
    stowe = evidence['vt-2022-stowe-cost-shift-position']
    assert stowe.speaker == 'Stowe Electric, quoted in the order'
    assert stowe.outcome == 'No commission outcome annotated'
    assert 'As Stowe Electric stated' in stowe.attribution_quote
    assert evidence['vt-2022-blended-residential-rate'].outcome == 'Adopted in the quoted passage'
    future_rates = evidence['ma-esmp-future-rate-recovery-review']
    assert future_rates.outcome == 'No commission outcome annotated'
    assert 'whether to allow the proposed rate changes' in future_rates.quote
    assert evidence['ma-efficiency-plan-approval-with-modifications'].outcome == 'Conditions required in the quoted passage'


def test_source_verifier_rejects_changed_quote_page_bytes_and_identity(tmp_path: Path, catalog: Catalog, monkeypatch: pytest.MonkeyPatch) -> None:
    value = json.loads(catalog.model_dump_json(exclude={"corpus_version"}))
    value["documents"] = value["documents"][:1]
    value["evidence"] = value["evidence"][:1]
    path = tmp_path / "doc-0.pdf"
    with fitz.open() as pdf:
        pdf.new_page()
        pdf.new_page().insert_textbox((50,50,550,750), value["evidence"][0]["quote"])
        pdf.save(path)
    value["documents"][0]["pdf_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    c = Catalog.model_validate({**value,"corpus_version":digest(value)})
    report = AuditReport(id="doc-0",company="Utility 0",company_raw="Utility 0",source_page_url="https://www.ferc.gov/audits",
        pdf_download_url=c.documents[0].source_url,captured_at=date(2026,11,28),page_count=2)
    monkeypatch.setattr(preflight_catalog,"load_reports",lambda _: [report])
    assert verify_catalog(c,tmp_path)==(1,1)
    value["evidence"][0]["pdf_page"] = 1
    bad = Catalog.model_validate({**value,"corpus_version":digest(value)})
    with pytest.raises(ValueError, match="quotation absent"):
        verify_catalog(bad,tmp_path)
    path.write_bytes(path.read_bytes()+b"\n")
    with pytest.raises(ValueError, match="source bytes missing or changed"):
        verify_catalog(c,tmp_path)


def test_exact_page_limit_and_encrypted_pdf_are_rejected_before_extraction(tmp_path: Path) -> None:
    path = tmp_path / "500-pages.pdf"
    make_pdf(path,500)
    assert len(read_draft(path).pages)==500
    path501 = tmp_path / "501-pages.pdf"
    make_pdf(path501,501)
    with pytest.raises(ValueError,match="1–500 pages"):
        read_draft(path501)
    encrypted = tmp_path / "encrypted.pdf"
    with fitz.open() as pdf:
        pdf.new_page()
        pdf.save(encrypted,encryption=fitz.PDF_ENCRYPT_AES_256,owner_pw="synthetic-owner",user_pw="synthetic-user")
    with pytest.raises(ValueError,match="Encrypted PDF"):
        read_draft(encrypted)


@pytest.mark.skipif(os.name != 'posix', reason='POSIX pipe input')
def test_pipe_input_is_rejected_without_waiting(tmp_path: Path) -> None:
    path = tmp_path / 'pipe.txt'
    os.mkfifo(path)
    started = time.monotonic()
    with pytest.raises(ValueError, match='regular file'):
        read_draft(path)
    assert time.monotonic() - started < 1


def test_archive_exports_still_protect_source_and_other_git_roots(tmp_path: Path, catalog: Catalog, monkeypatch: pytest.MonkeyPatch) -> None:
    packet = review(draft_file(tmp_path), Scope(jurisdiction='VA', as_of=date(2025, 6, 1)), catalog)
    def missing_git(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError('git unavailable')
    monkeypatch.setattr(preflight.subprocess, 'run', missing_git)
    assert write_packet(packet, tmp_path / 'private.json').is_file()
    with pytest.raises(ValueError, match='repository/worktree'):
        write_packet(packet, config.ROOT / 'private-must-not-exist.json')
    other = tmp_path / 'other-checkout'
    other.mkdir()
    (other / '.git').write_text('gitdir: /somewhere')
    with pytest.raises(ValueError, match='Git checkouts'):
        write_packet(packet, other / 'private.json')


def test_garbled_extraction_is_disclosed_and_not_searched(tmp_path: Path, catalog: Catalog) -> None:
    text = 'Fuel costs and purchased power ' + '\x01\x02\x03'*40
    draft = draft_file(tmp_path, text)
    assert draft.pages[0].low_text
    packet = review(draft, Scope(jurisdiction='VA', as_of=date(2025, 6, 1)), catalog)
    assert not packet.items and packet.coverage['draft_low_text_sections'] == 1
    assert preflight_catalog.limited_text('readable (cid:27) ' * 10)
    assert not preflight_catalog.limited_text('Énergie 🧮 𝛼 cost allocation costs.\n' * 20)
    assert not preflight_catalog.limited_text('Ordinary text with one replacement \ufffd character. ' * 2)


def test_oversized_length_header_is_rejected_before_integer_conversion(local_server: ThreadingHTTPServer) -> None:
    headers = local_headers(local_server)
    assert http_call(local_server, 'POST', '/validate', {}, {**headers, 'Content-Length': '9' * 6000})[0] == 413


def test_public_replay_rejects_changed_bytes_and_unheld_inputs_before_cli(tmp_path: Path, catalog: Catalog, monkeypatch: pytest.MonkeyPatch) -> None:
    from pipeline import preflight_evaluate
    d = catalog.documents[0]
    report = AuditReport(id=d.id, company=d.company, company_raw=d.company, source_page_url=d.source_page_url,
                        pdf_download_url=d.source_url, captured_at=date(2026,11,28), page_count=2)
    path = tmp_path / 'source.pdf'
    path.write_bytes(b'%PDF-private-substitution')
    monkeypatch.setattr(preflight_evaluate, 'pdf_for', lambda *args: path)
    with pytest.raises(ValueError, match='bytes changed'):
        preflight_evaluate.verified_input(d, report, tmp_path)
    wrong = report.model_copy(update={'pdf_download_url': 'https://www.ferc.gov/other.pdf'})
    with pytest.raises(ValueError, match='identity differs'):
        preflight_evaluate.verified_input(d, wrong, tmp_path)
    with pytest.raises(ValueError, match='Extra public report'):
        preflight_evaluate.replay_plan(catalog, ['/private/filing.pdf'])


def test_public_replay_plan_covers_forms_and_excludes_unknown_dates(catalog: Catalog) -> None:
    from pipeline.preflight_evaluate import replay_plan
    plan = replay_plan(catalog, [])
    assert {(d.jurisdiction, form) for d, form in plan} == {('VA',''),('SC',''),('FERC','1'),('FERC','2'),('FERC','6')}
    assert all(d.issued_date and d.evidence_count and d.collection != 'state_reference' for d, _ in plan)
    assert all(d.id != 'doc-3' for d, _ in plan)
    assert len(replay_plan(catalog, ['doc-0'], ['SC'])) == 2


@pytest.mark.parametrize('raw', [b'[' * 2000 + b']' * 2000, b'{"draft":"\xff"}'])
def test_malformed_local_json_leaves_no_export(local_server: ThreadingHTTPServer, tmp_path: Path, raw: bytes) -> None:
    headers = local_headers(local_server)
    conn = http.client.HTTPConnection('127.0.0.1', local_server.server_address[1], timeout=3)
    before = set(tmp_path.iterdir())
    try:
        conn.request('POST', '/export', body=raw, headers=headers)
        response = conn.getresponse()
        assert response.status == 400 and response.getheader('Cache-Control') == 'no-store'
        assert json.loads(response.read())['message']
        assert set(tmp_path.iterdir()) == before
    finally:
        conn.close()


def test_stricter_passage_rules_allow_rebuild_but_never_runtime_loading(tmp_path: Path, catalog: Catalog) -> None:
    value = json.loads(catalog.model_dump_json(exclude={'corpus_version'}))
    value['evidence'][0]['quote'] = 'Dylan has testified as an expert witness on over 150 occasions regarding cost of service, fuel costs, and rate design.'
    old = {**value, 'corpus_version': digest(value)}
    path = tmp_path / 'old-public-catalog.json'
    path.write_text(json.dumps(old))
    with pytest.raises(ValueError, match='biography'):
        load_catalog(path)
    previous = load_catalog(path, previous_snapshot=True)
    preflight_catalog.preserve_verified_sources(previous, catalog)
    old['corpus_version'] = '0' * 64
    path.write_text(json.dumps(old))
    with pytest.raises(ValueError, match='content/version mismatch'):
        load_catalog(path, previous_snapshot=True)
    assert not substantive_reference(value['evidence'][0]['quote'])


def test_caption_corrections_cannot_leak_later_testimony_or_invent_month_days(tmp_path: Path) -> None:
    catalog = load_catalog()
    by_id = {d.id: d for d in catalog.documents}
    swepco = by_id['2025-11-24_swepco_la-u-37794-application']
    assert swepco.issued_date == date(2026,3,6)
    assert swepco.doc_type == 'Supplemental testimony of Lynn Ferry-Nelson'
    assert swepco.date_receipt and swepco.date_receipt.doc_type == swepco.doc_type
    draft = draft_file(tmp_path, 'The fuel costs, cost allocation, capitalization, system improvement plan and rate recovery schedules support the proposed treatment.')
    early = review(draft, Scope(jurisdiction='LA', as_of=date(2026,3,5)), catalog)
    assert all(e.document_id != swepco.id for e in early.evidence)
    dickens = by_id['2021-12-09_entergy-louisiana_la-lake-charles-construction-review-dickens']
    assert dickens.issued_date is None and dickens.date_receipt and dickens.date_receipt.issued_date is None
    assert all(e.document_id != dickens.id for e in early.evidence)
    ri = by_id['2024-09_rhode-island-energy_ri-24-29-ng-gas-cost-recovery']
    assert ri.issued_date == date(2024,8,30) and ri.date_receipt.basis == 'document_date'


def test_previous_snapshot_hash_uses_saved_fields_before_new_defaults(tmp_path: Path, catalog: Catalog) -> None:
    value = json.loads(catalog.model_dump_json(exclude={'corpus_version'}))
    value['documents'][0]['date_receipt'] = dict(report_id='doc-0', issued_date='2025-01-01', basis='issuance',
        quote='The source was issued January 1, 2025.', pdf_page=1, pdf_sha256='a'*64, verified_at='2026-11-28', note='Prior caption date receipt before optional document type was added.')
    path = tmp_path / 'prior-schema.json'
    path.write_text(json.dumps({**value, 'corpus_version': digest(value)}))
    previous = load_catalog(path, previous_snapshot=True)
    assert previous.documents[0].date_receipt.doc_type is None
    value['documents'][0]['source_url'] = 'https://unofficial.example/file.pdf'
    path.write_text(json.dumps({**value, 'corpus_version': digest(value)}))
    with pytest.raises(ValueError, match='official HTTPS'):
        load_catalog(path, previous_snapshot=True)


def test_metadata_only_catalog_survives_rebuild_and_never_all_clear(tmp_path: Path, catalog: Catalog) -> None:
    value = json.loads(catalog.model_dump_json(exclude={'corpus_version'}))
    value['evidence'] = []
    for document in value['documents']:
        document['evidence_count'] = 0
    c = Catalog.model_validate({**value, 'corpus_version': digest(value)})
    packet = review(draft_file(tmp_path), Scope(jurisdiction='VA', as_of=date(2025,6,1)), c)
    assert not packet.items and packet.coverage['searched_evidence_rows'] == 0
    assert 'No match does not mean no issue' in packet.limitations[1]
    path = tmp_path / 'metadata-catalog.json'
    path.write_text(c.model_dump_json())
    assert not load_catalog(path, previous_snapshot=True).evidence


def test_public_held_out_input_does_not_need_its_own_admitted_passage(catalog: Catalog) -> None:
    from pipeline.preflight_evaluate import replay_plan
    value = json.loads(catalog.model_dump_json(exclude={'corpus_version'}))
    value['documents'][0]['evidence_count'] = 0
    value['evidence'] = [e for e in value['evidence'] if e['document_id'] != 'doc-0']
    c = Catalog.model_validate({**value, 'corpus_version': digest(value)})
    plan = replay_plan(c, ['doc-0'], ['SC'])
    assert {(d.id, form) for d, form in plan} == {('doc-1',''),('doc-0','')}
