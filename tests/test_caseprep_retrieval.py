"""Exercise the same pure retrieval/export code used by the brief page."""
from __future__ import annotations

import csv
import io
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT=Path(__file__).resolve().parents[1]
pytestmark=pytest.mark.skipif(shutil.which("node") is None,reason="node required for frontend logic tests")


def run(script: str) -> object:
    prelude=f"import * as B from {json.dumps((ROOT/'docs/js/case-preparation.mjs').as_uri())}; import fs from 'node:fs'; const index=JSON.parse(fs.readFileSync({json.dumps(str(ROOT/'docs/data/case_preparation.json'))},'utf8')); const scope={{jurisdiction:'VA',as_of:'2026-11-28'}}; "
    result=subprocess.run(["node","--input-type=module","-e",prelude+script],capture_output=True,text=True,timeout=20)
    assert result.returncode==0,result.stderr
    return json.loads(result.stdout)


def test_cutoff_drops_later_outcomes_and_keeps_earlier_positions() -> None:
    result=run("const b=B.prepareBrief(index,{jurisdiction:'VA',as_of:'2025-12-01',docket:'PUR-2025-00098'}); console.log(JSON.stringify(b));")
    same=[r for r in result["results"] if r["group"]=="Same case"]
    assert same and all(r["document"]["issued_date"]<="2025-12-01" for r in result["results"])
    assert all(r["passage"]["statement_role"]=="recommendation" for r in same)
    assert all(r["passage"]["outcome"]=="not_captured" for r in same)
    assert result["coverage"]["later_documents_excluded"]>0


def test_groups_exact_utility_docket_and_cross_state() -> None:
    result=run("const company=index.documents.find(d=>d.docket==='PUR-2026-00056').company; console.log(JSON.stringify(B.prepareBrief(index,{...scope,company,docket:' pur-2026-00056 ',analogies:true}))); ")
    assert {r["group"] for r in result["results"]}=={"Same case","Same utility history","Same-state examples","Other-state analogies"}
    assert all(r["document"]["docket"]=="PUR-2026-00056" for r in result["results"] if r["group"]=="Same case")
    assert result["results"][0]["group"]=="Same case"
    error=run("try{B.prepareBrief(index,{...scope,company:'Dominion'});}catch(e){console.log(JSON.stringify(e.message));}")
    assert "Choose a utility" in error


def test_unknown_dates_missing_sources_scans_and_case_dedup() -> None:
    result=run("""
    const d=structuredClone(index.documents.find(d=>d.jurisdiction==='VA'&&d.passages.length));
    const unknown={...d,id:'unknown',issued_date:null};
    const missing={...d,id:'missing',docket:null,passages:[],receipt:{...d.receipt,pdf_sha256:null,readable_pages:0,page_count:0,scanned_pages:[]}};
    const scan={...d,id:'scan',passages:[],receipt:{...d.receipt,readable_pages:0,scanned_pages:[1],page_count:1}};
    index.documents=[d,{...d,id:'duplicate-document'},unknown,missing,scan];
    console.log(JSON.stringify(B.prepareBrief(index,scope)));
    """)
    c=result["coverage"]
    assert c["held_documents"]==5 and c["undated_documents_excluded"]==1
    assert c["searched_documents"]==2 and c["matched_documents"]==2 and c["matched_cases"]==1
    assert c["source_unavailable_documents"]==1 and c["documents_with_scanned_pages"]==1


@pytest.mark.parametrize("value",["", "2025-02-29","2025-13-01","not-a-date"])
def test_invalid_cutoffs_fail(value: str) -> None:
    assert run(f"try{{B.prepareBrief(index,{{...scope,as_of:{json.dumps(value)}}});}}catch(e){{console.log(JSON.stringify(e.message));}}") == "Enter a valid review-as-of date."


def test_literal_phrase_does_not_match_biography_or_metadata_only() -> None:
    result=run("console.log(JSON.stringify(B.prepareBrief(index,{jurisdiction:'SC',as_of:'2026-11-28',phrase:'Nova Scotia'})));")
    assert not result["results"]
    assert result["coverage"]["searched_documents"]>0
    phrase=run("console.log(JSON.stringify(B.prepareBrief(index,{jurisdiction:'SC',as_of:'2026-11-28',phrase:'lighting accounts',theme:'Customer service & billing'})));")
    assert phrase["results"]
    assert all("lighting accounts" in r["passage"]["quote"].lower() for r in phrase["results"])


def test_exports_preserve_every_displayed_claim_and_citation() -> None:
    out=run("const b=B.prepareBrief(index,{...scope,analogies:true}); console.log(JSON.stringify({b,md:B.markdownBrief(b),csv:B.csvBrief(b)}));")
    rows=list(csv.DictReader(io.StringIO(out["csv"])));evidence=[r for r in rows if r["record_type"]=="evidence"]
    assert len(evidence)==len(out["b"]["results"])
    by_id={r["evidence_id"]:r for r in evidence}
    for r in out["b"]["results"]:
        a=r["passage"];e=by_id[a["id"]]
        assert e["quote"]==a["quote"] and e["attribution_quote"]==a["attribution_quote"]
        assert e["source_url"]==a["source_url"].split("#")[0]+"#page="+str(a["pdf_page"])
        assert e["speaker"]==a["speaker"] and e["outcome"]==out["b"]["outcomes"][a["outcome"]]
        assert a["id"] in out["md"] and e["source_url"] in out["md"] and e["attribution_source_url"] in out["md"]
    assert len([r for r in rows if r["record_type"]=="document"])==out["b"]["coverage"]["held_documents"]


@pytest.mark.parametrize("value",["=SUM(1,2)","  @SUM(1)","\t-1+2","+cmd",'plain "quote", newline\nnext'])
def test_csv_formula_protection_and_escaping(value: str) -> None:
    cell=run(f"console.log(JSON.stringify(B.csvCell({json.dumps(value)})));")
    actual=next(csv.reader(io.StringIO(cell)))[0]
    assert actual == ("'"+value if value.lstrip()[0] in "=+@-" else value)


@pytest.mark.parametrize("state,docket,role",[
    ("VA","PUR-2025-00059","determination"),("VA","PUR-2026-00056","determination"),
    ("VA","PUR-2026-00131","request"),("VA","PUR-2025-00057","determination"),
    ("VA","PUR-2025-00098","determination"),("VA","PUR-2025-00116","determination"),
    ("VA","PUR-2025-00058","request"),("VA","PUR-2025-00076","determination"),
    ("SC","2025-1-E","determination"),("SC","2025-2-E","agreement"),
    ("SC","2025-3-E","determination"),("SC","2024-2-E","agreement"),
])
def test_whole_case_evaluation(state: str,docket: str,role: str) -> None:
    result=run(f"console.log(JSON.stringify(B.prepareBrief(index,{{jurisdiction:{json.dumps(state)},as_of:'2026-11-28',docket:{json.dumps(docket)}}}))); ")
    same=[r for r in result["results"] if r["group"]=="Same case"]
    assert same and role in {r["passage"]["statement_role"] for r in same}
    assert all(r["document"]["docket"]==docket for r in same)
