"""Pure ranking, comparison and term-grid helpers for the transmission and large-load tools.

Driven through node (the repo's no-build-step JS pattern, see test_urlstate.py) against
the committed data, so a stale bake or a silent gap-to-zero change fails here.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "docs" / "data"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _node(script: str):
    proc = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True,
                          text=True, cwd=REPO, check=True, timeout=60)
    return json.loads(proc.stdout)


PRELUDE = """import fs from 'fs';
import {rankUtilities, compareRows, ownShare, rankingCsv} from './docs/js/account-rankings.mjs';
import {termMatrix} from './docs/js/large-load.mjs';
const u = JSON.parse(fs.readFileSync('docs/data/transmission_utilities.json'));
const ll = JSON.parse(fs.readFileSync('docs/data/large_load.json'));
"""


def test_ranking_population_matches_the_overview_reporter_count():
    explorer = json.loads((DATA / "transmission_explorer.json").read_text())
    out = _node(PRELUDE + "const y=[2011,2025].map(y=>rankUtilities(u,'StationEquipment',y));"
                "console.log(JSON.stringify(y.map(r=>({rep:r.reporters,fil:r.filings,top:r.rows.slice(0,3).map(x=>Number(x.amount))}))));")
    for result, year in zip(out, [explorer["years"][0], explorer["years"][-1]]):
        assert result["rep"] == year["accounts"]["StationEquipment"]["reporters"]
        assert result["fil"] == year["total_reporters"]
        assert result["top"] == sorted(result["top"], reverse=True)


def test_missing_values_stay_missing_and_negative_values_survive_csv():
    out = _node(PRELUDE + """
const rows = compareRows(u, ['C000522'], 'Total', [2011, 2012, 2013, 2025]);
const synth = {C1:[{year:2012,cid:'C1',company:'=Formula Co',report_id:'9',additions_usd:{Total:'-1053064'},footnoted_accounts:[]}],
               C2:[{year:2012,cid:'C2',company:'No account Co',report_id:'8',additions_usd:{},footnoted_accounts:[]}]};
const ranked = rankUtilities(synth, 'Total', 2012);
console.log(JSON.stringify({rows, ranked, csv: rankingCsv(ranked,'Total',2012),
  shares:[ownShare('5','0'), ownShare(null,'5'), ownShare('5',null), ownShare('1','4')]}));""")
    utility = json.loads((DATA / "transmission_utilities.json").read_text())["C000522"]
    held = {f["year"]: f["additions_usd"].get("Total") for f in utility}
    for row in out["rows"]:
        assert row["values"][0]["amount"] == held.get(row["year"])
    assert out["ranked"]["filings"] == 2 and out["ranked"]["reporters"] == 1
    line = out["csv"].split("\r\n")[1]
    assert '"-1053064"' in line and "\"'=Formula Co\"" in line
    assert out["shares"] == [None, None, None, 25]


def test_term_matrix_counts_every_held_category_and_follows_the_cutoff():
    data = json.loads((DATA / "large_load.json").read_text())
    out = _node(PRELUDE + """
const all = termMatrix(ll, {through: ll.captured_at});
const early = termMatrix(ll, {through: '2025-11-30'});
const recs = termMatrix(ll, {through: ll.captured_at, role: 'recommendation'});
console.log(JSON.stringify({all, early, recs}));""")
    expected = sum(len(e["categories"]) for e in data["events"])
    assert sum(c["count"] for row in out["all"]["cells"].values() for c in row.values()) == expected
    assert out["all"]["total"] == len(data["events"])
    for row in out["early"]["cells"].values():
        for cell in row.values():
            assert cell["latest"]["issued_date"] <= "2025-11-30"
    for row in out["recs"]["cells"].values():
        for cell in row.values():
            assert cell["latest"]["passage"]["statement_role"] == "recommendation"
    dominion = out["all"]["cells"]["Virginia Electric and Power Company (Dominion Energy Virginia)"]
    latest = max(e["issued_date"] for e in data["events"]
                 if e["company"].startswith("Virginia Electric") and "allocation" in e["categories"])
    assert dominion["allocation"]["latest"]["issued_date"] == latest
