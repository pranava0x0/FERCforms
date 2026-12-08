"""Every seed document maps to one registered findings parser, or to metadata-only."""
from __future__ import annotations

import json
from datetime import date

import pytest

from pipeline import config, sources
from pipeline.models import SourceSeed
from pipeline.state_structure import SEED_PARSERS, seed_parser_name, structure_ca_audit, structure_mo_audit
from pipeline.structure import _load_seeds_by_id

SEEDS = _load_seeds_by_id()


def _seed(**kw) -> SourceSeed:
    base = dict(
        id="x", collection="state_audit", jurisdiction="PA", source="pa_puc", company="X",
        doc_type="management & operations audit", issued_date=date(2024, 1, 1),
        source_page_url="https://www.puc.pa.gov/x", pdf_url="https://www.puc.pa.gov/pcdocs/x.pdf",
        captured_at=date(2026, 12, 7), parse=True,
    )
    base.update(kw)
    return SourceSeed(**base)


def test_registry_is_the_small_current_set() -> None:
    assert SEED_PARSERS == {
        "management_audit": structure_mo_audit,
        "cpuc_findings_of_fact": structure_ca_audit,
    }


@pytest.mark.parametrize("kw, expected", [
    ({}, "management_audit"),
    ({"jurisdiction": "NY", "doc_type": "comprehensive management & operations audit final report"}, "management_audit"),
    ({"jurisdiction": "CA", "doc_type": "ERRA compliance & reasonableness review decision"}, "cpuc_findings_of_fact"),
    ({"jurisdiction": "CA", "doc_type": "balancing accounts audit"}, None),
    ({"jurisdiction": "NJ", "doc_type": "base-rate case order"}, None),
    ({"jurisdiction": "PA", "doc_type": "management efficiency investigation"}, None),
    ({"parse": False}, None),
])
def test_seed_parser_name_routes_by_jurisdiction_and_doc_type(kw: dict, expected: str | None) -> None:
    assert seed_parser_name(_seed(**kw)) == expected


def test_parse_seed_document_keeps_unparsed_doc_types_metadata_only() -> None:
    assert sources.parse_seed_document(_seed(doc_type="rate case order"), [], []) is None


def test_every_parse_seed_maps_to_a_registered_parser() -> None:
    unmapped = sorted(rid for rid, seed in SEEDS.items() if seed.parse and seed_parser_name(seed) is None)
    assert unmapped == []


def test_parse_flag_matches_the_committed_records() -> None:
    """parse=True means a registered parser produced this record's findings;
    a record with findings must come from such a seed."""
    mismatched = []
    for rid, seed in SEEDS.items():
        path = config.PROCESSED_DIR / rid / "report.json"
        if not path.exists():
            continue
        has_findings = json.loads(path.read_text(encoding="utf-8")).get("finding_count", 0) > 0
        if has_findings != (seed_parser_name(seed) is not None):
            mismatched.append(rid)
    assert mismatched == []


def test_every_non_ferc_record_has_a_seed() -> None:
    """structure.py parses only FERC audits; any other record is re-parsed through its seed."""
    orphans = []
    for path in config.PROCESSED_DIR.glob("*/report.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("collection", "ferc_audit") != "ferc_audit" and path.parent.name not in SEEDS:
            orphans.append(path.parent.name)
    assert orphans == []


def test_non_management_audit_has_no_parser() -> None:
    assert seed_parser_name(_seed(jurisdiction="TX", doc_type="internal audit")) is None
