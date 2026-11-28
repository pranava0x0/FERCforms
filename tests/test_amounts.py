"""Offline unit tests for pipeline/amounts.py — dollar parsing, sentence-bounded
quote extraction, and page location. No network."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from requests import Session

from pipeline import amounts, amounts_enrich, verify_amounts
from pipeline.models import AuditReport, Finding, ListingEntry, PageText, Recommendation, ReportText


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("$536,555", 536555.0),
        ("$1,152,358", 1152358.0),
        ("$82,195", 82195.0),
        ("$16.36 million", 16_360_000.0),
        ("$16.36million", 16_360_000.0),
        ("$2 billion", 2_000_000_000.0),
        ("$500 thousand", 500_000.0),
        ("$100", 100.0),
        ("$3.45", 3.45),
    ],
)
def test_parse_dollar_amount(raw, expected):
    assert amounts.parse_dollar_amount(raw) == expected


def test_find_dollar_mention_returns_containing_sentence_not_a_char_window():
    text = (
        "PSCo has a long history of proper accounting. "
        "PSCo improperly recorded $82,195 in compromise settlement payments relating to "
        "claims of alleged employee discrimination in Account 920. "
        "This is a separate unrelated sentence about something else."
    )
    hit = amounts.find_dollar_mention(text)
    assert hit is not None
    assert hit.raw == "$82,195"
    assert hit.amount_usd == 82195.0
    # The quote must be the WHOLE sentence, not a blind +/-N char slice — it should
    # start and end at real sentence punctuation, and must not spill into neighbors.
    assert hit.quote.startswith("PSCo improperly recorded $82,195")
    assert "employee discrimination in Account 920." in hit.quote
    assert "separate unrelated sentence" not in hit.quote
    assert "long history of proper accounting" not in hit.quote


def test_find_dollar_mention_none_when_no_dollar_figure():
    assert amounts.find_dollar_mention("No dollar figures in this sentence at all.") is None
    assert amounts.find_dollar_mention(None) is None
    assert amounts.find_dollar_mention("") is None


def test_find_primary_dollar_mention_prefers_summary_over_recommendations():
    f = Finding(
        index=1,
        title="Test finding",
        summary="The company overbilled customers $536,555 due to a tariff error.",
        recommendations=[Recommendation(number=1, text="Refund the $1,000,000 immediately.")],
    )
    hit = amounts.find_primary_dollar_mention(f)
    assert hit.raw == "$536,555"


def test_find_primary_dollar_mention_falls_back_to_recommendations():
    f = Finding(
        index=1,
        title="Test finding",
        summary="The company failed to follow its own tariff procedures.",
        recommendations=[
            Recommendation(number=1, text="No monetary impact for this item."),
            Recommendation(number=2, text="Refund the $1,000,000 overcollection to ratepayers."),
        ],
    )
    hit = amounts.find_primary_dollar_mention(f)
    assert hit.raw == "$1,000,000"
    assert hit.amount_usd == 1_000_000.0


def test_find_primary_dollar_mention_none_when_no_figures_anywhere():
    f = Finding(
        index=1,
        title="Test finding",
        summary="A purely qualitative finding with no dollar figures.",
        recommendations=[Recommendation(number=1, text="Update the procedure manual.")],
    )
    assert amounts.find_primary_dollar_mention(f) is None


def test_locate_page_finds_exact_sentence_match():
    mention = amounts.DollarMention(
        raw="$82,195",
        quote="PSCo improperly recorded $82,195 in compromise settlement payments.",
        amount_usd=82195.0,
    )
    pages = [
        PageText(page=1, char_count=10, is_image_only=False, extractor="pymupdf", text="Cover page, nothing relevant here."),
        PageText(
            page=7, char_count=200, is_image_only=False, extractor="pymupdf",
            text="Some preamble.\nPSCo improperly recorded $82,195 in compromise\nsettlement payments.\nMore text follows.",
        ),
    ]
    assert amounts.locate_page(mention, pages) == 7


def test_locate_page_falls_back_to_bare_dollar_figure_when_sentence_reflows():
    # A page-break/line-wrap can reflow the sentence differently than the committed
    # quote (extra whitespace collapses fine via _normalize, but if the sentence
    # genuinely differs we still credit the page if the bare figure is found).
    mention = amounts.DollarMention(
        raw="$536,555",
        quote="NDPL billed shippers, resulting in an overcollection of $536,555 for the period.",
        amount_usd=536555.0,
    )
    pages = [
        PageText(page=1, char_count=10, is_image_only=False, extractor="pymupdf", text="irrelevant"),
        PageText(
            page=12, char_count=50, is_image_only=False, extractor="pymupdf",
            text="...resulted in an overcollection totaling $536,555 across all shippers...",
        ),
    ]
    assert amounts.locate_page(mention, pages) == 12


def test_locate_page_none_when_not_found_anywhere():
    mention = amounts.DollarMention(raw="$1,234", quote="Nobody mentions $1,234 anywhere.", amount_usd=1234.0)
    pages = [PageText(page=1, char_count=10, is_image_only=False, extractor="pymupdf", text="completely unrelated text")]
    assert amounts.locate_page(mention, pages) is None


# --- regression tests for the 2026-07-06 code review ---

def test_dollar_regex_multiplier_word_boundary():
    """'$5 thousandths of a percent' must not match as '$5 thousand' (a silent
    1000x inflation) — the multiplier word requires a real word boundary."""
    hit = amounts.find_dollar_mention("The measurement error was $5 thousandths of a percent, immaterial.")
    assert hit is not None
    assert hit.raw == "$5"
    assert hit.amount_usd == 5.0


def test_dollar_range_skips_low_bound_for_a_complete_figure():
    """'$5 to $10 million' must not report amount_usd=5.0 (the range's bare low
    bound, missing the shared multiplier) — it should skip to the complete,
    self-contained figure."""
    hit = amounts.find_dollar_mention(
        "The disallowance ranged from $5 to $10 million depending on the final rate design."
    )
    assert hit is not None
    assert hit.raw == "$10 million"
    assert hit.amount_usd == 10_000_000.0


def test_dollar_range_with_hyphen_also_skips_low_bound():
    hit = amounts.find_dollar_mention("Costs of $5-$10 million were disallowed.")
    assert hit is not None
    assert hit.amount_usd == 10_000_000.0


def test_locate_page_bare_figure_does_not_match_inside_a_longer_number():
    """A short raw figure like '$5' must not match as a prefix of an unrelated
    longer figure like '$500,000' on some other page."""
    mention = amounts.DollarMention(raw="$5", quote="The item cost only $5 according to the ledger.", amount_usd=5.0)
    pages = [
        PageText(
            page=3, char_count=30, is_image_only=False, extractor="pymupdf",
            text="Total settlement of $500,000 was reached with the affected customers.",
        ),
    ]
    assert amounts.locate_page(mention, pages) is None


@pytest.mark.parametrize("other_figure", ["$5,000", "$5.50", "$5 million"])
def test_page_locator_and_verifier_require_the_complete_monetary_token(other_figure: str) -> None:
    mention = amounts.DollarMention(raw="$5", quote="The adjustment was $5.", amount_usd=5.0)
    page = PageText(
        page=3, char_count=100, is_image_only=False, extractor="pymupdf",
        text=f"Unrelated costs total {other_figure} for this period.",
    )
    assert amounts.locate_page(mention, [page]) is None
    text = ReportText(id="test", accession_number="test", page_count=3, scanned_pages=[], ocr_used=False, pages=[page])
    finding = {"index": 1, "amount_usd": 5.0, "amount_usd_quote": mention.quote, "amount_usd_page": 3}
    assert verify_amounts.check_live_finding("test", finding, text)


def _amount_test_entry() -> ListingEntry:
    return ListingEntry(
        id="test", company="Test Utility", company_raw="TEST UTILITY",
        accession_number="20260101-3000", source_page_url="https://elibrary.ferc.gov/example",
        pdf_download_url="https://elibrary.ferc.gov/example.pdf", captured_at="2026-11-28",
    )


@pytest.mark.parametrize("fresh", [False, True])
def test_source_page_read_reextracts_pdf_without_touching_text_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fresh: bool,
) -> None:
    import fitz

    pdf_path = tmp_path / "source.pdf"
    with fitz.open() as document:
        document.new_page().insert_text((72, 72), "An independently read source page contains $10,000 in cited costs.")
        document.save(pdf_path)
    cache = tmp_path / "processed" / "test" / "text.json"
    cache.parent.mkdir(parents=True)
    cache.write_text("original extraction cache", encoding="utf-8")
    calls: list[bool] = []

    def fake_download(session: Session, entry: ListingEntry, directory: Path, *, force: bool = False) -> Path:
        calls.append(force)
        return pdf_path

    monkeypatch.setattr(amounts.fetch, "download_pdf", fake_download)
    monkeypatch.setattr(amounts.config, "PROCESSED_DIR", cache.parent.parent)
    source = amounts.fetch_and_extract(_amount_test_entry(), Session(), fresh=fresh)
    assert calls == [fresh]
    assert "$10,000" in source.pages[0].text
    assert source.pages[0].extractor == "pymupdf"
    assert cache.read_text(encoding="utf-8") == "original extraction cache"


def test_enrichment_preserves_every_nonamount_field_and_is_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = _amount_test_entry()
    original = AuditReport(
        id=entry.id, company=entry.company, company_raw=entry.company_raw,
        source_page_url=entry.source_page_url, pdf_download_url=entry.pdf_download_url,
        captured_at=entry.captured_at, page_count=1, finding_count=1,
        findings=[Finding(index=1, title="Plant — accounting", summary="Costs were $1,234 for this period.")],
    ).model_dump(mode="json", exclude_unset=True)
    report_path = tmp_path / "test" / "report.json"
    report_path.parent.mkdir()
    report_path.write_text(json.dumps(original, indent=2, ensure_ascii=False), encoding="utf-8")
    source = ReportText(
        id=entry.id, accession_number=entry.accession_number, page_count=1, scanned_pages=[], ocr_used=False,
        pages=[PageText(page=1, char_count=100, is_image_only=False, extractor="pymupdf", text="Costs were $1,234 for this period.")],
    )
    monkeypatch.setattr(amounts_enrich.config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(amounts_enrich.amounts, "fetch_and_extract", lambda *_: source)
    result = amounts_enrich.enrich_report(entry.id, {entry.id: entry}, Session(), missing_only=True)
    assert result["cited"] == 1
    enriched = json.loads(report_path.read_text(encoding="utf-8"))
    stripped = copy.deepcopy(enriched)
    for key in ("amount_usd", "amount_usd_quote", "amount_usd_page"):
        stripped["findings"][0].pop(key)
    assert stripped == original
    assert enriched["findings"][0]["amount_usd"] == 1234.0
    assert verify_amounts.check_offline(entry.id, enriched["findings"][0]) == []
    assert verify_amounts.check_live_finding(entry.id, enriched["findings"][0], source) == []
    first_bytes = report_path.read_bytes()
    rerun = amounts_enrich.enrich_report(entry.id, {entry.id: entry}, Session(), missing_only=True)
    assert rerun["changed"] == 0
    assert report_path.read_bytes() == first_bytes


def test_fresh_verification_requires_source_page_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["verify_amounts", "--fresh"])
    with pytest.raises(SystemExit) as error:
        verify_amounts.main()
    assert error.value.code == 2


@pytest.mark.parametrize(
    "field,value", [("amount_usd", float("nan")), ("amount_usd_page", 0), ("amount_usd_quote", "")],
)
def test_offline_verification_rejects_invalid_citation_values(field: str, value: object) -> None:
    finding = {
        "index": 1, "summary": "Costs were $5.", "amount_usd": 5.0,
        "amount_usd_quote": "Costs were $5.", "amount_usd_page": 1,
    }
    finding[field] = value
    assert verify_amounts.check_offline("test", finding)


def test_verification_does_not_ignore_an_incomplete_amount_unit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "test" / "report.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"findings": [{"index": 1, "amount_usd_quote": "Costs were $5."}]}), encoding="utf-8")
    monkeypatch.setattr(verify_amounts.config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["verify_amounts"])
    assert verify_amounts.main() == 1


def test_verification_rejects_an_unknown_report_filter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(verify_amounts.config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["verify_amounts", "--ids", "typo"])
    with pytest.raises(SystemExit) as error:
        verify_amounts.main()
    assert error.value.code == 2


def test_all_missing_enrichment_logs_a_failure_and_continues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = _amount_test_entry()
    second = first.model_copy(update={"id": "second", "accession_number": "20260102-3000"})
    listing = tmp_path / "listing.json"
    listing.write_text(json.dumps([entry.model_dump(mode="json") for entry in [first, second]]), encoding="utf-8")
    for entry in [first, second]:
        report = AuditReport(
            id=entry.id, company=entry.company, company_raw=entry.company_raw,
            source_page_url=entry.source_page_url, pdf_download_url=entry.pdf_download_url,
            captured_at=entry.captured_at, page_count=1, finding_count=1,
            findings=[Finding(index=1, title="Costs", summary="Costs were $5.")],
        )
        folder = tmp_path / "processed" / entry.id
        folder.mkdir(parents=True)
        (folder / "report.json").write_text(report.model_dump_json(), encoding="utf-8")
    processed: list[str] = []

    def fake_enrich(
        report_id: str, listing_by_id: dict[str, ListingEntry], session: Session, *, missing_only: bool = False,
    ) -> dict[str, int | str]:
        assert missing_only
        processed.append(report_id)
        if report_id == first.id:
            raise amounts.fetch.FetchError("source unavailable")
        return {"id": report_id, "cited": 1, "uncited_mention": 0, "no_mention": 0, "changed": 1}

    monkeypatch.setattr(amounts_enrich, "enrich_report", fake_enrich)
    monkeypatch.setattr(amounts_enrich.config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(amounts_enrich.config, "DATA_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["amounts_enrich", "--all", "--missing", "--listing", str(listing)])
    assert amounts_enrich.main() == 1
    assert processed == [first.id, second.id]
    failure = json.loads((tmp_path / "ingest_log.jsonl").read_text(encoding="utf-8"))
    assert failure["doc_id"] == first.id
    assert failure["retryable"] is True
    assert failure["url"] == first.pdf_download_url
