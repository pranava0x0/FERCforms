"""Tests for FERC form / industry / audit-type detection (pipeline/forms.py)."""
from __future__ import annotations

from pipeline import forms


def test_detect_forms():
    assert forms.detect_forms("FERC Form No. 1 and FERC Form No. 60") == ["1", "60"]
    assert forms.detect_forms("FERC Form No.2 here") == ["2"]
    assert forms.detect_forms("no forms mentioned") == []


def test_primary_industry_electric_financial():
    text = "compliance with FERC Form No. 1 under the Federal Power Act, 18 C.F.R. Part 101"
    assert forms.primary_industry(text) == "electric"


def test_primary_industry_electric_non_financial_without_form():
    # A non-financial (PA) audit that never cites the form — statute/OATT/ISO signals carry it.
    text = "audit of the Open Access Transmission Tariff of an independent system operator (ISO)"
    assert forms.primary_industry(text) == "electric"


def test_primary_industry_gas():
    text = "the FERC Gas Tariff under the Natural Gas Act; FERC Form No. 2 reporting"
    assert forms.primary_industry(text) == "gas"


def test_intrastate_gas_form_549d_keeps_suffix_and_classifies_gas() -> None:
    text = "FERC Form No. 549D, Quarterly Transportation and Storage Report of Intrastate Natural Gas and Hinshaw Pipelines."
    assert forms.detect_forms(text) == ["549D"]
    assert forms.primary_industry(text) == "gas"
    assert forms.detect_forms("FERC Form No. 3-Q and FERC Form No. 2-A") == ["2-A", "3-Q"]


def test_primary_industry_oil():
    text = "oil pipeline subject to the Interstate Commerce Act, FERC Form No. 6, Part 352"
    assert forms.primary_industry(text) == "oil"


def test_primary_industry_none():
    assert forms.primary_industry("nothing industry-identifying here") is None


def test_detect_functions_generation_only():
    text = "generator outage reporting to the RTO; GADS; market-based rate authority " * 3
    assert forms.detect_functions(text) == ["generation"]


def test_detect_functions_multi():
    text = (
        "wholesale distribution formula rate; distribution facilities " * 8
        + "open access transmission tariff (OATT); transmission formula rate " * 6
    )
    fns = forms.detect_functions(text)
    assert "transmission" in fns and "distribution" in fns
    assert fns == ["transmission", "distribution"]  # stable order, generation excluded


def test_detect_functions_none():
    assert forms.detect_functions("nothing functional here at all") == []


def test_audit_type_from_docket():
    assert forms.audit_type_from_docket("FA23-8") == "financial"
    assert forms.audit_type_from_docket("PA22-7") == "non-financial"
    assert forms.audit_type_from_docket("XY00-0") is None
    assert forms.audit_type_from_docket(None) is None


def test_detect_forms_ignores_page_number_after_wrapped_form_label():
    """PA24-7 (Houston Pipe Line) p. 32: "FERC Form No.\\n32\\nHouston Pipe Line" is a page break."""
    text = "on a quarterly basis in its FERC Form No.\n32\nHouston Pipe Line Company LP\nDocket No. PA24-7-000"
    assert forms.detect_forms(text) == []
    assert forms.detect_forms("in accordance with the FERC Form No.\n549D instructions.") == ["549D"]
    assert forms.detect_forms("refile its FERC Form No. 549Ds for the period") == ["549D"]
    assert forms.detect_forms("FERC Form No. 1\nnext sentence") == ["1"]


def test_wrapped_form_number_with_crlf_line_break():
    from pipeline.forms import detect_forms

    assert detect_forms("FERC Form No.\r\n1 annual report") == ["1"]
    assert detect_forms("FERC Form No.\r\n32\r\nnext page") == []


def test_wrapped_lone_form_suffix_does_not_backtrack_to_bare_number():
    from pipeline.forms import detect_forms

    assert detect_forms("FERC Form No.\n1-F\nnext page") == []
    assert detect_forms("FERC Form No.\n1-F annual report") == ["1-F"]
